import csv
import io

import pytest

from time_mark.app.review import seed_project
from time_mark.domain.anchors import (
    DomainError,
    add_comment,
    add_version,
    build_result,
    build_view,
    set_status,
    timecode,
)


def test_seed_has_two_versions_and_old_comment_stays_on_v1():
    project = seed_project()
    assert [v["id"] for v in project["versions"]] == ["v1", "v2"]
    assert project["versions"][0]["duration_ms"] == 12000
    assert project["versions"][1]["duration_ms"] == 10000
    view = build_view(project, "v2")
    assert view["selected_id"] == "v2"
    assert {c["id"] for c in view["current"]} == {"C4", "C5"}
    assert {c["id"] for c in view["old"]} == {"C1", "C2", "C3"}
    old = next(c for c in view["old"] if c["id"] == "C3")
    assert old["version"] == "v1"
    assert old["start_ms"] == 9200


def test_comment_requires_ordered_range_inside_version():
    project = seed_project()
    with pytest.raises(DomainError, match="晚于起点"):
        add_comment(project, "v2", 3000, 3000, "字幕", "无效")
    with pytest.raises(DomainError, match="超出"):
        add_comment(project, "v2", 9000, 10001, "画面", "超时长")
    with pytest.raises(DomainError, match="类别"):
        add_comment(project, "v2", 1000, 2000, "颜色", "非法类别")
    with pytest.raises(DomainError, match="未知版本"):
        add_comment(project, "v9", 1000, 2000, "画面", "未知版本")


def test_comment_gets_next_id_and_status_transitions():
    project = seed_project()
    updated = add_comment(project, "v2", 6100, 6900, "声音", "对白尾音被切")
    assert updated["comments"][-1]["id"] == "C6"
    assert updated["comments"][-1]["status"] == "待处理"
    assert len(project["comments"]) == 5
    reviewing = set_status(updated, "C6", "待复核")
    assert next(c for c in reviewing["comments"] if c["id"] == "C6")["status"] == "待复核"
    done = set_status(reviewing, "C6", "已处理")
    assert next(c for c in done["comments"] if c["id"] == "C6")["status"] == "已处理"


def test_duplicate_hash_is_rejected_for_uploaded_version():
    project = seed_project()
    with pytest.raises(DomainError, match="已作为"):
        add_version(project, "same.mp4", "/media/same.mp4", 10000, project["versions"][1]["sha256"])
    with pytest.raises(DomainError, match="64 位"):
        add_version(project, "bad.mp4", "/media/bad.mp4", 10000, "not-a-hash")


def test_csv_is_one_uniform_table_and_keeps_old_scope():
    project = seed_project()
    result = build_result(project, "v2")
    rows = list(csv.reader(io.StringIO(result["artifact"]["content"])))
    assert len({len(row) for row in rows}) == 1
    assert len(rows[0]) == 13
    assert rows[0] == ["comment_id", "version", "version_label", "start_ms", "end_ms", "start", "end", "kind", "text", "status", "scope", "created_at", "created_at_local"]
    assert any(row[0] == "C3" and row[10] == "old" for row in rows[1:])
    assert rows[1][12][:4] == "2026"
    assert "旧版" in result["summary"]
    assert timecode(9200) == "00:09.200"
