"""SQLite 适配器。业务层不导入这里。"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from sqlalchemy import JSON, DateTime, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(os.getenv("TIME_MARK_DB", str(ROOT / "data" / "time-mark.db")))


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"
    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    kind: Mapped[str] = mapped_column(String(48), index=True)
    status: Mapped[str] = mapped_column(String(16), default="ok")
    fields: Mapped[dict[str, Any]] = mapped_column(JSON)
    result: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


DB_PATH.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


def init_db() -> None:
    Base.metadata.create_all(engine)


class SqlStore:
    def save(self, kind: str, status: str, fields: dict[str, Any], result: dict[str, Any], record_id: str) -> str:
        with SessionLocal.begin() as db:
            db.add(Record(id=record_id, kind=kind, status=status, fields=fields, result=result))
        return record_id

    def mutate(
        self,
        kind: str,
        mutator: Callable[[dict[str, Any] | None, str | None], tuple[dict[str, Any], dict[str, Any]]],
    ) -> tuple[dict[str, Any], str]:
        """在 SQLite 写锁内读取最新快照、变换并追加一条记录。

        ``BEGIN IMMEDIATE`` 让并发提交排队，而不是各自拿着同一个旧快照覆盖；
        返回的新快照带 ``revision``，供下一次表单提交做过期检查。
        """
        conn = sqlite3.connect(str(DB_PATH), timeout=30, isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT id, fields FROM records WHERE kind = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (kind,),
            ).fetchone()
            current = json.loads(row[1]) if row else None
            revision = row[0] if row else None
            updated, result = mutator(current, revision)
            record_id = uuid4().hex[:12]
            updated["revision"] = record_id
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
            conn.execute(
                "INSERT INTO records (id, kind, status, fields, result, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (record_id, kind, "ok", json.dumps(updated, ensure_ascii=False), json.dumps(result, ensure_ascii=False), now, now),
            )
            conn.execute("COMMIT")
            return updated, record_id
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def get(self, record_id: str) -> dict[str, Any] | None:
        with SessionLocal() as db:
            row = db.get(Record, record_id)
            if row is None:
                return None
            return {"id": row.id, "kind": row.kind, "status": row.status, "fields": row.fields,
                    "result": row.result, "created_at": row.created_at.isoformat()}

    def list(self, kind: str, limit: int = 20) -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(select(Record).where(Record.kind == kind).order_by(Record.created_at.desc()).limit(limit)).all()
            return [{"id": r.id, "status": r.status, "summary": r.result.get("summary", ""),
                     "created_at": r.created_at.isoformat()} for r in rows]

    def latest(self, kind: str) -> dict[str, Any] | None:
        with SessionLocal() as db:
            row = db.scalars(select(Record).where(Record.kind == kind).order_by(Record.created_at.desc()).limit(1)).first()
            if row is None:
                return None
            return {"id": row.id, "kind": row.kind, "status": row.status, "fields": row.fields,
                    "result": row.result, "created_at": row.created_at.isoformat()}


store = SqlStore()
