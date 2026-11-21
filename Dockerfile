# recon-qa 可复现运行时
#
# 设计说明：
# - 这个镜像不是“唯一交付方式”，而是“可复现环境”的兜底。
# - QA 指标只需要 CPU；不要为它配 GPU。
# - 镜像较大（Open3D / Pillow），客户只做点云指标时用 pip 安装更轻。

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Open3D / Pillow 运行时需要的系统库
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src
COPY docs ./docs

RUN pip install ".[mesh,image]"

ENTRYPOINT ["recon-qa"]
CMD ["--help"]
