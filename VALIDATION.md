# 部署验证记录

2026-11-16（日本时间）。目标服务器 10.199.226.22，主仓库 /data/zjan/ardic-mlops-platform。

## 已确认

- Docker Engine 29.1.3；复用已有项目内 Compose，不改系统安装。
- 两张 NVIDIA H20；驱动 580.159.03；检查时无现有 GPU 训练进程。
- yolo-dev 与 swift-dev 均运行且 healthy；分别分配物理 GPU 0 / 1，容器内各可见一张卡。
- 两个容器的原仓库 bind mount 可用；以 UID 1002 / GID 1003 执行；主仓库只读挂载为 /platform。
- YOLO：PyTorch 2.6.0+cu124；SWIFT：PyTorch 2.10.0+cu128；两者 pip check 通过。
- 两个容器的 GPU 三步优化、MLflow 指标写入与读取、产物上传与下载均通过。
- YOLO 原训练入口完成一轮合成数据训练和验证，产出 best.pt、last.pt，MLflow run：5a823856a09740379125af446c1cdfa3。
- SWIFT 原训练入口完成三步 QLoRA 训练、评估和 checkpoint 保存，MLflow run：2cfd4fc601b143bea2d24159a4af1b6d。
- 原有六个容器全部保留；两个原 MLflow 服务持续运行。YOLO 原 configs/classes.json、configs/train.json 修改保留，未改训练源文件。

## 新增测试产物

- YOLO：/data/zjan/ardic-yolo-training/runs/train/platform-smoke-205f0b906090
- SWIFT：/data/zjan/ms-swift-training/runs/platform-smoke-fabba2b782ee
- 主仓库 reports/：连通性验证日志、训练日志、容器前后清单。
- MLflow：ardic-platform-validation（连通性），ardic-defect-detection（YOLO），ardic-swift-training（SWIFT）。

## 边界与后续工作

本轮是基础环境和训练流程验证，不是生产数据上的训练质量验证。历史 MLflow 实验未迁移，原服务由原脚本管理。SWIFT 目录尚无 Git，镜像内也缺少 Git，因此无法自动捕获提交号；训练和实验记录已验证可用。本轮没有训练大型正式模型、执行多卡训练或验证主机重启。容器设有 unless-stopped 重启策略，持久化内容存放在宿主机 bind mount。

参考：[Docker Compose GPU 配置](https://docs.docker.com/compose/how-tos/gpu-support/)；[MLflow Artifact Stores](https://www.mlflow.org/docs/latest/self-hosting/architecture/artifact-store/)。
