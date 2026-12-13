"""几何碰撞与净距校核（基于 shapely，禁止仅凭视觉判断）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from .site_model import Column, SiteModel

Point = Tuple[float, float]


@dataclass
class Station:
    id: str
    # 轴对齐外包：origin 为靠近发球机一端的左下角（本地坐标系再旋转）
    x: float
    y: float
    width: float  # 垂直于投篮方向的净宽
    depth: float  # 沿投篮方向的纵深
    heading_deg: float  # 0=投篮朝 +Y，90=朝 +X，180=朝 -Y，270=朝 -X
    rim_from_front: float = 0.90  # 篮心距机位前端（收球侧）

    def polygon(self) -> Polygon:
        # 本地：x∈[0,w], y∈[0,d]，投篮朝 +local_y，前端 y=d，后端(发球) y=0
        corners = [
            (0.0, 0.0),
            (self.width, 0.0),
            (self.width, self.depth),
            (0.0, self.depth),
        ]
        return Polygon([self._world(p) for p in corners])

    def _world(self, local: Point) -> Point:
        """heading_deg：投篮方向，0=+X，90=+Y，180=-X，270=-Y。
        本地：原点=发球端左下角，+lx=机位宽度方向，+ly=朝向篮筐。
        """
        import math

        lx, ly = local
        rad = math.radians(self.heading_deg)
        # 宽度轴 = 投篮方向逆时针 90°；纵深轴 = 投篮方向
        wx = self.x + lx * math.sin(rad) + ly * math.cos(rad)
        wy = self.y - lx * math.cos(rad) + ly * math.sin(rad)
        return (wx, wy)

    def rim_point(self) -> Point:
        return self._world((self.width / 2, self.depth - self.rim_from_front))

    def shoot_point(self, distance_from_rim: float) -> Point:
        # 沿投篮反方向后退
        return self._world(
            (self.width / 2, self.depth - self.rim_from_front - distance_from_rim)
        )

    def trajectory_corridor(self, site: SiteModel, lane_half_width: float = 0.45) -> Polygon:
        """正面罚球/三分轨迹走廊（水平投影），用于柱干涉检查。"""
        rim = self.rim_point()
        start = self.shoot_point(site.three_point_m)
        line = LineString([start, rim])
        return line.buffer(lane_half_width, cap_style=2)

    def machine_box(self, depth: float = 1.20, width: float = 2.20) -> Polygon:
        # 后端居中放置发球机占位
        x0 = (self.width - width) / 2
        corners = [(x0, 0.05), (x0 + width, 0.05), (x0 + width, 0.05 + depth), (x0, 0.05 + depth)]
        return Polygon([self._world(p) for p in corners])

    def net_zone(self) -> Polygon:
        # 前端收球网带
        corners = [
            (0.0, self.depth - self.rim_from_front - 0.2),
            (self.width, self.depth - self.rim_from_front - 0.2),
            (self.width, self.depth),
            (0.0, self.depth),
        ]
        return Polygon([self._world(p) for p in corners])


@dataclass
class ClearanceRecord:
    station_id: str
    column_id: str
    min_distance_m: float
    status: str  # PASS / FAIL / WARN
    note: str


@dataclass
class CollisionReport:
    scheme_id: str
    station_column_hits: List[str]
    trajectory_hits: List[str]
    machine_hits: List[str]
    net_hits: List[str]
    corridor_hits: List[str]
    clearances: List[ClearanceRecord]
    passed: bool

    def to_rows(self) -> List[Dict]:
        rows = []
        for c in self.clearances:
            rows.append(
                {
                    "scheme": self.scheme_id,
                    "station": c.station_id,
                    "column": c.column_id,
                    "min_clear_m": round(c.min_distance_m, 3),
                    "status": c.status,
                    "note": c.note,
                }
            )
        return rows


def column_polygon(col: Column, pad: float = 0.0) -> Polygon:
    pts = col.buffered(pad) if pad > 0 else col.footprint
    return Polygon(pts)


def min_distance_station_column(station: Station, col: Column) -> float:
    return station.polygon().distance(column_polygon(col))


def check_scheme(
    scheme_id: str,
    stations: Sequence[Station],
    site: SiteModel,
    lease_poly: Optional[Polygon] = None,
    corridor_polys: Optional[Sequence[Polygon]] = None,
    min_clear: float = 0.05,
) -> CollisionReport:
    """
    完整碰撞检查：
    - 柱不得进入机位训练区
    - 柱不得干涉发球机与收球网
    - 柱不得阻挡正面投篮轨迹走廊
    - 柱不得侵占公共通道
    """
    station_hits: List[str] = []
    traj_hits: List[str] = []
    machine_hits: List[str] = []
    net_hits: List[str] = []
    corridor_hits: List[str] = []
    clearances: List[ClearanceRecord] = []

    col_polys = [(c, column_polygon(c)) for c in site.columns]
    col_pad_polys = [(c, column_polygon(c, site.column_pad)) for c in site.columns]

    for st in stations:
        sp = st.polygon()
        traj = st.trajectory_corridor(site)
        machine = st.machine_box()
        net = st.net_zone()

        for col, cp in col_polys:
            d = sp.distance(cp)
            # 若相交，distance=0
            intersects = sp.intersects(cp) and not sp.touches(cp)
            overlap = sp.intersection(cp).area if intersects else 0.0
            if intersects and overlap > 1e-6:
                station_hits.append(f"{st.id}∩{col.id}")
                status = "FAIL"
                note = f"柱侵入训练区，重叠面积≈{overlap:.3f}㎡"
            elif d < min_clear:
                status = "WARN"
                note = f"净距过小 {d:.3f}m"
            else:
                status = "PASS"
                note = "无侵入"
            clearances.append(
                ClearanceRecord(st.id, col.id, d if not intersects else 0.0, status, note)
            )

        for col, cp in col_polys:
            if traj.intersects(cp) and traj.intersection(cp).area > 1e-6:
                traj_hits.append(f"{st.id}-traj∩{col.id}")
            if machine.intersects(cp) and machine.intersection(cp).area > 1e-6:
                machine_hits.append(f"{st.id}-machine∩{col.id}")
            if net.intersects(cp) and net.intersection(cp).area > 1e-6:
                net_hits.append(f"{st.id}-net∩{col.id}")

        # 缓冲柱对训练区的软干涉（允许贴边但记录）
        for col, cpp in col_pad_polys:
            if sp.intersects(cpp) and sp.intersection(cpp).area > 1e-4:
                # 仅当实体柱未侵入时记 WARN
                if f"{st.id}∩{col.id}" not in station_hits:
                    clearances.append(
                        ClearanceRecord(
                            st.id,
                            col.id,
                            sp.distance(column_polygon(col)),
                            "WARN",
                            "侵入柱周软包缓冲带（可接受若软包可减薄，仍建议复核）",
                        )
                    )

    if corridor_polys:
        for i, corridor in enumerate(corridor_polys):
            for col, cp in col_polys:
                if corridor.intersects(cp) and corridor.intersection(cp).area > 1e-6:
                    corridor_hits.append(f"corridor{i+1}∩{col.id}")

    # 机位之间不得严重重叠
    for i, a in enumerate(stations):
        for b in stations[i + 1 :]:
            inter = a.polygon().intersection(b.polygon())
            if inter.area > 0.05:
                station_hits.append(f"{a.id}∩{b.id}(overlap={inter.area:.2f})")

    if lease_poly is not None:
        for st in stations:
            if not lease_poly.buffer(0.01).contains(st.polygon()):
                station_hits.append(f"{st.id}超出租赁边界")

    passed = not (station_hits or traj_hits or machine_hits or net_hits or corridor_hits)
    # WARN-only still counts as passed for hard collision, but we track FAIL notes
    hard_fail = any(c.status == "FAIL" for c in clearances) or bool(
        station_hits or traj_hits or machine_hits or net_hits
    )
    return CollisionReport(
        scheme_id=scheme_id,
        station_column_hits=station_hits,
        trajectory_hits=traj_hits,
        machine_hits=machine_hits,
        net_hits=net_hits,
        corridor_hits=corridor_hits,
        clearances=clearances,
        passed=not hard_fail,
    )


def lease_rectangle(x0: float, y0: float, w: float, h: float) -> Polygon:
    return box(x0, y0, x0 + w, y0 + h)


def area(poly: Polygon) -> float:
    return float(poly.area)
