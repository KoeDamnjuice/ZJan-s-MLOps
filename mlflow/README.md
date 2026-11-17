# MLflow belongs to the platform

服务定义与启动参数集中在根目录 compose.yaml 的 mlflow 服务；数据库与产物保存在 /data/ardic/storage/outputs/mlflow，代码仓库不存放运行数据。

train_yolo.py、yolo_tracking.py 负责 YOLO 指标、来源和模型产物；train_swift.py 为基础训练入口注入报告配置，并记录训练仓库和平台仓库的 Git 提交号。

从平台根目录使用 bash run.sh yolo configs/modules/yolo.json 或 bash run.sh swift configs/modules/swift.json。YOLO 参数只由平台维护；基础脚本必须显式接收外部参数文件。
