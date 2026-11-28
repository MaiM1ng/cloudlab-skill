# CLI reference

All commands go through one script, standard library only:

```bash
python3 scripts/cloudlab.py [--account NAME] [--timeout SECS] <group> <action> ...
```

Exit codes: `0` ok, `1` request or business failure, `2` usage error.
Failures print JSON to stderr: `{"status": <int|null>, "error": "<message>"}`.
`status` is the real HTTP status code, or `null` when the request never reached
the server.

## Global flags

| Flag | Meaning |
|---|---|
| `--account NAME` | Use this account for this invocation only; does not persist |
| `--timeout SECS` | HTTP timeout, default 30 |

`--account` must precede the group: `cloudlab.py --account b exp list`.

## account

| Command | Effect |
|---|---|
| `account add NAME --token T [--portal-url URL] [--note TEXT]` | Store an account; `--token` omitted reads stdin |
| `account list` | List accounts, tokens masked, `*` marks the current one |
| `account set NAME` | Make NAME the current account (local, no network) |
| `account current` | Print the selected account and its portal URL |
| `account remove NAME` | Delete an account; clears `current` if it pointed there |
| `account verify` | Call `/version` to validate the token |

`add` defaults the portal URL to `https://boss.emulab.net:43794`. The first
account added also becomes `default`.

## exp

### `exp list [--project P]`

Prints one JSON object per line, sorted as the API returns them:
`id`, `name`, `project`, `status`, `expires_at`, `profile`.

### `exp create`

```bash
exp create --name N --project P --profile-name PN --profile-project PP
           [--duration H] [--bindings JSON] [--refspec R] [--sshpubkey K]
           [--wait] [--max-wait S] [--initial-delay S] [--max-delay S]
```

`--duration` is **hours**, default 1. `--bindings` takes a JSON object or
`@file`. With `--wait`, polls until `ready` (exit 0) or `failed` (exit 1),
printing status transitions to stderr and the final experiment to stdout.
Backoff starts at `--initial-delay` (10s) and doubles to `--max-delay` (60s);
`--max-wait` (900s) is the hard stop.

### `exp show <id>` / `exp ssh <id>`

`<id>` is a UUID or `project,name`. Both return the same node array with
`client_id`, `hostname`, `ipv4`, `state`, `status`, `cluster`. The SSH username
is the CloudLab login name and is not part of the API response.

### `exp extend <id> --by H | --expires-at T [--reason TEXT]`

`--by` adds hours; `--expires-at` sets an absolute ISO8601 end time. Long
extensions may need administrator approval — check the returned `expires_at`
to see what was actually granted.

### `exp terminate <id> --yes`

Refuses without `--yes`. Terminating is immediate and irreversible.

## profile

| Command | Effect |
|---|---|
| `profile list` | id, name, project, version per line |
| `profile get <id>` | Full profile object |
| `profile create --name N --project P [--script FILE] [--repository-url URL] [--public]` | Create a profile from a geni-lib script or a repo |

`--script` reads a Python geni-lib file from disk and sends its text.

## resgroup

| Command | Effect |
|---|---|
| `resgroup list` | All reservation groups |
| `resgroup get <id>` | One reservation group |
| `resgroup search --project P [--duration H] [--nodetypes JSON]` | Find a free slot |
| `resgroup create --project P --reason TEXT [--duration H] [--start-at T] [--expires-at T] [--nodetypes JSON]` | Request a reservation |
| `resgroup delete <id> --yes` | Refuses without `--yes` |

`--nodetypes` is `[{"count": 2, "nodetype": "d710", "urn": "urn:publicid:IDN+emulab.net+authority+cm"}]`,
as a JSON literal or `@file`. Reservations are usually auto-approved for the
first week or two; longer ones wait for an administrator.

## api (escape hatch)

```bash
api GET /experiments/<id>/manifests
api POST /experiments --body @create.json
api PATCH /experiments/<id> --body '{"bindings": {"nodeCount": "2"}}'
api DELETE /experiments/<id> --elaborate
```

Use this for the endpoints without a dedicated command: `manifests`,
`node/{id}/{reboot,reload,powercycle,start,stop}`, `nodes/{...}`,
`snapshot/{id}`, `vlan/{lan}/{connect,disconnect}`, `profiles/{id}/versions`,
`tokens/this`, `resgroups/{id}/reservations`. See `references/api.md`.

Unlike `exp terminate`, `api DELETE` has no `--yes` guard. Confirm with the user
first.
