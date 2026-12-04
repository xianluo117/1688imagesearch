"""Account-local protection and transactional persistent round-robin selection."""
from __future__ import annotations

import time

from product_sku.urls import normalize_url

from .alert_store import periodic_failure, reset_account_alert

MANUAL_PAUSE = "MANUAL"


async def initialize_accounts(db):
    cursor = await db.execute("PRAGMA table_info(accounts)")
    columns = {row[1] for row in await cursor.fetchall()}
    for name, declaration in (
        ("state", "TEXT NOT NULL DEFAULT 'normal'"),
        ("reason", "TEXT"),
        ("until", "REAL"),
        ("proxy_url", "TEXT NOT NULL DEFAULT ''"),
        ("user_agent", "TEXT NOT NULL DEFAULT ''"),
        ("periodic_test_enabled", "INTEGER NOT NULL DEFAULT 0"),
        ("periodic_test_url", "TEXT NOT NULL DEFAULT ''"),
        ("note", "TEXT NOT NULL DEFAULT ''"),
    ):
        if name not in columns:
            await db.execute(f"ALTER TABLE accounts ADD COLUMN {name} {declaration}")
    await db.execute("CREATE TABLE IF NOT EXISTS account_rotation (singleton INTEGER PRIMARY KEY CHECK(singleton=1), last_account_id TEXT)")
    await db.execute("INSERT OR IGNORE INTO account_rotation VALUES (1, NULL)")


class AccountStoreMixin:
    async def set_account_periodic_test(self, account_id, enabled):
        async with self._queue_connection() as db:
            cursor = await db.execute(
                "UPDATE accounts SET periodic_test_enabled=?, updated_at=? WHERE account_id=? AND state<>'deleting'",
                (int(enabled), time.time(), account_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def legacy_periodic_test_url(self):
        async with self._queue_connection() as db:
            cursor = await db.execute(
                "SELECT periodic_test_url FROM accounts WHERE periodic_test_url<>'' ORDER BY periodic_test_enabled DESC, updated_at DESC"
            )
            for row in await cursor.fetchall():
                try:
                    _product_id, canonical = normalize_url(str(row[0]).strip())
                    return canonical
                except ValueError:
                    continue
        return ""

    async def periodic_test_candidates(self):
        # Manual pauses are operator decisions: never probe, auto-recover or alert on them.
        async with self._queue_connection() as db:
            cursor = await db.execute("""SELECT account_id, proxy_url, updated_at
                FROM accounts WHERE periodic_test_enabled=1 AND state='paused'
                AND COALESCE(reason,'')<>?""", (MANUAL_PAUSE,))
            return [dict(row) for row in await cursor.fetchall()]

    async def recover_product_test(self, account, *, periodic=False):
        async with self._queue_connection() as db:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute("""UPDATE accounts SET state='normal', reason=NULL,
                until=NULL, updated_at=? WHERE account_id=? AND updated_at=?
                AND state IN ('paused', 'cooldown') AND COALESCE(reason,'')<>?
                AND (?=0 OR (state='paused' AND periodic_test_enabled=1))""",
                (time.time(), account["account_id"], account["updated_at"], MANUAL_PAUSE, int(periodic)))
            if cursor.rowcount:
                await reset_account_alert(db, account["account_id"])
            await db.commit()
            return cursor.rowcount > 0

    async def get_account_user_agent(self, account_id):
        async with self._queue_connection() as db:
            cursor = await db.execute("SELECT user_agent FROM accounts WHERE account_id=?", (account_id,))
            row = await cursor.fetchone()
            return row[0] if row else ""

    async def get_account_proxy(self, account_id):
        async with self._queue_connection() as db:
            cursor = await db.execute("SELECT proxy_url FROM accounts WHERE account_id=?", (account_id,))
            row = await cursor.fetchone()
            return row[0] if row else ""

    async def set_account_proxy(self, account_id, proxy_url):
        async with self._queue_connection() as db:
            cursor = await db.execute(
                "UPDATE accounts SET proxy_url=?, updated_at=? WHERE account_id=? AND state<>'deleting'",
                (proxy_url, time.time(), account_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def set_account_note(self, account_id, note):
        # Notes are operator metadata: they must not bump updated_at, which guards state recovery.
        async with self._queue_connection() as db:
            cursor = await db.execute(
                "UPDATE accounts SET note=? WHERE account_id=? AND state<>'deleting'",
                (note, account_id),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def _select_account_in_transaction(
        self, db, account_id=None, *, exclude=None, max_running=None,
        prefer_idle=False, select=True,
    ):
        now = time.time()
        await db.execute("UPDATE accounts SET state='normal', reason=NULL, until=NULL, updated_at=? WHERE state='cooldown' AND until<=?", (now, now))
        cursor = await db.execute("""
            SELECT a.account_id, c.version FROM accounts a
            JOIN cookie_versions c ON c.account_id=a.account_id AND c.is_active=1
            WHERE a.enabled=1 AND a.state='normal'
              AND (? IS NULL OR a.account_id=?)
              AND (? IS NULL OR a.account_id<>?)
              AND (? IS NULL OR (SELECT COUNT(*) FROM queue_tasks q
                   WHERE q.account_id=a.account_id AND q.status='running') < ?)
            ORDER BY CASE WHEN ? THEN (SELECT COUNT(*) FROM queue_tasks q
                WHERE q.account_id=a.account_id AND q.status='running') ELSE 0 END,
                CASE WHEN a.account_id > COALESCE(
                (SELECT last_account_id FROM account_rotation WHERE singleton=1), '') THEN 0 ELSE 1 END,
                a.account_id LIMIT 1
        """, (account_id, account_id, exclude, exclude, max_running, max_running, prefer_idle))
        row = await cursor.fetchone()
        if row is None:
            return None
        if not select:
            return str(row[0]), int(row[1])
        if account_id is None:
            await db.execute("UPDATE account_rotation SET last_account_id=? WHERE singleton=1", (row[0],))
        await db.execute("UPDATE accounts SET last_selected_at=?, updated_at=? WHERE account_id=?", (now, now, row[0]))
        return str(row[0]), int(row[1])

    async def get_account_state(self, account_id):
        async with self._queue_connection() as db:
            rows = await db.execute_fetchall("SELECT account_id, display_name, enabled, state, reason, until, proxy_url, periodic_test_enabled, note, updated_at FROM accounts WHERE account_id=?", (account_id,))
            if not rows:
                return None
            state = dict(rows[0])
            if state["state"] == "cooldown" and state["until"] <= time.time():
                state.update(state="normal", reason=None, until=None)
            return state

    async def manual_pause_account(self, account_id):
        async with self._queue_connection() as db:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute(
                "UPDATE accounts SET state='paused', reason=?, until=NULL, updated_at=? WHERE account_id=? AND state<>'deleting'",
                (MANUAL_PAUSE, time.time(), account_id))
            if cursor.rowcount:
                await reset_account_alert(db, account_id)
            await db.commit()
            return cursor.rowcount > 0

    async def manual_resume_account(self, account_id):
        """Operator override: return any paused/cooling account to normal and close its alert cycle."""
        async with self._queue_connection() as db:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute("SELECT state FROM accounts WHERE account_id=?", (account_id,))
            row = await cursor.fetchone()
            if row is None or row[0] == "deleting":
                await db.commit()
                return False
            await db.execute(
                "UPDATE accounts SET state='normal', reason=NULL, until=NULL, updated_at=? WHERE account_id=?",
                (time.time(), account_id))
            await reset_account_alert(db, account_id)
            await db.commit()
            return True

    async def pause_account(self, account_id, reason):
        async with self._queue_connection() as db:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute("SELECT state FROM accounts WHERE account_id=?", (account_id,))
            row = await cursor.fetchone()
            cursor = await db.execute("UPDATE accounts SET state='paused', reason=?, until=NULL, updated_at=? WHERE account_id=? AND state<>'deleting' AND NOT (state='paused' AND COALESCE(reason,'')=?)", (reason, time.time(), account_id, MANUAL_PAUSE))
            # No alert on pause: periodic checks alert only after repeated failures.
            if cursor.rowcount and row is not None and row[0] != "paused":
                await reset_account_alert(db, account_id)
            await db.commit()

    async def record_periodic_failure(self, account, detail):
        """Persist one failed periodic check for a still-paused account; returns True if it raised an alert."""
        async with self._queue_connection() as db:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute(
                "SELECT state, reason, periodic_test_enabled FROM accounts WHERE account_id=?",
                (account["account_id"],))
            row = await cursor.fetchone()
            alerted = False
            if row is not None and row[0] == "paused" and row[2] and row[1] != MANUAL_PAUSE:
                alerted = await periodic_failure(db, account["account_id"], row[1], detail)
            await db.commit()
            return alerted

    async def cooldown_account(self, account_id, reason, until):
        async with self._queue_connection() as db:
            await db.execute("UPDATE accounts SET state='cooldown', reason=?, until=MAX(COALESCE(until,0),?), updated_at=? WHERE account_id=? AND state NOT IN ('paused','deleting')", (reason, until, time.time(), account_id))
            await db.commit()
