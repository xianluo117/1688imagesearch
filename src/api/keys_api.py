"""Authenticated API key inspection, verification, and dynamic SKU key management."""
from __future__ import annotations

from dataclasses import replace
import hmac
import re
import time
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field

from .config import ConfigurationError
from .keys_page import KEYS_PAGE
from .sku import _authorize
from .sku_keys import (
    SkuClientKey,
    SkuPolicy,
    generate_api_key,
    mask_secret,
    validate_sku_key_secret,
)


class SkuPolicyInput(BaseModel):
    priority: int = Field(strict=True, ge=0)
    weight: int = Field(strict=True, ge=1)


class SkuKeyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    secret: str | None = None
    priority: int = Field(default=0, strict=True, ge=0)
    weight: int = Field(default=1, strict=True, ge=1)
    enabled: bool = True


class SkuKeyUpdateRequest(BaseModel):
    priority: int | None = Field(default=None, strict=True, ge=0)
    weight: int | None = Field(default=None, strict=True, ge=1)
    enabled: bool | None = None
    rotate: bool = False
    secret: str | None = None


class VerifyUploadKeyRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=512)


def _fernet_for(settings) -> Fernet:
    return Fernet(settings.cookie_encryption_key.encode("ascii"))


def _serialize_client(client: SkuClientKey) -> dict[str, object]:
    return {
        "name": client.name,
        "masked_key": mask_secret(client.secret),
        "length": len(client.secret),
        "priority": client.policy.priority,
        "weight": client.policy.weight,
        "enabled": client.enabled,
        "source": client.source,
        "updated_at": client.updated_at,
    }


async def _serialize_state(app) -> dict[str, object]:
    settings = app.state.settings
    persisted = (await app.state.database.get_runtime_sku_keys(_fernet_for(settings))) is not None
    return {
        "master_keys": [
            {
                "id": "search_api_key",
                "name": "主搜索与管理密钥",
                "env_var": "SEARCH_API_KEY",
                "scope": "管理后台 (/queue /console /setting /keys)、图搜与通用 SKU 查询",
                "masked_key": mask_secret(settings.search_api_key),
                "length": len(settings.search_api_key),
                "source": "env",
            },
            {
                "id": "cookie_upload_api_key",
                "name": "Cookie 同步密钥",
                "env_var": "COOKIE_UPLOAD_API_KEY",
                "scope": "浏览器扩展 / 油猴脚本上传 Cookie 与账号同步",
                "masked_key": mask_secret(settings.cookie_upload_api_key),
                "length": len(settings.cookie_upload_api_key),
                "source": "env",
            },
        ],
        "default_sku_policy": {
            "priority": settings.default_sku_policy.priority,
            "weight": settings.default_sku_policy.weight,
        },
        "sku_keys": [_serialize_client(client) for client in settings.sku_client_keys],
        "persisted_in_db": persisted,
    }


async def publish_sku_keys(
    app,
    default_policy: SkuPolicy,
    clients: tuple[SkuClientKey, ...],
) -> None:
    updated = replace(
        app.state.settings,
        default_sku_policy=default_policy,
        sku_client_keys=clients,
    )
    await app.state.database.update_sku_policies(updated.sku_policies)
    app.state.scheduler.settings = updated
    app.state.settings = updated


async def load_sku_keys(app) -> None:
    stored = await app.state.database.get_runtime_sku_keys(_fernet_for(app.state.settings))
    if stored is None:
        return
    default_policy, clients, _updated_at = stored
    async with app.state.scheduler.settings_lock:
        await publish_sku_keys(app, default_policy, clients)


class KeyManagementRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request):
            try:
                response = await handler(request)
            except RequestValidationError:
                # FastAPI's default validation response can echo the submitted secret or body.
                response = JSONResponse({"detail": "请求格式无效，请检查输入"}, status_code=422)
            response.headers["Cache-Control"] = "no-store"
            return response

        return handle


router = APIRouter(route_class=KeyManagementRoute)


@router.get("/keys", response_class=HTMLResponse, include_in_schema=False)
async def keys_page() -> HTMLResponse:
    return HTMLResponse(KEYS_PAGE)


@router.get("/api/v1/keys", dependencies=[Depends(_authorize)])
async def list_keys(request: Request) -> dict[str, object]:
    return await _serialize_state(request.app)


@router.post("/api/v1/keys/verify-upload-key", dependencies=[Depends(_authorize)])
async def verify_upload_key(body: VerifyUploadKeyRequest, request: Request) -> dict[str, bool]:
    expected = request.app.state.settings.cookie_upload_api_key
    matched = hmac.compare_digest(body.api_key.strip().encode("utf-8"), expected.encode("utf-8"))
    return {"matched": matched}


@router.put("/api/v1/keys/default-policy", dependencies=[Depends(_authorize)])
async def save_default_sku_policy(body: SkuPolicyInput, request: Request) -> dict[str, object]:
    app = request.app
    async with app.state.scheduler.settings_lock:
        default_policy = SkuPolicy(priority=body.priority, weight=body.weight)
        clients = app.state.settings.sku_client_keys
        await app.state.database.save_runtime_sku_keys(_fernet_for(app.state.settings), default_policy, clients)
        await publish_sku_keys(app, default_policy, clients)
    return await _serialize_state(app)


@router.post("/api/v1/keys/sku", dependencies=[Depends(_authorize)])
async def create_sku_key(body: SkuKeyCreateRequest, request: Request) -> dict[str, object]:
    app = request.app
    name = body.name.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name) or name == "default":
        raise HTTPException(422, detail="客户端标识须以字母或数字开头，仅可包含字母、数字、下划线和连字符，且不能为 default")

    raw_secret = (body.secret or "").strip()
    if raw_secret:
        try:
            secret = validate_sku_key_secret(raw_secret)
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from None
    else:
        secret = generate_api_key(40)

    async with app.state.scheduler.settings_lock:
        settings = app.state.settings
        if any(client.name == name for client in settings.sku_client_keys):
            raise HTTPException(409, detail=f"客户端名称已存在：{name}")
        existing_secrets = {
            settings.search_api_key,
            settings.cookie_upload_api_key,
            *(client.secret for client in settings.sku_client_keys),
        }
        while not raw_secret and secret in existing_secrets:
            secret = generate_api_key(40)
        if secret in existing_secrets:
            raise HTTPException(409, detail="该密钥与现有系统密钥或 SKU 密钥重复")

        now = time.time()
        new_client = SkuClientKey(
            name=name,
            secret=secret,
            policy=SkuPolicy(priority=body.priority, weight=body.weight),
            enabled=body.enabled,
            source="managed",
            updated_at=now,
            client_id=uuid4().hex,
        )
        new_clients = (*settings.sku_client_keys, new_client)
        try:
            replace(settings, sku_client_keys=new_clients)
        except ConfigurationError as exc:
            raise HTTPException(422, detail=str(exc)) from None

        await app.state.database.save_runtime_sku_keys(
            _fernet_for(settings), settings.default_sku_policy, new_clients
        )
        await publish_sku_keys(app, settings.default_sku_policy, new_clients)

    return {
        "client": _serialize_client(new_client),
        "secret": secret,
        "state": await _serialize_state(app),
    }


@router.put("/api/v1/keys/sku/{name:path}", dependencies=[Depends(_authorize)])
async def update_sku_key(name: str, body: SkuKeyUpdateRequest, request: Request) -> dict[str, object]:
    app = request.app
    target_name = name
    async with app.state.scheduler.settings_lock:
        settings = app.state.settings
        target = next((c for c in settings.sku_client_keys if c.name == target_name), None)
        if target is None:
            raise HTTPException(404, detail=f"SKU 客户端不存在：{target_name}")

        revealed_secret: str | None = None
        new_secret = target.secret
        raw_secret = (body.secret or "").strip()
        if raw_secret:
            try:
                new_secret = validate_sku_key_secret(raw_secret)
            except ValueError as exc:
                raise HTTPException(422, detail=str(exc)) from None
            revealed_secret = new_secret
        elif body.rotate:
            new_secret = generate_api_key(40)
            revealed_secret = new_secret

        other_secrets = {
            settings.search_api_key,
            settings.cookie_upload_api_key,
            *(c.secret for c in settings.sku_client_keys if c.name != target_name),
        }
        if body.rotate and not raw_secret:
            while new_secret == target.secret or new_secret in other_secrets:
                new_secret = generate_api_key(40)
            revealed_secret = new_secret
        elif new_secret in other_secrets or (raw_secret and new_secret == target.secret):
            raise HTTPException(409, detail="该密钥与现有系统密钥或 SKU 密钥重复")

        updated_client = SkuClientKey(
            name=target.name,
            secret=new_secret,
            policy=SkuPolicy(
                priority=body.priority if body.priority is not None else target.policy.priority,
                weight=body.weight if body.weight is not None else target.policy.weight,
            ),
            enabled=body.enabled if body.enabled is not None else target.enabled,
            source="managed",
            updated_at=time.time(),
            client_id=target.client_id,
        )
        new_clients = tuple(
            updated_client if c.name == target_name else c for c in settings.sku_client_keys
        )
        try:
            replace(settings, sku_client_keys=new_clients)
        except ConfigurationError as exc:
            raise HTTPException(422, detail=str(exc)) from None

        await app.state.database.save_runtime_sku_keys(
            _fernet_for(settings), settings.default_sku_policy, new_clients
        )
        await publish_sku_keys(app, settings.default_sku_policy, new_clients)

    return {
        "client": _serialize_client(updated_client),
        "secret": revealed_secret,
        "state": await _serialize_state(app),
    }


@router.delete("/api/v1/keys/sku/{name:path}", dependencies=[Depends(_authorize)])
async def delete_sku_key(name: str, request: Request) -> dict[str, object]:
    app = request.app
    target_name = name
    async with app.state.scheduler.settings_lock:
        settings = app.state.settings
        if not any(c.name == target_name for c in settings.sku_client_keys):
            raise HTTPException(404, detail=f"SKU 客户端不存在：{target_name}")
        new_clients = tuple(c for c in settings.sku_client_keys if c.name != target_name)
        await app.state.database.save_runtime_sku_keys(
            _fernet_for(settings), settings.default_sku_policy, new_clients
        )
        await publish_sku_keys(app, settings.default_sku_policy, new_clients)
    return await _serialize_state(app)


@router.post("/api/v1/keys/sku/reset-env", dependencies=[Depends(_authorize)])
async def reset_sku_keys_to_env(request: Request) -> dict[str, object]:
    app = request.app
    async with app.state.scheduler.settings_lock:
        settings = app.state.settings
        default_policy = (
            settings.env_default_sku_policy
            if settings.env_default_sku_policy is not None
            else SkuPolicy()
        )
        env_clients = (
            settings.env_sku_client_keys
            if settings.env_sku_client_keys is not None
            else ()
        )
        await app.state.database.delete_runtime_sku_keys()
        await publish_sku_keys(app, default_policy, env_clients)
    return await _serialize_state(app)
