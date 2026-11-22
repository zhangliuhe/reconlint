# reconlint 可复现运行时
#
# 设计说明：
# - 这个镜像不是“唯一交付方式”，而是“可复现环境”的兜底。
# - QA 指标只需要 CPU；不要为它配 GPU。
# - 只装 [mesh,image,las]，不装 Open3D（代码未使用，避免镜像膨胀）。
# - 非 root 运行，避免挂载目录写出 root 属主文件。

FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY docs ./docs

RUN pip install ".[mesh,image,las]"

RUN useradd --create-home --uid 10001 qa
USER qa

ENTRYPOINT ["reconlint"]
CMD ["--help"]
