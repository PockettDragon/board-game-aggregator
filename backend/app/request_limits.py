from collections import OrderedDict
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_WRITE_BYTES = 64 * 1024
MAX_AUTH_HEADER_LENGTH = 8192
USER_RATE = 120
GAME_WRITE_RATE = 20
OPERATOR_RATE = 60
DENIED_RATE = 60


class RequestRates:
    def __init__(self) -> None:
        self.buckets: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()
        self.lock = Lock()

    def check(self, operation: str, identity: str, limit: int) -> None:
        now = monotonic()
        key = operation, identity
        with self.lock:
            expires, count = self.buckets.get(key, (0.0, 0))
            if expires <= now:
                expires, count = now + 60, 0
            if count >= limit:
                raise HTTPException(
                    429, "Слишком много запросов. Повторите позже", headers={"Retry-After": str(ceil(expires - now))}
                )
            self.buckets[key] = (expires, count + 1)
            self.buckets.move_to_end(key)
            if len(self.buckets) > 4096:
                self.buckets.popitem(last=False)

    def reset(self) -> None:
        with self.lock:
            self.buckets.clear()


rates = RequestRates()


def client_address(request: Request) -> str:
    # ASGI server may resolve a forwarded address only from an explicitly trusted proxy.
    return request.client.host if request.client else "unknown"


class ApiRequestLimits:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return

        async def send_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend(
                    [
                        (b"cache-control", b"no-store"),
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"no-referrer"),
                    ]
                )
            await send(message)

        if scope["method"] not in {"POST", "PUT", "PATCH", "DELETE"}:
            await self.app(scope, receive, send_headers)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_WRITE_BYTES:
                await JSONResponse({"detail": "Тело запроса слишком большое"}, status_code=413)(
                    scope, receive, send_headers
                )
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        consumed = False

        async def receive_body() -> Message:
            nonlocal consumed
            if consumed:
                return await receive()
            consumed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, receive_body, send_headers)
