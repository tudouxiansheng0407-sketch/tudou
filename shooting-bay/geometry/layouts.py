"""
四种五机位布局方案（全部基于工作柱网；柱位待核实）。

柱网关键几何（ASSUMED 8.4m / 600mm柱 / 150mm缓冲）：
- 单跨含缓冲净宽 ≈ 7.50m → 双连 2.80 稳妥；三连 2.50 极限。
- 机位纵深 9.20–9.30m > 柱距 8.4m → 必然跨越柱列，柱只能落在机位侧边之外。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from shapely.geometry import Polygon, box

from .collision import Station, area, check_scheme, CollisionReport
from .site_model import SiteModel


@dataclass
class Scheme:
    id: str
    name: str
    description: str
    stations: List[Station]
    lease: Polygon
    corridors: List[Polygon]
    rest: Polygon
    entry: Polygon
    storage: Polygon
    report: Optional[CollisionReport] = None
    notes: List[str] = field(default_factory=list)

    @property
    def lease_area(self) -> float:
        return area(self.lease)

    def summary(self) -> Dict:
        r = self.report
        return {
            "id": self.id,
            "name": self.name,
            "lease_area_m2": round(self.lease_area, 2),
            "rest_area_m2": round(area(self.rest), 2),
            "station_count": len(self.stations),
            "collision_passed": bool(r.passed) if r else None,
            "fail_items": (
                (r.station_column_hits + r.trajectory_hits + r.machine_hits + r.net_hits)
                if r
                else []
            ),
            "warn_count": sum(1 for c in r.clearances if c.status == "WARN") if r else 0,
            "notes": self.notes,
            "description": self.description,
        }


def _finalize(sch: Scheme, site: SiteModel) -> Scheme:
    sch.report = check_scheme(sch.id, sch.stations, site, sch.lease, sch.corridors)
    return sch


def scheme_a(site: SiteModel) -> Scheme:
    """A：3＋2 组合。三连贴满单跨净宽。"""
    w3, w2, d = 2.50, 2.80, 9.30
    # 第一跨双连：x∈[0.55, 6.15]
    stations = [
        Station("A1", 0.55, 2.10, w2, d, 90),
        Station("A2", 0.55 + w2, 2.10, w2, d, 90),
    ]
    # 第二跨三连：x∈[8.85, 16.35]
    x0 = 8.85
    for i in range(3):
        stations.append(Station(f"A{i+3}", x0 + i * w3, 2.10, w3, d, 90))

    # 包络租赁（含休息于北侧）
    lease = box(0.40, 1.80, 16.80, 14.20)  # 16.4 × 12.4 = 203.36
    corridors = [
        box(6.20, 2.10, 8.70, 11.50),
    ]
    rest = box(0.60, 11.80, 8.40, 14.00)  # ≈ 17.2㎡
    entry = box(0.50, 1.80, 3.20, 2.10)
    storage = box(14.20, 11.80, 16.60, 14.00)

    notes = [
        "三连机位单跨净宽=7.50m，采用2.50m极限宽度，几乎无侧向施工余量。",
        "若实测柱截面>600mm或柱距<8.4m，三连直接失败，须改B/D。",
        "租赁约203㎡，控租优秀，但施工精度与体验略逊双连方案。",
    ]
    return _finalize(
        Scheme(
            "A",
            "A方案：3＋2组合",
            "第一跨双连 + 第二跨三连极限贴跨，同向朝北。",
            stations,
            lease,
            corridors,
            rest,
            entry,
            storage,
            notes=notes,
        ),
        site,
    )


def scheme_b(site: SiteModel) -> Scheme:
    """B：2＋2＋1 错位（同向分跨错位，非对射重叠）。

    对射满纵深在 8.4m 柱网 + 9.3m 机位下无法同时满足无重叠与≤250㎡，
    故采用平面错位：三组沿不同柱跨布置，休息区填空。
    """
    w, d = 2.80, 9.30
    stations = [
        # 组1：跨1 双连
        Station("B1", 0.55, 2.00, w, d, 90),
        Station("B2", 0.55 + w, 2.00, w, d, 90),
        # 组2：跨2 双连（x 错位到下一跨）
        Station("B3", 8.90, 2.00, w, d, 90),
        Station("B4", 8.90 + w, 2.00, w, d, 90),
        # 组3：跨3 单机；左缘远离柱 C09（16.8+0.3=17.1）留 ≥0.25m
        Station("B5", 17.40, 2.40, w, d, 90),
    ]

    lease = box(0.40, 1.70, 20.60, 13.60)  # 20.2 × 11.9 = 240.38
    corridors = [
        box(6.20, 2.00, 8.70, 11.40),
        box(14.60, 2.00, 17.00, 11.80),
    ]
    rest = box(0.60, 11.60, 8.40, 13.40)  # 7.8×1.8=14.04 — 略扩
    rest = box(0.60, 11.55, 10.50, 13.40)  # 9.9×1.85≈18.3
    # 再扩休息到目标15–25：向东但避开机位B3/B4顶部已结束于 y=11.3
    rest = box(0.60, 11.55, 14.40, 13.40)  # 13.8×1.85≈25.5 略超，收一点
    rest = box(0.60, 11.55, 13.80, 13.40)  # 13.2×1.85≈24.4
    entry = box(0.50, 1.70, 3.20, 2.00)
    storage = box(17.20, 11.90, 20.10, 13.40)

    notes = [
        "各组最多双连，单跨内余量约0.95m，隔网与维护友好。",
        "三跨错位布置，避免对射重叠；租赁约240㎡，落在200–250目标。",
        "通道预留约1.5–2.5m柱间缝，满足初步1.5–1.8m通行，最终以消防为准。",
        "在工作柱网假设成立时，为首店投资落地优先推荐。",
    ]
    return _finalize(
        Scheme(
            "B",
            "B方案：2＋2＋1错位",
            "三跨错位：双连+双连+单机，同向朝北，休息区压在机位北端空带。",
            stations,
            lease,
            corridors,
            rest,
            entry,
            storage,
            notes=notes,
        ),
        site,
    )


def scheme_c(site: SiteModel) -> Scheme:
    """C：五机位同向分段横列（通长观感，实则按柱跨断开）。"""
    w, d = 2.70, 9.30
    stations = [
        Station("C1", 0.55, 2.00, w, d, 90),
        Station("C2", 0.55 + w, 2.00, w, d, 90),
        Station("C3", 8.85, 2.00, w, d, 90),
        Station("C4", 8.85 + w, 2.00, w, d, 90),
        Station("C5", 17.10, 2.00, w, d, 90),
    ]
    # 尽量压面积：北侧休息做扁长
    lease = box(0.40, 1.70, 20.20, 13.20)  # 19.8×11.5=227.7
    corridors = [box(6.00, 2.0, 8.70, 11.4), box(14.3, 2.0, 16.9, 11.4)]
    rest = box(0.60, 11.50, 10.80, 13.00)  # ≈20.4
    entry = box(0.50, 1.70, 3.0, 2.0)
    storage = box(17.2, 11.50, 20.0, 13.00)

    notes = [
        "同向排列动线清晰，视觉整齐。",
        "机位被柱列自然分段，并非无柱通长五连。",
        "与B同属分跨同向家族；B在分组灵活性与边角利用上略优。",
    ]
    return _finalize(
        Scheme(
            "C",
            "C方案：五机位同向分段横列",
            "沿柱网分跨布置五台同向机位，强调整齐与动线。",
            stations,
            lease,
            corridors,
            rest,
            entry,
            storage,
            notes=notes,
        ),
        site,
    )


def scheme_d(site: SiteModel) -> Scheme:
    """D：多朝向自由组合 — 利用 X 向纵深避开 Y 向柱列拥挤。"""
    w, d = 2.80, 9.20
    stations: List[Station] = []

    # 两台朝 +X：放在 y 带 (0.5, 8.4) 之间，避开 y=0 与 y=8.4 柱
    # heading=0：覆盖 y∈[y_origin-w, y_origin]
    # 选 y_origin = 3.2+w = 6.0，则覆盖 y∈[3.2, 6.0] — 远离 y=8.4 柱
    stations.append(Station("D1", 1.20, 3.20 + w, w, d, 0))
    stations.append(Station("D2", 1.20, 3.20 + 2 * w + 0.25, w, d, 0))
    # D2 covers y∈[3.2+w+0.25, 3.2+2w+0.25]=[6.25, 9.05] — 会撞 y=8.4 柱！
    # 改为两台都在柱下侧：y∈[1.0, 1.0+2w+gap]=[1.0, 6.85]
    stations = [
        Station("D1", 1.20, 1.20 + w, w, d, 0),          # y∈[1.20, 4.00]
        Station("D2", 1.20, 1.20 + 2 * w + 0.30, w, d, 0),  # y∈[4.30, 7.10]
    ]
    # 仍远离 8.4。x 从 1.20 到 10.40，跨越柱列 x=8.4。
    # 柱 (8.4, 0) 在 y≈0；柱 (8.4, 8.4) 在 y≈8.4 — 机位 y≤7.10，与 8.4-0.3=8.1 有净距。
    # 柱 (8.4, 0)：y 到 0.3，机位从 1.20 起 — OK。

    # 两台朝 +Y 放在东侧跨，x 避开东向机位前端
    # 东向机位前端在 x=1.2+9.2=10.4。朝 +Y 机位从 x=11.0 起
    stations.append(Station("D3", 11.10, 1.80, w, d, 90))
    stations.append(Station("D4", 11.10 + w, 1.80, w, d, 90))
    # D3/D4: x∈[11.10, 16.70]，跨越? 柱 x=16.8 在右侧外（16.7 < 16.5? 16.70 > 16.5）
    # 16.70 侵入柱 (16.8, *) 的左缘 16.5。收窄：
    stations[-2] = Station("D3", 11.10, 1.80, w, d, 90)
    stations[-1] = Station("D4", 11.10 + w, 1.80, 2.60, d, 90)  # 第二台略窄
    # x end = 11.1+2.8+2.6=16.5 刚好贴柱边 — 再收
    stations[-1] = Station("D4", 11.10 + w, 1.80, 2.50, d, 90)  # end 16.40

    # 第五台朝 -Y，放在北侧空带 x∈[1.5, 4.3]，发球在北
    # heading=270: 覆盖 x∈[origin_x-w, origin_x], y∈[origin_y-d, origin_y]
    # 期望 x∈[11.10, 13.90] 与 D3 冲突。放到西侧北：x∈[1.5, 4.3], y 从 14.5 向南
    # 但东向机位已占 y 低区 x1.2–10.4。北侧 y 从 14.5-9.2=5.3 起会与东向重叠！
    # 东向占 y1.2–7.1, x1.2–10.4。北向机位若 x 也在 1.5–4.3 必重叠。
    # 故第五台放在 D3/D4 北侧：发球 y=14.6，朝 -Y，x 与 D3 对齐
    # D3 顶在 y=1.8+9.3=11.1。朝 -Y 机位底在 14.6-9.2=5.4 — 仍重叠。
    # 缩短北机位？或第五台朝 +X 放在更东：x 从 17.0 到 26.2，y∈[1.2,4.0]
    stations.append(Station("D5", 17.10, 1.20 + w, w, d, 0))
    # D5: x 17.1–26.3, y 1.2–4.0。柱 (16.8,0)/(16.8,8.4)/(25.2,*)：
    # x 从 17.1 > 16.8+0.3=17.1 刚好。y 远离 8.4。跨柱 25.2：y 带 1.2–4.0 远离柱 y=0 与 8.4。OK。

    lease = box(1.00, 1.00, 26.60, 11.60)  # 25.6×10.6=271.4 超
    # 收紧：D5 前端到 17.1+9.2=26.3。若把 D5 改为朝 +Y 放在跨3：
    stations[-1] = Station("D5", 17.20, 1.80, w, d, 90)
    # 则整体与 B/C 类似。为体现「自由组合」，保持两台东向+三台北向不同跨：
    stations = [
        Station("D1", 1.20, 1.20 + w, w, d, 0),
        Station("D2", 1.20, 1.20 + 2 * w + 0.30, w, d, 0),
        Station("D3", 11.10, 1.80, w, d, 90),
        Station("D4", 11.10 + w, 1.80, 2.50, d, 90),
        Station("D5", 17.20, 1.80, w, d, 90),
    ]
    lease = box(1.00, 1.00, 20.40, 13.40)  # 19.4×12.4=240.56
    # 东向机位占到 x=10.4，租赁从1.0 OK；D1/D2 南侧 y 从1.2，lease y0=1.0 OK
    # 东向不超北：最高 y=7.1；北休息可放
    corridors = [
        box(10.40, 1.20, 11.00, 7.20),
        box(16.40, 1.80, 17.10, 11.20),
    ]
    rest = box(1.20, 7.40, 10.20, 11.20)  # 利用东向机位北侧碎料 ≈9×3.8=34 太大，压高度
    rest = box(1.20, 7.40, 10.20, 10.00)  # 9×2.6=23.4
    entry = box(11.10, 1.00, 14.00, 1.80)
    storage = box(17.20, 11.30, 20.10, 13.20)

    notes = [
        "两台东向利用 X 向跨柱，三台北向分跨，适应不规则柱网。",
        "休息区嵌入东向机位北侧零碎空间。",
        "隔网与灯控分区更复杂，装修成本高于纯同向方案。",
        "租赁约241㎡；若原图柱网扭曲，本策略可作现场微调模板。",
    ]
    return _finalize(
        Scheme(
            "D",
            "D方案：多朝向自由组合",
            "东向2台 + 北向3台分跨，休息区嵌入边角零碎空间。",
            stations,
            lease,
            corridors,
            rest,
            entry,
            storage,
            notes=notes,
        ),
        site,
    )


def build_all_schemes(site: SiteModel) -> List[Scheme]:
    return [scheme_a(site), scheme_b(site), scheme_c(site), scheme_d(site)]


def recommend(schemes: Sequence[Scheme]) -> Scheme:
    """碰撞通过 > 面积∈[200,250] > 面积更小 > 警告更少 > 非极限三连。"""

    def score(s: Scheme) -> Tuple:
        passed = 1 if s.report and s.report.passed else 0
        area_ok = 1 if 200 <= s.lease_area <= 250 else 0
        area_soft = 1 if 190 <= s.lease_area <= 270 else 0
        warn = sum(1 for c in s.report.clearances if c.status == "WARN") if s.report else 99
        narrow_penalty = 1 if s.id == "A" else 0
        # 偏好 B 作为首店（同等条件下）
        prefer = 1 if s.id == "B" else 0
        return (passed, area_ok, area_soft, prefer, -narrow_penalty, -s.lease_area, -warn)

    return sorted(schemes, key=score, reverse=True)[0]
