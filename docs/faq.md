# FAQ

## 有行业标准吗？

没有统一的“三维重建模型质量”行业标准。

测绘类成果可以引用 GB/T 24356、CH/Z 3003/3004 等，但通用三维重建/3DGS 更多依赖 MVS 基准与论文方法。报告会附**评价依据**（指标出处）和**判定依据**（阈值来源），但不等同于合规认证。

## 阈值怎么定？

三种来源：

1. 合同 / 技术设计书（推荐）
2. 行业标准（需确认适用条款）
3. 工程默认（仅用于自检）

默认值：RMSE 0.05 m、完整度 95%、容差 0.05 m。**不是法定限差。**

## 为什么“需复核”不是失败？

它表示指标在阈值边缘，或只有单项超限。CI 里加 `--strict` 会返回 1。

## 参考点云有什么要求？

- 精度应明显高于结果
- 完整度应高于结果
- 密度不能比结果还稀（否则 RMSE 虚高）
- 坐标系、单位必须一致

报告会给出两侧的中位间距和包围盒重叠，密度不足会警告。

## 支持 LAS/LAZ 吗？

支持，需要可选依赖：

```bash
pip install -e ".[las]"
```

## 支持 C2M 吗？

支持。用 `--reference-mesh`：

```bash
reconlint audit ... --reference-mesh ref.obj
```

生产环境建议安装 `[c2m]`（Open3D），也支持已安装的 trimesh；零依赖兜底只适合小型 OBJ，用于测试。

## 支持 3DGS / NeRF 吗？

支持 PSNR / SSIM：

```bash
reconlint render --rendered renders/ --reference gt/
```

LPIPS 可选，需要 `[lpips]`（torch 较重）。渲染指标衡量图像相似度，不能替代几何精度。

## 能导出 PDF 吗？

可以，需要可选依赖：

```bash
pip install -e ".[pdf]"
reconlint audit ... --out report.html --pdf report.pdf
```

不装依赖时，HTML 报告也可以浏览器“打印 → 另存为 PDF”。

## 点云很大跑得动吗？

默认 scipy KDTree，百万级点可用。更大建议：

- `--voxel-size` 降采样
- 或分块跑 `batch`

## 能保证通过验收吗？

不能。工具给的是**可测量的判断**，不是验收承诺。正式验收以合同和标准为准。

## 数据会上传吗？

不会。本地 CLI，无遥测、无网络请求、报告不加载外部资源。

## 为什么报告里的命令是 `<result>`？

为了避免泄露本地绝对路径。`metrics.json` 的 `metadata.command` 用占位符记录，方便复现又不暴露目录结构。

## 和 CloudCompare / Metashape 的质检有什么区别？

CloudCompare 适合交互式检查，Metashape 有内置报告；本工具的目标是**可脚本化、可批量、可进 CI、报告带评价与判定依据**。它不替代这两个软件，而是补“自动化与可追溯”这一段。
