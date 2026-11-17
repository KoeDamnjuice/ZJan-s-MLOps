# 业务工具解耦审计

2026-11-17。平台 tools/ 已移除，没有将同一批代码复制到平台其它目录继续保留。

## 保留并迁回模块

| 原工具 | 当前归属 | 调整 |
|---|---|---|
| YOLO predict.py | ardic-yolo-training/scripts/predict.py | 显式输入权重、图片和输出目录，不依赖平台 common |
| YOLO validate.py | ardic-yolo-training/scripts/evaluate.py | 独立评估并输出 metrics.json，不直接依赖 MLflow |
| YOLO make_smoke.py | ardic-yolo-training/scripts/make_fixture.py | 生成合成标注、模型结构及测试参数；不读取平台配置 |
| SWIFT make_fixture.py | ardic-swift-training/scripts/make_fixture.py | 使用显式的新输出根目录，不修改源码目录或模板 |
| SWIFT smoke.py | ardic-swift-training/scripts/check_gpu.py | 独立 NCCL 与优化步骤检查 |
| SWIFT check_results.py 的适配器重载能力 | ardic-swift-training/scripts/check_adapter.py | 显式接收本地模型和适配器路径，不再绑定历史运行名 |

模块工具参数通过命令行传入，不在模块仓库增加另一套生产运行配置。预测与评估工具不自动记录 MLflow；需要平台记录时，应通过平台适配层扩展对应模块入口。

## 从当前代码移除的旧脚本

- common.py：只用于从工具目录反向导入平台 MLflow，导致耦合。
- init_dirs.sh：旧 Docker/.env 初始化，由平台现有存储与 Compose 管理替代。
- YOLO check_smoke.py：绑定历史运行名和旧目录。
- SWIFT check_results.py/check_mlflow.py/validate.sh：绑定历史测试目录、固定进程数或重复集成流程；适配器检查能力已提取为独立工具。
- 平台 scripts/train_smoke.py、scripts/final_validate_ardic.py：旧的框架专用辅助入口与历史结果检查，正式模块调度和 tests/integration_modules.py 已覆盖当前流程。

以上代码仍可从 Git 历史恢复。指标清洗测试迁至平台 tests/test_tracking_metrics.py，因为被测对象属于平台 MLflow 适配层。

## 平台保留的边界

平台仍保留模块注册、参数校验与解析、容器和存储管理、运行状态与日志、MLflow 接入适配、跨模块集成测试。mlflow/ 中的适配器调用模块训练接口；平台不再保存预测、评估、模型生成或业务样本生成实现。

## 验证

- 23 项平台测试通过。
- 不挂载 MLOps 仓库、模块代码只读挂载、关闭外部网络的临时容器中：YOLO 样本生成、真实图片推理、合成数据评估、SWIFT tiny-model 生成均通过。
- 独立 GPU 检查通过：单卡 NCCL all_reduce 与 DDP 优化步骤。
- 独立适配器加载与前向计算通过。
- 模块脚本没有 /platform 路径、from common 或 import mlflow；平台活动代码不再引用旧 tools/ 路径。

初次独立 GPU 检查因禁网容器的主机名解析失败而中止，改用显式 127.0.0.1 通信地址后通过；未修改正式训练容器。详细日志在 /data/ardic/logs/platform/tools-9f9a3c432d/。

已有训练数据、模型和正式容器均保留。此次验证不涉及生产模型质量评价，也没有执行旧多卡验证流水线。
