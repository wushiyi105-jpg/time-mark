"""生成 v0.1.2 样本库（不含 alembic_version，复现桌面版 create_all 建库方式）。"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

target = Path(sys.argv[1]).resolve()
target.parent.mkdir(parents=True, exist_ok=True)
target.unlink(missing_ok=True)
os.environ["TIME_MARK_DB"] = str(target)

from time_mark.adapters.db import Base, Record, SessionLocal, engine  # noqa: E402
from time_mark.app.review import seed_project  # noqa: E402
from time_mark.domain.anchors import build_result  # noqa: E402

Base.metadata.create_all(engine)
project = seed_project()
result = build_result(project, "v2")
with SessionLocal.begin() as db:
    db.add(Record(
        id="legacyv01201",
        kind="review-project",
        status="ok",
        fields=project,
        result=result,
        created_at=datetime(2026, 11, 28, 22, 10, tzinfo=timezone.utc),
        updated_at=datetime(2026, 11, 28, 22, 10, tzinfo=timezone.utc),
    ))
print(f"written {target} ({target.stat().st_size} bytes)")
