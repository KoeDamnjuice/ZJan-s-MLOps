# ARDIC MLOps Platform

统一入口：/data/ardic/repositories/ardic-mlops-platform。

## 目录与职责

```
/data/ardic/
├── repositories/
│   ├── ardic-mlops-platform/   # 所有 Dockerfile、Compose、依赖快照及管理脚本
│   ├── ardic-yolo-training/   # YOLO 训练代码、配置、测试
│   └── ardic-swift-training/  # SWIFT 训练代码、配置、测试
├── storage/
│   ├── datasets/{yolo,swift}/
│   ├── models/{yolo,swift,cache}/
│   └── outputs/{yolo,swift,mlflow,yolo-legacy-tracking}/
└── logs/
```

代码以 bind mount 挂入容器 /workspace；镜像构建上下文仅为平台仓库，不读取训练仓库。训练仓库中的 data、runs、weights/artifacts、cache、logs 链接至共享存储对应目录，兼容现有配置。绝对链接以 /data/ardic 为部署根；若更换根目录，需同时更新链接与 .env，不能只改 ARDIC_ROOT。

## 操作

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash scripts/start.sh
bash scripts/status.sh
bash scripts/enter.sh yolo
# python scripts/train.py --config configs/train.json --name 唯一名称
exit
bash scripts/enter.sh swift
# python scripts/train.py configs/qwen25-7b-lora.json --mlflow
exit
bash scripts/verify.sh
# 确认无训练后才停止：
bash scripts/stop.sh
```

默认 YOLO 使用物理 GPU 0、SWIFT 使用物理 GPU 1，容器内各为 cuda:0；SWIFT NPROC_PER_NODE=1。分配不是主机级独占锁。start.sh 不自动重建容器，镜像/配置变更后需在训练结束时显式维护。

## 镜像与依赖

docker/yolo.Dockerfile、docker/swift.Dockerfile 是镜像唯一活动配方；docker/*requirements.txt、docker/swift-constraints.txt 固化环境输入。训练仓库 requirements.txt 描述代码依赖，升级依赖时同步更新平台快照并构建验证。

`bash scripts/build.sh runtime` 基于已验证的现有镜像构建开发镜像，实际基础镜像 ID 固定在 .env；SWIFT 增加 Git，YOLO 清空旧镜像附带的训练源码。`bash scripts/build.sh rebuild` 使用 docker/*.rebuild.Dockerfile 从 PyTorch 基础镜像安装环境，不依赖训练仓库；此全量配方本轮未执行，构建依赖镜像源、APT 与 Python 包源可用。构建前备份当前标签或改用新标签，避免覆盖生产环境引用。

服务器未安装 buildx，build.sh 使用已有 Docker classic builder。Compose 插件保存在本仓库 .docker-tools，compose.sh 自动使用它。docker/legacy 保存迁移前配方供审计，不用于新环境运行。

## MLflow

Compose 同时管理 mlflow 服务。数据库和产物在 storage/outputs/mlflow，数据库由原服务在线一致性备份复制；历史共享实验与产物保留。新环境地址 http://mlflow:5000，主机仅监听 127.0.0.1:15052。

本机访问：
```bash
ssh -N -L 15000:127.0.0.1:15052 zjan@10.199.226.22
```
然后打开 http://localhost:15000。YOLO 使用 ardic-defect-detection，SWIFT 使用 ardic-swift-training，连通性测试使用 ardic-platform-validation。

原 /data/zjan 数据、容器和旧 MLflow 服务保留。新旧服务自迁移后独立，旧服务后来新增的实验不会自动同步。旧 YOLO SQLite 历史数据单独保存在 yolo-legacy-tracking，未合并到共享服务。

## 保留与回退

迁移完成后旧的两个开发容器停止但不删除，旧 MLflow 保持运行。回退前先停止新环境，随后在旧 /data/zjan/ardic-mlops-platform 执行原启动命令。回退不会自动同步新训练产物，需按需复制，禁止以旧数据覆盖新数据。

start.sh 会校验或建立存储兼容链接，遇到已有的非链接目录会停止，不会覆盖数据。

日志与验证记录放入 /data/ardic/logs/platform，历史记录在 logs/platform-history；Docker 服务日志通过 bash scripts/compose.sh logs 查看。SSH 私钥和 passphrase 不写入配置或日志。
