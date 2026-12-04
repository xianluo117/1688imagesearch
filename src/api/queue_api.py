"""Authenticated queue observability, operator recovery and asynchronous SKU API."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from .schemas import TaskStatus
from .proxy_test import test_proxy
from .sku import _authorize
from .sku_auth import authorize_sku
from .sku_http import canonical_url, idempotency_key, query_failed
from .sku_schemas import ProductSkuRequest
from .sku_service import SkuServiceError, restore_result, task_location
from .sku_v2_converter import convert_result
from .sku_v2_schemas import ProductSkuResponseV2

router = APIRouter()
operator_router = APIRouter(dependencies=[Depends(_authorize)])


class SchedulerStatus(BaseModel):
    state: str
    reason: str | None
    until: float | None
    updated_at: float
    cooldown_remaining: float


class SkuTaskResponse(BaseModel):
    task_id: str
    account_id: str
    requested_account_id: str | None = None
    attempt_count: int
    attempts: list[dict]
    status: TaskStatus
    cancel_requested: bool
    created_at: float
    updated_at: float
    started_at: float | None
    finished_at: float | None
    query_url: str
    result: ProductSkuResponseV2 | None
    error: dict[str, str] | None
    scheduler: SchedulerStatus


async def scheduler_status(database) -> dict:
    return (await database.queue_snapshot())["scheduler"]


class QueueCancelRequest(BaseModel):
    task_ids: list[str] = Field(min_length=1, max_length=500)


async def queue_task_summary(task_id: str, database) -> dict | None:
    task = await database.get_queue_task(task_id)
    if task is None:
        return None
    return {
        "seq": task.seq,
        "task_id": task.task_id,
        "account_id": task.account_id,
        "requested_account_id": task.payload.get("requested_account_id"),
        "attempt_count": task.payload.get("attempt", 1),
        "attempts": [{key: value for key, value in attempt.items() if key != "result"}
                     for attempt in await database.list_task_attempts(task.task_id)],
        "kind": task.kind,
        "status": task.status,
        "dependency_id": task.dependency_id,
        "cancel_requested": task.cancel_requested,
        "error_code": task.error_code,
        "error_message": task.error_message,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "started_at": task.started_at,
        "finished_at": task.finished_at,
    }


async def sku_task_response(task, database) -> SkuTaskResponse:
    try:
        result = convert_result(restore_result(task.result)) if task.result is not None else None
    except Exception:
        raise query_failed() from None
    return SkuTaskResponse(
        task_id=task.task_id, status=task.status, cancel_requested=task.cancel_requested,
        account_id=task.account_id, attempt_count=task.payload.get("attempt", 1),
        requested_account_id=task.payload.get("requested_account_id"),
        attempts=await database.list_task_attempts(task.task_id),
        created_at=task.created_at, updated_at=task.updated_at, started_at=task.started_at,
        finished_at=task.finished_at, query_url=task_location(task.task_id), result=result,
        error={"code": task.error_code, "message": task.error_message or "任务执行失败"} if task.error_code else None,
        scheduler=await scheduler_status(database),
    )


async def get_sku_task(database, task_id, sku_client=None):
    task = await database.get_queue_task(task_id)
    if task is None or task.kind != "sku" or (sku_client is not None and task.payload.get("sku_client") != sku_client):
        raise HTTPException(404, detail={"code": "SKU_TASK_NOT_FOUND", "message": "SKU 任务不存在"})
    return task


@operator_router.get("/api/v1/accounts")
async def list_accounts(request: Request):
    database = request.app.state.database
    accounts = await database.list_accounts()
    return {
        "periodic_test_url": request.app.state.settings.periodic_test_url,
        "accounts": [{**account, **await database.get_account_state(account["account_id"])} for account in accounts],
    }


@operator_router.delete("/api/v1/accounts/{account_id}")
async def delete_account(account_id: str, request: Request):
    result = await request.app.state.database.delete_account(account_id)
    if result is None:
        raise HTTPException(404, detail="账号不存在")
    return result


class AccountProxyRequest(BaseModel):
    proxy_url: str = ""


class AccountNoteRequest(BaseModel):
    note: str = Field(default="", max_length=500)


class ProxyTestRequest(BaseModel):
    proxy_url: str = ""
    account_id: str | None = None


@operator_router.post("/api/v1/proxy-test")
async def run_proxy_test(body: ProxyTestRequest, request: Request):
    proxy_url = body.proxy_url.strip()
    if proxy_url and not proxy_url.startswith(("http://", "socks5://", "socks5h://")):
        raise HTTPException(400, detail="代理地址须以 http://、socks5:// 或 socks5h:// 开头")
    user_agent = await request.app.state.database.get_account_user_agent(body.account_id)
    return await test_proxy(proxy_url, account_id=body.account_id, user_agent=user_agent)


@operator_router.put("/api/v1/accounts/{account_id}/proxy")
async def save_account_proxy(account_id: str, body: AccountProxyRequest, request: Request):
    proxy_url = body.proxy_url.strip()
    if proxy_url and not proxy_url.startswith(("http://", "socks5://", "socks5h://")):
        raise HTTPException(400, detail="代理地址须以 http://、socks5:// 或 socks5h:// 开头")
    if not await request.app.state.database.set_account_proxy(account_id, proxy_url):
        raise HTTPException(404, detail="账号不存在")
    return {"account_id": account_id, "proxy_url": proxy_url}


@operator_router.put("/api/v1/accounts/{account_id}/note")
async def save_account_note(account_id: str, body: AccountNoteRequest, request: Request):
    note = body.note.strip()
    if not await request.app.state.database.set_account_note(account_id, note):
        raise HTTPException(404, detail="账号不存在或正在删除")
    return {"account_id": account_id, "note": note}


@operator_router.post("/api/v1/accounts/{account_id}/pause")
async def pause_account_manually(account_id: str, request: Request):
    database = request.app.state.database
    if not await database.manual_pause_account(account_id):
        raise HTTPException(404, detail="账号不存在或正在删除")
    return await database.get_account_state(account_id)


@operator_router.post("/api/v1/accounts/{account_id}/resume")
async def resume_account_manually(account_id: str, request: Request):
    database = request.app.state.database
    if not await database.manual_resume_account(account_id):
        raise HTTPException(404, detail="账号不存在或正在删除")
    return await database.get_account_state(account_id)


@router.post("/api/v2/sku-tasks", response_model=SkuTaskResponse, status_code=202)
async def create_sku_task(body: ProductSkuRequest, request: Request, response: Response,
                          sku_client: str | None = Depends(authorize_sku)):
    url, key = canonical_url(body.product_url), idempotency_key(request)
    try:
        task_id = await request.app.state.sku_service.submit(
            url, idempotency_key=key, account_id=body.account_id, sku_client=sku_client,
        )
    except SkuServiceError as exc:
        raise HTTPException(exc.status_code, detail=exc.detail()) from None
    response.headers["Location"] = task_location(task_id)
    database = request.app.state.database
    return await sku_task_response(await get_sku_task(database, task_id, sku_client), database)


@router.get("/api/v2/sku-tasks/{task_id}", response_model=SkuTaskResponse)
async def query_sku_task(task_id: str, request: Request, sku_client: str | None = Depends(authorize_sku)):
    database = request.app.state.database
    return await sku_task_response(await get_sku_task(database, task_id, sku_client), database)


@router.delete("/api/v2/sku-tasks/{task_id}", response_model=SkuTaskResponse)
async def cancel_sku_task(task_id: str, request: Request, sku_client: str | None = Depends(authorize_sku)):
    database = request.app.state.database
    await get_sku_task(database, task_id, sku_client)
    task = await database.cancel_queue_task(task_id)
    if task is None:
        raise HTTPException(404, detail={"code": "SKU_TASK_NOT_FOUND", "message": "SKU 任务不存在"})
    return await sku_task_response(task, database)


@operator_router.get("/api/v1/queue")
async def queue_status(request: Request):
    snapshot = await request.app.state.scheduler.snapshot()
    snapshot["global_workers"] = request.app.state.settings.global_worker_count
    return snapshot


@operator_router.get("/api/v1/queue/tasks")
async def queue_tasks(
    request: Request,
    status: Literal["active", "all"] = Query(default="active"),
):
    statuses = ("queued", "running") if status == "active" else None
    database = request.app.state.database
    tasks = await database.list_queue_tasks(statuses)
    return {"tasks": [await queue_task_summary(task["task_id"], database) for task in tasks]}


@operator_router.get("/api/v1/queue/tasks/{task_id}/details")
async def task_error_details(task_id: str, request: Request):
    database = request.app.state.database
    task = await database.get_queue_task(task_id)
    if task is None:
        raise HTTPException(404, detail="任务不存在")
    attempts = await database.list_task_attempts(task_id, details=True)
    return {"task_id": task_id, "error_code": task.error_code, "error_message": task.error_message,
            "result": task.result, "attempts": attempts,
            "note": None if attempts else "历史任务未记录原始错误"}


@operator_router.post("/api/v1/queue/cancel")
async def cancel_queue_tasks(body: QueueCancelRequest, request: Request):
    database = request.app.state.database
    tasks = []
    for task_id in body.task_ids:
        await database.cancel_queue_task(task_id)
        task = await queue_task_summary(task_id, database)
        tasks.append(task or {"task_id": task_id, "status": "not_found"})
    return {"tasks": tasks}


@operator_router.post("/api/v1/queue/resume")
async def resume_queue(request: Request):
    await request.app.state.scheduler.resume()
    return await queue_status(request)


router.include_router(operator_router)
