ARG BASE_IMAGE=docker.m.daocloud.io/pytorch/pytorch@sha256:b574d4ccf6d8856a5d87dcadc667aa4f95dc18d337ef3a28d02b7b01897d7081
FROM ${BASE_IMAGE}
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 TOKENIZERS_PARALLELISM=false
RUN /usr/bin/python -m pip uninstall -y --break-system-packages spin
RUN python -m venv --without-pip --system-site-packages /opt/venv
ENV VIRTUAL_ENV=/opt/venv PATH="/opt/venv/bin:${PATH}"
COPY requirements.txt /opt/finetune/requirements.txt
COPY constraints.txt /opt/finetune/constraints.txt
RUN python -m pip install --no-cache-dir --index-url ${PIP_INDEX_URL} -c /opt/finetune/constraints.txt -r /opt/finetune/requirements.txt \
    && python -m pip check \
    && python -m pip freeze > /opt/finetune/environment.lock.txt
WORKDIR /workspace
CMD ["bash"]
