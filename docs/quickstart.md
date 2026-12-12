# 快速开始

## 1. 安装

```bash
git clone https://gitee.com/zhangliuhe/reconlint.git
cd reconlint
uv venv
# 显式指定 .venv：如果当前激活了 conda 环境，uv 可能装错地方
uv pip install --python .venv/bin/python -e ".[dev]"
source .venv/bin/activate
```

需要 LAS/LAZ 时：`uv pip install --python .venv/bin/python -e ".[dev,las]"`

没有 uv 时：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## 2. 自检

```bash
reconlint doctor
reconlint demo --out-dir demo_out
open demo_out/report.html        # Windows: start demo_out\report.html
```

应当看到一份“合格”的报告：指标表、带容差线的距离分布、数据与密度、输入文件哈希。

## 3. 用自己的数据

```bash
reconlint audit \
  --result  data/result.ply \
  --reference data/reference.ply \
  --tol 0.05 \
  --gcp data/checkpoints.csv \
  --crs EPSG:32650 \
  --out out/report.html \
  --json-out out/metrics.json
```

参数说明：

| 参数 | 含义 | 建议 |
|---|---|---|
| `--tol` | 完整度容差（米） | 按合同验收标准填 |
| `--max-rmse` | 精度阈值（米） | 不填则等于 `--tol` |
| `--min-completeness` | 完整度下限 | 默认 0.95 |
| `--gcp` | 检查点 CSV | 有 GCP 时强烈建议传 |
| `--crs` / `--units` | 坐标系与单位 | 必填，避免单位错位 |
| `--voxel-size` | 体素降采样 | 两侧密度差异大时用 |
| `--mesh` | 可选网格 | 需要拓扑指标时传 |
| `--grid` | 分区网格数 | 默认 4；`0` 关闭 |
| `--heatmap-axis` | 热力图投影轴 | `xy` / `xz` / `yz` |
| `--max-cell-rmse` | 最差格阈值 | 需要防“局部超限”时传 |
| `--standard` | 引用的标准/规范 | 如 `CH/Z 3003-2010` |
| `--basis` | 合同/项目依据 | 如 `合同第 5.2 条` |
| `--evidence` | 补充评价依据，可重复 | 如厂商手册、论文 |
| `--title` | 报告标题 | 写项目名，方便客户归档 |

### 判定依据

报告会显式写出：

- 判定规则（合格 / 不合格 / 需复核的条件）
- 每个阈值的来源（工程默认 / 项目指定）
- 标准与合同依据（`--standard`、`--basis`）
- 有效 RMSE 的组成（点云 / 检查点 / 最差格）
- 适用范围与免责声明

默认阈值只用于工程自检。正式验收请传合同或标准给定的阈值：

```bash
reconlint audit ... \
  --max-rmse 0.05 --min-completeness 0.95 \
  --standard "CH/Z 3003-2010" \
  --basis "合同第 5.2 条"
```

### 评价依据

报告会为每个指标附上方法出处（论文 / 标准 / 软件文档 / 厂商文档）：

```bash
reconlint references          # 查看内置依据库
reconlint references --json-output
```

项目特有的依据可以追加：

```bash
reconlint audit ... \
  --evidence "DJI Terra 用户手册 v4.0 (2024)，精度章节" \
  --evidence "项目技术设计书 3.2 节"
```

**评价依据**说明“指标凭什么代表模型好坏”；
**判定依据**说明“这次用什么阈值、谁定的、怎么判”。两者都会写进报告。

需要 PDF 时：

```bash
pip install -e ".[pdf]"
reconlint audit ... --out out/report.html --pdf out/report.pdf
```

### C2M（点云到网格）

```bash
pip install -e ".[c2m]"
reconlint audit ... \
  --reference-mesh reference.obj \
  --c2m-backend auto \
  --out out/report.html
```

生产环境建议 Open3D；零依赖兜底只支持小型 OBJ。

### 渲染评估（3DGS / NeRF）

```bash
pip install -e ".[render]"
reconlint render \
  --rendered renders/ \
  --reference gt/ \
  --min-psnr 30 \
  --min-ssim 0.90 \
  --out out/render_report.html
```

需要 LPIPS：

```bash
pip install -e ".[lpips]"
reconlint render ... --lpips --max-lpips 0.20
```

### 分区统计 CSV

```bash
reconlint audit ... --grid 4 --partitions-csv out/partitions.csv
```

导出的 CSV 可以直接进 Excel，字段包括每格的 RMSE、P95、完整度、最大未覆盖距离。

### 渲染批量回归

```bash
reconlint batch-render --manifest render_jobs.json --out batch_render_out
```

输出 `summary.html`、`summary.csv`、`summary.json` 和逐任务渲染报告。

### 合并几何 + 渲染

```bash
reconlint combine \
  --geometry-metrics out/metrics.json \
  --render-metrics out/render_metrics.json \
  --geometry-report out/report.html \
  --render-report out/render_report.html \
  --out out/project_report.html
```

## 4. 退出码与闸门

| 退出码 | 含义 |
|---|---|
| 0 | 合格 |
| 1 | 不合格 |
| 2 | 参数错误 |
| 3 | 需复核 |
| 4 | 执行错误（数据/IO/依赖） |

```bash
reconlint audit ... --out out/report.html
case $? in
  0) echo "放行" ;;
  1) echo "阻断" ;;
  3) echo "需人工复核" ;;
  4) echo "执行失败，先修数据或环境" ;;
esac
```

更完整的闸门见 `reconlint-delivery/scripts/qc_gate.py`：

```bash
python scripts/qc_gate.py \
  --result data/result.ply \
  --reference data/reference.ply \
  --max-rmse 0.05 \
  --min-completeness 0.95 \
  --out output
```

它会在运行前清理旧 `metrics.json`，并校验结论一致性，**崩溃不会变成放行**。

### 局部超限（分区统计）

```bash
reconlint audit \
  --result data/result.ply \
  --reference data/reference.ply \
  --grid 4 --heatmap-axis xy \
  --max-rmse 0.05 --max-cell-rmse 0.05 \
  --out out/report.html
```

报告会多出“分区统计”和“误差热力图”。全局 RMSE 达标但某一格超限时，
结论会变成“不合格”，并标出最差格。`--grid 0` 可关闭。

## 5. Docker

```bash
docker build -t reconlint .
docker run --rm -v "$PWD:/data" reconlint audit \
  --result /data/result.ply --reference /data/reference.ply \
  --tol 0.05 --out /data/report.html
```

## 6. 常见问题

**Q：报告里的“合格”能直接当验收结论吗？**
不能。它是工程自检，正式验收要以合同、测绘规范和第三方检测为准。

**Q：点云很大，跑得动吗？**
默认用 scipy KDTree，百万级点没问题。再大建议先 `--voxel-size` 降采样，或分块统计。

**Q：一定要装 trimesh 吗？**
不用。点云指标只需要 numpy + scipy。网格指标才需要 `[mesh]`。

**Q：参考点云比结果还稀怎么办？**
报告会给出“参考点云中位间距大于容差”的警告。先统一密度（`--voxel-size`）或换更密的参考数据。

**Q：为什么“需复核”不是失败？**
它表示指标在阈值边缘或只有单项超限，需要人判断。CI 里加 `--strict` 就会返回 1。
