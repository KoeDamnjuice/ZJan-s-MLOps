FROM docker.m.daocloud.io/pytorch/pytorch@sha256:b574d4ccf6d8856a5d87dcadc667aa4f95dc18d337ef3a28d02b7b01897d7081 AS rebuild
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 TOKENIZERS_PARALLELISM=false
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN /usr/bin/python -m pip uninstall -y --break-system-packages spin && python -m venv --without-pip --system-site-packages /opt/venv
ENV VIRTUAL_ENV=/opt/venv PATH="/opt/venv/bin:${PATH}"
COPY docker/swift-requirements.txt docker/swift-mlflow-requirements.txt docker/swift-constraints.txt /opt/ardic/
RUN python -m pip install --no-cache-dir --index-url ${PIP_INDEX_URL} -c /opt/ardic/swift-constraints.txt -r /opt/ardic/swift-requirements.txt -r /opt/ardic/swift-mlflow-requirements.txt && python -m pip check
COPY runner/requirements.txt /opt/ardic/runner-requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/ardic/runner-requirements.txt && python -m pip check
WORKDIR /workspace
CMD ["sleep", "infinity"]
