---
name: cloudlab
description: Operate CloudLab bare-metal experiments through the Portal API — list/create/monitor/terminate experiments, get SSH targets, manage profiles and reservation groups. Supports several CloudLab accounts with one selected as current. Use when the user mentions CloudLab, Emulab, Powder, a CloudLab profile/experiment/project, or asks to start/stop/inspect nodes on a CloudLab cluster.
---

# CloudLab

CloudLab is a bare-metal testbed. You instantiate a **profile** to get an
**experiment**: a set of nodes reachable over SSH. Everything goes through one
script with no third-party dependencies:

```bash
python3 scripts/cloudlab.py <group> <action> [args]
```

## Accounts first

CloudLab allows one token per account, roughly two months of validity, and no
account sharing. The user may hold several accounts; select one, then operate
only within it.

```bash
python3 scripts/cloudlab.py account list        # names, URLs, masked tokens
python3 scripts/cloudlab.py account set a       # persist the choice
python3 scripts/cloudlab.py account verify      # calls /version to test the token
```

Config lives in `~/.config/my-skills/cloudlab/` (`accounts.json` 0600 +
`current`). Override with `CLOUDLAB_CONFIG_DIR`. `account set` is local and
instant — it never calls the network. If no account is configured, ask the user
for a token rather than inventing one.

If the user has several accounts and did not say which one, ask. Never fan a
mutation out across accounts, and never "retry" a failed operation on a
different account: an experiment belongs to exactly one identity, so a 404
elsewhere means "not yours", not "deleted".

## Daily commands

```bash
python3 scripts/cloudlab.py exp list
python3 scripts/cloudlab.py exp create --name demo --project myproj \
    --profile-name small-lan --profile-project PortalProfiles --duration 1 --wait
python3 scripts/cloudlab.py exp show <uuid|project,name>
python3 scripts/cloudlab.py exp ssh <id>        # hostnames/IPs to SSH into
python3 scripts/cloudlab.py exp extend <id> --by 2
python3 scripts/cloudlab.py exp terminate <id> --yes
```

## Rules that matter

- **`--duration` is hours, default 1.** CloudLab's AUP forbids holding idle
  resources, so keep experiments short and terminate them when done.
- **`--wait` polls with backoff** (10s doubling to a 60s cap) and gives up at
  `--max-wait` (900s). Status is terminal only at `ready` or `failed`; anything
  else still means provisioning. CloudLab asks users not to poll aggressively.
- **Destructive calls need explicit confirmation.** `exp terminate` and
  `resgroup delete` refuse without `--yes`; confirm with the user before passing
  it. Never terminate an experiment the user did not ask about.
- **Exit codes are meaningful**: `0` ok, `1` request/business failure, `2` usage
  error. Errors arrive on stderr as JSON `{"status": <http>, "error": ...}`.
  `status` is the real HTTP code — use it, not the exit code, to tell an expired
  token (401) from a wrong account (404).
- **`exp ssh` returns data, not commands.** It prints `client_id`, `hostname`
  and `ipv4` per node. The SSH username is the user's CloudLab login name, which
  the API does not return — ask, or take it from the user's SSH config.

## Structure

`scripts/cloudlab.py` has two layers. `CloudLabClient` handles transport only:
URL joining (paths always get a trailing slash, since the Portal 307-redirects
bare paths), `X-Api-Token` auth, and decoding errors into `CloudLabError` with a
real `status`. Everything above it is command handling. When you need an
endpoint the CLI does not expose, use the escape hatch instead of editing the
client:

```bash
python3 scripts/cloudlab.py api GET /experiments/<id>/manifests
python3 scripts/cloudlab.py api POST /experiments --body @create.json
```

## References

- `references/cli.md` — full command tree, every flag, output shapes, and the
  `--wait`/`--yes` semantics.
- `references/accounts.md` — config file format, resolution order, token
  handling, and the multi-account constraints.
- `references/api.md` — all 30 endpoints with request bodies, for use with
  `cloudlab api`.
