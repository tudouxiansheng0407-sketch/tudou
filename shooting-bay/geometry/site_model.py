"""
意向场地工作几何模型
====================
重要声明：
本任务运行环境未收到原始建筑平面图 / DWG / 柱距标注图。
下列柱网、柱截面、建筑轮廓均为「工作假设」，一律标注 ASSUMED / 待核实。
禁止把本模型当作已实测的竣工图使用；收到原图后应替换 site_model.json 并重跑。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Tuple

Point = Tuple[float, float]
Polygon = List[Point]


@dataclass
class Assumption:
    key: str
    value: str
    status: str = "待核实"
    source: str = "任务文字条件 / 商业建筑常见柱网经验值"


@dataclass
class Column:
    id: str
    cx: float  # 柱中心 X (m)
    cy: float  # 柱中心 Y (m)
    width: float  # X 向截面 (m)
    depth: float  # Y 向截面 (m)
    assumed: bool = True

    @property
    def footprint(self) -> Polygon:
        hw, hd = self.width / 2, self.depth / 2
        return [
            (self.cx - hw, self.cy - hd),
            (self.cx + hw, self.cy - hd),
            (self.cx + hw, self.cy + hd),
            (self.cx - hw, self.cy + hd),
        ]

    def buffered(self, pad: float) -> Polygon:
        hw, hd = self.width / 2 + pad, self.depth / 2 + pad
        return [
            (self.cx - hw, self.cy - hd),
            (self.cx + hw, self.cy - hd),
            (self.cx + hw, self.cy + hd),
            (self.cx - hw, self.cy + hd),
        ]


@dataclass
class SiteModel:
    """约 844㎡ 斜线意向区域的工作几何模型（矩形近似，待核实）。"""

    name: str = "意向场地一层工作模型"
    # 建筑斜线区域近似外轮廓：5 跨 × 2.5 跨 @ 8.4m → 42.0 × 21.0 = 882㎡（毛），
    # 扣除外墙/设备间后按任务给出的 844㎡ 建筑面积做说明性对照。
    outline: Polygon = field(
        default_factory=lambda: [
            (0.0, 0.0),
            (42.0, 0.0),
            (42.0, 21.0),
            (0.0, 21.0),
        ]
    )
    building_area_m2: float = 844.0  # 任务给定
    usable_area_m2: float = 675.0  # 任务给定
    model_outline_area_m2: float = 42.0 * 21.0  # 882.0 工作轮廓面积
    grid_x: float = 8.4  # 柱中心距 X — ASSUMED
    grid_y: float = 8.4  # 柱中心距 Y — ASSUMED
    column_size: float = 0.60  # 柱截面 — ASSUMED 保守取值
    column_pad: float = 0.15  # 防撞软包 + 安全缓冲 — ASSUMED
    beam_clear_height_m: float = 5.30  # 任务给定梁底净高
    slab_soffit_height_m: float = 5.50  # 任务给定顶部高度
    rim_height_m: float = 3.05
    three_point_m: float = 6.75  # 正面三分，以篮筐中心垂直投影为基准
    free_throw_m: float = 5.65  # FIBA：罚球线距篮板面 5.80，篮心距板 0.15 → 5.65
    ball_radius_m: float = 0.12  # 标准球半径约 0.119–0.125
    station_width_range: Tuple[float, float] = (2.5, 3.0)
    station_depth_range: Tuple[float, float] = (9.0, 9.5)
    corridor_range: Tuple[float, float] = (1.5, 1.8)
    rest_area_range: Tuple[float, float] = (15.0, 25.0)
    lease_target_range: Tuple[float, float] = (200.0, 250.0)
    assumptions: List[Assumption] = field(default_factory=list)
    columns: List[Column] = field(default_factory=list)

    def build_columns(self) -> None:
        """在工作轮廓内按柱网生成柱中心（含边界柱）。"""
        xs = [i * self.grid_x for i in range(0, 6)]  # 0..42
        ys = [i * self.grid_y for i in range(0, 3)]  # 0, 8.4, 16.8  （21m 轮廓内）
        # 南侧 y=0 / 北侧 y=21 为外墙，柱沿外墙内退半柱或贴轴；此处按轴网落柱。
        # 为避免柱落在轮廓外，y 仅取 0, 8.4, 16.8；北边界 21.0 无第三整跨柱列对齐。
        cols: List[Column] = []
        n = 1
        for y in ys:
            for x in xs:
                cols.append(
                    Column(
                        id=f"C{n:02d}",
                        cx=x,
                        cy=y,
                        width=self.column_size,
                        depth=self.column_size,
                        assumed=True,
                    )
                )
                n += 1
        self.columns = cols

    def default_assumptions(self) -> None:
        self.assumptions = [
            Assumption("柱距 X", f"{self.grid_x} m（柱中心）", "待核实", "商业常见经济柱网 8.4m，原图未送达"),
            Assumption("柱距 Y", f"{self.grid_y} m（柱中心）", "待核实", "同上"),
            Assumption("柱截面", f"{self.column_size*1000:.0f}×{self.column_size*1000:.0f} mm", "待核实", "保守假设；实测前不得按更小截面压缩净距"),
            Assumption("柱周缓冲", f"{self.column_pad*1000:.0f} mm", "待核实", "防撞软包+通行安全余量"),
            Assumption("工作轮廓", "42.0×21.0 m ≈ 882㎡", "待核实", "用于逼近任务所述约844㎡斜线区域；非竣工实测"),
            Assumption("建筑面积", f"{self.building_area_m2}㎡", "任务给定", "斜线区域建筑面积"),
            Assumption("实用面积", f"{self.usable_area_m2}㎡", "任务给定", "物业实用口径"),
            Assumption("梁底净高", f"{self.beam_clear_height_m} m", "任务给定", "投篮轨迹关键高度"),
            Assumption("顶部高度", f"{self.slab_soffit_height_m} m", "任务给定", "板底/结构顶部约值"),
            Assumption("罚球距离", f"{self.free_throw_m} m", "规范推算", "FIBA 罚球线距板面5.80−篮心偏距0.15"),
            Assumption("三分距离", f"{self.three_point_m} m", "任务给定", "正面三分，篮心投影基准"),
            Assumption("自动发球机外形", "深度1.20m × 宽2.20m（含收球位）", "待核实", "设备选型前占位；以厂家图纸替换"),
            Assumption("收球网深度", "篮后 0.90 m", "待核实", "柔性隔网+收球通道占位"),
        ]

    def clear_span_x(self) -> float:
        """相邻柱中心间实际可用净距（扣柱宽，不含缓冲）。"""
        return self.grid_x - self.column_size

    def clear_span_x_with_pad(self) -> float:
        return self.grid_x - self.column_size - 2 * self.column_pad

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "disclaimer": (
                "原DWG/柱距图未随本云任务送达。本模型全部柱位与柱截面为工作假设，"
                "对外投资测算前必须以原图或现场实测替换。"
            ),
            "outline": self.outline,
            "building_area_m2": self.building_area_m2,
            "usable_area_m2": self.usable_area_m2,
            "model_outline_area_m2": self.model_outline_area_m2,
            "grid_x": self.grid_x,
            "grid_y": self.grid_y,
            "column_size": self.column_size,
            "column_pad": self.column_pad,
            "beam_clear_height_m": self.beam_clear_height_m,
            "slab_soffit_height_m": self.slab_soffit_height_m,
            "clear_span_x_m": self.clear_span_x(),
            "clear_span_x_with_pad_m": self.clear_span_x_with_pad(),
            "assumptions": [asdict(a) for a in self.assumptions],
            "columns": [asdict(c) for c in self.columns],
        }


def build_site(path: Path | None = None) -> SiteModel:
    site = SiteModel()
    site.default_assumptions()
    site.build_columns()
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(site.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return site


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "outputs" / "site_model.json"
    site = build_site(out)
    print(
        f"columns={len(site.columns)} clear={site.clear_span_x():.2f}m "
        f"clear+pad={site.clear_span_x_with_pad():.2f}m → {out}"
    )
