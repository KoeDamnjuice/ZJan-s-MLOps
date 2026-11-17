ARG RUNTIME_IMAGE=ardic-defect-training:torch2.6.0-yolo8.3.203
FROM ${RUNTIME_IMAGE} AS runtime
USER root
RUN find /workspace -mindepth 1 -maxdepth 1 -exec rm -rf {} +
COPY docker/yolo-requirements.txt /opt/ardic/requirements.txt
RUN git --version && python -m pip check
COPY runner/requirements.txt /opt/ardic/runner-requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/ardic/runner-requirements.txt && python -m pip check
WORKDIR /workspace
CMD ["sleep", "infinity"]
