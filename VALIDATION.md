# 精简训练仓库与集中 MLflow 验证

2026-11-16，日本时间。服务器 10.199.226.22。

## 最终职责

两个训练仓库的版本化内容仅包括 scripts/train.py、configs/train.json、README.md 和 Git 配置文件。YOLO 基础训练入口提供通用模型配置回调，不导入 MLflow；SWIFT 基础入口只负责调用训练框架，不处理平台报告逻辑。

平台 mlflow/ 集中维护实验记录适配器，compose.yaml 集中管理 MLflow 服务。统一命令为 scripts/train.sh。数据处理、评估和测试工具移至 tools/，示例配置移至 examples/，测试配置移至 tests/fixtures/，依赖清单集中在 docker/。

数据库和产物继续位于 storage/outputs/mlflow，不将运行数据放入 Git。训练仓库的必要外部存储链接保留。

## 验证结果

- 迁移后的 7 项数据处理与指标单元测试全部通过。
- 统一 YOLO 入口帮助命令、SWIFT 配置 dry-run 通过。
- YOLO 一轮合成训练完成，MLflow run 1ea0788eb1eb412493c678b9e7d827a7，FINISHED，14 个指标。
- SWIFT 三步 QLoRA 训练完成，run ea69d79964ff493fa7c69778b2874616，FINISHED，15 个指标。
- 两次运行均记录训练仓库 Git 提交号和平台 Git 提交号；SWIFT 原先缺少提交号的问题已修复。
- 新 YOLO best.pt 下载通过，SWIFT adapter checkpoint 存在，历史 MLflow 模型仍可下载。
- 两个开发容器及 MLflow 服务均健康，两个训练仓库工作区干净。

## 空目录清理

只用空目录删除操作清理以下 5 项，没有删除非空目录或训练数据：

- repositories/ardic-yolo-training/mlruns
- logs/yolo/training
- storage/outputs/yolo/predict/synthetic-predict/labels
- storage/outputs/yolo/train/ardic-v1-001/weights
- storage/outputs/yolo/evaluate/synthetic-test-interrupted

详细记录在 /data/ardic/logs/platform/lean-final-validation.json、lean-yolo-training.log、lean-swift-training.log 和 empty-directories-removed.txt。

## 验证边界

本次为合成小规模训练，不代表正式模型质量。完整从零镜像重建未执行。旧 /data/zjan 数据与旧容器继续保留。部分迁移的历史辅助工具保留原使用假设，运行前需检查参数并指定新输出目录。
