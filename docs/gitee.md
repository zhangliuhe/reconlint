# Gitee 仓库配置

## 基本信息

| 项 | 建议 |
|---|---|
| 仓库名 | `reconlint` |
| 地址 | https://gitee.com/zhangliuhe/reconlint |
| 默认分支 | `main` |
| 开源许可 | MIT |
| 语言 | Python |

**仓库简介**（Gitee 有字数限制，可截断）：

> 无人机三维重建质量审计 CLI：精度、完整度、GCP、分区热力图、HTML 报告。MIT 开源。

**标签**：

```
photogrammetry, drone, 3d-reconstruction, point-cloud, quality-assurance, python
```

## 推送

```bash
cd reconlint
git remote add origin git@gitee.com:zhangliuhe/reconlint.git
git push -u origin main --tags
```

## 发行版

1. 仓库 → 发行版 → 新建发行版
2. 标签：`v0.1.0`
3. 标题：`ReconLint v0.1.0`
4. 说明：粘贴 `CHANGELOG.md` 的 `0.1.0` 段

## Issue 规范

提 issue 时请附：

- `reconlint --version`
- 操作系统 / Python 版本
- 复现命令（路径脱敏）
- 数据说明（格式、点数、是否有 GCP）

**不要**上传客户原始数据、真实坐标、敏感区域截图。

## Gitee Pages

- 服务 → Gitee Pages → 部署目录 `docs/demo`
- 需要实名认证，且可能需要审核
- 如果不可用：
  - 直接让用户打开仓库内的 `docs/demo/report.html`
  - 或使用 GitHub 镜像 + GitHub Pages

## CI

Gitee Go 或任意 CI 都可以直接调用：

```bash
bash scripts/ci.sh
```

它会安装依赖、跑 ruff、跑测试、生成 demo。

## 镜像

GitHub 镜像：https://github.com/zhangliuhe/reconlint

同步方式：

```bash
git remote add github git@github.com:zhangliuhe/reconlint.git
git push github main --tags
```

## 开源设置 checklist

- [ ] 仓库公开
- [ ] 默认分支 `main`
- [ ] 许可证 MIT
- [ ] README 显示正常（相对图片/链接）
- [ ] `docs/demo/report.html` 可打开
- [ ] 发行版 `v0.1.0` 已创建
- [ ] Issue 模板/说明可用
- [ ] 标签（topics）已填写
- [ ] 镜像（可选）
