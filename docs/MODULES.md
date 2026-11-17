# 模块与统一运行参数

本次只实现代码层，不包含网页、HTTP API、后台任务队列或自动串联的 DAG。三个模块都是独立入口，由统一执行器调用现有开发容器。

## 入口

在服务器 `/data/ardic/repositories/ardic-mlops-platform` 中：

```bash
bash scripts/start.sh
bash run.sh --list
bash run.sh data_transference configs/modules/data.json
bash run.sh yolo configs/modules/yolo.json
bash run.sh swift configs/modules/swift.json
```

JSON 文件路径相对于调用者当前目录；`run.sh` 本身可以从任何目录用绝对路径调用。`swift` 对应 MS-SWIFT。YOLO 的旧 `scripts/train.sh yolo` 已转发到统一入口，接收同一份平台 JSON。YOLO 基础脚本必须显式接收外部参数文件，不再读取仓库内 train.json。SWIFT 的 scripts/train.sh 也转发统一入口，平台配置使用 preset/overrides。

| 模块 | 参数文件示例 | 预设执行环境 |
|---|---|---|
| data_transference | configs/modules/data.json | data-dev |
| yolo | configs/modules/yolo.json | yolo-dev |
| swift | configs/modules/swift.json | swift-dev |

模块映射固定在 `modules/registry.json`，用户配置不能注入入口脚本、容器名或任意 Shell 命令。GPU 分配、挂载路径、服务端口继续由 Compose/.env 管理，不混入训练超参数。

## 所有模块使用相同 JSON 结构

```json
{
  "schema_version": 1,
  "module": "yolo",
  "parameters": {
    "model": "/data/ardic/storage/models/yolo/yolo11n.pt",
    "data": "/data/ardic/storage/datasets/yolo/processed/v2/data.yaml",
    "name": "my-run-001",
    "epochs": 100,
    "batch": 4,
    "imgsz": 640,
    "lr0": 0.001
  },
  "runtime": {
    "tracking": true
  }
}
```

`parameters` 保存业务参数，`runtime` 保存执行选项。数据转换没有 MLflow 开关，runtime 为空对象；训练模块默认启用 tracking。缺省值来自对应 `modules/<模块>/schema.json`。运行时生成补齐默认值后的快照，不修改用户的原 JSON。

参数定义采用 JSON Schema 2020-12，包含字段标题、类型、默认值、必填项、范围和枚举。未知参数会报错，拼写错误不会被静默忽略；布尔值必须是 JSON true/false，数值不能写成字符串。新增框架参数要显式扩展对应 Schema（SWIFT 在其仓库 schemas/parameters.schema.json 中维护），不能通过任意额外字段透传。

本轮主要支持 YOLO 常用单卡训练参数、SWIFT 单卡 LoRA/全量微调常用参数以及 BNB 量化配置；多卡、恢复训练和其它高级选项没有承诺完整支持。训练模块是启动适配器，模型/数据可用性由实际环境和底层脚本继续检查。

## 校验与预览

```bash
bash run.sh yolo --schema
bash run.sh yolo configs/modules/yolo.json --validate
bash run.sh yolo configs/modules/yolo.json --dry-run
cat configs/modules/yolo.json | bash run.sh yolo - --validate
```

`--validate` 输出补齐默认值后的配置。`--dry-run` 额外显示服务与命令，不启动 Docker、不创建运行目录、不执行训练；它不保证数据或模型存在，也不保证输出目录尚未使用。

数据转换的 output 必须是 datasets 下的新目录，不能嵌套在 source 中；YOLO project 必须在 outputs/yolo 下，SWIFT output_dir 必须在 outputs/swift 下。每次训练和转换使用新的名称/版本。模板中的正式模型或数据路径需按实际准备情况修改。

## Shell 入口与“全局参数”

调用链：

```text
run.sh → runner/cli.py → Compose exec
       → modules/<模块>/entry.sh → runner/execute.py
       → 对应转换工具或训练脚本
```

参数通过标准输入传入容器，在 Shell 入口后由 Python 解析、再次校验，并建立本次任务的进程环境。不会用 `source` 或 `eval` 解释 JSON。

业务脚本可以读取以下任务上下文：

- `ARDIC_MODULE`：模块名。
- `ARDIC_RUN_ID`：本次任务 ID。
- `ARDIC_CONFIG_JSON`：完整归一化配置。
- `ARDIC_PARAMETERS_JSON`：业务参数对象。
- `ARDIC_PARAM_<大写字段名>`：单个参数的 JSON 编码值。
- `ARDIC_CONFIG_FILE`：仅包含业务参数的临时 JSON 文件，任务结束后自动清理。

例如在子进程 Python 中读取：

```python
import json, os
params = json.loads(os.environ["ARDIC_PARAMETERS_JSON"])
epochs = params["epochs"]
```

这些变量只属于本次任务及其子进程，不写入宿主机全局环境，也不覆盖容器其它任务。已有训练脚本继续读取临时 JSON，不必为了统一接口改成大量全局变量。

## 日志、状态与并发

每次实际执行生成一个任务目录：

```text
/data/ardic/logs/platform/jobs/<run_id>/
├── request.json   # 用户提交的原始请求
├── config.json    # 完整参数快照；SWIFT 包含模板指纹
├── status.json    # 模块、服务、状态、起止时间、退出码
└── output.log     # 容器执行日志
```

状态为 running、succeeded、failed 或 interrupted。时间以带时区的 UTC ISO 格式保存。执行是同步的，退出码会传回调用者；终端显示任务 ID 和目录，需要实时查看时另开终端 `tail -f <任务目录>/output.log`。

同一服务通过本执行器同时只接受一个任务，避免新入口重复启动 GPU 训练。这个锁不管理旧入口、手工 docker exec 或其它用户启动的任务。Ctrl+C/SSH 断开不等于可靠停止容器内训练；本轮没有取消 API，遇到 interrupted 或异常中断先检查容器中的训练进程，确认结束后再启动下一次。强制结束执行器可能留下 running 状态，状态文件不是后台进程管理服务。

配置快照和日志不应包含凭据。认证信息不作为模块参数。

## 未来网页如何接入

网页后端可以通过 `--list` 获取预设模块，通过 `--schema` 获取表单字段定义。表单提交相同 JSON，经 `--validate` 后由受控后端调用执行器，并读取任务状态与日志。不要让浏览器提交任意脚本路径或命令。

当前接口只是本机代码接口，未实现网络访问权限、用户隔离、排队、取消或完整流水线编排。`data_transference` 的产出 data.yaml 路径可填入下一步 YOLO 配置，但不会自动串联两个模块。

## 扩展新模块

1. 在 modules/registry.json 注册固定服务与说明。
2. 添加 modules/<模块>/schema.json 和 entry.sh。
3. 在 runner/core.py 的 invocation、normalize 中增加参数到命令的适配与必要业务约束。
4. 添加 configs/modules 示例和参数/执行测试。

运行依赖为 Python 3.10+、jsonschema 4.10–4.x，宿主机和两个容器都需要；当前环境已具备。依赖清单在 runner/requirements.txt。基础训练仓库不增加此依赖。

## YOLO 参数唯一来源

YOLO 当前全部受支持的运行参数显式列在 configs/modules/yolo.json 的 parameters 中，包含模型、数据、轮数、尺寸、批大小、设备、workers、seed、deterministic、patience、optimizer、lr0、project、name、exist_ok、cache、amp、pretrained。Schema 默认值也只属于平台；训练仓库不再维护另一份默认配置。原 project=runs/train 已转换为等价的宿主机绝对输出目录，其余原参数值保留。

## 数据转换模块代码归属

转换实现及单元测试位于独立仓库 ardic-data-transference。平台固定调度 data-dev 容器内的 scripts/prepare_data.py；该容器将独立仓库挂载到 /workspace，不分配 GPU。运行配置仍集中于平台，未复制到模块仓库。

## 类别表归属

类别表属于数据集元数据，不放在平台代码仓库。当前 data.json 显式引用 /data/ardic/storage/datasets/yolo/metadata/v3/classes.json；classes 为必填参数，没有共享默认类别表。转换输出仍为 processed/v3，不能提前创建该输出目录。不同数据版本分别维护类别名称及顺序。

## SWIFT 配置例外：模板 + 覆盖项

SWIFT parameters 不再接受平铺模型超参数，改为 preset 和 overrides。模板及业务 Schema 在 ardic-swift-training 内，平台动态读取定义。合并完成后保存冻结参数，容器不重新读取模板。详见 [SWIFT_PRESETS.md](SWIFT_PRESETS.md)。YOLO 与数据转换模块格式不变。

## 平台与业务工具边界

平台不再包含 tools/、scripts/train_smoke.py 或 scripts/final_validate_ardic.py。业务工具移至相应模块 scripts/，或因固定历史运行名而退役。平台保留模块调度、配置校验、存储/容器管理、MLflow 适配及跨模块集成测试；不保留预测、评估、模型或业务数据生成实现。
