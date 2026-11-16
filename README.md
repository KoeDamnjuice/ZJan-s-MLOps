# ARDIC MLOps Platform

服务器：10.199.226.22；目录：/data/zjan/ardic-mlops-platform。

Compose 管理两个长期运行、依赖隔离的开发容器。YOLO 默认使用物理 GPU 0，MS-SWIFT 默认使用物理 GPU 1；各容器内部均使用 cuda:0。GPU 分配不是主机级独占锁，启动正式训练前仍需检查 nvidia-smi。

代码、数据、缓存、训练输出通过 bind mount 保存在原有仓库目录。容器内临时 pip 安装不会在重建后保留，应将依赖变更固化到新镜像。实际部署 .env 使用现有镜像的完整 ID，避免同名标签变动。

## 日常使用

```bash
cd /data/zjan/ardic-mlops-platform
bash scripts/compose.sh up -d --no-recreate --pull never
bash scripts/compose.sh ps
bash scripts/enter.sh yolo
# 容器内：python scripts/train.py --config configs/train.json --name 唯一训练名称
exit
bash scripts/enter.sh swift
# 容器内：python scripts/train.py configs/qwen25-7b-lora.json --mlflow
```

正式训练前检查模型、数据路径、输出目录及 GPU 使用情况。默认 SWIFT 为单卡，NPROC_PER_NODE=1。修改 GPU 分配需要确认无训练运行后再重建对应开发容器；现有历史容器不属于本项目。

## MLflow

复用现有 ms-swift-mlflow，使用外部网络 ms-swift-tracking，容器内地址 http://ms-swift-mlflow:5000。现有 MLflow 服务生命周期仍由原目录脚本管理；本 Compose 不停止、不重建该服务。

主机端服务仅监听 127.0.0.1:5000。在本机使用 SSH 转发后访问 http://localhost:15000：

```bash
ssh -N -L 15000:127.0.0.1:5000 zjan@10.199.226.22
```

原 YOLO MLflow UI 及数据库继续保留，历史实验没有迁移。新 YOLO 实验 ardic-defect-detection 预先使用共享服务默认 artifact proxy 创建，避免原代码创建仅容器可见的 file:// 产物路径。SWIFT 使用 ardic-swift-training 实验，启动时需 --mlflow。

## 验证

```bash
bash scripts/compose.sh exec -T yolo-dev python -m pip check
bash scripts/compose.sh exec -T swift-dev python -m pip check
bash scripts/compose.sh exec -T yolo-dev python /platform/scripts/verify.py yolo
bash scripts/compose.sh exec -T swift-dev python /platform/scripts/verify.py swift
```

验证包含 CUDA 三步优化、MLflow 指标写入与读取、产物上传与下载；测试运行保留在 ardic-platform-validation。实际训练验证记录见 reports/。测试不代表生产数据上的模型质量。

Compose 程序从已存在的 YOLO .docker-tools 复制到本项目，不修改系统安装。重建环境时需恢复相同程序或安装兼容 Docker Compose，并恢复所需镜像、外部网络与 MLflow 服务。镜像构建配方仍在各训练目录；本次复用已验证环境，不宣称可从零离线重建。

禁止使用清理、卷删除或强制重建命令处理历史容器和数据。临时停用本项目可用 bash scripts/compose.sh stop；请先确认没有训练任务。

SSH 私钥和 passphrase 不进入仓库。YOLO 原有配置修改保留；MS-SWIFT 原目录未初始化 Git，本项目不会替它初始化。
