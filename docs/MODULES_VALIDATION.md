# 统一模块接口验证

日期：2026-11-17（日本时间）。服务器：10.199.226.22。

## 本轮实现

- run.sh 统一调度 data_transference、yolo、swift。
- 各模块提供 JSON Schema、固定 Shell 入口和 JSON 配置示例。
- 主机及容器边界校验配置；默认值补齐后生成任务上下文。
- 保存每次任务的 config.json、status.json、output.log。
- 同一服务的执行器任务互斥；失败退出码向调用者传递。
- 保留原训练入口兼容，没有增加网页或 HTTP 服务。

## 已执行检查

12 项单元测试通过：类型检查、默认值、未知参数、模块匹配、JSON 严格解析、比例校验、输出路径边界、Shell 参数安全传递、任务环境变量、tracking 开关、失败码传递和并发排他。

三个模块实际执行均成功：

| 模块 | 任务 ID | 结果 |
|---|---|---|
| data_transference | 20261117T062104Z-be8bcb55ca | 合成 Labelme 数据转换成功 |
| yolo | 20261117T062105Z-abf878d816 | 一轮合成训练成功 |
| swift | 20261117T062128Z-0c3ab53df5 | 三步 QLoRA 训练成功 |

YOLO MLflow run `3b8f821d6b464d75b9688f22165a9420`：FINISHED、14 个指标。
SWIFT MLflow run `e7ba802da321431fb4d73f8f6c7e814b`：FINISHED、15 个指标。

再次转换到已有输出目录时任务正确失败，状态和非零退出码已保存，已有 manifest 内容未改变。

集成报告：`/data/ardic/logs/platform/modules-a1d093dc1e/summary.json`。
任务日志：`/data/ardic/logs/platform/jobs/<任务ID>/`。

## 环境与保留事项

初次 SWIFT 验证因缺少 jsonschema 失败，依赖补齐后完整复验通过。两套 runtime 镜像已重新构建，使用新镜像启动临时容器导入校验器均成功；完整从零 rebuild 配方未执行。

现有开发容器未重建。SWIFT 当前容器已安装同一依赖，代码通过 bind mount 生效；后续重建容器可直接使用更新后的镜像。三个服务健康。

用户已有的 examples/yolo/classes.json 修改保留，未加入本轮提交。原训练仓库、已有数据、容器与训练产物未删除。

目前是同步单模块执行器，不包含队列、可靠取消、自动 DAG 编排、网页权限隔离或多卡训练支持。详见 MODULES.md 中的边界说明。
