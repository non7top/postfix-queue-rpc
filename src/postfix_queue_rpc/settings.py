import os
import shlex
from dataclasses import dataclass


def _env_or_file(name: str) -> str | None:
    path = os.environ.get(f"{name}_FILE")
    if path:
        with open(path) as handle:
            return handle.read().strip()
    return os.environ.get(name)


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8010
    unix_socket: str = ""
    exec_prefix: tuple[str, ...] = ()
    auth_token: str = ""
    timeout: float = 60.0

    @classmethod
    def load(cls) -> "Settings":
        prefix_raw = _env_or_file("POSTFIX_EXEC") or ""
        return cls(
            host=_env_or_file("POSTFIX_QUEUE_HOST") or "127.0.0.1",
            port=int(_env_or_file("POSTFIX_QUEUE_PORT") or 8010),
            unix_socket=_env_or_file("POSTFIX_QUEUE_UNIX_SOCKET") or "",
            exec_prefix=tuple(shlex.split(prefix_raw)),
            auth_token=_env_or_file("POSTFIX_QUEUE_TOKEN") or "",
            timeout=float(_env_or_file("POSTFIX_QUEUE_TIMEOUT") or 60.0),
        )
