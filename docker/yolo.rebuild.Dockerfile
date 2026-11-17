FROM docker.m.daocloud.io/pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime AS rebuild
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY docker/yolo-requirements.txt /opt/ardic/requirements.txt
RUN python -m pip install --index-url ${PIP_INDEX_URL} -r /opt/ardic/requirements.txt && python -m pip check
COPY runner/requirements.txt /opt/ardic/runner-requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/ardic/runner-requirements.txt && python -m pip check
WORKDIR /workspace
CMD ["sleep", "infinity"]
