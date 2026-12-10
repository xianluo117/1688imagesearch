from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from image_search.errors import AuthenticationError, ProtocolError

from .auth import require_api_key
from .config import Settings
from .cookie_store import CookieStore
from .database import Database, ProductTaskRecord, UploadTaskRecord
from .account_deletion import AccountDeletingError
from .response_encoding import JsonCharsetMiddleware
from .schemas import (
    CookieUploadResponse,
    DetailedHealthResponse,
    HealthResponse,
    ProductTaskCreate,
    ProductTaskCreated,
    ProductTaskStatusResponse,
    UploadTaskCreate,
    UploadTaskCreated,
    UploadTaskStatusResponse,
)
from .worker import TaskCleanupService
from .queue_scheduler import UnifiedQueueScheduler
from .queue_store import IdempotencyConflict, QueueNotAccepting
from .console_page import CONSOLE_PAGE
from .console_cookie_cors import ConsoleCookieCors
from .dingtalk import DingTalkNotifier
from .queue_api import router as queue_router, scheduler_status
from .queue_page import QUEUE_PAGE
from .product_test import router as product_test_router
from .account_periodic_test import AccountPeriodicTestService, router as periodic_test_router
from .keys_api import router as keys_router, load_sku_keys
from .settings_api import router as settings_router, load_settings
from .sku_http import idempotency_key
from .sku import _authorize, router as sku_router
from .sku_service import ProductSkuService
from .sku_v2 import router as sku_v2_router
from .workspace_auth import WorkspacePageGate, WorkspaceSessions, router as workspace_auth_router


def _error_payload(code: str | None, message: str | None) -> dict[str, str]:
    return {
        "code": code or "UNKNOWN_ERROR",
        "message": message or "任务执行失败",
    }


def _upload_task_response(task: UploadTaskRecord, scheduler: dict) -> UploadTaskStatusResponse:
    result = None
    if task.status == "succeeded" and task.image_id and task.search_page_url:
        result = {"image_id": task.image_id, "search_page_url": task.search_page_url}
    error = _error_payload(task.error_code, task.error_message) if task.status in {"failed", "cancelled"} else None
    return UploadTaskStatusResponse(
        task_id=task.task_id,
        status=task.status,
        created_at=task.created_at,
        updated_at=task.updated_at,
        started_at=task.started_at,
        finished_at=task.finished_at,
        result=result,
        error=error,
        scheduler=scheduler,
        cancel_requested=task.cancel_requested,
    )


def _product_task_response(task: ProductTaskRecord, scheduler: dict) -> ProductTaskStatusResponse:
    error = _error_payload(task.error_code, task.error_message) if task.status in {"failed", "cancelled"} else None
    return ProductTaskStatusResponse(
        task_id=task.task_id,
        upload_task_id=task.upload_task_id,
        status=task.status,
        created_at=task.created_at,
        updated_at=task.updated_at,
        started_at=task.started_at,
        finished_at=task.finished_at,
        result=task.result,
        error=error,
        scheduler=scheduler,
        cancel_requested=task.cancel_requested,
    )


def _raise_product_creation_error(code: str) -> None:
    definitions = {
        "UPLOAD_TASK_NOT_FOUND": (status.HTTP_404_NOT_FOUND, "上传任务不存在"),
        "UPLOAD_TASK_NOT_READY": (status.HTTP_409_CONFLICT, "上传任务尚未成功"),
        "UPLOAD_TASK_CANCELLED": (status.HTTP_409_CONFLICT, "上传任务已取消"),
        "UPLOAD_TASK_FAILED": (status.HTTP_409_CONFLICT, "上传任务已失败"),
        "QUEUE_FULL": (status.HTTP_429_TOO_MANY_REQUESTS, "任务队列已满"),
        "ACCOUNT_UNAVAILABLE": (status.HTTP_503_SERVICE_UNAVAILABLE, "指定账号不可用"),
        "COOKIE_UNAVAILABLE": (status.HTTP_503_SERVICE_UNAVAILABLE, "指定账号没有可用 Cookie"),
    }
    status_code, message = definitions[code]
    raise HTTPException(status_code=status_code, detail={"code": code, "message": message})


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or Settings.from_env()
    database = Database(resolved.database_path, sku_policies=resolved.sku_policies)
    cookie_store = CookieStore(database, resolved.cookie_encryption_key)
    notifier = DingTalkNotifier(database)
    scheduler = UnifiedQueueScheduler(database, cookie_store, resolved)
    cleanup_service = TaskCleanupService(database, resolved)
    periodic_test_service = AccountPeriodicTestService(database, cookie_store, resolved)
    sku_service = ProductSkuService(cookie_store, resolved, scheduler)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        await database.initialize()
        await load_settings(_app)
        await load_sku_keys(_app)
        await notifier.start()
        await scheduler.start()
        await cleanup_service.start()
        await periodic_test_service.start()
        try:
            yield
        finally:
            await periodic_test_service.stop()
            await scheduler.stop()
            await cleanup_service.stop()
            await notifier.stop()

    app = FastAPI(
        title="1688 Two-stage Image Search API",
        version="2.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(JsonCharsetMiddleware)
    if resolved.console_cookie_upload:
        app.add_middleware(ConsoleCookieCors)
    app.add_middleware(WorkspacePageGate)
    app.state.workspace_sessions = WorkspaceSessions()
    app.include_router(workspace_auth_router)
    app.state.settings = resolved
    app.state.database = database
    app.state.cookie_store = cookie_store
    app.state.scheduler = scheduler
    app.state.sku_service = sku_service
    app.state.dingtalk = notifier
    app.include_router(sku_router)
    app.include_router(sku_v2_router)
    app.include_router(queue_router)
    app.include_router(product_test_router)
    app.include_router(periodic_test_router)
    app.state.periodic_test_service = periodic_test_service
    app.include_router(settings_router)
    app.include_router(keys_router)

    @app.exception_handler(AccountDeletingError)
    async def account_deleting(_request: Request, exc: AccountDeletingError):
        return JSONResponse(status_code=409, content={"detail": {
            "code": "ACCOUNT_DELETING", "message": str(exc),
        }})

    @app.exception_handler(IdempotencyConflict)
    async def idempotency_conflict(_request: Request, _exc: IdempotencyConflict):
        return JSONResponse(status_code=409, content={"detail": {
            "code": "IDEMPOTENCY_CONFLICT", "message": "幂等键已用于不同参数",
        }})

    @app.exception_handler(QueueNotAccepting)
    async def queue_stopping(_request: Request, _exc: QueueNotAccepting):
        return JSONResponse(status_code=503, content={"detail": {
            "code": "QUEUE_STOPPING", "message": "任务队列正在停止",
        }})

    @app.exception_handler(ProtocolError)
    async def protocol_error_handler(_request: Request, exc: ProtocolError) -> JSONResponse:
        code = "COOKIE_INVALID" if isinstance(exc, AuthenticationError) else "INVALID_REQUEST"
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": {"code": code, "message": str(exc)}},
        )

    @app.get("/", include_in_schema=False)
    async def workspace_root() -> RedirectResponse:
        return RedirectResponse(url="/queue")

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/queue", response_class=HTMLResponse, include_in_schema=False)
    async def queue_page() -> HTMLResponse:
        return HTMLResponse(QUEUE_PAGE)

    @app.get("/console", response_class=HTMLResponse, include_in_schema=False)
    async def console_page() -> HTMLResponse:
        return HTMLResponse(CONSOLE_PAGE)

    @app.get("/api/v1/console/config", dependencies=[Depends(_authorize)])
    async def console_config() -> dict[str, object]:
        config = await notifier.get_config()
        return {"configured": config is not None, "updated_at": config.updated_at if config else None}

    @app.put("/api/v1/console/config", dependencies=[Depends(_authorize)])
    async def save_console_config(
        body: dict[str, str],
    ) -> dict[str, object]:
        config = await notifier.save_config(body["access_token"], body["secret"])
        return {"configured": True, "updated_at": config.updated_at}

    @app.post("/api/v1/console/test-dingtalk", dependencies=[Depends(_authorize)])
    async def test_dingtalk(
        body: dict[str, str],
    ) -> dict[str, object]:
        await notifier.send_text(body["content"])
        return {"sent": True}

    @app.get("/api/v1/console/alerts", dependencies=[Depends(_authorize)])
    async def console_alerts() -> dict[str, object]:
        now = __import__("time").time()
        alerts = await database.list_alert_events()
        return {"configured": await notifier.get_config() is not None, "alerts": alerts, "now": now}

    @app.get("/api/v1/health", response_model=DetailedHealthResponse)
    async def detailed_health(
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> DetailedHealthResponse:
        require_api_key(x_api_key, resolved.search_api_key, scope="搜索")
        return DetailedHealthResponse(
            status="ok",
            cookie=await cookie_store.status(),
            upload_workers=0,
            product_workers=0,
            global_workers=resolved.global_worker_count,
            queue=await scheduler.snapshot(),
            upload_tasks=await database.upload_task_counts(),
            product_tasks=await database.product_task_counts(),
        )

    @app.post("/api/v1/cookies", response_model=CookieUploadResponse)
    async def upload_cookies(
        request: Request,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> CookieUploadResponse:
        require_api_key(x_api_key, resolved.cookie_upload_api_key, scope="Cookie 上传")
        try:
            payload: Any = await request.json()
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "INVALID_JSON", "message": "请求体不是有效 JSON"},
            ) from exc
        account_id = request.query_params.get("account_id", "default").strip() or "default"
        metadata = await cookie_store.save(payload, account_id=account_id)
        metadata["account_id"] = account_id
        return CookieUploadResponse(status="updated", **metadata)

    @app.post("/api/v1/accounts/sync")
    async def sync_account(request: Request, x_api_key: str | None = Header(default=None, alias="X-API-Key")):
        require_api_key(x_api_key, resolved.cookie_upload_api_key, scope="Cookie 上传")
        body = await request.json()
        if not body.get("account_id") or body.get("login_confirmed") is not True or not body.get("identity_source"):
            raise HTTPException(400, detail={"code": "LOGIN_NOT_CONFIRMED", "message": "缺少已确认的账号身份或登录状态"})
        metadata = await cookie_store.save(
            body["cookie_payload"], account_id=body["account_id"],
            display_name=body.get("display_name"), confirmed_login=True,
            user_agent=body.get("user_agent"),
        )
        return {"status": "updated", "account_id": body["account_id"], **metadata}

    @app.post("/api/v1/accounts/risk")
    async def report_account_risk(request: Request, x_api_key: str | None = Header(default=None, alias="X-API-Key")):
        require_api_key(x_api_key, resolved.cookie_upload_api_key, scope="Cookie 上传")
        body = await request.json()
        if not body.get("account_id"):
            raise HTTPException(400, detail="缺少账号身份")
        await database.pause_account(body["account_id"], "RISK_CONTROL")
        return {"status": "paused", "account_id": body["account_id"]}

    @app.post(
        "/api/v1/upload-tasks",
        response_model=UploadTaskCreated,
        status_code=status.HTTP_202_ACCEPTED,
    )
    async def create_upload_task(
        body: UploadTaskCreate,
        request: Request,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> UploadTaskCreated:
        require_api_key(x_api_key, resolved.search_api_key, scope="搜索")
        task_id, error = await database._enqueue(
            "upload", {"image_url": str(body.image_url)},
            max_active=resolved.max_queued_tasks,
            idempotency_key=idempotency_key(request),
            account_id=request.query_params.get("account_id"),
        )
        if task_id is None:
            raise HTTPException(
                status_code=503 if error == "ACCOUNT_UNAVAILABLE" else 429,
                detail={"code": error, "message": "没有可用账号" if error == "ACCOUNT_UNAVAILABLE" else "任务队列已满"},
            )
        task = await database.get_upload_task(task_id)
        return UploadTaskCreated(task_id=task_id, status=task.status)

    @app.get("/api/v1/upload-tasks/{task_id}", response_model=UploadTaskStatusResponse)
    async def get_upload_task(
        task_id: str,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> UploadTaskStatusResponse:
        require_api_key(x_api_key, resolved.search_api_key, scope="搜索")
        task = await database.get_upload_task(task_id)
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "UPLOAD_TASK_NOT_FOUND", "message": "上传任务不存在"},
            )
        return _upload_task_response(task, await scheduler_status(database))

    @app.delete("/api/v1/upload-tasks/{task_id}", response_model=UploadTaskStatusResponse)
    async def cancel_upload_task(
        task_id: str,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> UploadTaskStatusResponse:
        require_api_key(x_api_key, resolved.search_api_key, scope="搜索")
        task = await database.cancel_upload_task(task_id)
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "UPLOAD_TASK_NOT_FOUND", "message": "上传任务不存在"},
            )
        return _upload_task_response(task, await scheduler_status(database))

    @app.post(
        "/api/v1/product-tasks",
        response_model=ProductTaskCreated,
        status_code=status.HTTP_202_ACCEPTED,
    )
    async def create_product_task(
        body: ProductTaskCreate,
        request: Request,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> ProductTaskCreated:
        require_api_key(x_api_key, resolved.search_api_key, scope="搜索")
        task_id, error_code = await database.create_product_task(
            body.upload_task_id,
            limit=body.limit,
            max_active=resolved.max_queued_tasks,
            idempotency_key=idempotency_key(request),
            account_id=request.query_params.get("account_id"),
        )
        if error_code is not None:
            _raise_product_creation_error(error_code)
        assert task_id is not None
        task = await database.get_product_task(task_id)
        return ProductTaskCreated(
            task_id=task_id,
            upload_task_id=body.upload_task_id,
            status=task.status,
        )

    @app.get("/api/v1/product-tasks/{task_id}", response_model=ProductTaskStatusResponse)
    async def get_product_task(
        task_id: str,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> ProductTaskStatusResponse:
        require_api_key(x_api_key, resolved.search_api_key, scope="搜索")
        task = await database.get_product_task(task_id)
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PRODUCT_TASK_NOT_FOUND", "message": "商品任务不存在"},
            )
        return _product_task_response(task, await scheduler_status(database))

    @app.delete("/api/v1/product-tasks/{task_id}", response_model=ProductTaskStatusResponse)
    async def cancel_product_task(
        task_id: str,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> ProductTaskStatusResponse:
        require_api_key(x_api_key, resolved.search_api_key, scope="搜索")
        task = await database.cancel_product_task(task_id)
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PRODUCT_TASK_NOT_FOUND", "message": "商品任务不存在"},
            )
        return _product_task_response(task, await scheduler_status(database))

    return app
