# SWIFT 模板与平台运行配置

SWIFT 仓库维护模型模板和业务参数定义；平台只维护模板引用、覆盖项、执行选项与任务记录。YOLO 配置方式不变。

```text
ardic-swift-training/
├── scripts/train.py
├── examples/*.json
└── schemas/parameters.schema.json

ardic-mlops-platform/
├── configs/modules/swift.json
├── modules/swift/schema.json
└── runner/swift_presets.py
```

原平台 examples/swift 的 9 份配置和 tests/fixtures/swift 的 5 份验证配置已移动到 SWIFT 的 examples/，原文件内容不变。重复的 SWIFT configs/train.json 已删除。

## 使用

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash run.sh swift --presets
bash run.sh swift --schema
bash run.sh swift configs/modules/swift.json --validate
bash run.sh swift configs/modules/swift.json --dry-run
bash run.sh swift configs/modules/swift.json
```

平台配置示例：

```json
{
  "schema_version": 1,
  "module": "swift",
  "parameters": {
    "preset": "qwen25-7b-lora",
    "overrides": {
      "dataset": ["/data/ardic/storage/datasets/swift/train.jsonl"],
      "output_dir": "/data/ardic/storage/outputs/swift/qwen25-run-001",
      "learning_rate": 0.0001
    }
  },
  "runtime": {"tracking": true}
}
```

模板名对应 SWIFT 仓库 examples 下的同名 JSON，不带 .json，不接受路径或脚本名。`overrides` 可以省略。数组整体替换，对象递归合并；标量直接覆盖。null 不表示删除字段，是否允许取决于字段类型。

合并顺序：**模板 → 本次 overrides → 为仍缺少的字段补充模块 Schema 默认值**。默认值不会抢先写进 overrides，也不会覆盖模板中的 LoRA rank、学习率等设置。未知字段、类型不正确的值和越界输出目录会报错。

所有模型参数及其校验规则由 SWIFT 仓库维护。平台 `--schema` 动态读取模块的参数定义，供未来表单使用；新增框架参数时扩展 SWIFT 的 schemas/parameters.schema.json。模板名枚举由 `--presets` 提供。

旧模板的 `output_dir: runs/xxx` 会解析为等价的 `/data/ardic/storage/outputs/swift/xxx`；模板文件本身不改写。建议每次显式覆盖新的 output_dir。模型和数据是否已准备、检查点是否存在，仍需在正式运行前确认。大模型示例不是已下载模型的承诺。

## 任务快照

平台在容器启动前完成解析，生成任务目录：

```text
jobs/<run_id>/
├── request.json   # 用户提交的 preset 与 overrides
├── config.json    # 合并后的完整参数及模板 SHA-256
├── status.json
└── output.log
```

config.json 的 provenance 记录 preset 和 preset_sha256。容器再次校验这份已解析配置，但不重新读取或合并模板；因此任务提交后修改模板不会悄悄改变本次参数。config.json 是内部执行快照，不是新的 preset 请求文件；重新运行时使用 request.json。

`ARDIC_PARAMETERS_JSON` 和临时参数文件中保存的是完整训练参数，基础训练脚本不需要理解 preset/overrides，也不依赖 MLOps。

`scripts/train.sh swift` 已转发统一入口；旧的平铺平台请求需要改为 preset/overrides 形式。SWIFT 基础脚本仍支持直接读取完整参数 JSON：

```bash
python scripts/train.py examples/qwen25-7b-lora.json --dry-run
```

默认执行环境仍为单卡。模板中历史 DDP、CPU 或恢复训练示例不是多卡编排支持声明。网页、队列和可靠取消仍未实现。
