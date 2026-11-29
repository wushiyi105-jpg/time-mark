"""审片意见：版本、整数毫秒区间、跨版本保留和状态流转。"""
from __future__ import annotations

import copy
import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Any, cast

LOCAL_TZ = timezone(timedelta(hours=8))
KINDS = ("画面", "声音", "字幕", "剪辑")
STATUSES = ("待处理", "待复核", "已处理")
STATUS_LABELS = {"待处理": "待处理", "待复核": "待复核", "已处理": "已处理"}


class DomainError(ValueError):
    """可以直接展示给用户的业务错误。"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def local_time(value: str) -> str:
    """把存下来的 UTC ISO 时间转成本机（Asia/Shanghai）显示。"""
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(value)[:16]


def local_date(value: str) -> str:
    return local_time(value)[:10]


def timecode(value: int) -> str:
    value = max(0, int(value))
    minutes, rem = divmod(value, 60_000)
    seconds, ms = divmod(rem, 1000)
    return f"{minutes:02d}:{seconds:02d}.{ms:03d}"


def _int(value: Any, label: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise DomainError(f"{label}必须是整数毫秒") from None
    if number < 0:
        raise DomainError(f"{label}不能小于 0")
    return number


def _version(project: dict[str, Any], version_id: str) -> dict[str, Any]:
    for version in project.get("versions", []):
        if version["id"] == version_id:
            return version
    raise DomainError(f"未知版本：{version_id}")


def validate_range(version: dict[str, Any], start: Any, end: Any) -> tuple[int, int]:
    start_ms = _int(start, "起点")
    end_ms = _int(end, "终点")
    if end_ms <= start_ms:
        raise DomainError("终点必须晚于起点")
    if end_ms > int(version["duration_ms"]):
        raise DomainError(f"终点 {timecode(end_ms)} 超出 {version['label']} 时长 {timecode(int(version['duration_ms']))}")
    return start_ms, end_ms


def add_comment(project: dict[str, Any], version_id: str, start: Any, end: Any, kind: str, text: str) -> dict[str, Any]:
    """新增一条绑定当前版本的意见，返回新的项目快照。"""
    version = _version(project, version_id)
    start_ms, end_ms = validate_range(version, start, end)
    if kind not in KINDS:
        raise DomainError(f"意见类别必须是：{'、'.join(KINDS)}")
    cleaned = " ".join(str(text).split())
    if not cleaned:
        raise DomainError("意见内容不能为空")
    if len(cleaned) > 500:
        raise DomainError("意见内容不能超过 500 字")
    result = copy.deepcopy(project)
    numeric = [int(c["id"][1:]) for c in result.get("comments", []) if c["id"][1:].isdigit()]
    comment_id = f"C{max(numeric, default=0) + 1}"
    comment = {
        "id": comment_id,
        "version": version_id,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "kind": kind,
        "text": cleaned,
        "status": "待处理",
        "created_at": _now(),
        "updated_at": _now(),
    }
    result.setdefault("comments", []).append(comment)
    result["updated_at"] = _now()
    return result


def set_status(project: dict[str, Any], comment_id: str, status: str) -> dict[str, Any]:
    if status not in STATUSES:
        raise DomainError(f"状态必须是：{'、'.join(STATUSES)}")
    for comment in project.get("comments", []):
        if comment["id"] == comment_id:
            result = copy.deepcopy(project)
            for item in result["comments"]:
                if item["id"] == comment_id:
                    item["status"] = status
                    item["updated_at"] = _now()
            result["updated_at"] = _now()
            return result
    raise DomainError(f"找不到意见：{comment_id}")


def add_version(project: dict[str, Any], filename: str, url: str, duration_ms: int, sha256: str, note: str = "") -> dict[str, Any]:
    """登记一个已经保存到本机的新视频版本。"""
    duration_ms = _int(duration_ms, "视频时长")
    if duration_ms < 1000 or duration_ms > 600_000:
        raise DomainError("视频时长必须在 1 秒到 10 分钟之间")
    digest = str(sha256).strip().lower()
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise DomainError("视频哈希必须是 64 位小写十六进制")
    for version in project.get("versions", []):
        if version.get("sha256") == digest:
            raise DomainError(f"同一视频已作为 {version['id'].upper()} 导入，未重复登记")
    result = copy.deepcopy(project)
    numeric = [int(v["id"][1:]) for v in result.get("versions", []) if v["id"][1:].isdigit()]
    next_number = max(numeric, default=0) + 1
    result.setdefault("versions", []).append({
        "id": f"v{next_number}",
        "label": f"V{next_number} 导入版",
        "filename": str(filename)[:120],
        "url": url,
        "duration_ms": duration_ms,
        "sha256": digest,
        "note": (note.strip() or "用户导入的视频")[:160],
        "created_at": _now(),
    })
    result["updated_at"] = _now()
    return result


def build_view(project: dict[str, Any], selected_version: str | None = None) -> dict[str, Any]:
    project = copy.deepcopy(project)
    project["updated_local"] = local_time(project.get("updated_at", ""))
    versions = project.get("versions", [])
    if not versions:
        raise DomainError("项目还没有视频版本")
    selected_candidate = selected_version or project.get("selected_version")
    selected_id = cast(str, selected_candidate if any(v["id"] == selected_candidate for v in versions) else versions[0]["id"])
    selected = _version(project, selected_id)
    comments = project.get("comments", [])
    current = sorted((c for c in comments if c["version"] == selected_id), key=lambda c: (c["start_ms"], c["id"]))
    old = sorted((c for c in comments if c["version"] != selected_id), key=lambda c: (c["version"], c["start_ms"]))
    open_count = sum(1 for c in comments if c["status"] != "已处理")
    for version in versions:
        mine = [c for c in comments if c["version"] == version["id"]]
        version["comment_count"] = len(mine)
        version["open_count"] = sum(1 for c in mine if c["status"] != "已处理")
        version["timecode"] = timecode(int(version["duration_ms"]))
        version["sha_short"] = str(version.get("sha256", ""))[:10]
    for comment in comments:
        comment["start"] = timecode(comment["start_ms"])
        comment["end"] = timecode(comment["end_ms"])
        comment["range"] = f"{comment['start']} – {comment['end']}"
        comment["status_label"] = STATUS_LABELS.get(comment["status"], comment["status"])
        comment["is_old"] = comment["version"] != selected_id
    for comment in current:
        comment["left_pct"] = round(comment["start_ms"] / int(selected["duration_ms"]) * 100, 3)
        comment["width_pct"] = round(max(0.4, (comment["end_ms"] - comment["start_ms"]) / int(selected["duration_ms"]) * 100), 3)
    return {
        "project": project,
        "versions": versions,
        "selected": selected,
        "selected_id": selected_id,
        "current": current,
        "old": old,
        "counts": {
            "total": len(comments),
            "current": len(current),
            "old": len(old),
            "open": open_count,
            "current_open": sum(1 for c in current if c["status"] != "已处理"),
        },
    }


def build_result(project: dict[str, Any], selected_version: str | None = None) -> dict[str, Any]:
    view = build_view(project, selected_version)
    selected = view["selected"]
    comments = project.get("comments", [])
    rows = []
    for comment in sorted(comments, key=lambda c: (c["version"], c["start_ms"], c["id"])):
        version = _version(project, comment["version"])
        rows.append([
            comment["id"],
            f"{timecode(int(comment['start_ms']))}–{timecode(int(comment['end_ms']))}",
            comment["kind"],
            comment["text"],
            STATUS_LABELS.get(comment["status"], comment["status"]),
            f"{version['id'].upper()} · {'旧版' if comment['version'] != selected['id'] else '当前版'}",
            local_date(comment.get("created_at", "")),
        ])
    version_rows = [
        [v["id"].upper(), v["label"], v["timecode"], v["comment_count"], v["open_count"], v["sha_short"], "✓" if v["id"] == selected["id"] else ""]
        for v in view["versions"]
    ]
    open_count = sum(1 for c in comments if c["status"] == "待处理")
    review_count = sum(1 for c in comments if c["status"] == "待复核")
    summary = f"{selected['label']} 共 {view['counts']['current']} 条意见，{view['counts']['current_open']} 条未结；另有 {view['counts']['old']} 条旧版意见仍指向原视频。"
    sections = [
        {"heading": "全部意见", "type": "table", "columns": ["ID", "时间", "类别", "内容", "状态", "版本", "日期"], "rows": rows},
        {"heading": "版本对照", "type": "table", "columns": ["版本", "名称", "时长", "意见数", "未处理", "视频 SHA-256", "当前"], "rows": version_rows},
        {"heading": "复核提示", "type": "list", "items": [
            f"{view['counts']['old']} 条意见属于其他版本；切换版本后位置不自动迁移，需要人工重新选点。",
            f"{open_count} 条待处理、{review_count} 条待复核，导出前按剪辑师回执逐条确认。",
        ]},
    ]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["comment_id", "version", "version_label", "start_ms", "end_ms", "start", "end", "kind", "text", "status", "scope", "created_at", "created_at_local"])
    for comment in sorted(comments, key=lambda c: (c["version"], c["start_ms"], c["id"])):
        writer.writerow([
            comment["id"], comment["version"], _version(project, comment["version"])["label"],
            comment["start_ms"], comment["end_ms"], timecode(int(comment["start_ms"]), ), timecode(int(comment["end_ms"])),
            comment["kind"], comment["text"], comment["status"],
            "old" if comment["version"] != selected["id"] else "current", comment.get("created_at", ""),
            local_time(comment.get("created_at", "")),
        ])
    return {
        "title": f"{project['name']} · 修改单",
        "status": "ok",
        "summary": summary,
        "metrics": [
            {"label": "意见总数", "value": str(len(comments))},
            {"label": "当前版未结", "value": str(view["counts"]["current_open"]), "tone": "bad" if view["counts"]["current_open"] else "good"},
            {"label": "旧版意见", "value": str(view["counts"]["old"])},
        ],
        "sections": sections,
        "artifact": {"filename": f"time-mark-{selected['id']}-review.csv", "content": out.getvalue()},
        "selected_version": selected["id"],
    }
