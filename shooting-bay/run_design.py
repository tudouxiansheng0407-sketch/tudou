#!/usr/bin/env python3
"""五机位自助投篮馆 — 几何计算与出图主入口。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from geometry.site_model import build_site
from geometry.layouts import build_all_schemes, recommend
from geometry.trajectory import analyze_height, results_to_dicts
from geometry.render import (
    render_column_map,
    render_scheme,
    export_dxf,
    write_clearance_csv,
    write_cost_csv,
    write_reports,
)
from geometry.render_section import render_section


def write_markdown_report(site, schemes, recommended, traj, cost_lo, cost_hi):
    out = ROOT / "outputs" / "reports" / "DESIGN_REPORT.md"
    lines = []
    lines.append("# 五机位24小时自助投篮馆平面布局设计报告\n\n")
    lines.append("场地对外名称：**意向场地**（不含具体商场名与地址）\n\n")
    lines.append("## 0. 数据完整性声明（必读）\n\n")
    lines.append(
        "本云端任务**未收到**原始建筑平面图、DWG 与柱距标注图。"
        "下列柱网按任务给出的面积条件与国内商业建筑常见 **8.4m 柱中心距**、"
        "**600×600mm 柱截面**建立**工作几何模型**，一律标注「待核实」。"
        "投资决策与施工放线前，必须以原图/现场实测替换 `outputs/site_model.json` 并重跑 `run_design.py`。\n\n"
    )
    lines.append("## 1. 柱网识别要点\n\n")
    lines.append(f"- 工作轮廓：42.0×21.0m（≈882㎡），对照任务建筑面积 {site.building_area_m2}㎡ / 实用 {site.usable_area_m2}㎡\n")
    lines.append(f"- 柱数量：{len(site.columns)} 根（ASSUMED）\n")
    lines.append(f"- 柱中心距：{site.grid_x}m × {site.grid_y}m（待核实）\n")
    lines.append(f"- 柱截面：{site.column_size*1000:.0f}mm 方形（待核实，取保守）\n")
    lines.append(f"- 柱中心距可用净距：{site.clear_span_x():.2f}m；含缓冲：{site.clear_span_x_with_pad():.2f}m\n")
    lines.append(f"- **关键结论**：单跨含缓冲净宽仅约 {site.clear_span_x_with_pad():.2f}m，"
                 f"三连 2.50m 机位贴满极限；双连 2.80m 更稳妥。机位纵深 9.3m > 柱距 8.4m，"
                 f"必然跨柱列，只能让柱落在机位侧边净空外。\n\n")

    lines.append("## 2. 四方案比选\n\n")
    lines.append("| 方案 | 租赁面积㎡ | 碰撞通过 | 要点 |\n|---|---:|:---:|---|\n")
    for s in schemes:
        ok = "是" if s.report and s.report.passed else "否"
        lines.append(f"| {s.name} | {s.lease_area:.1f} | {ok} | {s.description} |\n")
    lines.append("\n")
    for s in schemes:
        lines.append(f"### {s.name}\n\n")
        for n in s.notes:
            lines.append(f"- {n}\n")
        lines.append("\n")

    lines.append(f"## 3. 推荐方案：{recommended.name}\n\n")
    lines.append(f"- 租赁面积：**{recommended.lease_area:.2f}㎡**\n")
    lines.append(f"- 休息区：{recommended.rest.area:.2f}㎡\n")
    lines.append(f"- 碰撞校核：{'通过' if recommended.report.passed else '未通过'}\n")
    lines.append("- 推荐理由：在工作柱网假设下，硬碰撞可通过；双连避柱余量优于三连；面积落在 200–250 目标；"
                 "南北对投压缩进深，利于控租与首店落地。\n\n")

    lines.append("## 4. 层高与投篮轨迹\n\n")
    lines.append("| 工况 | 出手高m | 角度° | 距离m | 顶点m | 球顶m | 过梁余量m | 状态 |\n|---|---:|---:|---:|---:|---:|---:|---|\n")
    for t in traj:
        lines.append(
            f"| {t['case']} | {t['release_height_m']} | {t['release_angle_deg']} | {t['distance_m']} | "
            f"{t['apex_height_m']} | {t['ball_top_at_apex_m']} | {t['clearance_to_beam_m']} | {t['status']} |\n"
        )
    lines.append(
        "\n**结论**：5.3m 梁底对「标准/偏低弧三分」多数可过；对「低出手高弧」可能不足或余量过小。"
        "灯具若挂至 4.8m，高弧工况易干涉。**不得直接认定层高满足全部投篮需求**，必须现场抛球+管线实测。\n\n"
    )

    lines.append("## 5. 分割租赁面积\n\n")
    lines.append(f"- 推荐分割租赁面积：**{recommended.lease_area:.2f}㎡**\n")
    lines.append("- 目标区间：200–250㎡\n")
    lines.append("- 若消防通道强制 ≥1.5–1.8m 贯通，面积可能上浮 10–25㎡。\n\n")

    lines.append("## 6. 装修与投资匡算（初步）\n\n")
    lines.append(f"- 装修+设备初步合计区间：约 **{cost_lo/10000:.1f}–{cost_hi/10000:.1f} 万元 RMB**（待核实当地报价）\n")
    lines.append("- 不含房租、押金、运营流动资金。\n")
    lines.append("- 详见 `outputs/csv/09_fitout_cost_estimate.csv`\n\n")

    lines.append("## 7. 交付文件索引\n\n")
    lines.append("- `outputs/png/01_column_grid_identification.png` 柱网识别图\n")
    lines.append("- `outputs/png/02_scheme_A.png` … `02_scheme_D.png` 四方案\n")
    lines.append("- `outputs/png/03_recommended_dimensioned.png` 推荐方案尺寸图\n")
    lines.append("- `outputs/csv/05_column_station_clearance.csv` 净距校核表\n")
    lines.append("- `outputs/reports/06_collision_check.md` 碰撞检查\n")
    lines.append("- `outputs/png/07_section_height_analysis.png` 剖面层高\n")
    lines.append("- `outputs/png/08_fitout_mood.png` 装修方向效果图\n")
    lines.append("- `outputs/dxf/*.dxf` 可编辑平面\n")
    lines.append("- `outputs/svg/*.svg` 矢量平面\n")

    out.write_text("".join(lines), encoding="utf-8")
    return out


def main():
    site = build_site(ROOT / "outputs" / "site_model.json")
    schemes = build_all_schemes(site)
    recommended = recommend(schemes)
    traj = results_to_dicts(analyze_height(site))

    render_column_map(site)
    for s in schemes:
        render_scheme(site, s, f"02_scheme_{s.id}", "02 布局方案｜")
    render_scheme(site, recommended, "03_recommended_dimensioned", "03 推荐方案等比例尺寸图｜")
    render_section(site)
    export_dxf(site, schemes, recommended)
    write_clearance_csv(schemes)
    cost_path, cost_lo, cost_hi = write_cost_csv(recommended)
    write_reports(site, schemes, recommended, traj)
    report = write_markdown_report(site, schemes, recommended, traj, cost_lo, cost_hi)

    print("=== SCHEME SUMMARY ===")
    for s in schemes:
        print(json.dumps(s.summary(), ensure_ascii=False))
    print("RECOMMENDED:", recommended.id, recommended.lease_area)
    print("REPORT:", report)
    print("COST:", cost_path, cost_lo, cost_hi)


if __name__ == "__main__":
    main()
