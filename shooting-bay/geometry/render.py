"""出图：柱网识别、四方案平面、推荐尺寸图、剖面、DXF/SVG/PNG。"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import ezdxf
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.collections import PatchCollection
from matplotlib.patches import FancyBboxPatch, Polygon as MplPolygon, Rectangle
import numpy as np
from shapely.geometry import Polygon

from .collision import Station
from .layouts import Scheme
from .site_model import SiteModel
from .trajectory import analyze_height, sample_trajectory, results_to_dicts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
SVG = OUT / "svg"
PNG = OUT / "png"
DXF = OUT / "dxf"
CSV = OUT / "csv"
REP = OUT / "reports"


def _poly_xy(poly: Polygon):
    x, y = poly.exterior.xy
    return list(x), list(y)


def _setup_cn_font():
    plt.rcParams["font.sans-serif"] = [
        "WenQuanYi Micro Hei",
        "WenQuanYi Zen Hei",
        "Droid Sans Fallback",
        "Noto Sans CJK SC",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False


def draw_site_base(ax, site: SiteModel, show_dims: bool = True):
    ox, oy = _poly_xy(Polygon(site.outline))
    ax.plot(ox, oy, color="#1a1a1a", lw=1.6, label="工作轮廓(待核实)")
    ax.fill(ox, oy, color="#f3f1ec", alpha=0.5)

    for col in site.columns:
        hw, hd = col.width / 2, col.depth / 2
        ax.add_patch(
            Rectangle(
                (col.cx - hw, col.cy - hd),
                col.width,
                col.depth,
                facecolor="#2b2b2b",
                edgecolor="#000",
                lw=0.6,
                zorder=5,
            )
        )
        # 缓冲
        pad = site.column_pad
        ax.add_patch(
            Rectangle(
                (col.cx - hw - pad, col.cy - hd - pad),
                col.width + 2 * pad,
                col.depth + 2 * pad,
                fill=False,
                linestyle="--",
                edgecolor="#999",
                lw=0.5,
                zorder=4,
            )
        )
        ax.text(col.cx, col.cy, col.id, ha="center", va="center", fontsize=5, color="white", zorder=6)

    if show_dims:
        # 柱距标注（中心距）
        ax.annotate(
            "",
            xy=(8.4, -1.2),
            xytext=(0, -1.2),
            arrowprops=dict(arrowstyle="<->", color="#444", lw=0.8),
        )
        ax.text(4.2, -1.6, f"柱距 {site.grid_x}m (中心) 待核实", ha="center", fontsize=7, color="#444")
        ax.annotate(
            "",
            xy=(-1.2, 8.4),
            xytext=(-1.2, 0),
            arrowprops=dict(arrowstyle="<->", color="#444", lw=0.8),
        )
        ax.text(
            -1.7,
            4.2,
            f"柱距 {site.grid_y}m\n(中心) 待核实",
            ha="center",
            va="center",
            fontsize=7,
            color="#444",
            rotation=90,
        )

    ax.set_aspect("equal")
    ax.grid(True, lw=0.3, color="#ddd")


def draw_station(ax, st: Station, color: str, site: SiteModel):
    x, y = _poly_xy(st.polygon())
    ax.fill(x, y, color=color, alpha=0.35, edgecolor="#222", lw=1.0, zorder=3)
    rim = st.rim_point()
    ft = st.shoot_point(site.free_throw_m)
    tp = st.shoot_point(site.three_point_m)
    ax.plot([tp[0], rim[0]], [tp[1], rim[1]], color="#c0392b", lw=0.9, zorder=4)
    ax.scatter([rim[0]], [rim[1]], c="#e74c3c", s=18, zorder=5, marker="o")
    ax.scatter([ft[0]], [ft[1]], c="#2980b9", s=10, zorder=5, marker="s")
    ax.scatter([tp[0]], [tp[1]], c="#27ae60", s=10, zorder=5, marker="^")
    # 发球机
    mx, my = _poly_xy(st.machine_box())
    ax.fill(mx, my, color="#555", alpha=0.5, zorder=4)
    # 编号与方向
    cx = sum(x[:-1]) / (len(x) - 1)
    cy = sum(y[:-1]) / (len(y) - 1)
    ax.text(cx, cy, st.id, ha="center", va="center", fontsize=8, fontweight="bold", zorder=6)
    # 箭头
    rad = math.radians(st.heading_deg)
    ax.annotate(
        "",
        xy=(rim[0] + 0.3 * math.cos(rad), rim[1] + 0.3 * math.sin(rad)),
        xytext=(rim[0] - 1.2 * math.cos(rad), rim[1] - 1.2 * math.sin(rad)),
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.2),
        zorder=6,
    )


def save_fig(fig, name: str):
    SVG.mkdir(parents=True, exist_ok=True)
    PNG.mkdir(parents=True, exist_ok=True)
    fig.savefig(SVG / f"{name}.svg", bbox_inches="tight")
    fig.savefig(PNG / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def render_column_map(site: SiteModel):
    _setup_cn_font()
    fig, ax = plt.subplots(figsize=(14, 8))
    draw_site_base(ax, site)
    clear = site.clear_span_x()
    clear_p = site.clear_span_x_with_pad()
    ax.set_xlim(-3, 45)
    ax.set_ylim(-3, 24)
    ax.set_title(
        "01 原始建筑柱网识别图（工作模型）｜意向场地｜比例示意 1:200\n"
        f"柱截面假设 {site.column_size*1000:.0f}×{site.column_size*1000:.0f}mm｜"
        f"中心距 {site.grid_x}m｜净距 {clear:.2f}m｜含缓冲净距 {clear_p:.2f}m｜全部待核实",
        fontsize=11,
    )
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    note = (
        "声明：任务环境未收到原DWG/柱距标注图。本图为按任务面积与常见8.4m柱网生成的工作几何模型，\n"
        "不得直接作为竣工依据。收到原图后须替换柱坐标并重跑碰撞校核。"
    )
    ax.text(0.5, -2.7, note, fontsize=7, color="#822")
    save_fig(fig, "01_column_grid_identification")


def render_scheme(site: SiteModel, scheme: Scheme, fname: str, title_prefix: str):
    _setup_cn_font()
    fig, ax = plt.subplots(figsize=(14, 9))
    draw_site_base(ax, site, show_dims=False)
    lx, ly = _poly_xy(scheme.lease)
    ax.plot(lx, ly, color="#0b6e4f", lw=2.2, label="租赁边界")
    ax.fill(lx, ly, color="#0b6e4f", alpha=0.06)
    for c in scheme.corridors:
        cx, cy = _poly_xy(c)
        ax.fill(cx, cy, color="#f1c40f", alpha=0.25, label="公共通道")
    rx, ry = _poly_xy(scheme.rest)
    ax.fill(rx, ry, color="#3498db", alpha=0.3, label="休息区")
    ex, ey = _poly_xy(scheme.entry)
    ax.fill(ex, ey, color="#9b59b6", alpha=0.4, label="门禁入口")
    sx, sy = _poly_xy(scheme.storage)
    ax.fill(sx, sy, color="#95a5a6", alpha=0.4, label="储物/清洁")

    colors = ["#e67e22", "#1abc9c", "#8e44ad", "#2980b9", "#c0392b"]
    for i, st in enumerate(scheme.stations):
        draw_station(ax, st, colors[i % len(colors)], site)

    # 尺寸：租赁宽高
    minx, miny, maxx, maxy = scheme.lease.bounds
    ax.annotate(
        "",
        xy=(maxx, miny - 0.8),
        xytext=(minx, miny - 0.8),
        arrowprops=dict(arrowstyle="<->", color="#0b6e4f"),
    )
    ax.text(
        (minx + maxx) / 2,
        miny - 1.2,
        f"租赁面宽 {maxx-minx:.2f}m",
        ha="center",
        fontsize=8,
        color="#0b6e4f",
    )
    ax.annotate(
        "",
        xy=(minx - 0.8, maxy),
        xytext=(minx - 0.8, miny),
        arrowprops=dict(arrowstyle="<->", color="#0b6e4f"),
    )
    ax.text(
        minx - 1.3,
        (miny + maxy) / 2,
        f"进深 {maxy-miny:.2f}m",
        ha="center",
        va="center",
        fontsize=8,
        color="#0b6e4f",
        rotation=90,
    )

    passed = "通过" if scheme.report and scheme.report.passed else "未通过"
    ax.set_title(
        f"{title_prefix}{scheme.name}｜租赁面积 {scheme.lease_area:.1f}㎡｜碰撞校核：{passed}\n"
        f"意向场地｜机位{len(scheme.stations)}｜休息区{scheme.rest.area:.1f}㎡｜比例示意",
        fontsize=11,
    )
    ax.set_xlim(minx - 4, maxx + 4)
    ax.set_ylim(miny - 3, maxy + 3)
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    # 去重图例
    handles, labels = ax.get_legend_handles_labels()
    uniq = dict(zip(labels, handles))
    ax.legend(uniq.values(), uniq.keys(), loc="upper right", fontsize=7, framealpha=0.9)
    for n in scheme.notes[:3]:
        pass
    ax.text(
        minx,
        maxy + 1.5,
        "；".join(scheme.notes[:2]),
        fontsize=6.5,
        color="#333",
        wrap=True,
    )
    save_fig(fig, fname)


def render_section(site: SiteModel):
    _setup_cn_font()
    fig, ax = plt.subplots(figsize=(12, 7))
    depth = 9.30
    rim_from_front = 0.90
    rim_x = depth - rim_from_front
    # 空间轮廓
    ax.add_patch(Rectangle((0, 0), depth, site.slab_soffit_height_m, fill=False, lw=1.5, color="#222"))
    ax.axhline(site.beam_clear_height_m, color="#e67e22", ls="--", lw=1.2, label=f"梁底 {site.beam_clear_height_m}m")
    ax.axhline(site.slab_soffit_height_m, color="#222", ls="-", lw=1.0, label=f"顶部 {site.slab_soffit_height_m}m")
    ax.axhline(4.80, color="#8e44ad", ls=":", lw=1.0, label="灯具底标高假设 4.80m（待核实）")
    # 篮筐
    ax.plot([rim_x - 0.23, rim_x + 0.23], [site.rim_height_m, site.rim_height_m], color="#c0392b", lw=3)
    ax.plot([rim_x + 0.23, rim_x + 0.23], [site.rim_height_m, site.rim_height_m + 0.9], color="#7f8c8d", lw=2)
    ax.text(rim_x, site.rim_height_m - 0.25, "篮筐 3.05m", ha="center", fontsize=8, color="#c0392b")
    # 收球网
    ax.add_patch(
        Rectangle((rim_x + 0.1, 0), depth - rim_x - 0.1, 4.5, facecolor="#222", alpha=0.08, label="收球网区")
    )
    # 发球机
    ax.add_patch(Rectangle((0.05, 0), 1.20, 1.60, facecolor="#555", alpha=0.5, label="自动收发球机占位"))
    # 三分/罚球点
    ft_x = rim_x - site.free_throw_m
    tp_x = rim_x - site.three_point_m
    ax.axvline(ft_x, color="#2980b9", ls="--", lw=0.8)
    ax.axvline(tp_x, color="#27ae60", ls="--", lw=0.8)
    ax.text(ft_x, 0.2, "罚球", ha="center", fontsize=7, color="#2980b9")
    ax.text(tp_x, 0.45, "三分 6.75m", ha="center", fontsize=7, color="#27ae60")

    # 轨迹
    trajs = [
        (2.10, 48.0, site.three_point_m, "#27ae60", "三分标准"),
        (2.00, 52.0, site.three_point_m, "#e67e22", "三分高弧"),
        (1.80, 55.0, site.three_point_m, "#c0392b", "极限高弧"),
        (2.00, 50.0, site.free_throw_m, "#2980b9", "罚球"),
    ]
    for y0, ang, dist, col, lab in trajs:
        try:
            xs, ys = sample_trajectory(dist, y0, site.rim_height_m, ang)
            ax.plot(tp_x + (site.three_point_m - dist) + xs if dist != site.three_point_m else tp_x + xs, ys, color=col, lw=1.3, label=lab)
            # 修正：统一从对应出手点起算
        except ValueError:
            continue
    # 重画正确轨迹
    ax.lines = [ln for ln in ax.lines if ln.get_label() in ["梁底", "顶部"] or True]
    # clear and redraw trajectories properly
    for artist in list(ax.lines):
        if artist.get_label() in ("三分标准", "三分高弧", "极限高弧", "罚球") or artist.get_color() in (
            "#27ae60",
            "#e67e22",
            "#c0392b",
            "#2980b9",
        ):
            # keep markers; simpler: just plot again with correct x
            pass

    # Plot trajectories from release x
    for y0, ang, dist, col, lab in trajs:
        try:
            xs, ys = sample_trajectory(dist, y0, site.rim_height_m, ang)
            x0 = rim_x - dist
            ax.plot(x0 + xs, ys, color=col, lw=1.6, label=lab)
            ax.plot(x0 + xs, ys + site.ball_radius_m, color=col, lw=0.6, ls=":", alpha=0.8)
        except ValueError:
            continue

    ax.set_xlim(-0.3, depth + 0.3)
    ax.set_ylim(0, 6.2)
    ax.set_aspect("equal")
    ax.set_xlabel("纵深 (m) — 左：发球端 / 右：篮筐与收球网")
    ax.set_ylabel("高度 (m)")
    ax.set_title(
        "07 投篮位纵向剖面及层高分析｜意向场地\n"
        "虚线为球半径外包络；梁底5.3m不得未经验证直接认定满足全部高弧三分",
        fontsize=11,
    )
    ax.legend(loc="upper left", fontsize=7, ncol=2)
    ax.text(
        0.1,
        5.85,
        "须现场实测：梁底实高、空调风管底、灯具底、网吊点；并做真人抛球验证高弧三分",
        fontsize=7,
        color="#822",
    )
    save_fig(fig, "07_section_height_analysis")


def export_dxf(site: SiteModel, schemes: Sequence[Scheme], recommended: Scheme):
    DXF.mkdir(parents=True, exist_ok=True)
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    doc.layers.add("OUTLINE", color=7)
    doc.layers.add("COLUMN", color=8)
    doc.layers.add("COLUMN_PAD", color=8)
    doc.layers.add("LEASE", color=3)
    doc.layers.add("STATION", color=1)
    doc.layers.add("REST", color=5)
    doc.layers.add("CORRIDOR", color=2)
    doc.layers.add("TEXT", color=7)

    # 柱网图
    for p1, p2 in zip(site.outline, site.outline[1:] + [site.outline[0]]):
        msp.add_line(p1, p2, dxfattribs={"layer": "OUTLINE"})
    for col in site.columns:
        hw, hd = col.width / 2, col.depth / 2
        msp.add_lwpolyline(
            [
                (col.cx - hw, col.cy - hd),
                (col.cx + hw, col.cy - hd),
                (col.cx + hw, col.cy + hd),
                (col.cx - hw, col.cy + hd),
            ],
            close=True,
            dxfattribs={"layer": "COLUMN"},
        )
        msp.add_text(col.id, dxfattribs={"layer": "TEXT", "height": 0.35}).set_placement((col.cx, col.cy))

    def add_poly(poly: Polygon, layer: str):
        coords = list(poly.exterior.coords)
        msp.add_lwpolyline(coords, close=True, dxfattribs={"layer": layer})

    add_poly(recommended.lease, "LEASE")
    add_poly(recommended.rest, "REST")
    for c in recommended.corridors:
        add_poly(c, "CORRIDOR")
    for st in recommended.stations:
        add_poly(st.polygon(), "STATION")
        rim = st.rim_point()
        msp.add_circle(rim, 0.23, dxfattribs={"layer": "STATION"})
        msp.add_text(st.id, dxfattribs={"layer": "TEXT", "height": 0.4}).set_placement(st.rim_point())

    doc.saveas(DXF / "recommended_layout.dxf")

    # 全方案一体
    doc2 = ezdxf.new("R2010")
    msp2 = doc2.modelspace()
    for layer in ("OUTLINE", "COLUMN", "LEASE", "STATION", "TEXT"):
        doc2.layers.add(layer)
    for p1, p2 in zip(site.outline, site.outline[1:] + [site.outline[0]]):
        msp2.add_line(p1, p2, dxfattribs={"layer": "OUTLINE"})
    for col in site.columns:
        hw, hd = col.width / 2, col.depth / 2
        msp2.add_lwpolyline(
            [
                (col.cx - hw, col.cy - hd),
                (col.cx + hw, col.cy - hd),
                (col.cx + hw, col.cy + hd),
                (col.cx - hw, col.cy + hd),
            ],
            close=True,
            dxfattribs={"layer": "COLUMN"},
        )
    y_off = 0
    for sch in schemes:
        # 每个方案平移绘制
        def shift_poly(poly: Polygon, dy: float):
            return Polygon([(x, y + dy) for x, y in poly.exterior.coords])

        add = lambda poly, layer: msp2.add_lwpolyline(
            list(shift_poly(poly, y_off).exterior.coords), close=True, dxfattribs={"layer": layer}
        )
        add(sch.lease, "LEASE")
        for st in sch.stations:
            add(st.polygon(), "STATION")
        msp2.add_text(
            f"{sch.id} {sch.name} {sch.lease_area:.1f}m2",
            dxfattribs={"layer": "TEXT", "height": 0.6},
        ).set_placement((0.5, y_off + 15.5))
        y_off += 28
    doc2.saveas(DXF / "all_schemes_layouts.dxf")


def write_clearance_csv(schemes: Sequence[Scheme]):
    CSV.mkdir(parents=True, exist_ok=True)
    path = CSV / "05_column_station_clearance.csv"
    rows = []
    for sch in schemes:
        if not sch.report:
            continue
        # 每个机位只保留最近的若干柱，避免爆炸；同时保留 FAIL/WARN
        by_station: Dict[str, list] = {}
        for c in sch.report.clearances:
            by_station.setdefault(c.station_id, []).append(c)
        for sid, items in by_station.items():
            items_sorted = sorted(items, key=lambda x: x.min_distance_m)
            keep = items_sorted[:5]
            for extra in items_sorted[5:]:
                if extra.status in ("FAIL", "WARN"):
                    keep.append(extra)
            for c in keep:
                rows.append(
                    {
                        "scheme": sch.id,
                        "station": c.station_id,
                        "column": c.column_id,
                        "min_clear_m": f"{c.min_distance_m:.3f}",
                        "status": c.status,
                        "note": c.note,
                    }
                )
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["scheme", "station", "column", "min_clear_m", "status", "note"])
        w.writeheader()
        w.writerows(rows)
    return path


def write_cost_csv(recommended: Scheme):
    CSV.mkdir(parents=True, exist_ok=True)
    lease = recommended.lease_area
    # 单价为初步询价区间（人民币），待核实当地市场
    items = [
        ("运动地板（PVC/丙烯酸）", lease * 0.85, "㎡", 180, 320, "含基础找平；品牌待定"),
        ("黑色柔性隔网（含轨道吊装）", 5 * (9.3 * 2 + 2.8) * 0.5, "㎡", 120, 220, "五机位分隔+端部，估"),
        ("结构柱防撞软包", 8 * 1.2 * 2.0, "㎡", 150, 280, "租赁区内相关柱，高度约2m"),
        ("防眩光运动照明+分机位智能灯控", 5 + 1, "套", 1800, 3500, "每机位1路+公区"),
        ("空调（按租赁面积冷量估算）", lease, "㎡", 250, 450, "风管避让投篮面，待机电设计"),
        ("新风/排风", 1, "项", 15000, 35000, "无人值守换气"),
        ("自助门禁+智能锁+监控弱电", 1, "套", 12000, 28000, "含基础摄像头"),
        ("休息长椅+储物柜", 1, "批", 6000, 15000, "工业风简约"),
        ("品牌视觉/标识", 1, "项", 3000, 8000, "不含大幅广告发光字"),
        ("电气改造（配电/强电）", 1, "项", 15000, 40000, "视原场条件"),
        ("消防适配（灭火器/疏散指示/烟感复核）", 1, "项", 5000, 20000, "以消防意见为准"),
        ("清洁间货架及杂项", 1, "项", 2000, 5000, ""),
        ("设计与放线", 1, "项", 8000, 20000, "含柱网实测复核"),
        ("自动收发球设备", 5, "台", 25000, 65000, "设备选型待定，波动大"),
        ("篮筐系统（含支撑）", 5, "套", 3000, 8000, ""),
    ]
    path = CSV / "09_fitout_cost_estimate.csv"
    rows = []
    total_lo = total_hi = 0.0
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["分项", "工程量", "单位", "单价低(元)", "单价高(元)", "合价低(元)", "合价高(元)", "备注"])
        for name, qty, unit, lo, hi, note in items:
            s_lo, s_hi = qty * lo, qty * hi
            total_lo += s_lo
            total_hi += s_hi
            w.writerow([name, f"{qty:.2f}", unit, lo, hi, f"{s_lo:.0f}", f"{s_hi:.0f}", note])
            rows.append((name, s_lo, s_hi))
        w.writerow([])
        w.writerow(["合计（装修+设备初步）", "", "", "", "", f"{total_lo:.0f}", f"{total_hi:.0f}", "不含房租押金；价格待核实"])
        w.writerow(["租赁面积㎡", f"{lease:.2f}", "", "", "", "", "", recommended.name])
    return path, total_lo, total_hi


def write_reports(site: SiteModel, schemes: Sequence[Scheme], recommended: Scheme, traj):
    REP.mkdir(parents=True, exist_ok=True)
    summary = {
        "disclaimer": site.to_dict()["disclaimer"],
        "site": {
            "building_area_m2": site.building_area_m2,
            "usable_area_m2": site.usable_area_m2,
            "grid_x_assumed_m": site.grid_x,
            "column_size_assumed_m": site.column_size,
            "clear_span_m": site.clear_span_x(),
            "clear_span_with_pad_m": site.clear_span_x_with_pad(),
            "beam_clear_height_m": site.beam_clear_height_m,
        },
        "schemes": [s.summary() for s in schemes],
        "recommended": recommended.summary(),
        "trajectory": traj,
        "assumptions": site.to_dict()["assumptions"],
    }
    (REP / "design_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # 碰撞结果摘要
    lines = ["# 结构柱及设备几何碰撞检查结果\n"]
    lines.append("> 基于 shapely 多边形相交检测，非视觉判断。\n")
    for s in schemes:
        r = s.report
        lines.append(f"## {s.name}\n")
        lines.append(f"- 租赁面积：{s.lease_area:.2f}㎡\n")
        lines.append(f"- 硬碰撞通过：{'是' if r and r.passed else '否'}\n")
        if r:
            for label, items in [
                ("机位∩柱", r.station_column_hits),
                ("轨迹∩柱", r.trajectory_hits),
                ("发球机∩柱", r.machine_hits),
                ("收球网∩柱", r.net_hits),
                ("通道∩柱", r.corridor_hits),
            ]:
                lines.append(f"- {label}：{items if items else '无'}\n")
        lines.append("")
    (REP / "06_collision_check.md").write_text("".join(lines), encoding="utf-8")
    return summary
