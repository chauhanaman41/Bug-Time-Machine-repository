"""Pure ASGI FastAPI integration middleware and static route tagger (Doc 10 §6).

Never uses BaseHTTPMiddleware, never reads/buffers/logs request bodies, path, query,
headers, or cookies. Propagates exceptions and asyncio.CancelledError unchanged.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, MutableMapping
from typing import Any

from btm.sdk.client import BTMSDKClient

Scope = MutableMapping[str, Any]
Message = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

_OP_ID_SCOPE_KEY = "btm.operation_id"
_STATUS_SCOPE_KEY = "btm.http_status"


class BTMASGIMiddleware:
    """Pure ASGI lifecycle observer honoring zero-body-read and fail-open invariants."""

    def __init__(self, app: ASGIApp, client: BTMSDKClient) -> None:
        self.app = app
        self.client = client

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        _corr, token = self.client.start_operation()
        status_code: int | None = None
        completed_response = False

        async def _observe_send(message: Message) -> None:
            nonlocal status_code, completed_response
            if message.get("type") == "http.response.start":
                raw_status = message.get("status")
                if type(raw_status) is int:
                    status_code = raw_status
                    scope[_STATUS_SCOPE_KEY] = raw_status
            elif message.get("type") == "http.response.body" and not message.get(
                "more_body", False
            ):
                completed_response = True
            await send(message)

        try:
            # Pass `receive` straight through untouched — zero body interception.
            await self.app(scope, receive, _observe_send)
        except asyncio.CancelledError:
            # Never emit fake OP_END on cancellation.
            raise
        except BaseException as exc:
            op_id = scope.get(_OP_ID_SCOPE_KEY)
            if type(op_id) is int:
                try:
                    self.client.record_failure(operation_id=op_id, exc=exc)
                except Exception:
                    pass
            raise
        else:
            op_id = scope.get(_OP_ID_SCOPE_KEY)
            if completed_response and type(op_id) is int:
                try:
                    if status_code is not None and 400 <= status_code < 500:
                        self.client.record_expected_rejection(operation_id=op_id)
                    elif status_code is not None and status_code < 400:
                        self.client.record_op_end(operation_id=op_id)
                except Exception:
                    pass
        finally:
            self.client.end_operation_context(token)


def install_btm(app: Any, client: BTMSDKClient) -> None:
    """Install BTM pure ASGI middleware idempotently onto a FastAPI app."""
    existing = getattr(app.state, "btm_client", None)
    if existing is client:
        return
    if existing is not None:
        raise ValueError("Conflicting BTM SDK client already installed on app.")
    app.state.btm_client = client
    app.add_middleware(BTMASGIMiddleware, client=client)


def tag_scope_operation(scope: Scope, operation_id: int) -> None:
    """Record a static registered operation_id in the ASGI scope."""
    if type(operation_id) is int and operation_id > 0:
        scope[_OP_ID_SCOPE_KEY] = operation_id


def make_reviewed_route_class(operation_id: int) -> type[Any]:
    """Return an ``APIRoute`` subclass tagging static ``operation_id`` automatically (Doc 10 §6.3)."""
    from fastapi.routing import APIRoute

    class _ReviewedBTMRoute(APIRoute):
        def get_route_handler(self) -> Callable[[Any], Coroutine[Any, Any, Any]]:
            original = super().get_route_handler()

            async def _handler(request: Any) -> Any:
                tag_scope_operation(request.scope, operation_id)
                return await original(request)

            return _handler

    return _ReviewedBTMRoute
