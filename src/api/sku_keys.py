"""SKU-only API key configuration, masking, generation, and scheduling policy."""
from dataclasses import dataclass, field
import json
import secrets
import string

_KEY_ALPHABET = string.ascii_letters + string.digits + "-_"


@dataclass(frozen=True)
class SkuPolicy:
    priority: int = 0
    weight: int = 1


@dataclass(frozen=True)
class SkuClientKey:
    name: str
    secret: str = field(repr=False)
    policy: SkuPolicy
    enabled: bool = True
    source: str = "env"
    updated_at: float | None = None
    client_id: str | None = None

    @property
    def queue_identity(self) -> str:
        return f"managed:{self.client_id}:{self.name}" if self.client_id is not None else self.name


def validate_sku_key_secret(secret: str) -> str:
    if not isinstance(secret, str) or len(secret) < 24 or not all(33 <= ord(c) <= 126 for c in secret):
        raise ValueError("密钥须为至少 24 位可见 ASCII 字符，且不能包含空格")
    return secret


def mask_secret(secret: str) -> str:
    if len(secret) >= 12:
        return f"{secret[:4]}••••{secret[-4:]}"
    return "••••••••"


def generate_api_key(length: int = 40) -> str:
    size = max(24, min(int(length), 128))
    return "".join(secrets.choice(_KEY_ALPHABET) for _ in range(size))


def parse_sku_keys(raw: str) -> tuple[SkuPolicy, tuple[SkuClientKey, ...]]:
    def policy(entry):
        priority, weight = entry.get("priority", 0), entry.get("weight", 1)
        if type(priority) is not int or priority < 0 or type(weight) is not int or weight < 1:
            raise ValueError
        return SkuPolicy(priority, weight)

    try:
        entries = json.loads(raw)
        if not isinstance(entries, dict):
            raise ValueError
        default = entries.pop("default", {})
        if not isinstance(default, dict) or default.keys() - {"priority", "weight"}:
            raise ValueError
        clients = []
        for name, entry in entries.items():
            if not name.strip() or name.startswith("managed:") or not isinstance(entry, dict) or entry.keys() - {"key", "priority", "weight"}:
                raise ValueError
            secret = validate_sku_key_secret(entry.get("key"))
            clients.append(SkuClientKey(name, secret, policy(entry), enabled=True, source="env"))
        return policy(default), tuple(clients)
    except ValueError:
        raise ValueError("SKU_API_KEYS 须为有效的 JSON 配置：优先级为非负整数，权重为正整数，专用 Key 至少 24 位可见 ASCII 字符") from None
