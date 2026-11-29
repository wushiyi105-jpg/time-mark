"""升级后的 v0.1.2 样本库核对：旧快照、意见和 SQLite 完整性。"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

target = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ["TIME_MARK_DB"]).resolve()
os.environ["TIME_MARK_DB"] = str(target)

from time_mark.adapters.db import store  # noqa: E402

conn = sqlite3.connect(target)
try:
    version = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    records_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
finally:
    conn.close()

latest = store.latest("review-project")
if latest is None:
    raise SystemExit("旧库没有 review-project 记录")
fields = latest["fields"]
assert latest["id"] == "legacyv01201", latest["id"]
assert len(fields["versions"]) == 2, fields["versions"]
assert len(fields["comments"]) == 5, fields["comments"]
assert fields["comments"][2]["text"].startswith("旧版结尾镜头"), fields["comments"][2]
assert "revision" not in fields, "v0.1.2 旧快照不应带原子写入修订号"
assert latest["result"]["selected_version"] == "v2"
assert "旧版" in latest["result"]["summary"]
print(json.dumps({
    "db": str(target),
    "bytes": target.stat().st_size,
    "alembic_version": version[0] if version else None,
    "records": records_count,
    "integrity": integrity,
    "latest": latest["id"],
    "versions": len(fields["versions"]),
    "comments": len(fields["comments"]),
}, ensure_ascii=False))
