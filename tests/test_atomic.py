"""并发与过期提交：不能因为两个页面同时提交就丢掉一条意见。"""
from concurrent.futures import ThreadPoolExecutor

import pytest

from time_mark.app.review import (
    DomainError,
    add_project_comment_atomic,
    ensure_project,
    import_project_version_atomic,
)


def test_parallel_comments_are_serialized_and_all_kept():
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda i: add_project_comment_atomic("v2", 1000 + i * 100, 1500 + i * 100, "画面", f"并行意见 {i}"),
            range(2),
        ))
    assert results
    latest = ensure_project()
    texts = [c["text"] for c in latest["comments"]]
    assert "并行意见 0" in texts
    assert "并行意见 1" in texts


def test_parallel_version_imports_keep_both_hashes():
    hashes = ["a" * 64, "b" * 64]
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(
            lambda i: import_project_version_atomic(
                f"parallel-{i}.mp4", f"/media/parallel-{i}.mp4", 10_000, hashes[i], f"并行导入 {i}"
            ),
            range(2),
        ))
    latest = ensure_project()
    imported = [v for v in latest["versions"] if v["sha256"] in hashes]
    assert len(imported) == 2


def test_stale_revision_is_rejected_and_retry_after_refresh_works():
    project = ensure_project()
    revision = project["revision"]
    add_project_comment_atomic("v2", 6100, 6900, "声音", "先提交的意见", revision)
    with pytest.raises(DomainError, match="页面已更新"):
        add_project_comment_atomic("v2", 6100, 6900, "声音", "过期页面的意见", revision)
    latest = ensure_project()
    assert any(c["text"] == "先提交的意见" for c in latest["comments"])
    retried = add_project_comment_atomic("v2", 6100, 6900, "声音", "刷新后重试的意见", latest["revision"])
    assert any(c["text"] == "刷新后重试的意见" for c in retried["comments"])
