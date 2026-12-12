# ReconLint

**无人机三维重建质量审计 CLI：把“看起来还行”变成“可测量的合格”。**

[![Gitee stars](https://gitee.com/zhangliuhe/reconlint/badge/star.svg?theme=dark)](https://gitee.com/zhangliuhe/reconlint)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

> Gitee 主仓库：`https://gitee.com/zhangliuhe/reconlint`
> GitHub 镜像：`https://github.com/zhangliuhe/reconlint`
> 示例报告：仓库内 `docs/demo/report.html`（可直接打开）

## 目录

- [它解决什么问题](#它解决什么问题)
- [两条评估路线](#两条评估路线)
- [快速开始](#快速开始)
- [报告示例](#报告示例)
- [退出码契约](#退出码契约)
- [评价依据](#评价依据)
- [判定依据](#判定依据)
- [常用参数](#常用参数)
- [批量与趋势](#批量与趋势)
- [合并报告](#合并报告)
- [环境自检](#环境自检)
- [C2M（点云到网格）](#c2m点云到网格)
- [渲染评估（3DGS / NeRF）](#渲染评估3dgs--nerf)
- [安装选项](#安装选项)
- [Docker](#docker)
- [支持格式](#支持格式)
- [命令一览](#命令一览)
- [能力边界](#能力边界)
- [开发](#开发)
- [文档](#文档)
- [Gitee / GitHub](#gitee--github)
- [许可证](#许可证)

---

## 它解决什么问题

三维重建（SfM / MVS / LiDAR / 3DGS）的验收常常靠肉眼：
“看着还行”“这块有点糊”“应该没问题”。

`reconlint` 把这件事变成可复现的数字：

- **精度**：结果点云到参考点云的 RMSE / MAE / P95 / 最大偏差
- **C2M**：结果点到参考网格表面的距离（可选）
- **渲染质量**：3DGS / NeRF 的 PSNR、SSIM、可选 LPIPS
- **检查点精度**：GCP / 检查点的 RMSE（更接近测绘验收口径）
- **完整度**：参考点云在容差内被覆盖的比例、最大未覆盖距离
- **密度与配准**：中位点间距、包围盒重叠，提前发现“点太稀/坐标系错位”
- **分区统计与热力图**：按 XY/XZ/YZ 切网格，找出“全局达标、局部超限”
- **批量与趋势**：一次跑多个数据集，输出汇总表与趋势图
- **网格**：三角面数、顶点数、封闭性、连通分量（可选）
- **证据**：工具版本、运行命令、文件 SHA256、CRS、单位、点数
- **判定依据**：规则、阈值来源、标准/合同、有效 RMSE 组成，全部写进报告
- **评价依据**：每个指标对应的论文/标准/软件/厂商文档，可追加项目依据
- **报告**：单文件 HTML，可直接发给客户

## 两条评估路线

客户按需选择，不必同时装两套依赖：

| 客户需求 | 命令 | 指标 | 依赖 |
|---|---|---|---|
| 测量 / 算量 / 验收 | `reconlint audit` | C2C、C2M、GCP、完整度、分区、网格 | 核心；C2M 建议 `[c2m]` |
| 3DGS / NeRF 渲染展示 | `reconlint render` | PSNR、SSIM、可选 LPIPS | `[render]`；LPIPS 额外 `[lpips]` |

- 几何客户：`reconlint audit --reference-mesh ref.obj`
- 渲染客户：`reconlint render --rendered renders/ --reference gt/`

## 快速开始

```bash
# 1. 安装（核心依赖很轻）
uv venv
uv pip install --python .venv/bin/python -e ".[dev]"
source .venv/bin/activate

# 2. 生成演示数据并跑通
reconlint demo --out-dir demo_out
open demo_out/report.html

# 3. 真实数据
reconlint audit \
  --result  result.ply \
  --reference reference.ply \
  --tol 0.05 \
  --gcp checkpoints.csv \
  --crs EPSG:32650 \
  --out report.html
```

输出：

```
结论：合格
点云 RMSE：0.0174 m（阈值 0.05 m）
完整度：97.97%（下限 95.0%）
检查点 RMSE：0.0210 m
报告：report.html
指标：metrics.json
```

## 报告示例

仓库内 `docs/demo/report.html` 是合成数据的完整报告，包含：

- 结论与核心指标
- 评价依据与判定依据
- 距离分布（带容差线）
- 分区统计与误差热力图
- 数据与密度、CRS、单位
- 输入文件 SHA256

打开方式：下载仓库后直接双击，或：

```bash
open docs/demo/report.html
open docs/demo/render_report.html
```

## 退出码契约

| 退出码 | 含义 | CI 建议 |
|---|---|---|
| `0` | 合格 | 放行 |
| `1` | 不合格 | 阻断 |
| `2` | 参数/用法错误 | 修配置 |
| `3` | 需复核 | 人工确认，或加 `--strict` 当失败 |
| `4` | 执行错误（数据/IO/依赖） | 先修环境或数据，**绝不放行** |

> 关键：**崩溃 ≠ 不合格，更 ≠ 通过。** `reconlint-delivery/scripts/qc_gate.py` 按这个契约做闸门。

## 评价依据

报告会为每个指标给出“为什么这么评”的出处：

| 指标 | 方法 | 主要引用 |
|---|---|---|
| 点云 RMSE | 最近邻距离 + RMSE | ISO 19157、ASPRS 2014、DTU MVS、Tanks and Temples |
| 检查点 RMSE | 对应点坐标差 | ASPRS 2014、NSSDA、GB/T 24356 |
| 完整度 | 参考点覆盖率 | ISO 19157、DTU、ETH3D |
| 密度/配准 | 中位间距、包围盒 IoU | M3C2、CloudCompare |
| 分区统计 | 空间分块 | ISO 19157、ASPRS |
| 网格拓扑 | watertight / euler | trimesh |
| 纹理清晰度 | Laplacian 方差 | Pech-Pacheco et al. 2000 |

```bash
reconlint references          # 查看内置依据库
reconlint references --json-output

reconlint audit ... \
  --evidence "DJI Terra 用户手册 v4.0 (2024)，精度章节" \
  --evidence "项目技术设计书 3.2 节"
```

**评价依据 ≠ 判定依据**：

- **评价依据**回答“这些指标凭什么能代表模型好坏”
- **判定依据**回答“这次用什么阈值、谁定的、怎么判”

## 判定依据

报告里会单独列出“判定依据”，包含：

- **判定规则**：合格 / 不合格 / 需复核的完整条件
- **阈值与来源**：每个阈值是“工程默认”还是“项目指定”
- **标准 / 合同**：通过 `--standard`、`--basis` 写入
- **有效 RMSE 组成**：点云、检查点、最差格分别贡献多少
- **适用范围**：默认阈值只做工程自检，不构成法定测绘成果验收

```bash
reconlint audit \
  --result result.ply --reference reference.ply \
  --max-rmse 0.05 --min-completeness 0.95 \
  --standard "CH/Z 3003-2010" \
  --basis "合同第 5.2 条" \
  --out report.html
```

工具**不内置**任何标准的具体阈值——不同标准、不同比例尺、不同成果类型的限差不同，
必须由合同或技术设计书给定。报告负责把“你用了什么依据”记录清楚、可追溯。

## 常用参数

| 参数 | 含义 | 默认 |
|---|---|---|
| `--tol` | 完整度容差（米） | `0.05` |
| `--max-rmse` | 精度阈值（米） | 等于 `--tol` |
| `--min-completeness` | 完整度下限（0-1） | `0.95` |
| `--gcp` | 检查点 CSV：`mx,my,mz,rx,ry,rz` | — |
| `--mesh` | 结果网格，算拓扑（需 `[mesh]`） | — |
| `--reference-mesh` | 参考网格，算 C2M | — |
| `--c2m-backend` | C2M 后端 `auto/open3d/trimesh/numpy` | `auto` |
| `--crs` | 坐标系，如 `EPSG:32650` | `未指定` |
| `--units` | 单位 `m/cm/mm` | `m` |
| `--voxel-size` | 体素降采样（米），统一密度 | — |
| `--min-points` | 最小点数 | `100` |
| `--grid` | 分区网格数，`0` 关闭 | `4` |
| `--heatmap-axis` | 热力图投影轴 `xy/xz/yz` | `xy` |
| `--pdf` | PDF 输出路径（需 `[pdf]`） | — |
| `--partitions-csv` | 分区统计 CSV 输出路径 | — |
| `--max-cell-rmse` | 最差格 RMSE 阈值（米） | 不启用 |
| `--standard` | 引用的标准/规范 | `未指定` |
| `--basis` | 合同/项目依据 | `未指定` |
| `--evidence` | 补充评价依据，可重复 | — |
| `--strict` | 需复核也返回失败 | 关 |

**局部超限**：

```bash
reconlint audit \
  --result result.ply --reference reference.ply \
  --max-rmse 0.05 --max-cell-rmse 0.05 \
  --grid 4 --heatmap-axis xy \
  --out report.html
```

全局 RMSE 达标但某一格超限时，会判“不合格”，并在报告里标出最差格。

## 批量与趋势

几何审计：

```bash
reconlint batch --manifest jobs.json --out batch_out --grid 4
```

渲染评估：

```bash
reconlint batch-render --manifest render_jobs.json --out batch_render_out
```

输出 `summary.html`、`summary.csv`、`summary.json` 和逐任务报告。
适合月度回归、多项目验收、版本对比。详见 [docs/batch.md](docs/batch.md)。

## 合并报告

几何 + 渲染一起交付时，生成一份项目总览：

```bash
reconlint combine \
  --geometry-metrics out/metrics.json \
  --render-metrics out/render_metrics.json \
  --geometry-report out/report.html \
  --render-report out/render_report.html \
  --out project_report.html
```

总览包含两个 profile 的结论、关键指标和详细报告链接。

## 环境自检

```bash
reconlint doctor
```

列出 Python、核心依赖、可选依赖，以及当前能跑哪些 profile（几何 / C2M / 渲染 / LPIPS / LAS / PDF）。

## 检查点

```bash
# 支持表头、逗号/分号/空白分隔；含 NaN 会报错并给出行号
reconlint gcp --pairs checkpoints.csv --out gcp.json
```

## C2M（点云到网格）

适合测量、算量、体积类客户：

```bash
pip install -e ".[c2m]"
reconlint audit \
  --result result.ply \
  --reference reference.ply \
  --reference-mesh reference.obj \
  --out report.html
```

- 生产环境用 Open3D，快且稳
- 已装 `[mesh]` 时可走 trimesh
- 零依赖兜底只支持小型 OBJ，适合测试

C2M 会进入“有效 RMSE”，与 C2C、GCP、最差格一起取最大值判定。

## 渲染评估（3DGS / NeRF）

适合渲染、展示、新视角合成类客户：

```bash
pip install -e ".[render]"
reconlint render \
  --rendered renders/ \
  --reference gt/ \
  --min-psnr 30 \
  --min-ssim 0.90 \
  --out render_report.html
```

需要 LPIPS 时：

```bash
pip install -e ".[lpips]"
reconlint render ... --lpips --max-lpips 0.20
```

输出逐图 PSNR / SSIM / LPIPS、均值、阈值判定与评价依据。

## 安装选项

| 需求 | 命令 | 体积 |
|---|---|---|
| 点云指标 | `pip install -e .` | 小 |
| 网格指标 | `pip install -e ".[mesh]"` | 中 |
| 影像清晰度 | `pip install -e ".[image]"` | 小 |
| LAS/LAZ | `pip install -e ".[las]"` | 小 |
| PDF 导出 | `pip install -e ".[pdf]"` | 中 |
| C2M（推荐） | `pip install -e ".[c2m]"` | 大 |
| 渲染评估 | `pip install -e ".[render]"` | 小 |
| LPIPS | `pip install -e ".[lpips]"` | 很大 |
| 全量 | `pip install -e ".[full]"` | 大 |
| Docker | `docker build -t reconlint .` | 大 |

**核心路径只依赖 numpy / scipy / click / jinja2。**
`trimesh / Pillow / laspy / weasyprint` 都是可选 extra。

> 尚未发布到 PyPI。请从源码安装（`pip install -e .`），或使用 Gitee/GitHub 仓库。

## Docker

```bash
docker build -t reconlint .
docker run --rm -v "$PWD:/data" reconlint audit \
  --result /data/result.ply \
  --reference /data/reference.ply \
  --tol 0.05 \
  --out /data/report.html
```

镜像内包含 `[mesh,image,las]`，适合“客户环境不可控 / 需要可复现”的场景。
QA 指标不需要 GPU。PDF 依赖较大，未放进镜像；需要时在容器内
`pip install 'reconlint[pdf]'`。

## 支持格式

- 点云：`.ply`（ascii / binary）、`.csv`、`.txt`、`.xyz`、`.pts`、`.npy`
- 激光点云：`.las` / `.laz`（需 `[las]`）
- 网格：`.ply` / `.obj` / `.glb` / `.stl`（需 `[mesh]`）
- 影像：`.jpg` / `.png` / `.tif`（`reconlint texture`，需 `[image]`）

## 命令一览

| 命令 | 作用 |
|---|---|
| `reconlint audit` | 完整审计，出 HTML + JSON |
| `reconlint render` | 渲染评估：PSNR / SSIM / LPIPS |
| `reconlint batch` | 几何批量审计，出汇总表 + 趋势图 |
| `reconlint batch-render` | 渲染批量回归，出汇总表 + 趋势图 |
| `reconlint combine` | 合并几何 + 渲染，生成项目总览 |
| `reconlint doctor` | 检查依赖与可用 profile |
| `reconlint gcp` | 检查点 RMSE |
| `reconlint texture` | 纹理清晰度 |
| `reconlint demo` | 合成数据自检 |
| `reconlint --help` | 查看全部参数 |

## 指标定义

见 [docs/metrics.md](docs/metrics.md)。核心约定：

- 距离单位默认**米**，与点云坐标系一致。
- 完整度方向：**参考点 → 结果点**，衡量“真值被覆盖了多少”。
- 精度方向：**结果点 → 参考点**，衡量“结果偏离真值多少”。
- 两者不能互相替代；点云精度（C2C）与检查点精度（GCP）也不能互相替代。

## 能力边界

- **不是法定测绘成果验收**。正式验收以合同、技术设计书或行业标准为准。
- **不内置标准限差**。不同比例尺、成果类型、精度等级对应不同限差，需要显式传入。
- **不生产模型**。只评估，不重建、不补飞、不修模。
- **C2M 需要参考网格**。生产环境建议安装 `[c2m]`（Open3D）；零依赖兜底只适合小型 OBJ。
- **渲染评估是图像相似度**。PSNR/SSIM 已内置，LPIPS 需额外 `[lpips]`；三者都不能替代几何精度。
- **PDF 需可选依赖** `[pdf]`，否则用浏览器打印。

## 开发

```bash
make setup   # 创建虚拟环境并安装
make test    # 跑测试
make demo    # 生成演示报告
make lint    # ruff 检查
```

## 文档

- [快速开始](docs/quickstart.md)
- [指标定义](docs/metrics.md)
- [批量审计](docs/batch.md)
- [架构](docs/architecture.md)
- [FAQ](docs/faq.md)
- [Gitee 配置](docs/gitee.md)
- [Roadmap](ROADMAP.md)

## Gitee / GitHub

- **Gitee 主仓库**：`https://gitee.com/zhangliuhe/reconlint`
- **GitHub 镜像**：`https://github.com/zhangliuhe/reconlint`
- **问题反馈**：优先使用 Gitee Issues
- **发行版**：Gitee「发行版」或 GitHub Releases
- **示例报告**：`docs/demo/report.html`
- **CI**：任意环境可运行 `bash scripts/ci.sh`

## 许可证

MIT。指标定义与报告模板可自由用于商业交付。
