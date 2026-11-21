# 快速开始

## 1. 安装

```bash
git clone <your-repo>
cd recon-qa
uv venv
# 显式指定 .venv：如果当前激活了 conda 环境，uv 可能装错地方
uv pip install --python .venv/bin/python -e ".[dev]"
```

没有 uv 时：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## 2. 自检

```bash
recon-qa demo --out-dir demo_out
open demo_out/report.html
```

应当看到一份“合格”的报告和一张距离分布图。

## 3. 用自己的数据

```bash
recon-qa audit \
  --result  data/result.ply \
  --reference data/reference.ply \
  --tol 0.05 \
  --out out/report.html \
  --json-out out/metrics.json
```

参数说明：

| 参数 | 含义 | 建议 |
|---|---|---|
| `--tol` | 完整度容差（米） | 按合同验收标准填 |
| `--mesh` | 可选网格 | 需要拓扑指标时传 |
| `--title` | 报告标题 | 写项目名，方便客户归档 |

## 4. 接进流水线

`recon-qa audit` 在结论为“不合格”时返回退出码 `1`，可以直接当闸门：

```bash
recon-qa audit --result r.ply --reference ref.ply --tol 0.05 \
  --out out/report.html || echo "质检未通过，阻断发布"
```

更完整的闸门见 `recon-qa-delivery/scripts/qc_gate.py`。

## 5. Docker

```bash
docker build -t recon-qa .
docker run --rm -v "$PWD:/data" recon-qa audit \
  --result /data/result.ply --reference /data/reference.ply \
  --tol 0.05 --out /data/report.html
```

## 6. 常见问题

**Q：报告里的“合格”能直接当验收结论吗？**
不能。它是工程自检，正式验收要以合同、测绘规范和第三方检测为准。

**Q：点云很大，跑得动吗？**
默认用 scipy KDTree，百万级点没问题。再大建议先降采样，或分块统计。

**Q：一定要装 Open3D 吗？**
不用。点云指标只需要 numpy + scipy。网格指标才需要 `[mesh]`。
