from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet

from product_sku.urls import normalize_url

from .sku_keys import SkuClientKey, SkuPolicy, parse_sku_keys


class ConfigurationError(RuntimeError):
    pass


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} 必须是整数") from exc
    if value <= 0:
        raise ConfigurationError(f"{name} 必须大于 0")
    return value


def _non_negative_int(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} 必须是整数") from exc
    if value < 0:
        raise ConfigurationError(f"{name} 不能小于 0")
    return value


def _positive_float(name: str, default: float) -> float:
    raw = os.getenv(name, str(default))
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} 必须是数字") from exc
    if not math.isfinite(value) or value <= 0:
        raise ConfigurationError(f"{name} 必须为有限正数")
    return value


def _required_secret(name: str) -> str:
    value = os.getenv(name, "").strip()
    if len(value) < 24:
        raise ConfigurationError(f"{name} 未配置或长度不足 24 个字符")
    return value


@dataclass(frozen=True)
class Settings:
    cookie_upload_api_key: str
    search_api_key: str
    cookie_encryption_key: str
    database_path: Path
    # Deprecated compatibility fields; never determine unified execution capacity.
    upload_worker_count: int = 2
    product_worker_count: int = 2
    max_queued_tasks: int = 100
    upload_task_timeout_seconds: float = 240.0
    product_task_timeout_seconds: float = 180.0
    task_retention_seconds: int = 86400
    download_connect_timeout: float = 10.0
    download_timeout: float = 30.0
    max_image_bytes: int = 8 * 1024 * 1024
    search_http_timeout: float = 90.0
    search_network_retries: int = 1
    search_ready_retries: int = 8
    search_ready_interval: float = 1.5
    sku_max_concurrency: int = 2  # Deprecated; unified scheduler ignores this value.
    sku_http_timeout: float = 20.0
    sku_query_timeout_seconds: float = 90.0
    global_worker_count: int = 1
    account_request_interval_min_seconds: float = 2.0
    account_request_interval_max_seconds: float = 4.0
    account_max_concurrency: int = 4
    request_interval_min_seconds: float = 2.0
    request_interval_max_seconds: float = 4.0
    rate_limit_cooldown_seconds: float = 60.0
    sku_task_timeout_seconds: float = 180.0
    periodic_test_url: str = ""
    default_sku_policy: SkuPolicy = SkuPolicy()
    sku_client_keys: tuple[SkuClientKey, ...] = ()
    env_default_sku_policy: SkuPolicy | None = None
    env_sku_client_keys: tuple[SkuClientKey, ...] | None = None
    console_cookie_upload: bool = False

    @property
    def sku_policies(self) -> dict[str, SkuPolicy]:
        return {
            "default": self.default_sku_policy,
            **{client.queue_identity: client.policy for client in self.sku_client_keys if client.enabled},
        }

    def __post_init__(self) -> None:
        secrets = {self.search_api_key, self.cookie_upload_api_key}
        names: set[str] = set()
        for client in self.sku_client_keys:
            if not client.name or client.name == "default":
                raise ConfigurationError("SKU 客户端名称不能为空且不能为 default")
            if client.name in names:
                raise ConfigurationError(f"SKU 客户端名称重复: {client.name}")
            names.add(client.name)
            if client.secret in secrets:
                raise ConfigurationError("SKU 专用 Key 必须互不相同，且不能与现有 API Key 重复")
            secrets.add(client.secret)
        for name, upper in (("global_worker_count", 32), ("max_queued_tasks", 100000), ("account_max_concurrency", 32)):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= upper:
                raise ConfigurationError(f"{name} 必须为 1 到 {upper} 之间的整数")
        for name, upper in (
            ("request_interval_min_seconds", 3600), ("request_interval_max_seconds", 3600),
            ("account_request_interval_min_seconds", 3600), ("account_request_interval_max_seconds", 3600),
            ("rate_limit_cooldown_seconds", 86400), ("sku_task_timeout_seconds", 86400),
            ("upload_task_timeout_seconds", 86400), ("product_task_timeout_seconds", 86400),
        ):
            value = getattr(self, name)
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= upper:
                raise ConfigurationError(f"{name} 必须为大于 0 且不超过 {upper} 的有限数值")
        if self.request_interval_min_seconds > self.request_interval_max_seconds:
            raise ConfigurationError("request_interval_min_seconds 不能大于 request_interval_max_seconds")
        if self.account_request_interval_min_seconds > self.account_request_interval_max_seconds:
            raise ConfigurationError("account_request_interval_min_seconds 不能大于 account_request_interval_max_seconds")
        if type(self.sku_max_concurrency) is not int or not 1 <= self.sku_max_concurrency <= 8:
            raise ConfigurationError("sku_max_concurrency 必须在 1 到 8 之间")
        if not math.isfinite(self.sku_http_timeout) or not 0 < self.sku_http_timeout <= 120:
            raise ConfigurationError("sku_http_timeout 必须大于 0 且不超过 120 秒")
        if not math.isfinite(self.sku_query_timeout_seconds) or self.sku_query_timeout_seconds <= 0:
            raise ConfigurationError("sku_query_timeout_seconds 必须为有限正数")
        if not 1 <= self.upload_worker_count <= 2:
            raise ConfigurationError("upload_worker_count 必须在 1 到 2 之间")
        if not 1 <= self.product_worker_count <= 2:
            raise ConfigurationError("product_worker_count 必须在 1 到 2 之间")
        if self.cookie_upload_api_key == self.search_api_key:
            raise ConfigurationError("Cookie 上传密钥与搜索密钥不能相同")
        if len(self.cookie_upload_api_key) < 24 or len(self.search_api_key) < 24:
            raise ConfigurationError("两类 API Key 长度均不能少于 24 个字符")
        if type(self.periodic_test_url) is not str:
            raise ConfigurationError("periodic_test_url 必须是字符串")
        cleaned_url = self.periodic_test_url.strip()
        if cleaned_url:
            try:
                _product_id, canonical = normalize_url(cleaned_url)
            except ValueError:
                raise ConfigurationError("periodic_test_url 需要标准 1688 商品详情链接") from None
            object.__setattr__(self, "periodic_test_url", canonical)
        elif self.periodic_test_url:
            object.__setattr__(self, "periodic_test_url", "")

    @classmethod
    def from_env(cls) -> "Settings":
        encryption_key = _required_secret("COOKIE_ENCRYPTION_KEY")
        try:
            Fernet(encryption_key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise ConfigurationError(
                "COOKIE_ENCRYPTION_KEY 必须是 Fernet.generate_key() 生成的 URL-safe Base64 密钥"
            ) from exc

        try:
            default_sku_policy, sku_client_keys = parse_sku_keys(os.getenv("SKU_API_KEYS", "").strip() or "{}")
        except ValueError as exc:
            raise ConfigurationError(str(exc)) from None

        return cls(
            default_sku_policy=default_sku_policy,
            sku_client_keys=sku_client_keys,
            env_default_sku_policy=default_sku_policy,
            env_sku_client_keys=sku_client_keys,
            console_cookie_upload=os.getenv("CONSOLE_COOKIE_UPLOAD", "0").strip() == "1",
            cookie_upload_api_key=_required_secret("COOKIE_UPLOAD_API_KEY"),
            search_api_key=_required_secret("SEARCH_API_KEY"),
            cookie_encryption_key=encryption_key,
            database_path=Path(os.getenv("DATABASE_PATH", "data/image-search.db")),
            upload_worker_count=_positive_int("UPLOAD_WORKER_COUNT", 2),
            product_worker_count=_positive_int("PRODUCT_WORKER_COUNT", 2),
            max_queued_tasks=_positive_int("MAX_QUEUED_TASKS", 100),
            upload_task_timeout_seconds=_positive_float("UPLOAD_TASK_TIMEOUT_SECONDS", 240.0),
            product_task_timeout_seconds=_positive_float("PRODUCT_TASK_TIMEOUT_SECONDS", 180.0),
            task_retention_seconds=_positive_int("TASK_RETENTION_SECONDS", 86400),
            download_connect_timeout=_positive_float("DOWNLOAD_CONNECT_TIMEOUT", 10.0),
            download_timeout=_positive_float("DOWNLOAD_TIMEOUT", 30.0),
            max_image_bytes=_positive_int("MAX_IMAGE_BYTES", 8 * 1024 * 1024),
            search_http_timeout=_positive_float("SEARCH_HTTP_TIMEOUT", 90.0),
            search_network_retries=_non_negative_int("SEARCH_NETWORK_RETRIES", 1),
            search_ready_retries=_non_negative_int("SEARCH_READY_RETRIES", 8),
            search_ready_interval=_positive_float("SEARCH_READY_INTERVAL", 1.5),
            sku_max_concurrency=_positive_int("SKU_MAX_CONCURRENCY", 2),
            sku_http_timeout=_positive_float("SKU_HTTP_TIMEOUT", 20.0),
            sku_query_timeout_seconds=_positive_float("SKU_QUERY_TIMEOUT_SECONDS", 90.0),
            global_worker_count=_positive_int("GLOBAL_WORKER_COUNT", 1),
            request_interval_min_seconds=_positive_float("REQUEST_INTERVAL_MIN_SECONDS", 2.0),
            request_interval_max_seconds=_positive_float("REQUEST_INTERVAL_MAX_SECONDS", 4.0),
            account_request_interval_min_seconds=_positive_float("ACCOUNT_REQUEST_INTERVAL_MIN_SECONDS", 2.0),
            account_request_interval_max_seconds=_positive_float("ACCOUNT_REQUEST_INTERVAL_MAX_SECONDS", 4.0),
            account_max_concurrency=_positive_int("ACCOUNT_MAX_CONCURRENCY", 4),
            rate_limit_cooldown_seconds=_positive_float("RATE_LIMIT_COOLDOWN_SECONDS", 60.0),
            sku_task_timeout_seconds=_positive_float("SKU_TASK_TIMEOUT_SECONDS", 180.0),
            periodic_test_url=os.getenv("PERIODIC_TEST_URL", "").strip(),
        )
