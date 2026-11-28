import csv
import io
from pathlib import Path

from fastapi.testclient import TestClient

from time_mark.adapters.db import store
from time_mark.iface.web import app


def test_landing_and_workbench_render_real_video():
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert "真实样例的结果" in home.text
    assert "/static/videos/review-v1.mp4" in home.text
    assert "V1 初剪" in home.text
    app_page = client.get("/app")
    assert app_page.status_code == 200
    assert "/static/videos/review-v2.mp4" in app_page.text
    assert "加一条时间点意见" in app_page.text
    assert "导出修改单" in app_page.text


def test_add_comment_reload_export_and_snapshot():
    client = TestClient(app)
    response = client.post("/app/comments", data={
        "version": "v2", "start_ms": "6100", "end_ms": "6900", "kind": "声音", "text": "对白尾音被切，延长 80 ms。",
    }, follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    page = client.get(location)
    assert page.status_code == 200
    assert "对白尾音被切" in page.text
    assert "C6" in page.text
    csv_text = client.get("/app/export.csv?version=v2").text
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert len(rows) == 7
    c6 = next(row for row in rows[1:] if row[0] == "C6")
    assert c6[1] == "v2"
    assert client.get("/app/export.md?version=v2").status_code == 200
    latest = store.list("review-project", 1)[0]
    detail = client.get(f"/app/records/{latest['id']}")
    assert detail.status_code == 200
    assert "快照" in detail.text
    assert client.get(f"/app/records/{latest['id']}.csv").status_code == 200


def test_range_outside_duration_keeps_form_and_returns_400():
    client = TestClient(app, raise_server_exceptions=False)
    response = client.post("/app/comments", data={
        "version": "v2", "start_ms": "9000", "end_ms": "10001", "kind": "画面", "text": "不能悄悄截断",
    })
    assert response.status_code == 400
    assert "超出" in response.text
    assert "不能悄悄截断" in response.text
    assert "alert" in response.text


def test_status_change_and_version_switch_preserve_old_comments():
    client = TestClient(app)
    response = client.post("/app/comments/C4/status", data={"status": "已处理", "version": "v2"}, follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/app?version=v2")
    assert "C4" in page.text
    assert "重新打开" in page.text
    old = client.get("/app?version=v1&anchor=C3")
    assert old.status_code == 200
    assert "旧版结尾镜头" in old.text
    assert "C5" in old.text  # V2 的 C5 在 V1 视图里显示为其他版本意见


def test_uploaded_video_gets_new_version_and_duplicate_is_409():
    client = TestClient(app)
    sample = Path(__file__).resolve().parents[1] / "static" / "videos" / "review-v2.mp4"
    original = sample.read_bytes()
    duplicate = client.post("/app/versions", files={"file": ("review-v2.mp4", original, "video/mp4")},
                            data={"duration_ms": "10000"})
    assert duplicate.status_code == 409
    assert "已作为" in duplicate.text
    changed = original + b"\n"
    imported = client.post("/app/versions", files={"file": ("review-v2-copy.mp4", changed, "video/mp4")},
                           data={"duration_ms": "10000", "note": "客户端回片"})
    assert imported.status_code == 200  # TestClient follows the 303 redirect
    assert "V3 导入版" in imported.text
    assert "客户端回片" in imported.text
    assert "/media/upload-" in imported.text


def test_bad_upload_content_is_rejected():
    client = TestClient(app)
    bad = client.post("/app/versions", files={"file": ("fake.mp4", b"not a video", "video/mp4")},
                      data={"duration_ms": "3000"})
    assert bad.status_code == 400
    assert "不是可播放" in bad.text
