# ZJan's MLOps 使用指南

MLOps 为每次任务新建容器，保存参数快照、日志和结果；任务结束后删除该任务容器。模块选择用户已安装的镜像。项目维护代码、容器内启动脚本、参数和 MLflow 上报，无需维护常驻容器。

以下服务器命令均以 `zjan` 登录 `10.199.226.22` 后执行。示例项目为 `/data/ardic/repositories/my-project`，请换成自己的实际目录。

## 镜像库

镜像归档集中放在 `/data/ardic/storage/images`。网页选择的是 Docker 已加载的镜像；Docker 底层数据仍在 `/data/docker`。

在平台目录操作：

```bash
python3 scripts/images.py list
python3 scripts/images.py load my-training.tar
python3 scripts/images.py save my-training:latest my-training.tar
```

也可自行 `docker build` 或 `docker pull` 安装镜像，再在网页点击“刷新镜像列表”。运行任务不会自动拉取镜像。每次提交记录实际镜像 ID，避免运行中因标签变化选错镜像。

## 1. 代码仓如何适配 MLOps

在项目仓库中准备：

```text
my-project/
├── mlops.json                 # 告诉网页去哪里找入口和参数
├── configs/job.json           # 项目自己的参数，必须是 JSON 对象
└── scripts/
    ├── run.sh                 # 启动入口
    └── train.py               # 实际业务代码
```

`mlops.json`：

```json
{
  "entrypoint": "scripts/run.sh",
  "config": "configs/job.json"
}
```

如需参数校验，可再添加 `"schema": "schemas/job.schema.json"`，并在仓库中提供对应 JSON Schema 文件。

`scripts/run.sh` 示例（假设你的 `train.py` 接受 `--config`）：

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
config="${1:?请传入 JSON 参数文件路径}"
exec python3 -u scripts/train.py --config "$config"
```

接入只需遵守这几条：

- 启动脚本的**第一个参数**是本次 JSON 参数快照的绝对路径；MLOps 将仓库挂载到容器 `/workspace` 并在该目录执行脚本，参数快照位于 `/mlops-run/config.json`。
- 启动脚本直接运行镜像中的程序，不要再调用 Docker；平台负责创建容器。镜像需预装项目依赖，使用 Bash/Python 入口时需提供 `bash`/`python`。
- 数据集、模型和输出目录通过模块的“额外数据挂载”配置。参数中的路径必须是容器可见的路径；持久化输出应写入挂载目录，容器自身文件层会随任务清理。
- 脚本必须等待任务完成，成功返回 `0`、失败返回非 `0`；不要在脚本内部用 `nohup` 或 `&` 把训练放走。
- stdout/stderr 自动成为网页日志。可选：将结果 JSON 写入环境变量 `MLOPS_RESULT_FILE` 指定的文件；网页会展示它。`MLOPS_RUN_ID` 为本次运行 ID。
- 是否启用 MLflow 写在项目参数中，由项目代码读取并执行。平台不解释这个开关，也不要求项目导入平台代码。

目前只接入**服务器本地目录**，Git 仓库需要先由使用者克隆到服务器。`mlops.json` 用于发现文件，不代表已经注册模块。

## 2. 如何在后台注册模块

确认 Web/API 已运行：

```bash
systemctl --user status zjan-mlops-web --no-pager
# 仅当服务未运行时启动：
systemctl --user start zjan-mlops-web
```

在服务器终端调用注册接口，名称和 ID 均可自定义：

```bash
curl --fail-with-body -sS http://127.0.0.1:18780/api/modules \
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
    "mounts": [{"source":"/data/ardic/storage","target":"/data/ardic/storage","read_only":false}]
  }
}
JSON
```

`image` 必须已加载；`gpus` 留空表示 CPU，`0,1` 表示指定两张卡。公共 MLflow 使用 `mlops-tracking` 网络，不需要追踪可选 `bridge`。

`repository` 是绝对目录，其余文件路径相对于仓库根目录；没有 Schema 时留空。注册会检查文件，但**不会运行训练**。示例用于首次创建；ID 需唯一，后续修改可在网页中完成。

查看已注册模块：

```bash
cd /data/ardic/repositories/ardic-mlops-platform
bash run.sh --list
```

模块定义保存在 `/data/ardic/logs/platform/modules.json`，后台注册后刷新网页即可看到。不要手工编辑该文件。

## 3. 如何在后台运行代码仓

**通过 MLOps 运行**，日志、状态和结果会出现在网页历史中：

```bash
cd /data/ardic/repositories/ardic-mlops-platform
# 只检查参数，不启动任务
bash run.sh my-training /data/ardic/repositories/my-project/configs/job.json --validate

# 前台运行，等待任务结束
bash run.sh my-training /data/ardic/repositories/my-project/configs/job.json
```

如果希望关闭 SSH 后任务仍继续，改用下面这一条启动，**不要与上面的运行命令重复执行**：

```bash
cd /data/ardic/repositories/ardic-mlops-platform
launch_log=$(mktemp /tmp/mlops-launch.XXXXXX.log)
nohup bash run.sh my-training \
  /data/ardic/repositories/my-project/configs/job.json \
  > "$launch_log" 2>&1 < /dev/null &
echo "启动记录：$launch_log"
```

启动记录中会给出 `run_id`。实际任务日志在 `/data/ardic/logs/platform/jobs/<run_id>/output.log`，状态在同目录的 `status.json`；也可直接在网页查看。此处 `nohup` 包住的是整个平台运行器，项目启动脚本仍须等待训练结束。同一仓库同时只允许一个平台任务。

**不通过 MLOps 独立运行**也可以，但不会自动生成平台运行记录：

```bash
cd /data/ardic/repositories/my-project
docker run --rm -v "$PWD:/workspace" -w /workspace \
  --entrypoint bash my-training:latest scripts/run.sh configs/job.json
```

## 4. 如何通过 SSH 使用网页

在**自己的电脑**打开 PowerShell 或终端，建立 SSH 隧道并保持窗口打开：

```bash
ssh -N -L 18780:127.0.0.1:18780 zjan@10.199.226.22
```

浏览器访问 **http://127.0.0.1:18780**。这是“通过 SSH 隧道访问网页”，网页本身不提供 SSH 终端。若隧道已存在，直接打开网址即可。

网页操作：

1. 点击“创建模块”，填写名称，选择已加载镜像、GPU、共享内存和容器网络，再填写**服务器上的**仓库目录。
2. 点击“发现仓库配置”：优先读取 `mlops.json`；未声明时扫描 JSON，多个候选由你选择。
3. 确认启动脚本、参数文件、可选 Schema 和数据挂载，点击“保存模块”。后台已注册的模块可直接选择。
4. 在表单或 JSON 编辑器中检查参数，点击“运行此模块”并确认。
5. 在“运行记录”中查看状态、日志和结果。提交后关闭网页不会主动终止任务。

网页参数修改只用于本次任务，不覆盖仓库原文件。当前不提供任务排队或停止按钮；用户选择 GPU 并协调资源。平台进程意外退出时，不会强行删除仍在运行的容器，会保留容器 ID 供核验。
