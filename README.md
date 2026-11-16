# ARDIC MLOps Platform

统一入口：`/data/ardic/repositories/ardic-mlops-platform`。

## 仓库分工

```
ardic-mlops-platform/
├── compose.yaml          # MLflow 与两个开发容器
├── docker/               # 镜像、依赖与历史配方
├── mlflow/               # 服务说明、YOLO/SWIFT 实验记录适配器
├── scripts/              # 启停、状态、进入容器、统一训练入口
├── tools/                # 数据处理、评估和验证工具
├── examples/             # 示例配置、类别表
└── tests/fixtures/       # 冒烟测试配置

ardic-yolo-training/      ardic-swift-training/
├── scripts/train.py     ├── scripts/train.py
├── configs/train.json   ├── configs/train.json
└── README.md            └── README.md
```

训练仓库另外保留 Git 元数据和必要的外部存储链接；不保存 Docker 配置、MLflow 实现、环境依赖清单或辅助脚本。基础训练脚本可以独立运行，平台通过调用它们添加实验记录。

共享数据位于 `/data/ardic/storage/datasets`，模型与缓存位于 `storage/models`，训练输出和 MLflow 数据位于 `storage/outputs`，日志位于 `/data/ardic/logs`。仓库中的 data、weights/artifacts、runs、cache 为兼容链接，不是数据副本。删除链接不会删除其目标数据，但运行训练需要这些路径。

## 日常操作

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash scripts/start.sh
bash scripts/status.sh

# 配置路径相对于对应训练仓库；启动前确认数据、模型及唯一输出目录。
bash scripts/train.sh yolo configs/train.json --name 新的训练名称
bash scripts/train.sh swift configs/train.json

# 或进入容器，直接执行基础脚本；直接运行不会自动启用平台 MLflow。
bash scripts/enter.sh yolo
bash scripts/enter.sh swift

# 无训练运行时停止本项目，不删除容器或数据。
bash scripts/stop.sh
```

默认 YOLO 分配物理 GPU 0、SWIFT 分配物理 GPU 1；容器内各使用 cuda:0，SWIFT 默认单卡。GPU 分配不是全局独占锁。start.sh 不自动重建现有容器，并校验必要的存储链接。

## MLflow

MLflow 服务定义在本仓库 compose.yaml，由 start.sh/stop.sh 统一管理。mlflow/ 中的适配器负责指标、产物和 Git 提交号，基础训练仓库不导入 MLflow。

数据库与产物放在 `/data/ardic/storage/outputs/mlflow`，不提交到 Git。容器内使用 http://mlflow:5000，宿主机监听 127.0.0.1:15052。本机访问：

```bash
ssh -N -L 15000:127.0.0.1:15052 zjan@10.199.226.22
```

打开 http://localhost:15000。YOLO 实验为 ardic-defect-detection，SWIFT 为 ardic-swift-training。

## 构建与验证

```bash
bash scripts/build.sh runtime
bash scripts/verify.sh
bash scripts/compose.sh exec -T yolo-dev python /platform/scripts/train_smoke.py yolo
bash scripts/compose.sh exec -T swift-dev python /platform/scripts/train_smoke.py swift
```

runtime 构建复用 .env 中固定的已有镜像。完整安装配方为 docker/*.rebuild.Dockerfile，可用 `bash scripts/build.sh rebuild` 执行；本轮未验证从零完整重建。所有构建输入都在平台仓库，镜像不复制训练代码，代码通过 bind mount 提供。服务器使用项目内 Compose 插件与 classic builder。

tools/ 是从训练仓库集中迁入的辅助工具。部分历史工具会生成数据或配置，应先检查参数并选择新路径。测试配置在 tests/fixtures，正式模型示例在 examples。依赖升级统一修改 docker/ 下的清单。

旧 `/data/zjan` 内容保留，旧开发容器停止但未删除；旧 MLflow 独立运行，新旧服务不会自动同步。历史 YOLO SQLite 数据单独保留在 storage/outputs/yolo-legacy-tracking。运行日志与验证记录放在 logs/platform。无用空目录已经清理，必要挂载目录和所有非空训练数据保留。
