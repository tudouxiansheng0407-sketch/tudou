"""正面三分 / 罚球投篮轨迹与层高干涉分析。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List, Tuple

import numpy as np

from .site_model import SiteModel

G = 9.80665


@dataclass
class ShotCase:
    name: str
    release_height_m: float
    release_angle_deg: float
    horizontal_distance_m: float
    note: str


@dataclass
class TrajectoryResult:
    case: str
    release_height_m: float
    release_angle_deg: float
    distance_m: float
    v0_mps: float
    apex_height_m: float
    apex_x_m: float
    rim_entry_angle_deg: float
    ball_top_at_apex_m: float
    clearance_to_beam_m: float
    clearance_to_slab_m: float
    beam_conflict: bool
    slab_conflict: bool
    fixture_conflict_assumed_lights_at_m: float
    light_conflict: bool
    status: str
    note: str


def solve_release_speed(
    dx: float, y0: float, y1: float, angle_deg: float
) -> Tuple[float, float, float]:
    """给定出手角，求刚好命中篮筐中心的初速及轨迹参数。"""
    theta = np.radians(angle_deg)
    # y1 = y0 + x tanθ - g x² / (2 v² cos²θ)
    # → v² = g x² / (2 cos²θ (x tanθ - (y1-y0)))
    denom = dx * np.tan(theta) - (y1 - y0)
    if denom <= 0:
        raise ValueError("出手角过小，抛物线无法到达篮筐高度")
    v2 = G * dx**2 / (2 * np.cos(theta) ** 2 * denom)
    v0 = float(np.sqrt(v2))
    # 顶点
    t_apex = (v0 * np.sin(theta)) / G
    x_apex = v0 * np.cos(theta) * t_apex
    y_apex = y0 + v0 * np.sin(theta) * t_apex - 0.5 * G * t_apex**2
    # 入筐角度（速度方向）
    vx = v0 * np.cos(theta)
    vy = v0 * np.sin(theta) - G * (dx / (v0 * np.cos(theta)))
    entry = float(np.degrees(np.arctan2(-vy, vx)))  # 相对水平向下为正锐角时取绝对值
    entry_angle = abs(entry)
    return v0, float(x_apex), float(y_apex), entry_angle


def analyze_height(site: SiteModel) -> List[TrajectoryResult]:
    rim = site.rim_height_m
    beam = site.beam_clear_height_m
    slab = site.slab_soffit_height_m
    r = site.ball_radius_m
    # 灯具挂高假设：梁下吊装，灯底标高 4.80m（待核实）
    light_bottom = 4.80

    cases = [
        ShotCase("矮个罚球-低弧", 1.70, 48.0, site.free_throw_m, "儿童/女性常见出手高"),
        ShotCase("成年罚球-标准", 2.00, 50.0, site.free_throw_m, "常规罚球"),
        ShotCase("成年三分-低弧", 2.00, 45.0, site.three_point_m, "平弧挑战层高较小"),
        ShotCase("成年三分-标准", 2.10, 48.0, site.three_point_m, "主流训练弧线"),
        ShotCase("成年三分-高弧", 2.00, 52.0, site.three_point_m, "高抛入筐，顶点最高"),
        ShotCase("高大球员三分", 2.30, 47.0, site.three_point_m, "出手点高，顶点相对较低"),
        ShotCase("极限低出手三分", 1.80, 55.0, site.three_point_m, "低出手高弧，最不利层高"),
    ]

    results: List[TrajectoryResult] = []
    for c in cases:
        try:
            v0, xa, ya, entry = solve_release_speed(
                c.horizontal_distance_m, c.release_height_m, rim, c.release_angle_deg
            )
        except ValueError as e:
            results.append(
                TrajectoryResult(
                    case=c.name,
                    release_height_m=c.release_height_m,
                    release_angle_deg=c.release_angle_deg,
                    distance_m=c.horizontal_distance_m,
                    v0_mps=float("nan"),
                    apex_height_m=float("nan"),
                    apex_x_m=float("nan"),
                    rim_entry_angle_deg=float("nan"),
                    ball_top_at_apex_m=float("nan"),
                    clearance_to_beam_m=float("nan"),
                    clearance_to_slab_m=float("nan"),
                    beam_conflict=True,
                    slab_conflict=True,
                    fixture_conflict_assumed_lights_at_m=light_bottom,
                    light_conflict=True,
                    status="INVALID",
                    note=str(e),
                )
            )
            continue

        ball_top = ya + r
        # 额外安全余量 50mm
        safety = 0.05
        clear_beam = beam - ball_top - safety
        clear_slab = slab - ball_top - safety
        clear_light = light_bottom - ball_top - safety
        beam_c = clear_beam < 0
        slab_c = clear_slab < 0
        light_c = clear_light < 0

        if beam_c:
            status = "FAIL_BEAM"
            note = f"球顶越过梁底，差 {abs(clear_beam)*1000:.0f} mm；须实测梁底与管道"
        elif light_c:
            status = "WARN_LIGHT"
            note = (
                f"球顶可能碰到假设灯底({light_bottom:.2f}m)，余量 {clear_light*1000:.0f} mm；"
                "灯具须上移贴梁或侧移出轨迹面"
            )
        elif clear_beam < 0.15:
            status = "WARN_MARGIN"
            note = f"过梁余量仅 {clear_beam*1000:.0f} mm（含50mm安全），建议现场抛球实测"
        else:
            status = "PASS"
            note = f"过梁余量 {clear_beam*1000:.0f} mm；{c.note}"

        results.append(
            TrajectoryResult(
                case=c.name,
                release_height_m=c.release_height_m,
                release_angle_deg=c.release_angle_deg,
                distance_m=c.horizontal_distance_m,
                v0_mps=round(v0, 2),
                apex_height_m=round(ya, 3),
                apex_x_m=round(xa, 3),
                rim_entry_angle_deg=round(entry, 1),
                ball_top_at_apex_m=round(ball_top, 3),
                clearance_to_beam_m=round(clear_beam, 3),
                clearance_to_slab_m=round(clear_slab, 3),
                fixture_conflict_assumed_lights_at_m=light_bottom,
                light_conflict=light_c,
                beam_conflict=beam_c,
                slab_conflict=slab_c,
                status=status,
                note=note,
            )
        )
    return results


def sample_trajectory(
    dx: float, y0: float, y1: float, angle_deg: float, n: int = 80
) -> Tuple[np.ndarray, np.ndarray]:
    v0, _, _, _ = solve_release_speed(dx, y0, y1, angle_deg)
    theta = np.radians(angle_deg)
    xs = np.linspace(0, dx, n)
    ys = y0 + xs * np.tan(theta) - (G * xs**2) / (2 * v0**2 * np.cos(theta) ** 2)
    return xs, ys


def results_to_dicts(results: List[TrajectoryResult]) -> List[Dict]:
    return [asdict(r) for r in results]
