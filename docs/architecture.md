# 架构

## 设计目标

1. **可复现**：同样的输入、同样的参数，得到同样的指标。
2. **可解释**：每个指标有定义、有出处、有方向。
3. **可交付**：报告能直接发给客户，不依赖外部资源。
4. **轻核心**：核心只依赖 numpy / scipy / click / jinja2。

## 评估 profile

| profile | 命令 | 指标 | 依赖 |
|---|---|---|---|
| geometry | `reconlint audit` | C2C、C2M、GCP、完整度、分区、网格 | 核心；C2M 建议 `[c2m]` |
| rendering | `reconlint render` | PSNR、SSIM、可选 LPIPS | `[render]`；LPIPS 额外 `[lpips]` |

两条 profile 独立，客户按需选择，不必同时安装两套依赖。

## 数据流

```
输入点云（PLY/CSV/XYZ/PTS/NPY/LAS）
        │
        ▼
load_points_with_info
  ├─ 格式解析
  ├─ NaN/Inf 剔除（记录数量）
  └─ 行数统计
        │
        ▼
校验（最小点数、容差、网格）
        │
        ▼
可选体素降采样
        │
        ├─ 精度：结果 → 参考（最近邻）
        ├─ 完整度：参考 → 结果（容差覆盖）
        ├─ 密度：中位最近邻间距
        ├─ 配准：包围盒 IoU
        ├─ 分区：网格统计
        ├─ GCP：对应点坐标差
        └─ 网格：trimesh 拓扑
        │
        ▼
判定：有效 RMSE + 完整度 → 合格 / 不合格 / 需复核
        │
        ├─ HTML 报告（单文件）
        └─ metrics.json（结构化）
```

## 模块

| 模块 | 职责 |
|---|---|
| `io.py` | 点云读写、GCP CSV、脏数据处理 |
| `metrics/accuracy.py` | 点云 RMSE、检查点 RMSE |
| `metrics/completeness.py` | 覆盖率、最大未覆盖距离 |
| `metrics/distance.py` | 最近邻、密度、暴力兜底 |
| `partition.py` | 网格划分、最差格 |
| `heatmap.py` | 纯 SVG 热力图 |
| `core.py` | 审计流程、判定、元数据、隐私 |
| `report.py` + `templates/` | HTML 报告 |
| `metrics/c2m.py` | 点云到网格（C2M） |
| `metrics/rendering.py` | PSNR / SSIM / LPIPS |
| `render.py` | 渲染评估流程、配对、报告 |
| `batch_render.py` | 渲染批量回归、趋势 |
| `combine.py` | 几何 + 渲染合并总览 |
| `doctor.py` | 依赖与 profile 自检 |
| `export.py` | 分区 CSV 导出 |
| `references.py` | 评价依据库 |
| `batch.py` | 批量审计、汇总、趋势 |
| `cli.py` | 命令、参数校验、退出码 |

## 退出码

| 码 | 含义 |
|---|---|
| 0 | 合格 |
| 1 | 不合格 |
| 2 | 参数错误 |
| 3 | 需复核 |
| 4 | 执行错误（数据/IO/依赖） |

**异常不能等于通过。**

## 隐私设计

- 报告只显示文件名、大小、SHA256，不显示绝对路径。
- `metrics.json` 的 `metadata.command` 会把输入路径替换为 `<result>` / `<reference>`，其余绝对路径替换为 `<path>`。
- 报告不加载外部脚本、字体或图片。
- 不做遥测、不上传数据。

## 扩展点

**新增指标**：

1. 在 `metrics/` 加计算函数。
2. 在 `core.run_audit` 调用。
3. 在 `models.AuditResult.metrics` 加展示行。
4. 在 `docs/metrics.md` 写定义和方向。
5. 加测试。

**新增格式**：在 `io.load_points_with_info` 加分支，错误统一抛 `DataError`。

**新增报告章节**：改 `templates/report.html.j2`，在 `render_report` 传上下文。

## 非目标

- 不做重建、补飞、修模。
- 不内置法定测绘限差。
- 不做 Web 平台。
- 不做 3DGS 渲染指标（当前版本）。
