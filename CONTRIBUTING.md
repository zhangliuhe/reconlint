# 贡献指南

感谢你愿意改进 `reconlint`。这是一个面向无人机三维重建质量审计的小工具，优先保证**可复现、可解释、可交付**。

## 开发环境

```bash
uv venv
uv pip install --python .venv/bin/python -e ".[dev]"
source .venv/bin/activate
pytest
ruff check .
```

需要网格/影像/LAS 时：

```bash
uv pip install --python .venv/bin/python -e ".[dev,mesh,image,las]"
```

## 提交前

- [ ] `pytest` 全部通过
- [ ] `ruff check .` 无报错
- [ ] 新增指标有对应文档（`docs/metrics.md`）
- [ ] 新增 CLI 参数有 `--help` 文案
- [ ] 不包含任何客户数据、真实坐标、个人信息

## 代码约定

- Python 3.10+
- 核心路径只依赖 numpy / scipy / click / jinja2
- 重依赖（trimesh / pillow / laspy）放 optional extra
- 错误信息用中文，且要能指导用户下一步
- 所有可预期错误抛 `DataError` / `DependencyError`，不要裸 `ValueError`

## 提交信息

使用中文，格式：

```
feat: 增加分区统计
fix: 修正 PLY 属性解析
docs: 补充判定依据
test: 覆盖空点云
```

## Gitee 贡献流程

1. Fork `https://gitee.com/zhangliuhe/reconlint`
2. 新建分支：`git checkout -b feat/your-feature`
3. 提交并推送
4. 在 Gitee 发起 Pull Request，说明动机与测试情况

GitHub 镜像接受同样的 PR 流程。

## 数据与隐私

**不要**在 issue、PR、测试中提交：

- 客户原始影像、点云、模型
- 真实项目坐标、CRS、控制点
- 人脸、车牌、门牌等可识别信息
- 任何涉密或敏感区域数据

需要复现问题时，请用合成数据或公开数据集。

## 新增评价依据

`src/reconlint/references.py` 中每条引用必须包含：

- 可核对的标题、作者/机构、年份
- 类型（标准/论文/软件文档/厂商文档）
- 适用说明与边界

不接受“据说”“业内公认”这类无法核对的来源。

## 行为准则

见 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。技术讨论可以直接，但不要人身攻击。
