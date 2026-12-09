# ZJan MLOps Platform

**轻量级、模块化、基于 Docker 的机器学习任务管理平台**

为机器学习训练、模型评估及数据处理任务提供统一的运行环境、参数管理、日志记录和实验追踪能力。

---

## ✨ 项目简介

ZJan MLOps 采用 **按任务创建容器（Container per Job）** 的运行模式。

每次提交任务时，平台会创建独立容器，保存参数快照、运行日志与执行结果，并在任务结束后自动清理任务容器。

项目只需维护自身代码、启动脚本、配置文件及 MLflow 上报逻辑，**无需维护常驻训练容器**。

### 核心特性

| 功能 | 说明 |
|---|---|
| ������ 容器隔离 | 每次任务创建独立 Docker 容器 |
| ������ 模块化管理 | 不同项目可以注册为独立模块 |
| ⚙️ 参数管理 | JSON 配置、Schema 校验及参数快照 |
| ������ GPU 支持 | 支持指定 GPU 设备及共享内存 |
| ������ 实验追踪 | 支持项目自主接入 MLflow |
| ������ 运行记录 | 自动保存任务状态、日志及结果 |
| ������ Web UI | 浏览器管理模块、配置及运行历史 |
| ������ 自动清理 | 任务结束后清理容器，保留持久化数据 |

### 运行流程

```text
              ┌─────────────────────┐
              │      Web UI / CLI   │
              │      提交任务        │
              └──────────┬──────────┘
                         │
                         ▼
              ┌─────────────────────┐
              │    加载模块配置      │
              │   JSON / Schema     │
              └──────────┬──────────┘
                         │
                         ▼
              ┌─────────────────────┐
              │    创建任务容器      │
              │ Docker Image + GPU  │
              └──────────┬──────────┘
                         │
                         ▼
              ┌─────────────────────┐
              │     执行项目代码     │
              │      run.sh         │
              └──────────┬──────────┘
                         │
                 ┌───────┴───────┐
                 ▼               ▼
           Logs / Results     MLflow
                 │
                 ▼
              ┌─────────────────────┐
              │   保存运行记录       │
              │   清理任务容器       │
              └─────────────────────┘
```

---

## ������ 目录与环境

以下操作均在服务器上执行：

| 项目 | 路径 / 地址 |
|---|---|
| SSH 用户 | `zjan` |
| 服务器 | `10.199.226.22` |
| 平台目录 | `/data/ardic/repositories/ardic-mlops-platform` |
| 项目仓库目录 | `/data/ardic/repositories/` |
| 镜像归档 | `/data/ardic/storage/images` |
| 数据存储 | `/data/ardic/storage` |
| 平台运行日志 | `/data/ardic/logs/platform` |
| Docker 数据 | `/data/docker` |
| Web/API 地址 | `http://127.0.0.1:18780` |

**连接服务器**

```bash
ssh zjan@10.199.226.22
```

> 本文使用 `/data/ardic/repositories/my-project` 作为示例项目路径。实际使用时，请替换为自己的仓库目录。

---

## ������ 快速开始

完成以下五个步骤，即可将现有代码仓接入平台。

1. 准备包含启动脚本和 JSON 配置的项目仓库。
2. 确保所需 Docker 镜像已安装。
3. 在 Web UI 中创建并注册模块。
4. 配置参数、GPU 和数据挂载。
5. 提交任务，在运行历史中查看结果。

### 1. 准备项目结构

项目仓库至少应包含以下文件：

```text
my-project/
├── mlops.json
├── configs/
│   └── job.json
└── scripts/
    ├── run.sh
    └── train.py
```

文件说明：

| 文件 | 用途 |
|---|---|
| `mlops.json` | 声明入口脚本及配置文件路径 |
| `configs/job.json` | 项目运行参数 |
| `scripts/run.sh` | 容器内的任务启动入口 |
| `scripts/train.py` | 实际业务或训练代码 |

### 2. 配置项目入口

在仓库根目录创建 `mlops.json`：

```json
{
  "entrypoint": "scripts/run.sh",
  "config": "configs/job.json"
}
```

如需进行参数校验，可添加 JSON Schema：

```json
{
  "entrypoint": "scripts/run.sh",
  "config": "configs/job.json",
  "schema": "schemas/job.schema.json"
}
```

`config` 对应的 JSON 文件必须是一个 JSON 对象。

> `mlops.json` 用于发现项目配置，不代表模块已经注册。模块仍需通过 Web UI 或后台接口注册。

### 3. 编写启动脚本

创建 `scripts/run.sh`：

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

config="${1:?请传入 JSON 参数文件路径}"

exec python3 -u scripts/train.py --config "$config"
```

该示例假设 `train.py` 支持 `--config` 参数。

**启动脚本必须遵守以下规则：**

- 第一个命令行参数为本次 JSON 参数快照的绝对路径。
- 平台将项目仓库挂载至容器内 `/workspace`。
- 参数快照位于 `/mlops-run/config.json`。
- 在脚本中直接执行镜像中的程序，不要再次启动 Docker。
- 脚本必须等待任务执行结束。
- 成功时返回退出码 `0`，失败时返回非 `0`。
- 不要在项目启动脚本中使用 `nohup` 或 `&` 将训练进程放到后台。

镜像需要预装项目依赖，包括脚本所需的 Bash、Python 及训练框架。

### 4. 配置数据持久化

数据集、模型权重和训练输出通过模块的**额外数据挂载**配置。

例如，将服务器目录：

```text
/data/ardic/storage
```

挂载到容器内相同位置。

**注意：** 所有配置中的路径必须在容器内部可访问。

需要保留的模型、检查点和输出文件应写入持久化挂载目录。任务容器删除后，其自身文件层中的数据不会保留。

### 5. 启动任务

在平台目录执行：

```bash
cd /data/ardic/repositories/ardic-mlops-platform
```

先检查配置：

```bash
bash run.sh my-training \
  /data/ardic/repositories/my-project/configs/job.json \
  --validate
```

验证通过后运行：

```bash
bash run.sh my-training \
  /data/ardic/repositories/my-project/configs/job.json
```

以上示例假设模块 `my-training` 已完成注册。

---

## ������ Docker 镜像管理

### 镜像存储机制

平台使用服务器上**已经加载到 Docker 的镜像**。

| 位置 | 作用 |
|---|---|
| `/data/ardic/storage/images` | Docker 镜像归档文件 |
| `/data/docker` | Docker 底层数据 |
| Web UI 镜像列表 | 当前 Docker 可用镜像 |

平台在运行任务时**不会自动拉取镜像**。

### 镜像管理命令

在平台根目录执行：

**查看镜像**

```bash
python3 scripts/images.py list
```

**导入镜像**

```bash
python3 scripts/images.py load my-training.tar
```

**导出镜像**

```bash
python3 scripts/images.py save \
  my-training:latest \
  my-training.tar
```

也可以使用标准 Docker 命令：

```bash
docker build -t my-training:latest .
```

或：

```bash
docker pull <image-name>
```

安装新镜像后，在 Web UI 中点击**刷新镜像列表**。

平台会记录每次任务实际使用的镜像 ID，防止镜像标签变化影响运行记录的可追溯性。

---

## ������ 模块管理

模块用于描述一个可执行的项目，包括代码仓库、启动入口、参数配置和容器运行环境。

### 模块配置字段

| 字段 | 说明 | 示例 |
|---|---|---|
| `id` | 唯一模块标识 | `my-training` |
| `title` | 显示名称 | `我的训练任务` |
| `description` | 模块描述 | `自定义项目` |
| `repository` | 服务器仓库绝对路径 | `/data/ardic/repositories/my-project` |
| `entrypoint` | 仓库相对启动脚本路径 | `scripts/run.sh` |
| `config` | 仓库相对 JSON 配置路径 | `configs/job.json` |
| `schema` | 可选 JSON Schema 路径 | `""` |
| `image` | 已安装的 Docker 镜像 | `my-training:latest` |
| `gpus` | GPU 设备 | `0` |
| `shm_size` | 共享内存大小 | `4g` |
| `network` | Docker 网络 | `mlops-tracking` |
| `mounts` | 额外数据挂载 | 挂载配置数组 |

### GPU 与网络

GPU 配置：

```text
""       CPU 任务
"0"      使用 GPU 0
"0,1"    使用 GPU 0 和 GPU 1
```

Docker 网络：

| 网络 | 用途 |
|---|---|
| `mlops-tracking` | 需要连接公共 MLflow 的任务 |
| `bridge` | 不需要公共追踪网络的任务 |

### 通过后台接口注册模块

首先确认平台 Web/API 服务状态：

```bash
systemctl --user status zjan-mlops-web --no-pager
```

仅当服务没有运行时启动：

```bash
systemctl --user start zjan-mlops-web
```

然后调用模块注册接口：

```bash
curl --fail-with-body -sS \
  http://127.0.0.1:18780/api/modules \
  -H 'Content-Type: application/json' \
  -H 'X-MLOps-Client: web' \
  --data-binary @- <<'JSON'
{
  "module": {
    "id": "my-training",
    "title": "我的训练任务",
    "description": "自定义项目",
    "repository": "/data/ardic/repositories/my-project",
    "entrypoint": "scripts/run.sh",
    "config": "configs/job.json",
    "schema": "",
    "image": "my-training:latest",
    "gpus": "0",
    "shm_size": "4g",
    "network": "mlops-tracking",
    "mounts": [
      {
        "source": "/data/ardic/storage",
        "target": "/data/ardic/storage",
        "read_only": false
      }
    ]
  }
}
JSON
```

注册时会校验仓库路径、配置文件及镜像等信息，**但不会执行训练**。

其中：

- `repository` 必须是服务器上的绝对路径。
- `entrypoint`、`config` 和 `schema` 使用相对于仓库根目录的路径。
- 不需要 Schema 时，将 `schema` 设为空字符串。
- 新模块的 `id` 必须唯一。
- 已注册模块可在网页中修改配置。

### 查看已注册模块

```bash
cd /data/ardic/repositories/ardic-mlops-platform

bash run.sh --list
```

模块定义保存在：

```text
/data/ardic/logs/platform/modules.json
```

> 请通过平台提供的接口或 Web UI 管理模块，不要直接编辑 `modules.json`。

---

## ▶️ 任务运行

平台支持前台运行、后台运行，以及脱离平台的独立 Docker 运行。

### 方式一：前台运行

适合调试或短时间任务。

```bash
cd /data/ardic/repositories/ardic-mlops-platform

bash run.sh my-training \
  /data/ardic/repositories/my-project/configs/job.json
```

终端将等待任务执行完成。

运行状态、日志和结果会被平台记录，并显示在 Web UI 历史中。

### 方式二：SSH 断开后继续运行

适合长时间训练任务。

```bash
cd /data/ardic/repositories/ardic-mlops-platform

launch_log=$(mktemp /tmp/mlops-launch.XXXXXX.log)

nohup bash run.sh my-training \
  /data/ardic/repositories/my-project/configs/job.json \
  > "$launch_log" 2>&1 < /dev/null &

echo "启动记录：$launch_log"
```

启动记录中会给出 `run_id`。

**重要：** 后台运行与前台运行是两种替代方式，不要重复提交相同任务。

这里的 `nohup` 仅用于保护整个平台运行器；容器内的项目启动脚本仍须等待实际任务完成。

同一仓库同时只允许运行一个平台任务。

### 方式三：直接运行 Docker

如果不需要 MLOps 的任务记录功能，也可以独立运行项目：

```bash
cd /data/ardic/repositories/my-project

docker run --rm \
  -v "$PWD:/workspace" \
  -w /workspace \
  --entrypoint bash \
  my-training:latest \
  scripts/run.sh configs/job.json
```

这种方式不会自动生成 MLOps 平台的任务运行记录。

如需使用 GPU、共享存储或其他容器参数，需要自行在 Docker 命令中配置。

---

## ������ 日志与结果管理

每次平台任务会生成独立的运行 ID：

```text
run_id
```

任务记录目录：

```text
/data/ardic/logs/platform/jobs/<run_id>/
├── output.log
└── status.json
```

| 文件 | 内容 |
|---|---|
| `output.log` | 标准输出与错误输出 |
| `status.json` | 任务状态信息 |

### 自定义结果上报

项目可以通过环境变量：

```bash
MLOPS_RESULT_FILE
```

获取结果文件写入位置。

如果项目将结果写为 JSON，网页会展示该结果。

另一个可用环境变量：

```bash
MLOPS_RUN_ID
```

用于获取当前任务 ID。

### MLflow 集成

MLflow 是否启用，由**项目自身的参数和代码控制**。

例如，项目可以在 JSON 参数中定义：

```json
{
  "runtime": {
    "tracking": true
  }
}
```

此配置仅为项目侧的示例约定，平台不会自动解释 `tracking` 字段。

项目代码负责读取该开关，并根据实际配置向 MLflow 上报实验信息。

使用公共 MLflow 时，模块容器网络可选择：

```text
mlops-tracking
```

MLOps 不要求项目导入任何平台 Python 模块。

---

## ������ Web UI 使用指南

### SSH 隧道访问

平台 Web/API 监听服务器本地地址：

```text
http://127.0.0.1:18780
```

在**自己的电脑**打开 PowerShell 或终端，建立 SSH 端口转发：

```bash
ssh -N -L 18780:127.0.0.1:18780 zjan@10.199.226.22
```

保持终端窗口打开。

然后在本地浏览器访问：

**http://127.0.0.1:18780**

如果隧道已建立，可以直接打开网页。

> Web UI 通过 SSH 隧道访问，但网页自身不提供 SSH 终端功能。

### 创建模块

在网页中完成以下操作：

1. 点击**创建模块**。
2. 输入模块名称，选择已安装的 Docker 镜像。
3. 配置 GPU、共享内存及 Docker 网络。
4. 输入服务器上的项目仓库目录。
5. 点击**发现仓库配置**。
6. 检查启动脚本、JSON 配置及可选 Schema。
7. 配置额外数据挂载。
8. 点击**保存模块**。

发现仓库配置时，平台优先读取 `mlops.json`；没有声明时会扫描 JSON 文件，存在多个候选时由用户选择。

### 执行任务

选择已注册模块后：

1. 在表单或 JSON 编辑器中检查本次运行参数。
2. 点击**运行此模块**。
3. 确认提交。
4. 进入**运行记录**查看任务状态、日志和结果。

网页中修改的运行参数仅针对本次任务，不会覆盖仓库中的原始配置文件。

提交成功后，关闭网页不会主动终止正在运行的任务。

---

## ⚠️ 运行约束与注意事项

### 当前能力边界

| 项目 | 当前行为 |
|---|---|
| Git 仓库 | 需要提前克隆到服务器 |
| 镜像拉取 | 运行时不会自动拉取 |
| 任务排队 | 暂不支持 |
| 任务停止按钮 | 暂不支持 |
| GPU 调度 | 用户自行选择并协调 |
| 同仓库并发 | 同时只允许一个平台任务 |
| 参数修改 | 不覆盖原始仓库文件 |
| 任务容器 | 正常结束后自动清理 |
| 异常退出 | 保留仍在运行的容器及其 ID 供核验 |

### 使用建议

**1. 避免数据丢失**

所有需要长期保留的数据、模型检查点和训练结果都应写入持久化挂载目录。

**2. 保证任务可追踪**

建议为不同实验使用独立参数配置，并通过 MLflow 记录关键指标。

**3. 保持镜像环境一致**

在运行任务前确保镜像已正确安装，避免随意覆盖正在使用的镜像标签。

**4. 正确管理 GPU 资源**

当前没有任务排队机制，提交任务前应确认 GPU 资源是否可用，并与其他使用者协调。

**5. 避免重复提交**

长时间任务建议使用平台后台运行方式，并通过运行记录检查状态，而不是反复执行启动命令。

---

## ������ 常用命令速查

以下命令均在平台目录中运行，除非另有说明。

| 操作 | 命令 |
|---|---|
| 查看镜像 | `python3 scripts/images.py list` |
| 导入镜像 | `python3 scripts/images.py load my-training.tar` |
| 导出镜像 | `python3 scripts/images.py save my-training:latest my-training.tar` |
| 查看模块 | `bash run.sh --list` |
| 查看 Web 服务 | `systemctl --user status zjan-mlops-web --no-pager` |
| 启动 Web 服务 | `systemctl --user start zjan-mlops-web` |

任务校验：

```bash
bash run.sh <module-id> <config-path> --validate
```

任务运行：

```bash
bash run.sh <module-id> <config-path>
```

本地 SSH 隧道：

```bash
ssh -N -L 18780:127.0.0.1:18780 zjan@10.199.226.22
```

---

**ZJan MLOps Platform**

*One Job. One Container. Reproducible Experiments.*

## Container Runtime 配置

模块支持结构化 `runtime`。这是容器配置，与项目参数 JSON 内的 `runtime` 完全独立，不会改变项目 MLflow 开关。

```json
{
  "runtime": {
    "image": "my-training:latest",
    "gpu": {"mode": "device", "devices": ["0", "1"]},
    "cpus": 4,
    "memory": "8g",
    "shm_size": "1g",
    "network": "mlops-tracking",
    "workdir": "/workspace",
    "mounts": [{"source": "/data/ardic/storage/datasets", "target": "/data/ardic/storage/datasets", "read_only": true}],
    "env": {"MLFLOW_TRACKING_URI": "http://mlflow:5000"}
  }
}
```

### 默认值、Schema 和历史兼容

- 顺序：平台默认值 → 模块默认值 → 本次任务覆盖。模块保存显式填写的字段，其余继续继承。
- 平台策略：`configs/runtime-policy.json`；管理员可用 `MLOPS_RUNTIME_POLICY` 指定另一文件，Web 和 Runner 必须使用同一配置，请求不能覆盖它。默认 GPU none、CPU/memory 不限制、shm 1g、network bridge、workdir `/workspace`；不设全局镜像。
- 历史平铺字段 `image/gpus/shm_size/network/mounts` 继续有效；同层结构化 `runtime` 字段优先。旧 `gpus` 的空字符串、all、0,1 分别转换为 none、all、device。不批量改写现有模块注册文件。
- `gpu` 和 `mounts` 整体替换；`mounts: []` 清空额外挂载。`env` 按键合并，值为 `null` 删除继承变量；`cpus: null`、`memory: null` 清除资源限制。省略字段表示继承。
- GPU 支持 `none/all/device`，device 必须提供不重复的数字编号字符串。CPU 为正数，memory/shm 为正整数加 k/m/g。网络只允许现有 bridge/null 类型网络，包括 none、mlops-tracking，禁止 host。
- `configs/container-runtime.schema.json` 定义局部覆盖格式；真实路径、镜像、网络及保留项由服务端进一步校验。

### CLI、Web、API 和快照

```bash
bash run.sh <module-id> /path/to/project-job.json \
  --runtime /path/to/container-override.json --dry-run
```

`--dry-run` 和 `--validate` 只校验和预览，移除后才运行。`--runtime` 不与 `--snapshot` 混用。

Web 模块编辑器提供镜像、GPU、CPU、memory、shm、network、workdir、mounts、环境变量；任务页面直接使用模块保存的容器配置；如需调整镜像、工作目录或资源，请编辑所选模块。提交确认窗口及运行详情仍展示 resolved runtime 和 Docker argv。CLI/API 继续支持本次覆盖。

`POST /api/validate` 与 `POST /api/jobs` 使用以下格式，`request_id` 仅提交时必需：

```json
{
  "request_id": "unique-request-id",
  "config": {
    "module": "my-module",
    "parameters": {"project_parameter": "value"},
    "runtime": {"gpu": {"mode": "none"}, "cpus": 4, "memory": "8g"}
  }
}
```

`GET /api/runtime/schema` 返回 Schema 和平台策略；镜像列表继续使用 `GET /api/runtime`。校验响应保留 `config`，增加 `resolved_runtime`、`image_id`、`docker_argv`。预览中的 `PREVIEW_RUN_ID` 会替换为实际任务 ID／目录；提交时重新解析配置并固定镜像 ID。

Runner 沿用 `docker create` → `docker start --attach`，始终传递 argv，不拼接 shell。`request.json` 保存提交快照及 resolved runtime，`resolved-runtime.json` 保存实际容器配置，`container-command.json` 保存实际 argv。旧快照执行时也会补充实际 runtime 文件。

### 安全及运行约束

- 源目录须存在，realpath 必须在管理员 `mount_allowlist` 内。初始允许 `/data/ardic/storage`、`/data/zjan/download`；历史越界挂载会明确报错。
- 禁止 socket、越界软链接、重复／嵌套目标；执行前重新校验。目录校验会遍历子目录，大目录可能耗时。允许目录应由可信宿主用户管理；不能让不可信用户在校验与 Docker 创建之间修改它们。
- 禁止覆盖 `/workspace`、`/mlops-run`、`/proc`、`/sys`、`/dev`、`/etc`、`/bin`、`/sbin`、`/lib`、`/lib64`、`/usr`、`/run`、`/var/run`、`/boot` 及其父子目录；禁止 Docker socket、privileged、任意 devices/capabilities、host network、任意 Docker argv。
- 代码始终挂载至 `/workspace`，配置／结果始终位于 `/mlops-run`；更改 workdir 不移动这些路径。依赖仓库当前目录的历史入口应继续用 `/workspace`。
- 保留 `MLOPS_*`、`HOME`、`PYTHONUNBUFFERED` 及 GPU 可见性变量。MLflow 环境变量可正常配置；network none 无法访问公共 MLflow。项目追踪开关仍由项目自身控制。
- runtime 和 argv 原样记录环境变量，不要在其中存放不适合进入任务记录的凭据。

### ASR 示例与上线

`configs/asr-runtime.example.json` 对应原型：python:3.12-slim、CPU only、4 cores、8g memory、1g shm、network none、/workspace，以及 `/data/ardic/storage/datasets` 同名读写挂载。它不是平台全局默认，不自动修改 ASR 模块。镜像必须已安装，入口及依赖必须匹配；硬编码 `/opt/venv/bin/python3` 的脚本需由项目侧适配，不能直接假设 slim 镜像可运行。

代码更新后，需要在获准维护时重启 Web 服务以加载新后端，本改动不自动重启。新页面检测不到 runtime 接口会阻止提交并提示管理员处理，避免覆盖被旧后端忽略。不会清理既有运行容器或镜像。

验证命令（需要 Docker、已安装 ghcr.io/mlflow/mlflow:v3.18.0 和 jsonschema）：

```bash
python3 -m unittest discover -s tests -v
node --check web/static/app.js
```

测试使用独立临时状态和短时容器，Web 测试使用本机 18781 端口。`tests/check_server_compatibility.py` 额外检查本服务器 SWIFT/ASR/YOLO 配置，并在测试容器内访问公共 MLflow `/health`，不启动训练或写入实验。
