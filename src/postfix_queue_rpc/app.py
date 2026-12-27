import hmac

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

from postfix_queue_rpc.queue import PostfixQueue, QueueError, validate_queue_ids
from postfix_queue_rpc.settings import Settings


class QueueIdsIn(BaseModel):
    queue_ids: list[str]

    @field_validator("queue_ids")
    @classmethod
    def check_queue_ids(cls, value: list[str]) -> list[str]:
        return validate_queue_ids(value)


def create_app(queue: PostfixQueue, auth_token: str = "") -> FastAPI:
    app = FastAPI(title="postfix-queue-rpc", version="1")

    @app.exception_handler(QueueError)
    async def handle_queue_error(_request: Request, exc: QueueError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    def require_auth(authorization: str = Header(default="")) -> None:
        if not auth_token:
            return
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(token, auth_token):
            raise HTTPException(status_code=401, detail="unauthorized")

    v1 = APIRouter(prefix="/v1", dependencies=[Depends(require_auth)])

    @v1.get("/queue")
    def list_queue(sender: str | None = None, queue_name: str | None = None) -> list[dict]:
        return queue.list_queue(sender=sender, queue_name=queue_name)

    def _apply(action, body: QueueIdsIn) -> dict[str, bool | int]:
        count = action(body.queue_ids)
        return {"changed": count > 0, "count": count}

    @v1.post("/queue/hold")
    def hold_queue(body: QueueIdsIn) -> dict[str, bool | int]:
        return _apply(queue.hold, body)

    @v1.post("/queue/release")
    def release_queue(body: QueueIdsIn) -> dict[str, bool | int]:
        return _apply(queue.release, body)

    @v1.post("/queue/delete")
    def delete_queue(body: QueueIdsIn) -> dict[str, bool | int]:
        return _apply(queue.delete, body)

    @v1.post("/queue/flush")
    def flush_queue(body: QueueIdsIn) -> dict[str, bool | int]:
        return _apply(queue.flush, body)

    @app.get("/health")
    def health() -> JSONResponse:
        try:
            queue.ping()
        except QueueError as exc:
            return JSONResponse(status_code=503, content={"ok": False, "detail": str(exc)})
        return JSONResponse(status_code=200, content={"ok": True})

    app.include_router(v1)
    return app


def from_environment() -> FastAPI:
    settings = Settings.load()
    queue = PostfixQueue(exec_prefix=settings.exec_prefix, timeout=settings.timeout)
    return create_app(queue, auth_token=settings.auth_token)
