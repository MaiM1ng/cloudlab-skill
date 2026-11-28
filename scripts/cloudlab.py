#!/usr/bin/env python3
"""CloudLab Portal API client and CLI.

Two layers:
  CloudLabClient  transport: URL joining, X-Api-Token auth, status codes, JSON.
  CLI commands     business: account switching, experiments, profiles, resgroups.

No third-party dependencies. Python 3.9+ standard library only.

Configuration lives in $CLOUDLAB_CONFIG_DIR (default
$XDG_CONFIG_HOME/my-skills/cloudlab, else ~/.config/my-skills/cloudlab):
  accounts.json   {"default": "a", "accounts": {"a": {portal_url, token, note}}}
  current         one line: the account name selected by `account set`

Environment overrides:
  CLOUDLAB_CONFIG_DIR  use a different config directory
  CLOUDLAB_ACCOUNT     pick an account for this invocation only
  CLOUDLAB_TOKEN       supply a token directly, bypassing accounts.json
  CLOUDLAB_PORTAL_URL  supply the portal URL, used with CLOUDLAB_TOKEN

Exit codes: 0 ok, 1 request or business failure, 2 usage error.
Errors go to stderr as JSON: {"status": <int|null>, "error": ...}
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


## Errors


class CloudLabError(Exception):
    """A failed Portal API request.

    `status` is the real HTTP status code (400, 401, 403, 404, 500, ...) or
    None when the request never reached the server. `body` is the decoded
    JSON error payload when the server sent one.
    """

    def __init__(self, message: str, *, status: int | None = None, body=None):
        super().__init__(message)
        self.status = status
        self.body = body


class UsageError(Exception):
    """Bad command-line usage. Maps to exit code 2."""


## Transport


class CloudLabClient:
    """Thin HTTP transport for the CloudLab Portal API.

    Knows nothing about accounts: callers construct one per identity with a
    portal URL and a token. Every verb funnels through `request`, so URL
    joining, headers and error decoding live in exactly one place.
    """

    def __init__(self, portal_url: str, token: str, *, timeout: float = 30.0):
        if not portal_url:
            raise UsageError("portal URL is empty")
        if not token:
            raise UsageError("portal token is empty")
        # Trailing slashes on the base would yield "//path", which the Portal
        # treats as a different route.
        self.base = portal_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def get(self, path: str, *, params: dict | None = None, elaborate: bool = False):
        return self.request("GET", path, params=params, elaborate=elaborate)

    def post(self, path: str, body=None, *, elaborate: bool = False):
        return self.request("POST", path, body=body, elaborate=elaborate)

    def put(self, path: str, body=None, *, elaborate: bool = False):
        return self.request("PUT", path, body=body, elaborate=elaborate)

    def patch(self, path: str, body=None, *, elaborate: bool = False):
        return self.request("PATCH", path, body=body, elaborate=elaborate)

    def delete(self, path: str, *, elaborate: bool = False):
        return self.request("DELETE", path, elaborate=elaborate)

    def request(
        self,
        method: str,
        path: str,
        *,
        body=None,
        params: dict | None = None,
        elaborate: bool = False,
        timeout: float | None = None,
    ):
        """Perform one request and return the decoded JSON body.

        Raises CloudLabError on any non-2xx response or transport failure.
        """
        url = self._url(path, params)
        data = None
        headers = {
            "X-Api-Token": self.token,
            "Accept": "application/json",
        }
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if elaborate:
            headers["X-Api-Elaborate"] = "true"

        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            raise self._http_error(method, path, exc) from exc
        except urllib.error.URLError as exc:
            raise CloudLabError(
                f"cannot reach {self.base}: {exc.reason} "
                "(check network, and that the portal URL carries the right port)",
                status=None,
            ) from exc
        except TimeoutError as exc:
            raise CloudLabError(f"timed out calling {path}", status=None) from exc

        return self._decode(raw)

    def _url(self, path: str, params: dict | None) -> str:
        if not path.startswith("/"):
            path = "/" + path
        # The Portal 307-redirects bare paths to a trailing-slash route; asking
        # for the final form directly avoids a round trip and keeps the method.
        if not path.endswith("/"):
            path += "/"
        url = self.base + path
        if params:
            clean = {k: v for k, v in params.items() if v is not None}
            if clean:
                url += "?" + urllib.parse.urlencode(clean)
        return url

    def _decode(self, raw: bytes):
        if not raw:
            return None
        text = raw.decode("utf-8", errors="replace")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Some endpoints (manifests) return XML inside a JSON envelope, but
            # a bare non-JSON body means we should surface it verbatim.
            return {"raw": text}

    def _http_error(self, method: str, path: str, exc: urllib.error.HTTPError):
        try:
            raw = exc.read()
        except Exception:  # pragma: no cover - defensive
            raw = b""
        body = self._decode(raw)
        detail = body.get("detail") if isinstance(body, dict) else None
        detail = detail or (body.get("error") if isinstance(body, dict) else None)
        message = f"{method.upper()} {path} -> {exc.code}"
        if detail:
            message += f": {detail}"
        return CloudLabError(message, status=exc.code, body=body)


## Accounts


ACCOUNTS_FILE = "accounts.json"
CURRENT_FILE = "current"


def config_dir() -> Path:
    """Resolve the config directory, honouring CLOUDLAB_CONFIG_DIR and XDG."""
    override = os.environ.get("CLOUDLAB_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or "~/.config"
    return Path(base).expanduser() / "my-skills" / "cloudlab"


def _read_json(path: Path, default):
    try:
        text = path.read_text()
    except FileNotFoundError:
        return default
    except OSError as exc:
        raise CloudLabError(f"cannot read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise CloudLabError(f"{path} is not valid JSON: {exc}") from exc


def _write_private(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def load_config() -> dict:
    data = _read_json(config_dir() / ACCOUNTS_FILE, {})
    if not isinstance(data, dict):
        raise CloudLabError("accounts.json must contain a JSON object")
    accounts = data.setdefault("accounts", {})
    if not isinstance(accounts, dict):
        raise CloudLabError("accounts.json: 'accounts' must be an object")
    return data


def save_config(data: dict) -> None:
    _write_private(config_dir() / ACCOUNTS_FILE, json.dumps(data, indent=2) + "\n")


def _mask(token: str) -> str:
    if not token:
        return ""
    if len(token) <= 8:
        return "*" * len(token)
    return f"{token[:4]}...{token[-4:]}"


def _validate_name(name: str) -> str:
    if not name or any(ch in name for ch in " \t\n/"):
        raise UsageError(f"invalid account name: {name!r}")
    return name


def current_account() -> str | None:
    path = config_dir() / CURRENT_FILE
    try:
        value = path.read_text().strip()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise CloudLabError(f"cannot read {path}: {exc}") from exc
    return value or None


def set_current(name: str | None) -> None:
    path = config_dir() / CURRENT_FILE
    if name is None:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    _write_private(path, name + "\n", mode=0o644)


def resolve_account(name: str | None = None) -> tuple[str, dict]:
    """Pick an account: explicit arg > CLOUDLAB_ACCOUNT > current > default."""
    cfg = load_config()
    accounts = cfg["accounts"]

    chosen = name or os.environ.get("CLOUDLAB_ACCOUNT") or current_account() or cfg.get("default")
    if not chosen:
        known = ", ".join(sorted(accounts)) or "none"
        raise UsageError(
            "no account selected. "
            f"Known accounts: {known}. Run `cloudlab account add <name> ...` or "
            "`cloudlab account set <name>`."
        )
    chosen = _validate_name(str(chosen))

    entry = accounts.get(chosen)
    if entry is None:
        known = ", ".join(sorted(accounts)) or "none"
        raise UsageError(f"unknown account {chosen!r}. Known accounts: {known}.")
    if not isinstance(entry, dict):
        raise CloudLabError(f"account {chosen!r}: entry must be an object")
    return chosen, entry


def build_client(account: str | None = None, *, timeout: float = 30.0) -> tuple[str, CloudLabClient]:
    """Build a client for the selected identity.

    CLOUDLAB_TOKEN (with CLOUDLAB_PORTAL_URL) bypasses the config file so CI
    can run without creating one.
    """
    env_token = os.environ.get("CLOUDLAB_TOKEN")
    if env_token:
        url = os.environ.get("CLOUDLAB_PORTAL_URL", "https://boss.emulab.net:43794")
        return os.environ.get("CLOUDLAB_ACCOUNT") or "env", CloudLabClient(url, env_token, timeout=timeout)

    name, entry = resolve_account(account)
    url = entry.get("portal_url") or "https://boss.emulab.net:43794"
    token = entry.get("token")
    if not token:
        raise UsageError(f"account {name!r} has no token; run `account add` again")
    return name, CloudLabClient(url, token, timeout=timeout)


## Output helpers


def emit(obj) -> None:
    print(json.dumps(obj, indent=2, default=str))


def fail(message: str, *, status: int | None = None, code: int = 1) -> int:
    print(json.dumps({"status": status, "error": message}), file=sys.stderr)
    return code


def _experiment_brief(exp: dict) -> dict:
    return {
        "id": exp.get("id"),
        "name": exp.get("name"),
        "project": exp.get("project"),
        "status": exp.get("status"),
        "expires_at": exp.get("expires_at"),
        "profile": f"{exp.get('profile_project')},{exp.get('profile_name')}",
    }


def _nodes_of(exp: dict) -> list[dict]:
    rows = []
    for agg_urn, agg in (exp.get("aggregates") or {}).items():
        for node in agg.get("nodes") or []:
            rows.append(
                {
                    "client_id": node.get("client_id"),
                    "hostname": node.get("hostname"),
                    "ipv4": node.get("ipv4"),
                    "state": node.get("state"),
                    "status": node.get("status"),
                    "cluster": agg.get("name") or agg_urn,
                }
            )
    return rows


## Command groups


def cmd_account(args, parser) -> int:
    action = args.account_action

    if action == "add":
        name = _validate_name(args.name)
        token = args.token
        if not token and not sys.stdin.isatty():
            token = sys.stdin.readline().strip()
        if not token:
            return fail("no token given; pass --token or pipe it on stdin", code=2)
        cfg = load_config()
        cfg["accounts"][name] = {
            "portal_url": args.portal_url or "https://boss.emulab.net:43794",
            "token": token,
            "note": args.note or "",
        }
        cfg.setdefault("default", name)
        save_config(cfg)
        emit({"added": name, "portal_url": cfg["accounts"][name]["portal_url"]})
        return 0

    if action == "list":
        cfg = load_config()
        cur = current_account() or cfg.get("default")
        for name in sorted(cfg["accounts"]):
            entry = cfg["accounts"][name]
            marker = "*" if name == cur else " "
            note = entry.get("note") or ""
            print(
                f"{marker} {name:<16} {entry.get('portal_url', '?'):<40} "
                f"{_mask(entry.get('token', ''))}  {note}"
            )
        return 0

    if action == "set":
        name = _validate_name(args.name)
        cfg = load_config()
        if name not in cfg["accounts"]:
            known = ", ".join(sorted(cfg["accounts"])) or "none"
            return fail(f"unknown account {name!r}; known: {known}", code=2)
        set_current(name)
        emit({"current": name})
        return 0

    if action == "current":
        cfg = load_config()
        name = current_account() or cfg.get("default")
        emit({"current": name, "portal_url": (cfg["accounts"].get(name) or {}).get("portal_url")})
        return 0

    if action == "remove":
        name = _validate_name(args.name)
        cfg = load_config()
        if name not in cfg["accounts"]:
            return fail(f"unknown account {name!r}", code=2)
        del cfg["accounts"][name]
        if cfg.get("default") == name:
            cfg["default"] = next(iter(cfg["accounts"]), None)
        if current_account() == name:
            set_current(None)
        save_config(cfg)
        emit({"removed": name})
        return 0

    if action == "verify":
        name, client = build_client(args.account)
        try:
            version = client.get("/version")
        except CloudLabError as exc:
            return fail(str(exc), status=exc.status)
        emit({"account": name, "ok": True, "version": version})
        return 0

    parser.error(f"unknown account action {action!r}")


def cmd_exp(args, parser) -> int:
    action = args.exp_action
    name, client = build_client(args.account, timeout=args.timeout)

    try:
        if action == "list":
            params = {"project": args.project} if args.project else None
            data = client.get("/experiments", params=params)
            experiments = data.get("experiments", []) if isinstance(data, dict) else data or []
            for exp in experiments:
                print(json.dumps(_experiment_brief(exp), default=str))
            return 0

        if action == "create":
            body = {
                "name": args.name,
                "project": args.project,
                "profile_name": args.profile_name,
                "profile_project": args.profile_project,
            }
            if args.duration is not None:
                body["duration"] = args.duration
            if args.bindings:
                body["bindings"] = _load_json_arg(args.bindings, "bindings")
            if args.refspec:
                body["refspec"] = args.refspec
            if args.sshpubkey:
                body["sshpubkey"] = args.sshpubkey
            exp = client.post("/experiments", body)
            if not args.wait:
                emit(_experiment_brief(exp))
                return 0
            return _wait_ready(client, exp.get("id"), args)

        if action == "show":
            exp = client.get(f"/experiments/{args.experiment}")
            payload = _experiment_brief(exp)
            payload["nodes"] = _nodes_of(exp)
            emit(payload)
            return 0

        if action == "ssh":
            exp = client.get(f"/experiments/{args.experiment}")
            emit({"experiment": exp.get("id"), "status": exp.get("status"), "nodes": _nodes_of(exp)})
            return 0

        if action == "extend":
            body = {}
            if args.by is not None:
                body["extend_by"] = args.by
            if args.expires_at:
                body["expires_at"] = args.expires_at
            if args.reason:
                body["reason"] = args.reason
            exp = client.put(f"/experiments/{args.experiment}", body)
            emit(_experiment_brief(exp))
            return 0

        if action == "terminate":
            if not args.yes:
                return fail("refusing to terminate without --yes (destructive)", code=2)
            client.delete(f"/experiments/{args.experiment}")
            emit({"terminated": args.experiment})
            return 0

    except CloudLabError as exc:
        return fail(str(exc), status=exc.status)

    parser.error(f"unknown exp action {action!r}")


def _wait_ready(client: CloudLabClient, experiment_id, args) -> int:
    if not experiment_id:
        return fail("no experiment id returned")
    deadline = time.monotonic() + args.max_wait
    delay = args.initial_delay
    last = None
    while True:
        exp = client.get(f"/experiments/{experiment_id}")
        status = (exp.get("status") or "").lower()
        if status != last:
            print(
                f"[{time.strftime('%H:%M:%S')}] status={status} expires_at={exp.get('expires_at')}",
                file=sys.stderr,
            )
            last = status
        if status in ("ready", "isup"):
            payload = _experiment_brief(exp)
            payload["nodes"] = _nodes_of(exp)
            emit(payload)
            return 0
        if status in ("failed", "error", "terminated"):
            emit(exp)
            return 1
        if time.monotonic() >= deadline:
            print(f"error: still {status!r} after {args.max_wait}s", file=sys.stderr)
            emit(exp)
            return 1
        time.sleep(min(delay, max(0.0, deadline - time.monotonic())))
        delay = min(delay * 2, args.max_delay)


def cmd_profile(args, parser) -> int:
    name, client = build_client(args.account, timeout=args.timeout)
    try:
        if args.profile_action == "list":
            data = client.get("/profiles")
            profiles = data.get("profiles", []) if isinstance(data, dict) else data or []
            for prof in profiles:
                print(
                    json.dumps(
                        {
                            "id": prof.get("id"),
                            "name": prof.get("name"),
                            "project": prof.get("project"),
                            "version": prof.get("version"),
                        },
                        default=str,
                    )
                )
            return 0

        if args.profile_action == "get":
            emit(client.get(f"/profiles/{args.profile}"))
            return 0

        if args.profile_action == "create":
            body = {"name": args.name, "project": args.project}
            if args.script:
                body["script"] = Path(args.script).read_text()
            if args.repository_url:
                body["repository_url"] = args.repository_url
            if args.public:
                body["public"] = True
            emit(client.post("/profiles", body))
            return 0

    except CloudLabError as exc:
        return fail(str(exc), status=exc.status)
    except OSError as exc:
        return fail(f"cannot read script: {exc}", code=2)

    parser.error(f"unknown profile action {args.profile_action!r}")


def cmd_resgroup(args, parser) -> int:
    name, client = build_client(args.account, timeout=args.timeout)
    try:
        if args.resgroup_action == "list":
            emit(client.get("/resgroups"))
            return 0

        if args.resgroup_action == "get":
            emit(client.get(f"/resgroups/{args.resgroup}"))
            return 0

        if args.resgroup_action == "search":
            body = {"project": args.project}
            if args.duration is not None:
                body["duration"] = args.duration
            if args.nodetypes:
                body["nodetypes"] = _load_json_arg(args.nodetypes, "nodetypes")
            emit(client.post("/resgroups/search", body))
            return 0

        if args.resgroup_action == "create":
            body = {"project": args.project, "reason": args.reason}
            if args.duration is not None:
                body["duration"] = args.duration
            if args.start_at:
                body["start_at"] = args.start_at
            if args.expires_at:
                body["expires_at"] = args.expires_at
            if args.nodetypes:
                body["nodetypes"] = _load_json_arg(args.nodetypes, "nodetypes")
            emit(client.post("/resgroups", body))
            return 0

        if args.resgroup_action == "delete":
            if not args.yes:
                return fail("refusing to delete without --yes (destructive)", code=2)
            client.delete(f"/resgroups/{args.resgroup}")
            emit({"deleted": args.resgroup})
            return 0

    except CloudLabError as exc:
        return fail(str(exc), status=exc.status)

    parser.error(f"unknown resgroup action {args.resgroup_action!r}")


def _load_json_arg(spec: str, what: str):
    if spec.startswith("@"):
        try:
            return json.loads(Path(spec[1:]).read_text())
        except OSError as exc:
            raise UsageError(f"cannot read {what} file: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise UsageError(f"{what} file is not valid JSON: {exc}") from exc
    try:
        return json.loads(spec)
    except json.JSONDecodeError as exc:
        raise UsageError(f"{what} is not valid JSON: {exc}") from exc


def cmd_api(args, parser) -> int:
    name, client = build_client(args.account, timeout=args.timeout)
    body = _load_json_arg(args.body, "body") if args.body else None
    try:
        result = client.request(args.method, args.path, body=body, elaborate=args.elaborate)
    except CloudLabError as exc:
        return fail(str(exc), status=exc.status)
    emit(result)
    return 0


## Parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cloudlab",
        description="CloudLab Portal API client. Zero third-party dependencies.",
    )
    parser.add_argument("--account", help="use this account for this invocation only")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout (s)")
    sub = parser.add_subparsers(dest="group", required=True)

    p = sub.add_parser("account", help="manage portal identities")
    ap = p.add_subparsers(dest="account_action", required=True)

    a = ap.add_parser("add", help="add an account")
    a.add_argument("name")
    a.add_argument("--portal-url", default="https://boss.emulab.net:43794")
    a.add_argument("--token", help="token; omit to read from stdin")
    a.add_argument("--note", default="")

    ap.add_parser("list", help="list accounts (tokens masked)")
    a = ap.add_parser("set", help="select the account used by later commands")
    a.add_argument("name")
    ap.add_parser("current", help="show the selected account")
    a = ap.add_parser("remove", help="remove an account")
    a.add_argument("name")
    a = ap.add_parser("verify", help="call /version to validate the token")
    a.add_argument("--account")

    p = sub.add_parser("exp", help="experiments")
    ep = p.add_subparsers(dest="exp_action", required=True)

    a = ep.add_parser("list", help="list experiments")
    a.add_argument("--project")

    a = ep.add_parser("create", help="create an experiment")
    a.add_argument("--name", required=True)
    a.add_argument("--project", required=True)
    a.add_argument("--profile-name", required=True)
    a.add_argument("--profile-project", required=True)
    a.add_argument("--duration", type=int, default=1, help="hours (default 1)")
    a.add_argument("--bindings", help="JSON object of profile bindings")
    a.add_argument("--refspec")
    a.add_argument("--sshpubkey")
    a.add_argument("--wait", action="store_true", help="poll until ready or failed")
    a.add_argument("--max-wait", type=float, default=900.0)
    a.add_argument("--initial-delay", type=float, default=10.0)
    a.add_argument("--max-delay", type=float, default=60.0)

    a = ep.add_parser("show", help="show an experiment and its nodes")
    a.add_argument("experiment", help="UUID or project,name")
    a = ep.add_parser("ssh", help="print SSH targets for all nodes")
    a.add_argument("experiment")
    a = ep.add_parser("extend", help="extend an experiment")
    a.add_argument("experiment")
    a.add_argument("--by", type=int, help="hours to add")
    a.add_argument("--expires-at", help="absolute ISO8601 end time")
    a.add_argument("--reason")
    a = ep.add_parser("terminate", help="terminate an experiment (destructive)")
    a.add_argument("experiment")
    a.add_argument("--yes", action="store_true")

    p = sub.add_parser("profile", help="profiles")
    pp = p.add_subparsers(dest="profile_action", required=True)
    pp.add_parser("list", help="list profiles")
    a = pp.add_parser("get", help="get a profile")
    a.add_argument("profile", help="UUID or project,name")
    a = pp.add_parser("create", help="create a profile")
    a.add_argument("--name", required=True)
    a.add_argument("--project", required=True)
    a.add_argument("--script", help="path to a geni-lib Python script")
    a.add_argument("--repository-url")
    a.add_argument("--public", action="store_true")

    p = sub.add_parser("resgroup", help="reservation groups")
    rp = p.add_subparsers(dest="resgroup_action", required=True)
    rp.add_parser("list", help="list reservation groups")
    a = rp.add_parser("get", help="get a reservation group")
    a.add_argument("resgroup")
    a = rp.add_parser("search", help="search for a free slot")
    a.add_argument("--project", required=True)
    a.add_argument("--duration", type=int)
    a.add_argument("--nodetypes", help="JSON or @file: [{count,nodetype,urn}]")
    a = rp.add_parser("create", help="create a reservation group")
    a.add_argument("--project", required=True)
    a.add_argument("--reason", required=True)
    a.add_argument("--duration", type=int)
    a.add_argument("--start-at")
    a.add_argument("--expires-at")
    a.add_argument("--nodetypes", help="JSON or @file: [{count,nodetype,urn}]")
    a = rp.add_parser("delete", help="delete a reservation group (destructive)")
    a.add_argument("resgroup")
    a.add_argument("--yes", action="store_true")

    p = sub.add_parser("api", help="call any endpoint (escape hatch)")
    p.add_argument("method", choices=["GET", "POST", "PUT", "PATCH", "DELETE"])
    p.add_argument("path", help="e.g. /experiments")
    p.add_argument("--body", help="JSON literal or @file")
    p.add_argument("--elaborate", action="store_true")

    return parser


GROUPS = {
    "account": cmd_account,
    "exp": cmd_exp,
    "profile": cmd_profile,
    "resgroup": cmd_resgroup,
    "api": cmd_api,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = GROUPS[args.group]
    try:
        return handler(args, parser)
    except UsageError as exc:
        return fail(str(exc), code=2)
    except CloudLabError as exc:
        return fail(str(exc), status=exc.status)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
