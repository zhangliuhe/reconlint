# 更新日志

## [0.1.0] - 2026-11-22

首个可交付版本。

### 新增

- `audit`：点云精度、完整度、密度、配准、分区统计、网格、GCP
- `batch`：批量审计，输出汇总表、CSV、趋势图
- `gcp`：检查点 RMSE，支持表头、拒绝 NaN
- `texture`：Laplacian 清晰度
- `references`：内置评价依据库（论文/标准/软件/厂商文档）
- `demo`：合成数据自检
- HTML 报告：指标表、距离直方图、分区统计、误差热力图、参考文献、判定依据
- 可选 PDF 导出（`[pdf]`）
- `metrics.json` schema 版本（`1.0`）
- 退出码契约：0 合格 / 1 不合格 / 2 参数错误 / 3 需复核 / 4 执行错误
- 可选依赖：`[mesh]` / `[image]` / `[las]` / `[pdf]` / `[full]`
- Dockerfile：非 root、可复现运行时
- 测试：55 个用例，覆盖边界、脏数据、退出码、分区、依据、批量
- 隐私：报告与 JSON 不记录绝对路径

### 已知限制

- 未计算 3DGS / NeRF 的 PSNR/SSIM/LPIPS
- 未提供点云到网格（C2M）精度
- 未内置法定测绘标准限差，需通过参数传入

[0.1.0]: https://gitee.com/zhangliuhe/reconlint/releases/tag/v0.1.0
