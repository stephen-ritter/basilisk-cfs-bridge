FROM nvidia/cuda:13.3.0-runtime-ubuntu24.04

USER root

RUN apt-get update -y --no-install-recommends && apt-get install -y --no-install-recommends \
    wget \
    tar \
    unzip \
    git \
    python3 \
    python3-pip \
    python3-opencv \
    xvfb \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
ADD https://github.com/protocolbuffers/protobuf/releases/download/v35.0/protoc-35.0-linux-x86_64.zip .
RUN unzip protoc-35.0-linux-x86_64.zip -d protoc
RUN mv protoc/bin/* /usr/local/bin

COPY Vizard_Linux_2.4.0.zip .
RUN unzip Vizard_Linux_2.4.0.zip -d vizard

USER ubuntu
ADD --chown=ubuntu:ubuntu https://astral.sh/uv/install.sh uv-installer.sh
RUN sh uv-installer.sh && rm uv-installer.sh
ENV PATH="/home/ubuntu/.local/bin/:$PATH"

WORKDIR /app
COPY --chown=ubuntu:ubuntu . .
WORKDIR /app/backend
ENV UV_PROJECT_ENVIRONMENT="/app/backend/.venv"
RUN uv sync --all-groups

WORKDIR /app
