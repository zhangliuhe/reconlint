# recon-qa

**无人机三维重建质量审计 CLI：把“看起来还行”变成“可测量的合格”。**

[![CI](https://github.com/yourname/recon-qa/actions/workflows/ci.yml/badge.svg)](https://github.com/yourname/recon-qa/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## 它解决什么问题

三维重建（SfM / MVS / 3DGS）的结果，验收常常靠肉眼：
“看着还行”“这块有点糊”“应该没问题”。

`recon-qa` 把这件事变成可复现的数字：

- **精度**：结果点云到参考点云的 RMSE / MAE / P95 / 最大偏差
- **完整度**：参考点云在容差内被覆盖的比例、最大空洞
- **网格**：三角面数、顶点数、封闭性、连通分量（可选）
- **报告**：单文件 HTML，可直接发给客户

## 快速开始

```bash
# 1. 安装（核心依赖很轻）
uv venv
uv pip install --python .venv/bin/python -e ".[dev]"
source .venv/bin/activate

# 2. 生成演示数据并跑通
recon-qa demo --out-dir demo_out

# 3. 打开报告
open demo_out/report.html
```

真实数据：

```bash
recon-qa audit \
  --result  result.ply \
  --reference reference.ply \
  --tol 0.05 \
  --out report.html \
  --json-out metrics.json
```

输出：

```
结论：合格
RMSE：0.0102 m（容差 0.05 m）
完整度：99.87%
报告：report.html
指标：metrics.json
```

## 检查点精度

```bash
# CSV 六列：mx,my,mz,rx,ry,rz
recon-qa gcp --pairs checkpoints.csv --out gcp.json
```

## 安装选项

| 需求 | 命令 | 体积 |
|---|---|---|
| 只要点云指标 | `pip install recon-qa` | 小 |
| 加网格指标 | `pip install "recon-qa[mesh]"` | 中（含 Open3D） |
| 加影像清晰度 | `pip install "recon-qa[image]"` | 小 |
| 全量 | `pip install "recon-qa[full]"` | 大 |
| 用 Docker | `docker build -t recon-qa .` | 大 |

**设计原则**：核心路径不依赖重型库；重依赖按需安装。

## Docker

```bash
docker build -t recon-qa .
docker run --rm -v "$PWD:/data" recon-qa audit \
  --result /data/result.ply \
  --reference /data/reference.ply \
  --tol 0.05 \
  --out /data/report.html
```

镜像内已包含 `[mesh,image]`，适合“客户环境不可控 / 需要可复现”的场景。
GPU 不需要：QA 指标在 CPU 上就能跑。

## 支持格式

- 点云：`.ply`（ascii / binary）、`.csv`、`.txt`、`.xyz`、`.npy`
- 网格：`.ply` / `.obj` / `.glb` / `.stl`（需 `[mesh]`）
- 影像：`.jpg` / `.png` / `.tif`（需 `[image]`）

## 命令一览

| 命令 | 作用 |
|---|---|
| `recon-qa audit` | 完整审计，出 HTML + JSON |
| `recon-qa gcp` | 检查点 RMSE |
| `recon-qa demo` | 合成数据自检 |
| `recon-qa --help` | 查看全部参数 |

## 指标定义

见 [docs/metrics.md](docs/metrics.md)。核心约定：

- 距离单位默认**米**，与点云坐标系一致。
- 完整度方向：**参考点 → 结果点**，衡量“真值被覆盖了多少”。
- 精度方向：**结果点 → 参考点**，衡量“结果偏离真值多少”。

## 开发

```bash
make setup   # 创建虚拟环境并安装
make test    # 跑测试
make demo    # 生成演示报告
make lint    # ruff 检查
```

## 许可证

MIT。指标定义与报告模板可自由用于商业交付。
