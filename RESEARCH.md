# CloudLab API / CLI 调研

> 调研日期：2026-11-28。本文件只记录**已验证**的事实，推断单独标注。

## 结论先行

CloudLab 有两套可编程接口，**必须选新的那套**：

| | 新：Portal API | 旧：Legacy XMLRPC API |
|---|---|---|
| 协议 | REST/JSON (OpenAPI 3.0.3) | XMLRPC over SSL |
| 端点 | `https://boss.emulab.net:43794` | `https://www.emulab.net:43794`（历史值） |
| 认证 | `X-Api-Token` header | 证书 + 私钥（`.ssl/emulab.pem`） |
| 客户端 | `portal-api`（官方，v0.2.1） | `portal-tools`（已废弃） |
| 状态 | 官方推荐，仍在开发 | 文档明确写 "should be considered deprecated" |

官方手册原话（`docs.cloudlab.us/advanced-topics.html` §12.7/§12.8）：

- "The CloudLab portal provides an API that makes it possible to programmatically instantiate, interact with, and terminate experiments."
- "We provide a Python client library containing both programmatic API bindings and an interactive CLI tool."
- 关于旧接口："The legacy Portal API should be considered deprecated."

## 一、新 Portal API（官方客户端 portal-cli）

### 获取与安装

- 仓库：<https://gitlab.flux.utah.edu/emulab/portal-api>（GitLab，非 GitHub）
- 版本：`cloudlabclient.__version__ == "0.2.1"`，Python 包名 `portal-api`
- **不在 PyPI 上**（已确认：`portal-api` / `cloudlabclient` 均 404），只能从源码装
- 安装：`pip install '.[cli]'`（需要 Python ≥3.8；实测 3.12 可用）
- 安装后得到两个入口：`portal-cli`（CLI）和 `portal-tokens`（节点内读 token）
- 交互式 OpenAPI 文档（每个 endpoint 有 CLI + Python 两个 tab）：
  <http://emulab.pages.flux.utah.edu/portal-api>

### 认证

1. 登录 CloudLab/Powder Web UI → 右上角用户名 → **Portal API Token** → 下载。
2. 一个账号同时只能有 **一个** token，有效期约 **两个月**，需定期重下。
3. token 明文、无密码保护，**绝不能进公开仓库**。
4. 使用方式：

```bash
export PORTAL_TOKEN="your_token_string"
export PORTAL_HTTP="https://boss.emulab.net:43794"
portal-cli experiment list
```

或用命令行参数：`portal-cli --token "..." --portal-url "https://..." experiment list`。

补充：`portal-cli token this get` 可查 token 元数据（过期时间、scope）；`portal-cli token this refresh` 会**吊销旧 token 并发新的**，调完必须保存新值。

### 端点清单（`openapi.json`，共 30 个 path）

实验：

```
GET    /experiments
POST   /experiments
GET    /experiments/{experiment_id}
PUT    /experiments/{experiment_id}          # extend
PATCH  /experiments/{experiment_id}          # modify bindings
DELETE /experiments/{experiment_id}          # terminate
GET    /experiments/{experiment_id}/manifests
GET    /experiments/{experiment_id}/node/{client_id}
POST   /experiments/{experiment_id}/node/{client_id}/{reboot|reload|powercycle|start|stop}
POST   /experiments/{experiment_id}/nodes/{reboot|reload|powercycle|start|stop}
POST   /experiments/{experiment_id}/snapshot/{client_id}
GET    /experiments/{experiment_id}/snapshot/{snapshot_id}
POST   /experiments/{experiment_id}/vlan/{source_lan}/{connect|disconnect}
```

Profile / 预约 / token / 版本：

```
GET    /profiles        POST   /profiles        GET    /profiles/{profile_id}
PATCH  /profiles/{profile_id}  PUT    /profiles/{profile_id}   DELETE /profiles/{profile_id}
GET    /profiles/{profile_id}/versions/{version_id}
DELETE /profiles/{profile_id}/versions/{version_id}
GET    /resgroups       POST   /resgroups       POST   /resgroups/search
GET    /resgroups/{resgroup_id}  PUT    /resgroups/{resgroup_id}  DELETE /resgroups/{resgroup_id}
POST   /resgroups/{resgroup_id}/reservations
DELETE /resgroups/{resgroup_id}/reservations/{reservation_id}
POST   /tokens/redeem   GET    /tokens/this     PUT    /tokens/this/refresh
GET    /version
```

三个全局 header：

- `X-Api-Token`：必填（除少数 endpoint）。
- `X-Api-Elaborate: true`：返回完整子对象，否则子对象只给摘要。
- `X-Api-Force-Update: true`：强制更新/删除。

### CLI 命令树

```
portal-cli experiment   create|extend|get|list|modify|terminate|vlan|manifests|node|nodes|snapshot
portal-cli profile      create|delete|get|list|modify|update|version
portal-cli resgroup     create|delete|get|list|modify|reservation|search
portal-cli token        this|redeem
```

子命令名直接由 endpoint 名机械生成：`list_experiments` → `experiment list`，`create_experiment` → `experiment create`。
参数用 `--kebab-case`，例如 `--experiment-id`、`--profile-name`、`--bindings @file.json`。
`@file` 表示从文件读 JSON，适合 bindings / nodetypes / profile script。

### 关键 schema

`ExperimentCreate`（required: `name`, `project`, `profile_name`, `profile_project`）

```
name, project, group?, profile_name, profile_project,
start_at?, stop_at?, duration?      # 小时
paramset_name?, paramset_owner?, bindings?, refspec?, sshpubkey?
```

`Experiment`：`id`, `name`, `project`, `status`, `expires_at`, `profile_id/name/project`,
`bindings`, `aggregates`（按 cluster URN 分组，内含 `nodes[].client_id/hostname/ipv4/state/status/rawstate`）等。

`ExtensionRequest`：`extend_by`（小时）或 `expires_at`（绝对时间），可选 `reason`。
`SnapshotRequest`：`image_name`（必填）、`whole_disk`。
`ResGroup`：`project`、`reason` 必填；`nodetypes[{count, nodetype, urn}]`、`start_at`、`expires_at`、`ranges`、`routes`。

### 实测行为

本机安装 v0.2.1 后实测：

- `portal-cli --portal-url https://boss.emulab.net:43794 --token BOGUS experiment list`
  → `Error 400: {"detail":"Token invalid: Not enough segments"}`
- 不带 token → `sync_detailed() missing 1 required keyword-only argument: 'x_api_token'`
- 直接打 `/version/` 无 token → `400 {"error":"[{'type': 'missing', 'loc': ('header', 'x-api-token'), ...}]"}`

说明：服务在线、路径正确、认证在 header 上生效。端点根路径 `/version` 会 307 跳到 `/version/`（FastAPI 默认行为），`portal-cli` 自己会跟随。

### 值得注意的坑

1. **URL 必须带端口和协议**：README 里 `boss.emulab.net:43794` 是 https；`openapi.json` 的 `servers` 却写 `http://boss.emulab.net:43795`（另一个端口、另一个协议）。以 README/实测的 `https://boss.emulab.net:43794` 为准。
2. **`version` 不在 CLI 里**：`cli/__main__.py` 的 `exclude_api_groups` 显式排除 `version`，所以 `portal-cli version` 报 "No such command"。要查版本得直接打 HTTP。
3. **退出码不是 HTTP 状态码**：实测认证失败时退出码是 `144`（`typer.Exit(400)` 被 shell 截断成 `400 & 0xFF = 144`），不是 `400`。**不要用退出码区分错误类型**，直接解析 stderr 的 JSON（`Error 400: {...}`）。
4. **`extend` 有两种调用形式**：`portal-cli experiment extend`（exploded，自动先 GET 再 PUT）和 `extend_raw`。前者更安全。
5. **snapshot 是异步的**：start 后返回 `status: imaging`，需轮询 `snapshot get` 直到 `ready` 或 `failed`。
6. **`duration` 单位是小时**；`expires_at` / `start_at` 是 GMT/ISO8601。
7. **预约审批**：前 1–2 周通常自动批，更久需要管理员批。`extend` 被拒时查 `expires_at` 看实际给了多少。
8. **CloudLab 有多个 cluster**：`boss.emulab.net:43794` 只是 Emulab 的入口，不同 cluster 是否有独立 Portal 端点尚未验证。

## 二、旧版 Legacy XMLRPC API（仅了解，别用）

- 仓库：<https://gitlab.flux.utah.edu/stoller/portal-tools>
- 认证：Portal 上 "Download Credentials" 拿 `.pem`（含加密私钥+证书），放到节点 `~/.ssl/emulab.pem`
- CLI 命令（装在节点上）：

```
startExperiment      terminateExperiment    experimentStatus
experimentManifests  extendExperiment        experimentReboot
modifyExperiment     createReservation       reservationStatus     deleteReservation
```

- Python 侧：`emulab_sslxmlrpc` 模块，方法签名为 `api.startExperiment(rpc, params).apply()`，返回 `(exitval, response)`。
- 手册明确建议不要短轮询；实验 ready 时会发邮件。

## 三、节点内自取凭据（重要，skill 可能用得上）

`cloudlabclient/common/manifest.py` 实现了 `portal-tokens`：

- 调 `/usr/local/etc/emulab/tmcc.bin geni_manifest` 拿 manifest XML；
- manifest 里的 `<password name="experiment-rpctoken">` 和 `<password name="user-rpctoken">` 是用 `geni_key` SMIME 加密的；
- 解出来后得到 `{"experiment": "...", "user": "..."}` 两个 token。

也就是说：**在 CloudLab 节点内部，可以不经过用户手动贴 token，自己拿到作用域受限的 API token**。这是"实验内自动化"的正规入口。

## 四、对 CloudLab skill 的设计含义

最终实现（`scripts/cloudlab.py`）**没有**采用 `portal-cli`，理由如下：

1. **零依赖可行**：30 个 endpoint 只有 `application/json` 一种 content-type，
   没有 XML、没有 multipart、没有文件上传；`pyproject.toml` 里的
   `websockets>=10` 在代码中零引用。Python 标准库 `urllib.request` 足够。
2. **退出码不可用**：`portal-cli` 把 `typer.Exit(400)` 截断成 `144`，调用方
   无法据此区分 401（token 过期）和 404（账号不对）。自己发请求能拿到真实
   HTTP 状态码。
3. **安装成本**：`portal-cli` 不在 PyPI（同名的 PyPI 包是无关的 Docker 镜像
   工具），必须 git clone + venv + pip install，约两分钟。零依赖脚本用户
   拿到即可运行。
4. **覆盖度**：`portal-cli` 显式排除了 `version` 组；自己实现可以覆盖全部
   endpoint。

因此设计要点改为：

1. 传输层收敛到 `CloudLabClient`：`get/post/put/patch/delete` 全部走
   `request()`，URL 拼接、认证头、错误解码只写一遍。
2. 路径一律补尾斜杠——Portal 对裸路径返回 307，直接请求最终形式可省一次
   往返并保持 method 不变。
3. 认证：`~/.config/my-skills/cloudlab/accounts.json`（0600），支持多账号，
   `--account` / `CLOUDLAB_ACCOUNT` / `current` 文件 / `default` 四级选择；
   CI 用 `CLOUDLAB_TOKEN` 直接跳过配置文件。
4. 轮询用指数退避（10s 起翻倍，60s 上限），`--max-wait` 兜底——官方明确
   要求不要短轮询。
5. 破坏性操作（terminate / delete）强制 `--yes`，这是 skill 层硬约束。
6. `duration` 默认 1 小时，避免闲置占用资源（AUP 要求）。
7. 退出码语义化：`0` 成功、`1` 请求或业务失败、`2` 用法错误；错误以 JSON
   输出到 stderr，带真实 HTTP `status`。

## 五、参考链接

- 手册 Advanced Topics：<https://docs.cloudlab.us/advanced-topics.html>
- Portal API 仓库：<https://gitlab.flux.utah.edu/emulab/portal-api>
- OpenAPI 交互文档：<http://emulab.pages.flux.utah.edu/portal-api>
- Legacy portal-tools：<https://gitlab.flux.utah.edu/stoller/portal-tools>
- 手册主页：<https://docs.cloudlab.us>
