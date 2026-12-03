"""审片台应用服务：项目快照、版本导入、状态流转与导出。"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from time_mark.adapters.db import init_db, store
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
                "id": "C1",
                "version": "v1",
                "start_ms": 2000,
                "end_ms": 4200,
                "kind": "画面",
                "text": "开场灯牌偏灰，提亮半档；桌角穿帮一并修掉。",
                "status": "待处理",
                "created_at": "2026-11-28T10:20:00+00:00",
                "updated_at": "2026-11-28T10:20:00+00:00",
            },
            {
                "id": "C2",
                "version": "v1",
                "start_ms": 7200,
                "end_ms": 8100,
                "kind": "声音",
                "text": "环境声压住旁白，对白轨提高 2 dB。",
                "status": "已处理",
                "created_at": "2026-11-28T10:31:00+00:00",
                "updated_at": "2026-11-28T11:05:00+00:00",
            },
            {
                "id": "C3",
                "version": "v1",
                "start_ms": 9200,
                "end_ms": 11000,
                "kind": "剪辑",
                "text": "旧版结尾镜头；V2 已删，若复用得重新选点。",
                "status": "待处理",
                "created_at": "2026-11-28T10:44:00+00:00",
                "updated_at": "2026-11-28T10:44:00+00:00",
            },
            {
                "id": "C4",
                "version": "v2",
                "start_ms": 4000,
                "end_ms": 5400,
                "kind": "字幕",
                "text": "第二行字幕断句太碎，改成「他没有回头，只是把灯关了」。",
                "status": "待处理",
                "created_at": "2026-11-28T21:52:00+00:00",
                "updated_at": "2026-11-28T21:52:00+00:00",
            },
            {
                "id": "C5",
                "version": "v2",
                "start_ms": 8000,
                "end_ms": 9600,
                "kind": "画面",
                "text": "结尾黑场多留了半秒，压到 00:09.200 收。",
                "status": "待复核",
                "created_at": "2026-11-28T22:00:00+00:00",
                "updated_at": "2026-11-28T22:02:00+00:00",
            },
        ],
    }


def ensure_project() -> dict[str, Any]:
    rec = store.latest(KIND)
    if rec is None:
        return reset_project()
    project = rec["fields"]
    # 旧库没有 revision 字段；最新记录 id 就是这一版的修订号。
    project["revision"] = rec["id"]
    return project


def save_project(project: dict[str, Any]) -> str:
    """兼容入口：把给定快照直接落库。业务路由使用下面的 *_atomic。"""
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    result = build_result(project, project.get("selected_version") or "v2")
    record_id = uuid4().hex[:12]
    project["revision"] = record_id
    store.save(KIND, "ok", project, result, record_id)
    return record_id


def _check_revision(base_revision: str, current_revision: str | None) -> None:
    if base_revision and base_revision != (current_revision or ""):
        raise DomainError("页面已更新（可能有其他人先提交），请刷新到最新意见后再重试。")


def _mutate(
    action: Callable[[dict[str, Any] | None, str | None], tuple[dict[str, Any], dict[str, Any]]],
) -> dict[str, Any]:
    updated, _ = store.mutate(KIND, action)
    return updated


def reset_project() -> dict[str, Any]:
    init_db()

    def action(_current: dict[str, Any] | None, _revision: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
        project = seed_project()
        return project, build_result(project, "v2")

    return _mutate(action)


def add_project_comment_atomic(
    version_id: str, start: Any, end: Any, kind: str, text: str, base_revision: str = ""
) -> dict[str, Any]:
    def action(current: dict[str, Any] | None, revision: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
        project = current or seed_project()
        _check_revision(base_revision, revision)
        updated = add_comment(project, version_id, start, end, kind, text)
        updated["selected_version"] = version_id
        return updated, build_result(updated, version_id)

    return _mutate(action)


def change_status_atomic(comment_id: str, status: str, base_revision: str = "") -> dict[str, Any]:
    def action(current: dict[str, Any] | None, revision: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
        project = current or seed_project()
        _check_revision(base_revision, revision)
        updated = set_status(project, comment_id, status)
        selected = next(
            (c["version"] for c in updated["comments"] if c["id"] == comment_id),
            updated.get("selected_version", "v1"),
        )
        updated["selected_version"] = selected
        return updated, build_result(updated, selected)

    return _mutate(action)


def import_project_version_atomic(
    filename: str, url: str, duration_ms: int, sha256: str, note: str = "", base_revision: str = ""
) -> dict[str, Any]:
    def action(current: dict[str, Any] | None, revision: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
        project = current or seed_project()
        _check_revision(base_revision, revision)
        updated = add_version(project, filename, url, duration_ms, sha256, note)
        updated["selected_version"] = updated["versions"][-1]["id"]
        return updated, build_result(updated, updated["selected_version"])

    return _mutate(action)


def view(project: dict[str, Any], selected_version: str | None = None) -> dict[str, Any]:
    return build_view(project, selected_version)


def current_result(project: dict[str, Any], selected_version: str | None = None) -> dict[str, Any]:
    return build_result(project, selected_version)


__all__ = [
    "DomainError",
    "ensure_project",
    "save_project",
    "reset_project",
    "add_project_comment_atomic",
    "change_status_atomic",
    "import_project_version_atomic",
    "view",
    "current_result",
    "ROOT",
]
