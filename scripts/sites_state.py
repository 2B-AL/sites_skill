"""Local token cache for the Sites Skill CLI.

Stores the API base URL, user identity, and access/refresh tokens in a 0600
file at ~/.openclaw/sites-skill/auth.json (override with SITES_SKILL_AUTH_FILE).
Permissions are repaired automatically; if repair fails the CLI refuses to
continue so tokens are never left world-readable.
"""

import json
import os
import stat
import tempfile
from pathlib import Path

from sites_util import SkillError

DEFAULT_AUTH_FILE = Path.home() / ".openclaw" / "sites-skill" / "auth.json"


def auth_file_path():
    override = os.environ.get("SITES_SKILL_AUTH_FILE")
    return Path(override).expanduser() if override else DEFAULT_AUTH_FILE


class AuthState:
    """In-memory view of the token cache with atomic, 0600 persistence."""

    def __init__(self, path, data):
        self.path = path
        self.data = data

    @classmethod
    def load(cls):
        path = auth_file_path()
        if not path.exists():
            return cls(path, {})
        _ensure_secure_permissions(path)
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise SkillError("INTERNAL", f"Cannot read auth file {path}: {exc}")
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            raise SkillError("INTERNAL", f"Auth file {path} is corrupted; run auth login again")
        return cls(path, data)

    # -- accessors ---------------------------------------------------------

    @property
    def api_base_url(self):
        return self.data.get("api_base_url")

    @property
    def access_token(self):
        return self.data.get("access_token")

    @property
    def refresh_token(self):
        return self.data.get("refresh_token")

    @property
    def access_token_expires_at(self):
        return self.data.get("access_token_expires_at")

    @property
    def user(self):
        return self.data.get("user") or {}

    # -- mutations ---------------------------------------------------------

    def set_api_base_url(self, base_url):
        self.data["api_base_url"] = base_url
        self.save()

    def set_tokens(self, *, api_base_url, user, access_token, access_token_expires_at,
                   refresh_token, refresh_token_expires_at):
        self.data.update(
            {
                "api_base_url": api_base_url,
                "user": user,
                "access_token": access_token,
                "access_token_expires_at": access_token_expires_at,
                "refresh_token": refresh_token,
                "refresh_token_expires_at": refresh_token_expires_at,
            }
        )
        self.save()

    def clear_tokens(self):
        for key in (
            "access_token",
            "access_token_expires_at",
            "refresh_token",
            "refresh_token_expires_at",
            "user",
        ):
            self.data.pop(key, None)
        self.save()

    def save(self):
        path = self.path
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".auth-", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(self.data, handle, ensure_ascii=False, indent=2)
                os.chmod(tmp, 0o600)
                os.replace(tmp, path)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        except OSError as exc:
            raise SkillError("INTERNAL", f"Cannot persist auth file {path}: {exc}")


def _ensure_secure_permissions(path):
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            os.chmod(path, 0o600)
            if stat.S_IMODE(path.stat().st_mode) & 0o077:
                raise SkillError(
                    "INTERNAL",
                    f"Auth file {path} has unsafe permissions and could not be repaired",
                )
    except OSError as exc:
        raise SkillError("INTERNAL", f"Cannot inspect auth file {path}: {exc}")
