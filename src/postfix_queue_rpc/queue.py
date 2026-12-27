import json
import re
import subprocess

QUEUE_ID_RE = re.compile(r"^[A-Za-z0-9]+$")


class QueueError(RuntimeError):
    """Raised when running Postfix queue commands fails or returns malformed output."""


def validate_queue_ids(queue_ids: list[str]) -> list[str]:
    """Validates and deduplicates Postfix queue IDs in submission order."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for queue_id in queue_ids:
        if not isinstance(queue_id, str) or not QUEUE_ID_RE.fullmatch(queue_id):
            raise ValueError(f"invalid queue id: {queue_id!r}")
        if queue_id not in seen:
            seen.add(queue_id)
            cleaned.append(queue_id)
    return cleaned


class PostfixQueue:
    """Runs postqueue and postsuper via an optional command prefix without a shell."""

    def __init__(
        self,
        exec_prefix: list[str] | tuple[str, ...] | None = None,
        timeout: float = 60.0,
    ):
        self._prefix = list(exec_prefix or ())
        self._timeout = timeout

    def _run(self, argv: list[str], stdin: str | None = None) -> str:
        try:
            done = subprocess.run(
                self._prefix + argv,
                input=stdin,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                check=True,
            )
        except subprocess.CalledProcessError as exc:
            detail = (exc.stderr or exc.stdout or str(exc)).strip()
            raise QueueError(f"command failed ({exc.returncode}): {detail}") from exc
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise QueueError(f"command error: {exc}") from exc
        return done.stdout

    def list_queue(self, sender: str | None = None, queue_name: str | None = None) -> list[dict]:
        out = self._run(["postqueue", "-j"])
        entries: list[dict] = []
        sender_lower = sender.lower() if sender is not None else None
        for line in out.splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as exc:
                raise QueueError(f"invalid postqueue JSON output: {exc}") from exc
            if sender_lower is not None and entry.get("sender", "").lower() != sender_lower:
                continue
            if queue_name is not None and entry.get("queue_name") != queue_name:
                continue
            entries.append(entry)
        return entries

    def _postsuper(self, flag: str, queue_ids: list[str]) -> int:
        valid = validate_queue_ids(queue_ids)
        if not valid:
            return 0
        self._run(["postsuper", flag, "-"], stdin="\n".join(valid) + "\n")
        return len(valid)

    def hold(self, queue_ids: list[str]) -> int:
        return self._postsuper("-h", queue_ids)

    def release(self, queue_ids: list[str]) -> int:
        valid = validate_queue_ids(queue_ids)
        if not valid:
            return 0
        # postsuper -H leaves released messages deferred until postqueue -i nudges delivery.
        self._run(["postsuper", "-H", "-"], stdin="\n".join(valid) + "\n")
        for queue_id in valid:
            self._run(["postqueue", "-i", queue_id])
        return len(valid)

    def delete(self, queue_ids: list[str]) -> int:
        return self._postsuper("-d", queue_ids)

    def flush(self, queue_ids: list[str]) -> int:
        valid = validate_queue_ids(queue_ids)
        for queue_id in valid:
            self._run(["postqueue", "-i", queue_id])
        return len(valid)

    def ping(self) -> None:
        self._run(["postqueue", "-p"])
