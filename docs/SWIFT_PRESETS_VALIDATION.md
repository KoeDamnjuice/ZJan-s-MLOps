# SWIFT 模板引用验证

日期：2026-11-17（日本时间）。

- 9 份模型示例与 5 份验证模板从平台移至 ardic-swift-training/examples，共 14 份，迁移前后逐字节一致。
- 业务参数 Schema 移至 ardic-swift-training/schemas/parameters.schema.json；平台仅保存 preset/overrides/runtime。
- SWIFT 原 configs/train.json 与重复模板内容相同，已移除；平台旧模板目录已移除。
- 22 项单元测试通过，覆盖旧模块行为、模板优先级、数组替换、字段类型、未知字段、路径穿越、符号链接越界、冻结快照及错误请求拒绝。
- 14 份模板均能通过解析和最终参数校验；这不代表全部模板完成了训练。
- 实际使用 smoke-qlora 模板完成三步训练，任务 20261117T070350Z-2367d0a345。
- 已校验 request.json 与提交内容一致；config.json 保留模板 lora_rank=4，覆盖 learning_rate=0.0002，并保存模板 SHA-256；checkpoint-3/adapter_model.safetensors 存在。
- MLflow run 960cc3ed14b44240833b28a0dc392163 为 FINISHED，有 15 个指标，学习率参数为 0.0002。
- 兼容入口 scripts/train.sh swift 的 dry-run 通过；历史辅助工具路径已更新并通过语法检查，旧的多卡/CPU完整验证流程未重跑。

日志与快照位于 /data/ardic/logs/platform/jobs/20261117T070350Z-2367d0a345。

此次没有更改 YOLO 参数方式，没有增加网页或执行大型正式模型训练。模块脚本依然可以直接读取完整 JSON 独立运行，不依赖平台。
