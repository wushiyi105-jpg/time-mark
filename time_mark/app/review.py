"""审片台应用服务：项目快照、版本导入、状态流转与导出。"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from time_mark.adapters.db import store
from time_mark.domain.anchors import (
    DomainError,
    add_comment,
    add_version,
    build_result,
    build_view,
    set_status,
)

ROOT = Path(__file__).resolve().parents[2]
VIDEOS = ROOT / "static" / "videos"
KIND = "review-project"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed_project() -> dict[str, Any]:
    created = "2026-11-28T22:10:00+00:00"
    return {
        "id": "night-flight",
        "name": "《夜航测试片》审片室",
        "client": "夜航短片组",
        "created_at": created,
        "updated_at": created,
        "selected_version": "v2",
        "versions": [
            {
                "id": "v1",
                "label": "V1 初剪",
                "filename": "review-v1.mp4",
                "url": "/static/videos/review-v1.mp4",
                "poster": "/static/videos/review-v1-poster.jpg",
                "duration_ms": 12_000,
                "sha256": _sha(VIDEOS / "review-v1.mp4"),
                "note": "12 秒初剪，保留旧版结尾镜头",
                "created_at": "2026-11-28T10:00:00+00:00",
            },
            {
                "id": "v2",
                "label": "V2 复剪",
                "filename": "review-v2.mp4",
                "url": "/static/videos/review-v2.mp4",
                "poster": "/static/videos/review-v2-poster.jpg",
                "duration_ms": 10_000,
                "sha256": _sha(VIDEOS / "review-v2.mp4"),
                "note": "10 秒复剪，结尾镜头已删",
                "created_at": "2026-11-28T21:40:00+00:00",
            },
        ],
        "comments": [
            {
                "id": "C1", "version": "v1", "start_ms": 2000, "end_ms": 4200,
                "kind": "画面", "text": "开场灯牌偏灰，提亮半档；桌角穿帮一并修掉。",
                "status": "待处理", "created_at": "2026-11-28T10:20:00+00:00", "updated_at": "2026-11-28T10:20:00+00:00",
            },
            {
                "id": "C2", "version": "v1", "start_ms": 7200, "end_ms": 8100,
                "kind": "声音", "text": "环境声压住旁白，对白轨提高 2 dB。",
                "status": "已处理", "created_at": "2026-11-28T10:31:00+00:00", "updated_at": "2026-11-28T11:05:00+00:00",
            },
            {
                "id": "C3", "version": "v1", "start_ms": 9200, "end_ms": 11000,
                "kind": "剪辑", "text": "旧版结尾镜头；V2 已删，若复用得重新选点。",
                "status": "待处理", "created_at": "2026-11-28T10:44:00+00:00", "updated_at": "2026-11-28T10:44:00+00:00",
            },
            {
                "id": "C4", "version": "v2", "start_ms": 4000, "end_ms": 5400,
                "kind": "字幕", "text": "第二行字幕断句太碎，改成「他没有回头，只是把灯关了」。",
                "status": "待处理", "created_at": "2026-11-28T21:52:00+00:00", "updated_at": "2026-11-28T21:52:00+00:00",
            },
            {
                "id": "C5", "version": "v2", "start_ms": 8000, "end_ms": 9600,
                "kind": "画面", "text": "结尾黑场多留了半秒，压到 00:09.200 收。",
                "status": "待复核", "created_at": "2026-11-28T22:00:00+00:00", "updated_at": "2026-11-28T22:02:00+00:00",
            },
        ],
    }


def ensure_project() -> dict[str, Any]:
    rec = store.latest(KIND)
    if rec is None:
        project = seed_project()
        save_project(project)
        return project
    return rec["fields"]


def save_project(project: dict[str, Any]) -> str:
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = build_result(project, project.get("selected_version") or "v2")
    record_id = uuid4().hex[:12]
    store.save(KIND, "ok", project, result, record_id)
    return record_id


def reset_project() -> dict[str, Any]:
    project = seed_project()
    save_project(project)
    return project


def add_project_comment(project: dict[str, Any], version_id: str, start: Any, end: Any, kind: str, text: str) -> dict[str, Any]:
    updated = add_comment(project, version_id, start, end, kind, text)
    updated["selected_version"] = version_id
    save_project(updated)
    return updated


def change_status(project: dict[str, Any], comment_id: str, status: str) -> dict[str, Any]:
    updated = set_status(project, comment_id, status)
    selected = next((c["version"] for c in updated["comments"] if c["id"] == comment_id), updated.get("selected_version", "v1"))
    updated["selected_version"] = selected
    save_project(updated)
    return updated


def import_project_version(project: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    updated = add_version(project, **kwargs)
    updated["selected_version"] = updated["versions"][-1]["id"]
    save_project(updated)
    return updated


def view(project: dict[str, Any], selected_version: str | None = None) -> dict[str, Any]:
    return build_view(project, selected_version)


def current_result(project: dict[str, Any], selected_version: str | None = None) -> dict[str, Any]:
    return build_result(project, selected_version)


__all__ = [
    "DomainError", "ensure_project", "save_project", "reset_project", "add_project_comment",
    "change_status", "import_project_version", "view", "current_result", "ROOT",
]
