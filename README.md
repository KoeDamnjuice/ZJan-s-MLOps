# ARDIC MLOps Platform

统一入口：`/data/ardic/repositories/ardic-mlops-platform`。

## 仓库分工

```
ardic-mlops-platform/
├── compose.yaml          # MLflow 与两个开发容器
├── docker/               # 镜像、依赖与历史配方
├── mlflow/               # 服务说明、YOLO/SWIFT 实验记录适配器
├── scripts/              # 启停、状态、进入容器、统一训练入口
├── tools/                # 数据处理、评估和验证工具
└── tests/fixtures/       # 冒烟测试配置

ardic-yolo-training/      ardic-swift-training/
├── scripts/train.py     ├── scripts/train.py
│                       ├── examples/*.json
│                       ├── schemas/parameters.schema.json
└── README.md            └── README.md
```

YOLO 仓库不再包含 train.json；其所有运行参数显式保存在平台 configs/modules/yolo.json，修改名称、轮数等也只编辑该文件。scripts/train.sh yolo 已转发到新入口，不再支持旧的仓库内配置或 --name 覆盖。

训练仓库另外保留 Git 元数据和必要的外部存储链接；不保存 Docker 配置、MLflow 实现、环境依赖清单或辅助脚本。基础训练脚本可以独立运行，平台通过调用它们添加实验记录。

共享数据位于 `/data/ardic/storage/datasets`，模型与缓存位于 `storage/models`，训练输出和 MLflow 数据位于 `storage/outputs`，日志位于 `/data/ardic/logs`。仓库中的 data、weights/artifacts、runs、cache 为兼容链接，不是数据副本。删除链接不会删除其目标数据，但运行训练需要这些路径。

## 统一模块入口与 JSON 参数

新增统一入口，代码层已可独立使用；本次不包含网页。

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash scripts/start.sh
bash run.sh --list
bash run.sh data_transference configs/modules/data.json
bash run.sh yolo configs/modules/yolo.json
bash run.sh swift configs/modules/swift.json
```

运行前按实际数据、模型和新输出名称编辑 JSON。每个模块的字段定义在 `modules/<模块>/schema.json`，支持默认值、必填项、类型和范围检查。

```bash
bash run.sh yolo --schema
bash run.sh yolo configs/modules/yolo.json --validate
bash run.sh yolo configs/modules/yolo.json --dry-run
```

每次执行都会保存配置快照、日志和退出状态到 `/data/ardic/logs/platform/jobs/<run_id>/`。参数作为本次任务的进程上下文传入，不写入共享全局变量。详见 [模块参数与执行协议](docs/MODULES.md)。旧入口仍保留兼容。

## 日常操作（原兼容入口）

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash scripts/start.sh
bash scripts/status.sh

# 配置路径相对于对应训练仓库；启动前确认数据、模型及唯一输出目录。
bash run.sh yolo configs/modules/yolo.json
bash run.sh swift configs/modules/swift.json

# 或进入容器，直接执行基础脚本；直接运行不会自动启用平台 MLflow。
bash scripts/enter.sh yolo
bash scripts/enter.sh swift

# 无训练运行时停止本项目，不删除容器或数据。
bash scripts/stop.sh
```

默认 YOLO 分配物理 GPU 0、SWIFT 分配物理 GPU 1；容器内各使用 cuda:0，SWIFT 默认单卡。GPU 分配不是全局独占锁。start.sh 不自动重建现有容器，并校验必要的存储链接。

## YOLO 数据转换（Labelme → YOLO 检测）

以下命令在服务器上执行。转换代码位于独立仓库 `/data/ardic/repositories/ardic-data-transference/scripts/prepare_data.py`，由独立的 CPU 容器 `data-dev` 执行。参数和调度仍由本平台管理。

### 1. 准备图片与标注

将原始图片和 Labelme JSON 放到 `/data/ardic/storage/datasets/yolo/raw/`，允许包含子目录：

```text
raw/
├── image001.jpg
├── image001.json
├── image002.jpg
└── image002.json
```

每个 JSON 的 `imagePath` 须指向原始数据目录内的实际图片，尺寸须与图片一致；只有内嵌图片的 JSON 需先导出图片。至少需要 3 张标注图片。支持 rectangle 和 polygon，polygon 会转换为外接检测框，不生成分割标签。重复图片内容、未知类别和越界坐标会报错。

### 2. 核对类别表

编辑 `/data/ardic/storage/datasets/yolo/metadata/v3/classes.json`。类别表属于数据集版本元数据，平台只保存其路径。metadata/v3 与 processed/v3 分开存放，避免提前创建转换输出目录。文件内容为类别名称数组，名称须与 Labelme 标注完全一致；数组顺序对应从 0 开始的类别编号。已有数据版本使用后不要随意调整类别顺序；类别变化应建立新数据版本。

### 3. 执行转换

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash scripts/start.sh

bash scripts/compose.sh exec -T data-dev \
  python scripts/prepare_data.py \
  --source /data/ardic/storage/datasets/yolo/raw \
  --output /data/ardic/storage/datasets/yolo/processed/v2 \
  --classes /data/ardic/storage/datasets/yolo/metadata/v3/classes.json \
  --ratios 0.8 0.1 0.1 \
  --seed 20261110
```

`v2` 是示例版本号，输出目录必须尚不存在，脚本不会覆盖已有版本。转换会复制图片，原始图片与标注保持不变。必须显式传入 `--classes`，因为脚本原默认路径 `configs/classes.json` 已不在精简后的训练仓库中。

脚本按图片以可复现方式划分 train/val/test，目标比例为 80%/10%/10%，小样本时会取整。生成：

```text
processed/v2/
├── images/{train,val,test}/
├── labels/{train,val,test}/
├── data.yaml
└── manifest.json
```

检查终端输出的各集合图片数、负样本数和类别目标数。如果提示某集合缺少类别，先检查分布再训练。同一设备或同一采集批次的相关图片可能被分到不同集合；当前脚本没有按设备或批次分组的参数，有分组隔离要求时应先调整划分方案。

### 4. 接入训练

在平台仓库 `configs/modules/yolo.json` 中，将 `parameters.data` 改为下面的路径，并在 `parameters.name` 中设置新的训练名称（例如 `ardic-v2-001`）：

```json
"data": "/data/ardic/storage/datasets/yolo/processed/v2/data.yaml"
```

保留其他配置字段，并确认模型路径有效。`manifest.json` 需与 `data.yaml` 保存在同一数据版本目录，平台会将其记录到 MLflow。然后从平台仓库启动训练，使用未使用过的训练名称：

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash run.sh yolo configs/modules/yolo.json
```

## MLflow

MLflow 服务定义在本仓库 compose.yaml，由 start.sh/stop.sh 统一管理。mlflow/ 中的适配器负责指标、产物和 Git 提交号，基础训练仓库不导入 MLflow。

数据库与产物放在 `/data/ardic/storage/outputs/mlflow`，不提交到 Git。容器内使用 http://mlflow:5000，宿主机监听 127.0.0.1:15052。本机访问：

```bash
ssh -N -L 15000:127.0.0.1:15052 zjan@10.199.226.22
```

打开 http://localhost:15000。YOLO 实验为 ardic-defect-detection，SWIFT 为 ardic-swift-training。

## 构建与验证

```bash
bash scripts/build.sh runtime
bash scripts/verify.sh
bash scripts/compose.sh exec -T yolo-dev python /platform/scripts/train_smoke.py yolo
bash scripts/compose.sh exec -T swift-dev python /platform/scripts/train_smoke.py swift
```

runtime 构建复用 .env 中固定的已有镜像。完整安装配方为 docker/*.rebuild.Dockerfile，可用 `bash scripts/build.sh rebuild` 执行；本轮未验证从零完整重建。所有构建输入都在平台仓库，镜像不复制训练代码，代码通过 bind mount 提供。服务器使用项目内 Compose 插件与 classic builder。

tools/ 是从训练仓库集中迁入的辅助工具。部分历史工具会生成数据或配置，应先检查参数并选择新路径。测试配置在 tests/fixtures，SWIFT 模型模板在独立仓库 ardic-swift-training/examples。依赖升级统一修改 docker/ 下的清单。

旧 `/data/zjan` 内容保留，旧开发容器停止但未删除；旧 MLflow 独立运行，新旧服务不会自动同步。历史 YOLO SQLite 数据单独保留在 storage/outputs/yolo-legacy-tracking。运行日志与验证记录放在 logs/platform。无用空目录已经清理，必要挂载目录和所有非空训练数据保留。

## 独立数据转换模块

`ardic-data-transference` 与三个原仓库并列，拥有自己的 Git 历史。转换实现和转换测试已从平台移出。平台只保留 data_transference 的参数定义、默认配置、Shell 入口及调度适配。推荐入口：`bash run.sh data_transference configs/modules/data.json`。data-dev 复用现有镜像中的 Python/Pillow，但不请求 GPU，不依赖训练仓库或 MLflow。

合成数据生成工具 make_smoke.py 现在只生成原始样本和 data.json/yolo.json；先执行打印的数据转换命令，再执行训练命令。

## SWIFT 模板引用

SWIFT 的模型模板和参数定义已移到 ardic-swift-training；平台只保留 preset、overrides 和 runtime。`bash run.sh swift --presets` 列出模板；`bash run.sh swift configs/modules/swift.json --validate` 查看最终合并参数。执行任务同时保存 request.json 与完整 config.json，并记录模板 SHA-256。详见 [SWIFT 模板使用说明](docs/SWIFT_PRESETS.md)。
