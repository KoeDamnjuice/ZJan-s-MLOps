# /data/ardic 架构迁移验证

日期：2026-11-16（日本时间）。服务器：10.199.226.22。

## 已完成

- 三个仓库位于 /data/ardic/repositories：ardic-mlops-platform、ardic-yolo-training、ardic-swift-training。
- 数据、模型、输出分别集中在 storage/datasets、storage/models、storage/outputs，日志集中在 logs。原有相对路径通过兼容链接继续可用。
- Dockerfile、Compose、依赖构建快照、构建及启停脚本全部归平台仓库。两个训练仓库没有活动 Docker 配置，也没有容器管理脚本。
- 已构建 ardic/yolo-dev:20261116、ardic/swift-dev:20261116。运行镜像不复制训练代码，代码由 bind mount 提供。SWIFT 镜像已安装 Git，SWIFT 代码已初始化 Git。
- Compose 管理 mlflow、yolo-dev、swift-dev 三个服务；都健康。YOLO 使用物理 GPU 0，SWIFT 使用物理 GPU 1。
- 1,037 个数据、模型、输出和历史 MLflow 产物文件 SHA-256 校验一致；YOLO 原用户配置内容一致；迁移数据库 integrity_check 通过。
- 两个容器的 pip check、Git 版本读取、GPU 三步优化、MLflow 指标读写与产物往返通过。
- YOLO 原训练入口完成一轮合成训练：run a414e9dc93b241c5ba3ba4b069ebbed7，14 个指标，FINISHED；best.pt 已下载验证。
- SWIFT 原入口完成三步 QLoRA：run 99b1dd9029064b598e492d304c2815fa，15 个指标，FINISHED；checkpoint-3/adapter_model.safetensors 已验证。
- 新服务可下载迁移前的 YOLO best.pt，证明历史 MLflow 产物路径仍有效。
- 实际执行 stop.sh / start.sh 后三个容器 ID 不变，服务恢复健康，训练记录和模型文件仍可访问。
- 旧的两个开发容器已停止但未删除；旧 MLflow 服务仍运行；/data/zjan 原目录保留。

## 记录与边界

详细日志：/data/ardic/logs/platform；迁移前平台记录：/data/ardic/logs/platform-history。

本次执行的是基于已有验证镜像的 runtime 构建。docker/*.rebuild.Dockerfile 提供完整重建配方，但未实际全量构建验证。没有运行大模型正式训练或主机重启测试。GPU 分配不是跨项目独占锁。

YOLO 本次运行已记录 Git 提交号。SWIFT 镜像 Git 与仓库提交可读取，但原生训练集成未自动保存提交号标签；这部分实验追溯仍可后续完善。

旧服务与新服务从迁移时点起独立写入，不自动双向同步。旧 YOLO SQLite 数据保存为 storage/outputs/yolo-legacy-tracking，未合并到共享 MLflow。原目录中的 .venv、tmp 等临时环境未搬入新代码仓，仍留在原位置。
