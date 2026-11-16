# MLflow belongs to the platform

服务定义与启动参数集中在根目录 compose.yaml 的 mlflow 服务；数据库与产物保存在 /data/ardic/storage/outputs/mlflow，代码仓库不存放运行数据。

train_yolo.py、yolo_tracking.py 负责 YOLO 指标、来源和模型产物；train_swift.py 为基础训练入口注入报告配置，并记录训练仓库和平台仓库的 Git 提交号。

从平台根目录使用 bash scripts/train.sh yolo|swift configs/train.json。直接调用训练仓库 train.py 不自动启用 MLflow。
