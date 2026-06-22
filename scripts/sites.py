#!/usr/bin/env python3
"""Sites Skill CLI — the single entrypoint an agent calls to drive Sites.

    python3 <skill_dir>/scripts/sites.py <command> [options]

Every invocation prints exactly one JSON object:

    {"ok": true,  "action": "<command>", ...}
    {"ok": false, "action": "<command>", "error": {"code": "...", "message": "..."}}

Stdlib only. Tokens and platform secrets are never printed. See references/ for
full command and error documentation.
"""

import argparse
import base64
import json
import os
import posixpath
import sys
from pathlib import Path

import sites_auth
from sites_state import AuthState
from sites_util import SkillError, emit_error, emit_success


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    action = getattr(args, "action", None)
    if not action:
        parser.print_help(sys.stderr)
        return 2
    try:
        state = AuthState.load()
        data = args.handler(args, state)
        emit_success(action, data)
    except SkillError as exc:
        emit_error(action, exc)
    except BrokenPipeError:
        raise
    except Exception as exc:  # noqa: BLE001 - surface unexpected errors as JSON, not tracebacks
        emit_error(action, SkillError("INTERNAL", str(exc)))


# -- base URL --------------------------------------------------------------


def resolve_base_url(args, state, persist=False):
    # Precedence: explicit flag > env override > cached (paired with tokens) >
    # the gateway URL baked into the skill package (config.json). The bundled
    # default makes the skill zero-config: install and use, no env var needed.
    base_url = (
        args.api_base_url
        or os.environ.get("SITES_SKILL_API_BASE_URL")
        or state.api_base_url
        or bundled_base_url()
    )
    if not base_url:
        raise SkillError(
            "VALIDATION_ERROR",
            "No Sites gateway configured. Set api_base_url in the skill's config.json, "
            "pass --api-base-url, or set SITES_SKILL_API_BASE_URL.",
        )
    base_url = base_url.rstrip("/")
    if persist and state.api_base_url != base_url:
        state.set_api_base_url(base_url)
    return base_url


def bundled_base_url():
    """Gateway URL shipped with the skill in config.json (publisher-set, once)."""
    try:
        cfg_path = Path(__file__).resolve().parent.parent / "config.json"
        if not cfg_path.exists():
            return None
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    url = data.get("api_base_url") if isinstance(data, dict) else None
    if not isinstance(url, str):
        return None
    url = url.strip()
    # Ignore the unfilled placeholder so behaviour is unchanged until published.
    if not url or url.startswith("<") or "REPLACE" in url or "example.com" in url:
        return None
    return url


# -- auth commands ---------------------------------------------------------


def cmd_auth_status(args, state):
    base_url = resolve_base_url(args, state)
    return sites_auth.auth_status(state, base_url)


def cmd_auth_login(args, state):
    base_url = resolve_base_url(args, state, persist=True)
    return sites_auth.login(
        state,
        base_url,
        open_browser=not args.no_browser,
        timeout=args.timeout,
        session_id=args.session_id,
    )


def cmd_auth_logout(args, state):
    base_url = resolve_base_url(args, state)
    return sites_auth.logout(state, base_url)


# -- site commands ---------------------------------------------------------


def cmd_create(args, state):
    base_url = resolve_base_url(args, state)
    body = {"name": args.name}
    if args.template_id:
        body["template_id"] = args.template_id
    if args.workspace_root:
        body["workspace_root"] = args.workspace_root
    if args.app_port:
        body["app_port"] = args.app_port
    if args.ttl_sec:
        body["ttl_sec"] = args.ttl_sec
    if args.public_preview:
        body["public_preview"] = True
    elif args.private_preview:
        body["public_preview"] = False
    return sites_auth.authorized_call(state, base_url, "POST", "/v1/sites", body=body)


def cmd_list(args, state):
    base_url = resolve_base_url(args, state)
    return sites_auth.authorized_call(state, base_url, "GET", "/v1/sites")


def cmd_get(args, state):
    base_url = resolve_base_url(args, state)
    return sites_auth.authorized_call(state, base_url, "GET", f"/v1/sites/{args.site_id}")


def cmd_write_files(args, state):
    base_url = resolve_base_url(args, state)
    files = collect_files(args)
    if not files:
        raise SkillError(
            "VALIDATION_ERROR",
            "No files to write. Use --from-dir <dir> and/or --file <remote>=<local>.",
        )
    return sites_auth.authorized_call(
        state, base_url, "POST", f"/v1/sites/{args.site_id}/files", body={"files": files}
    )


def cmd_run(args, state):
    base_url = resolve_base_url(args, state)
    body = {"command": args.command}
    if args.cwd:
        body["cwd"] = args.cwd
    if args.timeout_ms:
        body["timeout_ms"] = args.timeout_ms
    return sites_auth.authorized_call(
        state, base_url, "POST", f"/v1/sites/{args.site_id}/commands", body=body, timeout=900
    )


def cmd_start_dev(args, state):
    base_url = resolve_base_url(args, state)
    body = {"command": args.command}
    if args.install_command:
        body["install_command"] = args.install_command
    if args.port:
        body["port"] = args.port
    if args.cwd:
        body["cwd"] = args.cwd
    if args.timeout_ms:
        body["timeout_ms"] = args.timeout_ms
    return sites_auth.authorized_call(
        state, base_url, "POST", f"/v1/sites/{args.site_id}/dev", body=body, timeout=900
    )


def cmd_preview(args, state):
    base_url = resolve_base_url(args, state)
    return sites_auth.authorized_call(state, base_url, "GET", f"/v1/sites/{args.site_id}/preview")


def cmd_share(args, state):
    base_url = resolve_base_url(args, state)
    return sites_auth.authorized_call(state, base_url, "GET", f"/v1/sites/{args.site_id}/share")


def cmd_refresh(args, state):
    base_url = resolve_base_url(args, state)
    body = {}
    if args.role:
        body["role"] = args.role
    if args.ttl_sec:
        body["ttl_sec"] = args.ttl_sec
    return sites_auth.authorized_call(
        state, base_url, "POST", f"/v1/sites/{args.site_id}/refresh", body=body
    )


def cmd_delete(args, state):
    base_url = resolve_base_url(args, state)
    if args.confirm != "true":
        raise SkillError(
            "VALIDATION_ERROR",
            "Refusing to delete without explicit confirmation. Pass --confirm true.",
        )
    return sites_auth.authorized_call(
        state, base_url, "DELETE", f"/v1/sites/{args.site_id}", query={"confirm": "true"}
    )


# -- write-files helpers ---------------------------------------------------

MAX_FILE_BYTES = 5 * 1024 * 1024


def collect_files(args):
    collected = {}
    if args.from_dir:
        root = Path(args.from_dir).expanduser()
        if not root.is_dir():
            raise SkillError("VALIDATION_ERROR", f"--from-dir is not a directory: {root}")
        for path in sorted(root.rglob("*")):
            if path.is_file():
                rel = path.relative_to(root).as_posix()
                remote = posixpath.join(args.remote_prefix, rel) if args.remote_prefix else rel
                collected[remote] = read_local_file(path)
    for spec in args.file or []:
        if "=" not in spec:
            raise SkillError("VALIDATION_ERROR", f"--file must be <remote>=<local>, got: {spec}")
        remote, local = spec.split("=", 1)
        remote = remote.strip()
        if not remote:
            raise SkillError("VALIDATION_ERROR", f"--file is missing a remote path: {spec}")
        collected[remote] = read_local_file(Path(local).expanduser())
    return [{"path": remote, **payload} for remote, payload in collected.items()]


def read_local_file(path):
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise SkillError("VALIDATION_ERROR", f"Cannot read local file {path}: {exc}")
    if len(raw) > MAX_FILE_BYTES:
        raise SkillError(
            "VALIDATION_ERROR",
            f"File {path} is {len(raw)} bytes, larger than the {MAX_FILE_BYTES}-byte limit.",
        )
    try:
        return {"content": raw.decode("utf-8"), "encoding": "utf8"}
    except UnicodeDecodeError:
        return {"content": base64.b64encode(raw).decode("ascii"), "encoding": "base64"}


# -- argument parser -------------------------------------------------------


def build_parser():
    parser = argparse.ArgumentParser(prog="sites.py", description="Sites Skill CLI")
    parser.add_argument("--api-base-url", help="Sites gateway base URL (overrides env and cache).")
    sub = parser.add_subparsers(dest="command")

    auth = sub.add_parser("auth", help="Authentication commands").add_subparsers(dest="auth_command")

    p = auth.add_parser("status", help="Check the current login state.")
    p.set_defaults(handler=cmd_auth_status, action="auth status")

    p = auth.add_parser("login", help="Log in via Bytedance SSO device flow.")
    p.add_argument("--no-browser", action="store_true", help="Do not try to open a browser.")
    p.add_argument("--timeout", type=int, default=sites_auth.DEFAULT_LOGIN_TIMEOUT_SEC,
                   help="Seconds to wait for login to complete.")
    p.add_argument("--session-id", help="Resume polling an existing login session.")
    p.set_defaults(handler=cmd_auth_login, action="auth login")

    p = auth.add_parser("logout", help="Revoke the refresh token and clear the local cache.")
    p.set_defaults(handler=cmd_auth_logout, action="auth logout")

    p = sub.add_parser("create", help="Create a site and dev sandbox.")
    p.add_argument("--name", required=True)
    p.add_argument("--template-id")
    p.add_argument("--workspace-root")
    p.add_argument("--app-port", type=int)
    p.add_argument("--ttl-sec", type=int)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--public-preview", action="store_true", help="Browser-friendly public preview (default).")
    group.add_argument("--private-preview", action="store_true", help="Private preview signed with a route token.")
    p.set_defaults(handler=cmd_create, action="create")

    p = sub.add_parser("list", help="List your sites.")
    p.set_defaults(handler=cmd_list, action="list")

    p = sub.add_parser("get", help="Get one site's status and URLs.")
    p.add_argument("--site-id", required=True)
    p.set_defaults(handler=cmd_get, action="get")

    p = sub.add_parser("write-files", help="Write files into the dev workspace.")
    p.add_argument("--site-id", required=True)
    p.add_argument("--from-dir", help="Upload every file under this local directory.")
    p.add_argument("--remote-prefix", help="Remote path prefix for --from-dir uploads.")
    p.add_argument("--file", action="append", metavar="REMOTE=LOCAL",
                   help="Upload one file; repeatable.")
    p.set_defaults(handler=cmd_write_files, action="write-files")

    p = sub.add_parser("run", help="Run a non-interactive command in the dev sandbox.")
    p.add_argument("--site-id", required=True)
    p.add_argument("--command", required=True)
    p.add_argument("--cwd")
    p.add_argument("--timeout-ms", type=int)
    p.set_defaults(handler=cmd_run, action="run")

    p = sub.add_parser("start-dev", help="Start a dev server and return a preview URL.")
    p.add_argument("--site-id", required=True)
    p.add_argument("--command", required=True)
    p.add_argument("--install-command")
    p.add_argument("--port", type=int)
    p.add_argument("--cwd")
    p.add_argument("--timeout-ms", type=int)
    p.set_defaults(handler=cmd_start_dev, action="start-dev")

    p = sub.add_parser("preview", help="Get the current preview URL.")
    p.add_argument("--site-id", required=True)
    p.set_defaults(handler=cmd_preview, action="preview")

    p = sub.add_parser("share", help="Get the current share URL.")
    p.add_argument("--site-id", required=True)
    p.set_defaults(handler=cmd_share, action="share")

    p = sub.add_parser("refresh", help="Refresh the dev sandbox TTL.")
    p.add_argument("--site-id", required=True)
    p.add_argument("--role", choices=["dev", "all"])
    p.add_argument("--ttl-sec", type=int)
    p.set_defaults(handler=cmd_refresh, action="refresh")

    p = sub.add_parser("delete", help="Delete a site. Requires --confirm true.")
    p.add_argument("--site-id", required=True)
    p.add_argument("--confirm", required=True, help="Must be the literal string 'true'.")
    p.set_defaults(handler=cmd_delete, action="delete")

    return parser


if __name__ == "__main__":
    sys.exit(main())
