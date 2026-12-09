# Container Runtime validation - 2026-12-04

- Final repository: 17 unittest cases passed in 4.790 seconds.
- CLI: dry-run, real CPU container execution, frozen image ID, resource/env/mount flags, preview-to-actual argv comparison, resolved runtime snapshots passed.
- Runner GPU all/device: Docker create + inspect verified DeviceRequests; containers were never started for GPU checks. GPU training was not performed.
- Web API: schema, runtime overrides, validation rejection, idempotent submission, successful execution and actual runtime retrieval passed.
- Browser on isolated port 28879: edited module CPU/memory/env, previewed task overrides, confirmed merged env, submitted and observed succeeded / UI smoke test.
- Existing SWIFT and ASR definitions/configs passed; YOLO discovery, definition and schema passed. No real training was started.
- MLflow: isolated container on mlops-tracking reached http://mlflow:5000/health and returned OK. No experiments were written.
- Safety tests: allowlist/realpath, escaped symlinks, sockets, system/reserved mounts, duplicate/nested mounts, forbidden fields and reserved environment variables passed.
- node --check web/static/app.js and git diff --check passed.
- Production Web service remains active at original PID 2578877; no production restart was performed. New backend requires an authorized restart before using the new UI.
- User README bytes were retained as a prefix, with documentation appended. Existing module registry was not migrated or changed.
- Backup: /tmp/mlops-runtime.nsNlmB/before-update (temporary server directory).
- ASR python:3.12-slim preset is only an example; image is not currently installed and was not pulled.
