"""独立剖面出图，避免主 render 中轨迹重复绘制问题。"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from .site_model import SiteModel
from .trajectory import sample_trajectory

OUT_SVG = Path(__file__).resolve().parents[1] / "outputs" / "svg"
OUT_PNG = Path(__file__).resolve().parents[1] / "outputs" / "png"


def render_section(site: SiteModel):
    plt.rcParams["font.sans-serif"] = [
        "WenQuanYi Micro Hei",
        "WenQuanYi Zen Hei",
        "Droid Sans Fallback",
        "Noto Sans CJK SC",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

    fig, ax = plt.subplots(figsize=(12, 7))
    depth = 9.30
    rim_from_front = 0.90
    rim_x = depth - rim_from_front

    ax.add_patch(
        Rectangle((0, 0), depth, site.slab_soffit_height_m, fill=False, lw=1.5, color="#222")
    )
    ax.axhline(site.beam_clear_height_m, color="#e67e22", ls="--", lw=1.4, label=f"梁底 {site.beam_clear_height_m}m")
    ax.axhline(site.slab_soffit_height_m, color="#222", ls="-", lw=1.0, label=f"顶部约 {site.slab_soffit_height_m}m")
    ax.axhline(4.80, color="#8e44ad", ls=":", lw=1.2, label="灯具底假设 4.80m（待核实）")

    ax.plot([rim_x - 0.23, rim_x + 0.23], [site.rim_height_m] * 2, color="#c0392b", lw=3, label="篮筐 3.05m")
    ax.plot([rim_x + 0.23, rim_x + 0.23], [site.rim_height_m, site.rim_height_m + 1.0], color="#7f8c8d", lw=2)
    ax.add_patch(Rectangle((rim_x + 0.05, 0), depth - rim_x - 0.05, 4.6, facecolor="#222", alpha=0.08, label="收球网区"))
    ax.add_patch(Rectangle((0.05, 0), 1.20, 1.60, facecolor="#555", alpha=0.55, label="自动收发球机占位"))

    ft_x = rim_x - site.free_throw_m
    tp_x = rim_x - site.three_point_m
    ax.axvline(ft_x, color="#2980b9", ls="--", lw=0.9)
    ax.axvline(tp_x, color="#27ae60", ls="--", lw=0.9)
    ax.text(ft_x, 0.15, "罚球线", ha="center", fontsize=7, color="#2980b9")
    ax.text(tp_x, 0.40, "三分 6.75m", ha="center", fontsize=7, color="#27ae60")
    ax.text(rim_x, site.rim_height_m - 0.28, "篮心投影", ha="center", fontsize=7, color="#c0392b")

    trajs = [
        (2.10, 48.0, site.three_point_m, "#1e8449", "三分标准 2.10m/48°"),
        (2.00, 52.0, site.three_point_m, "#d68910", "三分高弧 2.00m/52°"),
        (1.80, 55.0, site.three_point_m, "#c0392b", "极限高弧 1.80m/55°"),
        (2.00, 50.0, site.free_throw_m, "#2471a3", "罚球 2.00m/50°"),
    ]
    for y0, ang, dist, col, lab in trajs:
        try:
            xs, ys = sample_trajectory(dist, y0, site.rim_height_m, ang)
            x0 = rim_x - dist
            ax.plot(x0 + xs, ys, color=col, lw=1.7, label=lab)
            ax.plot(x0 + xs, ys + site.ball_radius_m, color=col, lw=0.7, ls=":", alpha=0.85)
        except ValueError:
            continue

    ax.set_xlim(-0.2, depth + 0.4)
    ax.set_ylim(0, 6.3)
    ax.set_aspect("equal")
    ax.set_xlabel("纵深 (m)｜左=发球端，右=篮筐/收球网")
    ax.set_ylabel("高度 (m)")
    ax.set_title(
        "07 投篮位纵向剖面及层高分析｜意向场地\n"
        "点线=篮球半径外包络；不得未经验证认定 5.3m 梁底满足全部高弧三分",
        fontsize=11,
    )
    ax.legend(loc="upper left", fontsize=7, ncol=2, framealpha=0.92)
    ax.text(
        0.1,
        5.95,
        "现场必测：梁底实高、风管底、灯具底、网吊点；并做真人高弧三分抛球验证",
        fontsize=7.5,
        color="#7b241c",
    )
    ax.grid(True, lw=0.3, color="#ddd")
    OUT_SVG.mkdir(parents=True, exist_ok=True)
    OUT_PNG.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_SVG / "07_section_height_analysis.svg", bbox_inches="tight")
    fig.savefig(OUT_PNG / "07_section_height_analysis.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
