# ZJan's MLOps

内网模块工作台。提供注册模块选择、Schema 表单、JSON 编辑/导出、服务端参数校验、真实任务提交、运行历史和日志。没有引入模型或数据处理实现。

## 架构

浏览器 → 同源 Python API → 现有 `runner/cli.py` → Compose 中的模块入口。

API 在宿主机以普通用户运行，复用已有 Docker 权限、Python 和 jsonschema。服务通过 sg 激活用户已有的 docker 组（此接入已经用户明确授权），避免长期存在的用户服务管理器缺少补充组。无需将 Docker socket 暴露给新的 Web 容器。训练仍在现有隔离容器中执行。模块配置文件只读，页面修改只影响本次提交；SWIFT 模板与参数定义仍实时读取 SWIFT 仓库。

## 启动及访问

在平台仓库中执行：

```bash
mkdir -p ~/.config/systemd/user
cp web/zjan-mlops-web.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now zjan-mlops-web
```

服务单元使用当前服务器仓库的绝对路径；更换部署根目录时修改 WorkingDirectory 和 ExecStart。需要宿主机 Python 依赖 `runner/requirements.txt`。

当前用户未启用 systemd linger：服务随用户会话启动，SSH 隧道会维持会话。不是机器开机后无需登录即可访问的全局服务。

在自己电脑上建立 SSH 隧道，并保持命令运行：

```bash
ssh -N -L 18780:127.0.0.1:18780 zjan@10.199.226.22
```

打开 http://127.0.0.1:18780 。SSH 密钥认证由用户完成，网页不接收或存储密钥口令。

服务仅绑定服务器回环地址，校验 Host/Origin 和自定义请求头，未开启跨域。它面向通过 SSH 授权的开发者，不能未经身份认证扩展就改为共享公网服务。此版本不是多用户权限系统。

```bash
systemctl --user status zjan-mlops-web
journalctl --user -u zjan-mlops-web -n 100
systemctl --user restart zjan-mlops-web
```

## 运行语义

- 校验和运行是两个操作。确认对话框展示服务端解析后的完整参数，确认才会启动真实任务。
- 提交记录保存在 `/data/ardic/logs/platform/web-submissions/<request-id>/`。相同 ID 和相同配置重复提交不重复启动；ID 冲突返回错误。
- 独立工作进程调用现有 CLI；页面关闭或 Web 服务重启不会主动终止训练。服务使用 `KillMode=process` 保留工作进程。
- 正式运行记录仍在 `/data/ardic/logs/platform/jobs/<run-id>/`，CLI 的服务级互斥锁仍有效；环境繁忙时提交失败，日志会显示原因。没有隐式排队。
- 页面显示最近 100 条运行，每 5 秒刷新，日志读取最近 64 KiB。没有伪造进度条或模型精度。
- 本版本不提供终止任务按钮；Docker exec 连接中断不能证明训练已经停止。
- 机器异常重启后，旧 Runner 记录可能停留在 running；需要检查实际容器进程，不能单凭该状态判断仍在训练。
- 当前运行环境由注册模块决定；页面不能输入任意 Shell 命令或切换到未注册环境。

## API

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | /api/catalog | 模块描述、Schema、当前配置与模板名称 |
| POST | /api/validate | `{config}` → 解析后的配置 |
| POST | /api/jobs | `{request_id, config}` → 提交记录 |
| GET | /api/jobs | Runner 历史与提交状态 |
| GET | /api/jobs/{id} | 状态、日志、冻结配置 |
| GET | /api/submissions/{id} | 提交状态与启动日志 |

POST 必须带 `X-MLOps-Client: web`，JSON 配置限制为 256 KiB。生产运行参数不会写回仓库。前端为无构建依赖的 HTML/CSS/JavaScript，后端仅新增 Python 标准库代码。
## 语言与主题

右上角可选择中文、日本語或 English，以及普通、暗黑、和风、中华主题。选择仅存储在当前浏览器的 localStorage，不修改服务器配置，也不会影响其他用户。

语言切换覆盖页面导航、模块说明、参数标签、运行状态、操作提示和日期格式。JSON 参数键、输入值、路径、运行 ID 与原始训练日志保持原样；服务端原始报错保留技术内容。切换语言和主题不会清空尚未提交的表单。

新增语言文案维护在 web/static/i18n.js；主题语义色和响应式布局维护在 web/static/themes.css。未来模块新增的自定义标签需要补充词典，未收录时显示模块提供的原始文案。
