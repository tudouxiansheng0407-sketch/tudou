# 五机位24小时自助投篮馆 — 平面布局设计专项

对外场地名称统一为：**意向场地**（图纸不含具体商场名与地址）。

## 重要声明

本任务运行时**未收到**原始建筑平面图 / DWG / 柱距标注图。  
柱网按任务面积条件与商业建筑常见 **8.4m 柱中心距**、**600×600mm 柱截面**建立**工作几何模型**，全部标注「待核实」。

收到原图后：

1. 更新 `outputs/site_model.json`（或改 `geometry/site_model.py`）
2. 运行 `python3 run_design.py`
3. 以新的碰撞校核与面积为准

## 快速结论

| 项 | 值 |
|---|---|
| 推荐方案 | **B：2＋2＋1 错位** |
| 分割租赁面积 | **约 240㎡**（目标 200–250） |
| 硬碰撞（工作模型） | 四方案均可通过 |
| 层高 5.3m 梁底 | 标准/偏低弧三分多数可过；高弧 + 灯具/风管须现场实测，**不得直接认定全部满足** |
| 装修+设备匡算 | 约 **32–75 万元**（含5台设备，价格待核实） |

## 运行

```bash
pip install matplotlib numpy shapely svgwrite ezdxf pillow
python3 run_design.py
```

## 交付索引

| # | 成果 | 路径 |
|---|---|---|
| 1 | 柱网识别图 | `outputs/png/01_column_grid_identification.png` |
| 2 | 四方案平面 | `outputs/png/02_scheme_{A,B,C,D}.png` |
| 3 | 推荐尺寸图 | `outputs/png/03_recommended_dimensioned.png` |
| 4 | 机位-柱净距表 | `outputs/csv/04_recommended_min_clearance.csv` |
| 5 | 全方案净距 | `outputs/csv/05_column_station_clearance.csv` |
| 6 | 碰撞检查 | `outputs/reports/06_collision_check.md` |
| 7 | 纵向剖面/层高 | `outputs/png/07_section_height_analysis.png` |
| 8 | 装修方向效果 | `outputs/png/08_fitout_mood.png` |
| 8b | 实拍感装修参考（单机位/五机位/篮球馆） | `outputs/png/references/` |
| 9 | 询价清单 | `outputs/csv/09_fitout_cost_estimate.csv` |
| 10 | DXF / SVG | `outputs/dxf/`、`outputs/svg/` |
| — | 设计报告 | `outputs/reports/DESIGN_REPORT.md` |
