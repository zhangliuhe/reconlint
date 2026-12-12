# 批量审计

一次跑多个数据集，输出逐任务报告 + 汇总表 + 趋势图。适合：

- 月度回归（同一项目不同版本）
- 多项目并行验收
- 客户交付时附一份总览

## Manifest

JSON：

```json
{
  "jobs": [
    {
      "name": "2026-01",
      "result": "data/2026-01/result.ply",
      "reference": "data/reference.ply",
      "gcp": "data/2026-01/gcp.csv",
      "tol": 0.05,
      "max_rmse": 0.05,
      "min_completeness": 0.95
    }
  ]
}
```

CSV：

```csv
name,result,reference,max_rmse,min_completeness
2026-01,data/2026-01/result.ply,data/reference.ply,0.05,0.95
```

路径**相对 manifest 所在目录**解析；也支持绝对路径。

字段：

| 字段 | 必填 | 说明 |
|---|---|---|
| `name` | 否 | 任务名，用于报告与趋势图 |
| `result` | 是 | 结果点云 |
| `reference` | 是 | 参考点云 |
| `gcp` | 否 | 检查点 CSV |
| `mesh` | 否 | 网格文件 |
| `tol` | 否 | 完整度容差 |
| `max_rmse` | 否 | RMSE 阈值 |
| `min_completeness` | 否 | 完整度下限 |

命令行的 `--tol` / `--max-rmse` / `--min-completeness` 是默认值，job 内可覆盖。

## 运行

```bash
reconlint batch \
  --manifest jobs.json \
  --out batch_out \
  --grid 4 \
  --max-rmse 0.05 \
  --min-completeness 0.95
```

输出：

```
batch_out/
├── summary.html        总览（表格 + RMSE/完整度趋势）
├── summary.csv         便于导入 Excel
├── summary.json        结构化汇总
└── jobs/
    ├── 01-2026-01/
    │   ├── report.html
    │   └── metrics.json
    └── 02-2026-02/
        ├── report.html
        └── metrics.json
```

## 退出码

| 码 | 含义 |
|---|---|
| 0 | 全部合格 |
| 1 | 至少一个不合格 |
| 3 | 至少一个需复核（`--strict` 时为 1） |
| 4 | 至少一个执行错误 |

**一个任务失败不会中断其他任务**，但总体退出码会反映最严重的那一个。

## 渲染批量

```bash
reconlint batch-render --manifest render_jobs.json --out batch_render_out
```

Manifest：

```json
{
  "jobs": [
    {
      "name": "v1",
      "rendered": "renders/v1",
      "reference": "gt",
      "min_psnr": 30,
      "min_ssim": 0.90
    }
  ]
}
```

输出与几何 batch 类似：`summary.html`、`summary.csv`、`summary.json`、逐任务 `render_report.html`。

## 注意

- 每个任务单独应用阈值，不会互相影响
- 汇总页的趋势图只画成功任务
- 任务名重复时会自动加序号前缀
- 报告不含绝对路径，汇总页只链接相对路径
- **batch 目前只跑几何审计**；渲染评估用 `reconlint render`（后续会支持 render manifest）
