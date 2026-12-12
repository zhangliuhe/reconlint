# 更新日志

## [0.1.1] - 2026-12-12

### 新增

- `doctor`：检查依赖与可用 profile（几何 / C2M / 渲染 / LPIPS / LAS / PDF）
- `combine`：合并几何审计与渲染评估，生成项目级总览
- `batch-render`：渲染批量回归，输出汇总与 PSNR/SSIM 趋势
- `audit --partitions-csv`：导出分区统计 CSV

### 改进

- `doctor` 能区分 C2M 的 open3d / trimesh / numpy 兜底
- 文档补齐批量渲染、合并报告、分区 CSV、环境自检

## [0.1.0] - 2026-11-22

首个可交付版本。

### 新增

- `audit`：点云精度、完整度、密度、配准、分区统计、网格、GCP、C2M
- `batch`：批量审计，输出汇总表、CSV、趋势图
- `render`：3DGS / NeRF 渲染评估，PSNR / SSIM / 可选 LPIPS
- `batch-render`：渲染批量回归，输出汇总与趋势
- `combine`：合并几何 + 渲染，生成项目总览
- `doctor`：检查依赖与可用 profile
- `--partitions-csv`：导出分区统计 CSV
- `gcp`：检查点 RMSE，支持表头、拒绝 NaN
- `texture`：Laplacian 清晰度
- `references`：内置评价依据库（论文/标准/软件/厂商文档）
- `demo`：合成数据自检
- HTML 报告：指标表、距离直方图、分区统计、误差热力图、参考文献、判定依据
- 可选 PDF 导出（`[pdf]`）
- `metrics.json` schema 版本（`1.0`）
- 退出码契约：0 合格 / 1 不合格 / 2 参数错误 / 3 需复核 / 4 执行错误
- 可选依赖：`[mesh]` / `[image]` / `[las]` / `[pdf]` / `[c2m]` / `[render]` / `[lpips]` / `[full]`
- Dockerfile：非 root、可复现运行时
- 测试：覆盖边界、脏数据、退出码、分区、依据、批量、C2M、渲染
- 隐私：报告与 JSON 不记录绝对路径

### 已知限制

- LPIPS 未纳入默认 CI（依赖 torch，体积大）
- C2M 的零依赖兜底只支持小型 OBJ
- 未内置法定测绘标准限差，需通过参数传入

[0.1.1]: https://gitee.com/zhangliuhe/reconlint/releases/tag/v0.1.1
[0.1.0]: https://gitee.com/zhangliuhe/reconlint/releases/tag/v0.1.0
