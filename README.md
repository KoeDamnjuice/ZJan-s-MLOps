# ARDIC MLOps Platform

ARDIC 的统一运行平台，负责模块调度、参数校验、容器环境、任务日志和 MLflow 实验记录。数据转换、YOLO 训练和 MS-SWIFT 训练由各自的独立仓库实现。

当前提供命令行入口，不包含网页、任务队列或自动串联的流水线。

## 1. 目录与仓库职责

服务器：`10.199.226.22`。所有日常命令默认在服务器上执行。

```text
/data/ardic/
├── repositories/
│   ├── ardic-mlops-platform/     # 环境、调度、运行配置、MLflow
│   ├── ardic-data-transference/  # Labelme → YOLO 转换代码及测试
│   ├── ardic-yolo-training/      # 基础 YOLO 训练脚本
│   └── ardic-swift-training/     # SWIFT 训练脚本、模型模板、参数定义
├── storage/
│   ├── datasets/                # 原始数据、类别元数据、转换后数据
│   ├── models/                  # 模型权重和缓存
│   └── outputs/                 # 训练产物、检查点和 MLflow 数据
└── logs/                        # 任务日志、配置快照、验证记录
```

| 内容 | 维护位置 |
|---|---|
| Dockerfile、Compose、容器管理 | 本仓库 `docker/`、`compose.yaml`、`scripts/` |
| 统一执行器和模块注册 | 本仓库 `run.sh`、`runner/`、`modules/` |
| 数据转换运行参数 | 本仓库 `configs/modules/data.json` |
| YOLO 全部受支持的运行参数 | 本仓库 `configs/modules/yolo.json` |
| SWIFT 模板选择、本次覆盖项 | 本仓库 `configs/modules/swift.json` |
| SWIFT 模型参数模板、业务参数定义 | SWIFT 仓库 `examples/`、`schemas/parameters.schema.json` |
| 类别名称及编号顺序 | 数据存储中的版本化 `classes.json` |
| MLflow 集成代码 | 本仓库 `mlflow/` |

YOLO 训练、预测、评估及测试样本生成代码均在 YOLO 仓库。YOLO 仓库不再包含 `train.json`；基础脚本必须接收外部配置。SWIFT 仓库维护模型模板，平台按模板名称读取后合并覆盖项。数据转换模块不依赖训练仓库。所有模块均通过参数文件或命令行接收输入，不导入平台实现。

代码使用 bind mount 挂入容器。仓库内保留的 `data`、`runs`、`weights`、`artifacts`、`cache` 等兼容链接指向外部存储，不是数据副本，也不是配置来源。

## 2. 启动与查看环境

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash scripts/start.sh
bash scripts/status.sh
bash run.sh --list
```

| 服务 | 用途 | 默认资源 |
|---|---|---|
| `data-dev` | 数据转换 | CPU，不请求 GPU |
| `yolo-dev` | YOLO 训练 | 物理 GPU 0 |
| `swift-dev` | MS-SWIFT 训练 | 物理 GPU 1 |
| `mlflow` | 实验记录与产物服务 | CPU |

两个训练容器内的 GPU 均编号为 `0`；当前默认单卡。GPU 分配、挂载和端口由 Compose 与 `.env` 管理，不由模型超参数修改。

`start.sh` 使用已有镜像并等待服务健康，不自动构建镜像或重建现有容器。确认没有训练任务后停止本项目：

```bash
bash scripts/stop.sh
```

此操作停止服务，不删除容器或存储数据。

## 3. 统一入口与配置校验

统一格式：

```bash
bash run.sh <模块名> <JSON配置文件>
```

| 模块名 | 配置文件 |
|---|---|
| `data_transference` | `configs/modules/data.json` |
| `yolo` | `configs/modules/yolo.json` |
| `swift` | `configs/modules/swift.json` |

运行前可查看参数定义、校验配置和预览命令：

```bash
bash run.sh yolo --schema
bash run.sh yolo configs/modules/yolo.json --validate
bash run.sh yolo configs/modules/yolo.json --dry-run
```

`--validate` 输出最终参数；`--dry-run` 额外显示执行环境与命令。两者都不启动训练，也不保证模型、数据或输出目录在运行时可用。配置文件路径相对于调用命令时的当前目录。

配置统一包含 `schema_version`、`module`、`parameters` 和可选的 `runtime`。未知字段、类型错误和超出允许范围的参数会被拒绝。参数只进入本次任务的进程上下文，不写入共享全局变量，也不通过 Shell `eval` 执行。

## 4. Labelme 数据转换

### 准备数据和类别表

将实际图片和 Labelme JSON 放入数据目录，例如：

```text
/data/ardic/storage/datasets/yolo/raw/
├── image001.jpg
├── image001.json
├── image002.jpg
└── image002.json
```

支持子目录；JSON 的 `imagePath` 必须指向 source 目录内的实际图片，标注尺寸须与图片一致。至少需要 3 张标注图片。支持 rectangle 和 polygon，polygon 转为外接检测框，不生成分割标签。

类别表是名称数组，顺序对应从 0 开始的类别编号。它属于数据集元数据，不保存在平台代码仓库中。当前配置使用：

```text
/data/ardic/storage/datasets/yolo/metadata/v3/classes.json
```

使用过的类别顺序不要随意修改；新版本应保存自己的类别表。

### 编辑转换配置并运行

编辑本仓库 `configs/modules/data.json`，例如：

```json
{
  "schema_version": 1,
  "module": "data_transference",
  "parameters": {
    "source": "/data/ardic/storage/datasets/yolo/raw",
    "output": "/data/ardic/storage/datasets/yolo/processed/v3",
    "classes": "/data/ardic/storage/datasets/yolo/metadata/v3/classes.json",
    "seed": 20261110,
    "ratios": [0.8, 0.1, 0.1]
  }
}
```

```bash
bash run.sh data_transference configs/modules/data.json --validate
bash run.sh data_transference configs/modules/data.json
```

输出目录必须尚不存在，且不能位于 source 内部。metadata 与 processed 分开存放，因此准备类别表时不会提前创建转换输出目录。转换复制图片，不修改原始图片和标注。

生成结果：

```text
processed/v3/
├── images/{train,val,test}/
├── labels/{train,val,test}/
├── data.yaml
└── manifest.json
```

查看任务日志中的图片数、负样本数和各类别数量。当前按图片划分，不按设备或采集批次分组；相关图片有分组隔离要求时，需要另行设计划分方案。

## 5. YOLO 训练

所有运行参数集中在本仓库 `configs/modules/yolo.json` 的 `parameters` 中，包括模型、数据、轮数、图像尺寸、批大小、优化器、学习率和输出名称。

数据转换完成后，修改以下字段；保留配置中的其余参数：

```json
{
  "data": "/data/ardic/storage/datasets/yolo/processed/v3/data.yaml",
  "project": "/data/ardic/storage/outputs/yolo/train",
  "name": "ardic-v3-001"
}
```

以上是 `parameters` 内的字段示例，不是完整配置文件。当前配置原先指向 v2；转换出新版本后需显式更新，不会自动切换。

```bash
bash run.sh yolo configs/modules/yolo.json --validate
bash run.sh yolo configs/modules/yolo.json
```

每次使用新的 `name`，不会覆盖已有输出。模型路径必须有效；`data.yaml` 所指数据目录应保留 `manifest.json`，平台会记录数据来源。产物位于 `parameters.project/parameters.name/`，包括训练指标和 `weights/best.pt` 等文件。

`runtime.tracking` 默认开启。YOLO 基础脚本仍可独立接收平铺参数 JSON，但日常使用统一入口以获得参数校验、任务记录和 MLflow 集成。

## 6. MS-SWIFT 训练

模板位于 SWIFT 仓库 `examples/`，平台通过名称引用，不复制完整模板。

```bash
bash run.sh swift --presets
```

编辑本仓库 `configs/modules/swift.json`，例如：

```json
{
  "schema_version": 1,
  "module": "swift",
  "parameters": {
    "preset": "qwen25-7b-lora",
    "overrides": {
      "dataset": ["/data/ardic/storage/datasets/swift/train.jsonl"],
      "val_dataset": ["/data/ardic/storage/datasets/swift/val.jsonl"],
      "output_dir": "/data/ardic/storage/outputs/swift/qwen25-run-001",
      "learning_rate": 0.0001
    }
  },
  "runtime": {"tracking": true}
}
```

```bash
bash run.sh swift configs/modules/swift.json --validate
bash run.sh swift configs/modules/swift.json
```

合并顺序为：**模板 → 本次 overrides → 为仍缺失的字段补齐 Schema 默认值**。数组整体替换，对象递归合并。模板名不带 `.json`，不接受任意文件路径。

新增模型模板或框架参数时，在 SWIFT 仓库维护 `examples/` 和 `schemas/parameters.schema.json`。正式运行前准备好模型与数据，并选择新的输出目录。历史测试模板不代表当前平台已提供多卡编排。

详见 [SWIFT 模板与覆盖项](docs/SWIFT_PRESETS.md)。

## 7. 任务日志与配置快照

每次实际执行都会打印任务 ID 和目录：

```text
/data/ardic/logs/platform/jobs/<run_id>/
├── request.json   # 原始请求
├── config.json    # 最终完整参数；SWIFT 包含模板 SHA-256
├── status.json    # 模块、服务、起止时间、退出码和状态
└── output.log     # 执行日志
```

可以在另一个终端查看：

```bash
tail -f /data/ardic/logs/platform/jobs/<run_id>/output.log
cat /data/ardic/logs/platform/jobs/<run_id>/status.json
```

`<run_id>` 需替换为实际任务 ID。时间使用带时区的 UTC 格式。状态包括 running、succeeded、failed 和 interrupted，失败退出码会传回调用者。

SWIFT 在提交时冻结合并参数，容器执行时不重新读取模板。修改模板不会改变已提交任务；重新运行使用 `request.json`，不要把内部 `config.json` 当作新的模板请求。

当前按单模块同步执行。同一服务的统一入口任务互斥，但不管理手工启动的训练。Ctrl+C 或 SSH 中断不保证容器内进程停止；重试前先确认原进程状态。数据转换和训练不会自动串联。

## 8. MLflow

服务定义和集成代码由平台管理；数据库及产物保存在：

```text
/data/ardic/storage/outputs/mlflow/
```

容器内地址为 `http://mlflow:5000`，服务器仅监听 `127.0.0.1:15052`。在自己的电脑上建立转发：

```bash
ssh -N -L 15000:127.0.0.1:15052 zjan@10.199.226.22
```

然后打开 [MLflow](http://localhost:15000)。YOLO 使用 `ardic-defect-detection`，SWIFT 使用 `ardic-swift-training`。数据转换任务使用平台任务日志，不单独创建 MLflow 实验。

## 9. 开发、构建与验证

进入环境：

```bash
bash scripts/enter.sh yolo
bash scripts/enter.sh swift
bash scripts/compose.sh exec data-dev bash
```

构建配置全部在平台仓库，镜像不复制训练仓库代码：

```bash
bash scripts/build.sh runtime
```

runtime 构建复用 `.env` 中指定的已有基础环境。完整安装配方位于 `docker/*.rebuild.Dockerfile`，可通过 `bash scripts/build.sh rebuild` 执行，但从零完整重建尚未完成端到端验证。`start.sh` 不会自动替换运行中的容器，镜像更新需另行安排维护。

宿主机执行器需要 Python 3.10+ 和 `runner/requirements.txt` 中的依赖。当前服务器已具备，镜像构建也已包含该依赖。现有服务器使用项目内 Compose 插件和 Docker classic builder。

常用验证：

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash scripts/compose.sh exec -T data-dev python -m unittest discover -s tests -v
bash scripts/verify.sh
```

如需完整小规模集成验证，可执行 `python3 tests/integration_modules.py`。它会创建新的合成数据版本、运行两套短训练并保留产物；确认 GPU 空闲后执行。平台已移除 tools/。预测、评估和测试样本生成由对应模块仓库的 scripts/ 提供，详见各模块 README。

## 10. 范围与保留数据

- 当前是命令行模块平台，没有网页、网络权限系统、后台队列或可靠取消 API。
- 默认支持单卡执行，GPU 分配不是整台服务器的独占锁。
- 旧 `/data/zjan` 数据和历史容器保留；旧 MLflow 与新服务独立，不自动同步。
- 历史 YOLO SQLite 数据保留在 `storage/outputs/yolo-legacy-tracking`，未合并到共享服务。
- 凭据不放入参数 JSON、源码或日志。

详细协议见 [模块与统一参数](docs/MODULES.md)。验证记录见 [模块接口验证](docs/MODULES_VALIDATION.md) 和 [SWIFT 模板验证](docs/SWIFT_PRESETS_VALIDATION.md)。

业务工具的归属、旧脚本处理和独立运行验证见 [工具解耦审计](docs/TOOLS_DECOUPLING.md)。

## ZJan's MLOps 网页工作台

Web 提供真实模块选择、Schema 参数表单、JSON 编辑与导出、服务端校验、任务提交、状态与日志。通过 SSH 隧道访问 http://127.0.0.1:18780 。启动和接口说明见 [Web README](web/README.md)，验证结果见 [Web 验证记录](web/VALIDATION.md)。

```bash
ssh -N -L 18780:127.0.0.1:18780 zjan@10.199.226.22
```

网页复用既有 Runner，业务算法仍由独立模块提供。网页编辑不会覆盖 configs/modules 中的配置。
