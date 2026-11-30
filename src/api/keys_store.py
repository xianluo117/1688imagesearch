"""Encrypted SQLite persistence for managed SKU API keys and scheduling policies."""
from __future__ import annotations

import json
import time

import aiosqlite
from cryptography.fernet import Fernet

from .sku_keys import SkuClientKey, SkuPolicy, validate_sku_key_secret


async def initialize_keys(db: aiosqlite.Connection) -> None:
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS runtime_sku_keys (
            singleton INTEGER PRIMARY KEY CHECK(singleton=1),
            encrypted_payload BLOB NOT NULL,
            updated_at REAL NOT NULL
        )
        """
    )


class KeysStoreMixin:
    async def get_runtime_sku_keys(
        self, fernet: Fernet
    ) -> tuple[SkuPolicy, tuple[SkuClientKey, ...], float] | None:
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                "SELECT encrypted_payload, updated_at FROM runtime_sku_keys WHERE singleton=1"
            )
            row = await cursor.fetchone()
        if not row:
            return None
        payload = json.loads(fernet.decrypt(row[0]).decode("utf-8"))
        default_raw = payload.get("default") or {}
        default_policy = SkuPolicy(
            priority=int(default_raw.get("priority", 0)),
            weight=int(default_raw.get("weight", 1)),
        )
        clients: list[SkuClientKey] = []
        for entry in payload.get("clients") or []:
            secret = validate_sku_key_secret(entry["secret"])
            clients.append(
                SkuClientKey(
                    name=entry["name"],
                    secret=secret,
                    policy=SkuPolicy(
                        priority=int(entry.get("priority", 0)),
                        weight=int(entry.get("weight", 1)),
                    ),
                    enabled=bool(entry.get("enabled", True)),
                    source=str(entry.get("source", "managed")),
                    updated_at=entry.get("updated_at"),
                    client_id=entry.get("client_id"),
                )
            )
        return default_policy, tuple(clients), float(row[1])

    async def save_runtime_sku_keys(
        self,
        fernet: Fernet,
        default_policy: SkuPolicy,
        clients: tuple[SkuClientKey, ...],
    ) -> float:
        now = time.time()
        payload = {
            "default": {
                "priority": default_policy.priority,
                "weight": default_policy.weight,
            },
            "clients": [
                {
                    "name": client.name,
                    "secret": client.secret,
                    "priority": client.policy.priority,
                    "weight": client.policy.weight,
                    "enabled": client.enabled,
                    "source": client.source,
                    "client_id": client.client_id,
                    "updated_at": client.updated_at or now,
                }
                for client in clients
            ],
        }
        encrypted = fernet.encrypt(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO runtime_sku_keys(singleton, encrypted_payload, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(singleton) DO UPDATE SET
                    encrypted_payload=excluded.encrypted_payload,
                    updated_at=excluded.updated_at
                """,
                (encrypted, now),
            )
            await db.commit()
        return now

    async def delete_runtime_sku_keys(self) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM runtime_sku_keys WHERE singleton=1")
            await db.commit()
