# Accounts and credentials

## Where config lives

```
~/.config/my-skills/cloudlab/
├── accounts.json     0600   credentials
└── current           0644   one line: account name chosen by `account set`
```

Resolution order for the directory: `CLOUDLAB_CONFIG_DIR` →
`$XDG_CONFIG_HOME/my-skills/cloudlab` → `~/.config/my-skills/cloudlab`.

`accounts.json`:

```json
{
  "default": "a",
  "accounts": {
    "a": {
      "portal_url": "https://boss.emulab.net:43794",
      "token": "…",
      "note": "daily driver"
    },
    "b": {
      "portal_url": "https://boss.emulab.net:43794",
      "token": "…",
      "note": "spare"
    }
  }
}
```

`default` is the fallback when nothing is selected; `current` is what
`account set` persisted. Deleting `current` falls back to `default`.

## How an account is chosen

For each invocation, in order:

1. `--account NAME`
2. `CLOUDLAB_ACCOUNT`
3. `current` file
4. `default` in `accounts.json`

If `CLOUDLAB_TOKEN` is set it wins outright, paired with `CLOUDLAB_PORTAL_URL`
(default `https://boss.emulab.net:43794`). This is the CI path: no config file
needed at all.

## Token handling

CloudLab issues **one token per account**, valid about two months. Tokens are
plaintext and carry no password, so:

- `account list` masks them (`SECR...AAAA`).
- The CLI never writes a token to a log, error message, or URL.
- `accounts.json` is created `0600` and written atomically (temp file + rename).
- `account add` reads the token from stdin when `--token` is omitted, so it
  stays out of shell history.
- `token this refresh` revokes the old token. Do not call it as part of a normal
  workflow — only when the user asks to rotate.

## Multi-account constraints

An experiment belongs to exactly one account. Only that account can list, read,
modify or terminate it. Consequences:

- `exp list` on account A says nothing about account B.
- A 404 on account B means "not visible from here", not "deleted".
- Never retry a mutation on a different account.
- `--account` changes identity per invocation; `account set` changes it for
  later invocations. Pick deliberately.

CloudLab's AUP prohibits **sharing** an account between people, and prohibits
obscuring the audit trail. Holding several accounts yourself is fine; using
them to pool resources or to evade per-account limits is not. When a workload
needs more than one account can hold, use a reservation group instead — that is
the audited path, and it goes through administrator approval.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `400 Token invalid: Not enough segments` | Malformed token; re-download it |
| `401` | Token expired or revoked; get a new one |
| `403` | Token lacks access to that project |
| `404` on an experiment | Wrong account, or it was terminated |
| `cannot reach … Connection refused` | Wrong port, or network/VPN blocks the portal |
| `cannot reach … timeout` | Portal down or unreachable from this host |
