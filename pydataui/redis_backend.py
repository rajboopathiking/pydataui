"""Optional distributed Redis backends for sessions, auth, ISR/image cache, and WebSocket pub/sub."""
from __future__ import annotations

import base64
import json
import threading
import time
from dataclasses import asdict
from typing import Any, Dict, Optional, Tuple

from .auth.models import APIKey, User
from .exceptions import ConcurrencyError
from .storage import BaseAuthStore, BaseSessionStore


def open_redis_client(url_or_client: Any) -> Any:
    """Return a Redis client from a ``redis://`` URL or pass through an existing client instance."""
    if not isinstance(url_or_client, str):
        return url_or_client
    try:
        import redis
    except ImportError as exc:
        raise ImportError(
            "Redis storage/cache requires the 'redis' package. Install it with: pip install 'pydataui[redis]'"
        ) from exc
    return redis.Redis.from_url(url_or_client, decode_responses=False)


def _decode_bytes(val: Any) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, (bytes, bytearray)):
        return val.decode("utf-8")
    return str(val)


def _decode_raw_bytes(val: Any) -> Optional[bytes]:
    if val is None:
        return None
    if isinstance(val, (bytes, bytearray)):
        return bytes(val)
    return str(val).encode("utf-8")


class RedisSessionStore(BaseSessionStore):
    """Distributed session store backed by Redis with optimistic version checks and TTL."""

    def __init__(self, url_or_client: Any, *, prefix: str = "pdu", ttl_seconds: int = 86400) -> None:
        self.client = open_redis_client(url_or_client)
        self.prefix = prefix.rstrip(":")
        self.ttl_seconds = max(60, int(ttl_seconds))
        self._lock = threading.RLock()

    def _key(self, session_id: str) -> str:
        return f"{self.prefix}:sess:{session_id}"

    def get(self, session_id: str) -> Optional[Dict[str, Any]]:
        raw = _decode_bytes(self.client.get(self._key(session_id)))
        if not raw:
            return None
        try:
            doc = json.loads(raw)
        except Exception:
            return None
        payload = dict(doc.get("payload") or {})
        payload["_version"] = int(doc.get("version") or 1)
        return payload

    def save(
        self,
        session_id: str,
        payload: Dict[str, Any],
        last_accessed: float,
        expected_version: Optional[int] = None,
    ) -> int:
        key = self._key(session_id)
        with self._lock:
            existing_raw = _decode_bytes(self.client.get(key))
            existing_ver = 0
            if existing_raw:
                try:
                    existing_ver = int(json.loads(existing_raw).get("version") or 1)
                except Exception:
                    existing_ver = 1
            if expected_version is not None and existing_ver and existing_ver != expected_version:
                raise ConcurrencyError(
                    f"Concurrent update conflict for session '{session_id}': "
                    f"expected version {expected_version}, found {existing_ver}."
                )
            new_ver = (existing_ver + 1) if existing_ver else 1
            clean_payload = {k: v for k, v in payload.items() if k != "_version"}
            encoded = json.dumps(
                {"payload": clean_payload, "last_accessed": float(last_accessed), "version": new_ver},
                default=str,
            )
            self.client.setex(key, self.ttl_seconds, encoded)
            return new_ver

    def touch(self, session_id: str, last_accessed: float) -> None:
        key = self._key(session_id)
        raw = _decode_bytes(self.client.get(key))
        if not raw:
            return
        try:
            doc = json.loads(raw)
            doc["last_accessed"] = float(last_accessed)
            self.client.setex(key, self.ttl_seconds, json.dumps(doc, default=str))
        except Exception:
            pass

    def delete(self, session_id: str) -> None:
        self.client.delete(self._key(session_id))

    def cleanup_expired(self, max_age: int) -> int:
        # Redis keys expire automatically via TTL.
        return 0


class RedisAuthStore(BaseAuthStore):
    """Distributed auth, API key, JWT revocation, and brute-force lockout store backed by Redis."""

    def __init__(self, url_or_client: Any, *, prefix: str = "pdu") -> None:
        self.client = open_redis_client(url_or_client)
        self.prefix = prefix.rstrip(":")
        self._lock = threading.RLock()

    def _h_users(self) -> str:
        return f"{self.prefix}:auth:users"

    def _h_usernames(self) -> str:
        return f"{self.prefix}:auth:usernames"

    def _h_keys(self) -> str:
        return f"{self.prefix}:auth:apikeys"

    def get_user(self, user_id: str) -> Optional[User]:
        raw = _decode_bytes(self.client.hget(self._h_users(), user_id))
        if not raw:
            return None
        return User(**json.loads(raw))

    def get_user_by_username(self, username: str) -> Optional[User]:
        uid = _decode_bytes(self.client.hget(self._h_usernames(), username.lower().strip()))
        return self.get_user(uid) if uid else None

    def save_user(self, user: User) -> None:
        with self._lock:
            self.client.hset(self._h_users(), user.id, json.dumps(asdict(user), default=str))
            self.client.hset(self._h_usernames(), user.username.lower().strip(), user.id)

    def get_all_users(self) -> Dict[str, User]:
        raw_map = self.client.hgetall(self._h_users()) or {}
        out: Dict[str, User] = {}
        for k, v in raw_map.items():
            dk = _decode_bytes(k)
            dv = _decode_bytes(v)
            if dk and dv:
                out[dk] = User(**json.loads(dv))
        return out

    def delete_user(self, user_id: str) -> bool:
        with self._lock:
            user = self.get_user(user_id)
            if not user:
                return False
            self.client.hdel(self._h_users(), user_id)
            self.client.hdel(self._h_usernames(), user.username.lower().strip())
            return True

    def get_api_key(self, digest: str) -> Optional[APIKey]:
        raw = _decode_bytes(self.client.hget(self._h_keys(), digest))
        return APIKey(**json.loads(raw)) if raw else None

    def save_api_key(self, digest: str, key: APIKey) -> None:
        self.client.hset(self._h_keys(), digest, json.dumps(asdict(key), default=str))

    def get_all_api_keys(self) -> Dict[str, APIKey]:
        raw_map = self.client.hgetall(self._h_keys()) or {}
        out: Dict[str, APIKey] = {}
        for k, v in raw_map.items():
            dk = _decode_bytes(k)
            dv = _decode_bytes(v)
            if dk and dv:
                out[dk] = APIKey(**json.loads(dv))
        return out

    def is_token_revoked(self, jti: str) -> bool:
        return bool(self.client.get(f"{self.prefix}:auth:revoked:{jti}"))

    def revoke_token(self, jti: str, exp: float) -> None:
        ttl = max(60, int(float(exp) - time.time()) + 60)
        self.client.setex(f"{self.prefix}:auth:revoked:{jti}", ttl, "1")

    def record_failed_login(
        self,
        key: str,
        window_seconds: int = 900,
        max_attempts: int = 5,
        lockout_seconds: int = 900,
    ) -> Tuple[bool, int]:
        fail_key = f"{self.prefix}:auth:fail:{key}"
        lock_key = f"{self.prefix}:auth:lock:{key}"
        count = int(self.client.incr(fail_key))
        if count == 1:
            self.client.expire(fail_key, max(1, int(window_seconds)))
        if count >= max_attempts:
            ttl = max(1, int(lockout_seconds))
            self.client.setex(lock_key, ttl, "1")
            return True, ttl
        return False, 0

    def is_login_locked(self, key: str) -> Tuple[bool, int]:
        lock_key = f"{self.prefix}:auth:lock:{key}"
        if not self.client.get(lock_key):
            return False, 0
        rem = self.client.ttl(lock_key)
        return True, max(1, int(rem)) if rem and int(rem) > 0 else 1

    def reset_failed_logins(self, key: str) -> None:
        self.client.delete(f"{self.prefix}:auth:fail:{key}")
        self.client.delete(f"{self.prefix}:auth:lock:{key}")


class RedisSharedCache:
    """Shared cross-pod ISR page cache, tag invalidation ledger, and image cache over Redis."""

    def __init__(self, url_or_client: Any, *, prefix: str = "pdu:cache") -> None:
        self.client = open_redis_client(url_or_client)
        self.prefix = prefix.rstrip(":")

    def get_json(self, key: str) -> Optional[Dict[str, Any]]:
        raw = _decode_bytes(self.client.get(f"{self.prefix}:{key}"))
        if not raw:
            return None
        try:
            return json.loads(raw)
        except Exception:
            return None

    def set_json(self, key: str, value: Dict[str, Any], ttl: int = 86400) -> None:
        self.client.setex(f"{self.prefix}:{key}", max(1, int(ttl)), json.dumps(value, default=str))

    def delete(self, key: str) -> bool:
        return bool(self.client.delete(f"{self.prefix}:{key}"))

    def get_image(self, disk_key: str) -> Optional[Tuple[bytes, str, str]]:
        doc = self.get_json(f"img:{disk_key}")
        if not doc or "b64" not in doc:
            return None
        try:
            payload = base64.b64decode(doc["b64"])
            return payload, str(doc.get("mime") or "image/webp"), str(doc.get("etag") or "")
        except Exception:
            return None

    def set_image(self, disk_key: str, payload: bytes, mime: str, etag: str, ttl: int = 86400 * 7) -> None:
        self.set_json(
            f"img:{disk_key}",
            {"b64": base64.b64encode(payload).decode("ascii"), "mime": mime, "etag": etag},
            ttl=ttl,
        )
