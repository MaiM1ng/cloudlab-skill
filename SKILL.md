---
name: cloudlab
description: 通过 Portal API 操作 CloudLab 裸机实验——列出/创建/监控/终止实验、获取 SSH 目标、管理 profile 与预约组。支持多个 CloudLab 账号并选定当前账号。当用户提到 CloudLab、Emulab、Powder、CloudLab 的 profile/experiment/project，或要在 CloudLab 集群上启停、查看节点时使用。
---

# CloudLab

CloudLab 是裸机测试床。你实例化一个 **profile**，得到一个 **experiment**，
也就是一组可以通过 SSH 访问的节点。所有操作都走同一个脚本，不依赖任何第三方库：

```bash
python3 scripts/cloudlab.py <group> <action> [args]
```

## 先确定账号

CloudLab 每个账号只能有一个 token，大约两个月过期，且禁止账号共享。用户可能
同时持有多个账号；选定一个，然后只在这个账号内操作。

```bash
python3 scripts/cloudlab.py account list        # 名称、URL、打码的 token
python3 scripts/cloudlab.py account set a       # 持久化这个选择
python3 scripts/cloudlab.py account verify      # 调 /version 验证 token
```

配置在 `~/.config/my-skills/cloudlab/`（`accounts.json` 权限 0600，加上
`current`）。可用 `CLOUDLAB_CONFIG_DIR` 覆盖。`account set` 是纯本地操作，
不访问网络。如果还没有配置任何账号，向用户要 token，不要自己编造。

如果用户有多个账号但没说是哪个，就问清楚。不要把一次写操作扩散到多个账号，
也不要"换个账号重试"：实验只属于一个身份，在别的账号下 404 意味着"不是你的"，
而不是"已删除"。

## 日常命令

```bash
python3 scripts/cloudlab.py exp list
python3 scripts/cloudlab.py exp create --name demo --project myproj \
    --profile-name small-lan --profile-project PortalProfiles --duration 1 --wait
python3 scripts/cloudlab.py exp show <uuid|project,name>
python3 scripts/cloudlab.py exp ssh <id>        # 可用于 SSH 的主机名/IP
python3 scripts/cloudlab.py exp extend <id> --by 2
python3 scripts/cloudlab.py exp terminate <id> --yes
```

## 必须遵守的规则

- **`--duration` 单位是小时，默认 1。** CloudLab 的 AUP 禁止闲置占用资源，
  实验要短，用完就终止。
- **`--wait` 用退避轮询**（10s 起，翻倍到 60s 上限），到 `--max-wait`（900s）
  放弃。只有 `ready` 和 `failed` 是终态，其他状态都表示还在部署中。CloudLab
  明确要求不要高频轮询。
- **破坏性操作必须显式确认。** `exp terminate` 和 `resgroup delete` 没有
  `--yes` 会拒绝执行；加之前先跟用户确认。不要终止用户没有提到的实验。
- **退出码有明确含义**：`0` 成功，`1` 请求或业务失败，`2` 用法错误。错误以
  JSON 形式输出到 stderr：`{"status": <http>, "error": ...}`。`status` 是真实
  的 HTTP 状态码——用它来区分 token 过期（401）和账号不对（404），不要看退出码。
- **`exp ssh` 返回数据，不返回命令。** 它输出每个节点的 `client_id`、
  `hostname` 和 `ipv4`。SSH 用户名是用户的 CloudLab 登录名，API 不返回这个
  信息——要么问用户，要么从用户的 SSH 配置里取。

## 结构

`scripts/cloudlab.py` 分两层。`CloudLabClient` 只负责传输：URL 拼接（路径
一律补尾斜杠，因为 Portal 会对裸路径做 307 重定向）、`X-Api-Token` 认证、
把错误解码成带真实 `status` 的 `CloudLabError`。它之上全部是命令处理。
需要 CLI 没有覆盖的 endpoint 时，用逃生舱，不要去改 client：

```bash
python3 scripts/cloudlab.py api GET /experiments/<id>/manifests
python3 scripts/cloudlab.py api POST /experiments --body @create.json
```

## 参考文档

- `references/cli.md` —— 完整命令树、每个参数、输出结构，以及
  `--wait`/`--yes` 的语义。
- `references/accounts.md` —— 配置文件格式、解析顺序、token 处理，以及
  多账号场景下的约束。
- `references/api.md` —— 全部 30 个 endpoint 及请求体，配合 `cloudlab api`
  使用。
