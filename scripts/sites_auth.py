"""Authentication orchestration for the Sites Skill CLI.

Implements the device-login flow, token cache reads, and automatic access-token
refresh against the Sites Skill Gateway. Tokens are saved to the local cache and
are never written to stdout/stderr.
"""

import time
import webbrowser

from sites_http import gateway_call
from sites_state import AuthState
from sites_util import SkillError, iso_to_epoch, login_retry_command, now_epoch

ACCESS_SKEW_SEC = 60
DEFAULT_LOGIN_TIMEOUT_SEC = 300


def ensure_access_token(state, base_url):
    """Return a valid access token, refreshing automatically when needed."""
    expires_at = iso_to_epoch(state.access_token_expires_at)
    if state.access_token and expires_at - ACCESS_SKEW_SEC > now_epoch():
        return state.access_token
    if state.refresh_token:
        return refresh_access_token(state, base_url)
    raise SkillError(
        "AUTH_REQUIRED",
        "Login required for Sites Skill.",
        retry_command=login_retry_command(),
    )


def refresh_access_token(state, base_url):
    try:
        data = gateway_call(
            "POST", base_url, "/v1/auth/refresh", body={"refresh_token": state.refresh_token}
        )
    except SkillError as exc:
        if exc.code in ("REFRESH_FAILED", "AUTH_REQUIRED", "TOKEN_EXPIRED"):
            state.clear_tokens()
            raise SkillError(
                "REFRESH_FAILED",
                "Session expired. Please log in again.",
                retry_command=login_retry_command(),
            )
        raise
    _save_token_set(state, base_url, data)
    return data["access_token"]


def authorized_call(state, base_url, method, path, body=None, query=None, timeout=None):
    """Call a /v1/sites endpoint with auto-refresh and a single retry on expiry."""
    kwargs = {"body": body, "query": query}
    if timeout is not None:
        kwargs["timeout"] = timeout
    token = ensure_access_token(state, base_url)
    try:
        return gateway_call(method, base_url, path, token=token, **kwargs)
    except SkillError as exc:
        if exc.code in ("TOKEN_EXPIRED", "AUTH_REQUIRED") and state.refresh_token:
            token = refresh_access_token(state, base_url)
            return gateway_call(method, base_url, path, token=token, **kwargs)
        if exc.code in ("AUTH_REQUIRED", "TOKEN_EXPIRED") and "retry_command" not in exc.extra:
            exc.extra["retry_command"] = login_retry_command()
        raise


def login(state, base_url, open_browser=True, timeout=DEFAULT_LOGIN_TIMEOUT_SEC, session_id=None):
    """Run the device-login flow and persist the resulting tokens."""
    if session_id:
        session = {"session_id": session_id, "interval": 3, "expires_at": None, "login_url": None}
    else:
        session = gateway_call("POST", base_url, "/v1/auth/device/start", body={"device": _device_label()})
        login_url = session.get("login_url")
        if open_browser and login_url:
            try:
                webbrowser.open(login_url)
            except Exception:  # noqa: BLE001 - headless environments are expected
                pass

    interval = max(1, int(session.get("interval") or 3))
    deadline = now_epoch() + timeout
    session_expiry = iso_to_epoch(session.get("expires_at")) if session.get("expires_at") else 0
    if session_expiry:
        deadline = min(deadline, session_expiry)

    while now_epoch() < deadline:
        data = gateway_call(
            "POST", base_url, "/v1/auth/device/poll", body={"session_id": session["session_id"]}
        )
        if data.get("status") == "authorized":
            user = _save_token_set(state, base_url, data)
            return {
                "status": "logged_in",
                "user": _safe_user(user),
                "access_token_expires_at": state.access_token_expires_at,
            }
        time.sleep(interval)

    raise SkillError(
        "AUTH_REQUIRED",
        "Login was not completed in time.",
        login_url=session.get("login_url"),
        session_id=session["session_id"],
        retry_command=login_retry_command() + f" --session-id {session['session_id']}",
    )


def auth_status(state, base_url):
    """Verify the current session against /v1/auth/me without exposing tokens."""
    data = authorized_call(state, base_url, "GET", "/v1/auth/me")
    return {
        "status": "logged_in",
        "user": _safe_user(data.get("user", {})),
        "scopes": data.get("scopes", []),
        "access_token_expires_at": state.access_token_expires_at,
    }


def logout(state, base_url):
    refresh_token = state.refresh_token
    if refresh_token:
        try:
            gateway_call("POST", base_url, "/v1/auth/logout", body={"refresh_token": refresh_token})
        except SkillError:
            pass  # Best-effort server revoke; always clear the local cache.
    state.clear_tokens()
    return {"status": "logged_out"}


# -- internals -------------------------------------------------------------


def _save_token_set(state, base_url, data):
    now = now_epoch()
    user = data.get("user", {})
    state.set_tokens(
        api_base_url=base_url,
        user=_safe_user(user),
        access_token=data["access_token"],
        access_token_expires_at=_iso(now + float(data.get("expires_in", 0))),
        refresh_token=data["refresh_token"],
        refresh_token_expires_at=_iso(now + float(data.get("refresh_expires_in", 0))),
    )
    return user


def _safe_user(user):
    if not isinstance(user, dict):
        return {}
    return {
        "subject": user.get("subject"),
        "email": user.get("email"),
        "name": user.get("name"),
    }


def _iso(epoch):
    from sites_util import epoch_to_iso

    return epoch_to_iso(epoch)


def _device_label():
    import platform

    try:
        return platform.node() or "sites-skill"
    except Exception:  # noqa: BLE001
        return "sites-skill"


# Convenience for callers that only need a fresh state.
def load_state():
    return AuthState.load()
