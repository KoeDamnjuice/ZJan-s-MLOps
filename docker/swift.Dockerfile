ARG RUNTIME_IMAGE=zjan/ms-swift:4.6.0-mlflow3.18
FROM ${RUNTIME_IMAGE} AS runtime
USER root
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY docker/swift-requirements.txt docker/swift-mlflow-requirements.txt docker/swift-constraints.txt /opt/ardic/
RUN git --version && python -m pip check
COPY runner/requirements.txt /opt/ardic/runner-requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/ardic/runner-requirements.txt && python -m pip check
WORKDIR /workspace
CMD ["sleep", "infinity"]
