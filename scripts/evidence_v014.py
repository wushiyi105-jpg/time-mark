"""v0.1.4 UI evidence: real server + Edge; reject pure-audio MP4/WebM.

The server must be started separately with TIME_MARK_DB pointing at a disposable
database. This script resets the review project, uploads the two audio-only
fixtures through the real form, and records the 400 pages plus workbench shots.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import struct
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8044"
DB = Path(os.getenv("TIME_MARK_DB", str(ROOT / "data" / "evidence-v0.1.4.db")))
SHOTS = ROOT / "assets" / "shots"
EVIDENCE = ROOT / "assets" / "evidence"
AUDIO_MP4 = ROOT / "tests" / "fixtures" / "audio-only.mp4"
AUDIO_WEBM = ROOT / "tests" / "fixtures" / "audio-only.webm"
UPLOADS = ROOT / "data" / "uploads"

SHOTS.mkdir(parents=True, exist_ok=True)
EVIDENCE.mkdir(parents=True, exist_ok=True)
for old in SHOTS.glob("time-mark-v0.1.4-*"):
    old.unlink()

shots: list[dict[str, object]] = []


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return 0, 0
    return struct.unpack(">II", data[16:24])


def shot(page, name: str) -> Path:
    path = SHOTS / f"time-mark-v0.1.4-{name}.png"
    page.screenshot(path=str(path), full_page=False)
    width, height = png_size(path)
    shots.append(
        {
            "name": path.name,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
            "width": width,
            "height": height,
        }
    )
    return path


def upload_names() -> list[str]:
    return sorted(
        path.name for path in UPLOADS.iterdir()
        if path.name.startswith("upload-") or path.name.startswith("probe-")
    )


def upload_audio(page, audio: Path, filename: str, note: str) -> dict[str, object]:
    page.goto(BASE + "/app?version=v2", wait_until="networkidle")
    page.locator(".import-box summary").click()
    page.set_input_files("#video-file", str(audio))
    page.wait_for_function(
        "() => { const b = document.querySelector('#import-submit'); return b && !b.disabled; }",
        timeout=10_000,
    )
    page.fill('input[name="note"]', note)
    with page.expect_response(
        lambda r: r.request.method == "POST" and "/app/versions" in r.url
    ) as info:
        page.locator("#import-submit").click()
    response = info.value
    if response.status in (301, 302, 303, 307, 308):
        page.wait_for_load_state("networkidle")
    else:
        page.wait_for_function(
            "() => document.body.innerText.includes('纯音频')",
            timeout=10_000,
        )
    body = page.locator("body").inner_text()
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(100)
    return {
        "file": filename,
        "status": response.status if response is not None else None,
        "url": page.url,
        "body_has_audio_error": "纯音频" in body,
        "body_excerpt": body[:500],
    }


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    browser_version = browser.version

    desktop = browser.new_context(viewport={"width": 1280, "height": 1000}, device_scale_factor=1)
    page = desktop.new_page()
    page.request.post(BASE + "/app/reset")
    page.goto(BASE + "/app?version=v2", wait_until="networkidle")
    shot(page, "workbench-1280")
    before_uploads = upload_names()
    conn = sqlite3.connect(DB)
    try:
        before_records = conn.execute(
            "SELECT COUNT(*) FROM records WHERE kind='review-project'"
        ).fetchone()[0]
    finally:
        conn.close()
    desktop_error = upload_audio(page, AUDIO_MP4, "audio-only.mp4", "纯音频 MP4，不应登记")
    shot(page, "audio-mp4-1280")
    desktop.close()

    mobile = browser.new_context(
        viewport={"width": 390, "height": 844},
        is_mobile=True,
        has_touch=True,
        device_scale_factor=1,
    )
    mp = mobile.new_page()
    mp.goto(BASE + "/app?version=v2", wait_until="networkidle")
    shot(mp, "workbench-390")
    mobile_error = upload_audio(mp, AUDIO_WEBM, "audio-only.webm", "纯音频 WebM，不应登记")
    shot(mp, "audio-webm-390")
    mobile.close()

    browser.close()

after_uploads = upload_names()
conn = sqlite3.connect(DB)
try:
    after_records = conn.execute(
        "SELECT COUNT(*) FROM records WHERE kind='review-project'"
    ).fetchone()[0]
    latest = conn.execute(
        "SELECT fields FROM records WHERE kind='review-project' ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
finally:
    conn.close()
latest_fields = json.loads(latest[0]) if latest else {}

evidence = {
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "base_url": BASE,
    "db": str(DB),
    "db_bytes": DB.stat().st_size,
    "browser": {"engine": "Microsoft Edge", "version": browser_version, "headless": True},
    "screenshots": shots,
    "upload": {
        "fixtures": {
            "audio-only.mp4": {"bytes": AUDIO_MP4.stat().st_size, "sha256": sha256(AUDIO_MP4)},
            "audio-only.webm": {"bytes": AUDIO_WEBM.stat().st_size, "sha256": sha256(AUDIO_WEBM)},
        },
        "desktop_mp4": desktop_error,
        "mobile_webm": mobile_error,
        "uploads_before": before_uploads,
        "uploads_after": after_uploads,
        "residue_unchanged": before_uploads == after_uploads,
    },
    "records": {
        "before": before_records,
        "after": after_records,
        "unchanged": before_records == after_records,
        "latest_versions": len(latest_fields.get("versions", [])),
    },
    "boundaries": [
        "手机为 Playwright + Microsoft Edge 390×844 模拟，不是真机。",
        "真实用户 0、真实模型 Key 0；未调用模型。",
        "本机无 Docker，本轮不声明 Docker。",
        "纯音频样本由 ffmpeg 生成，仅用于类型边界验证。",
    ],
}
(EVIDENCE / "time-mark-v0.1.4-ui.json").write_text(
    json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print(json.dumps({
    "screenshots": len(shots),
    "desktop": desktop_error["status"],
    "mobile": mobile_error["status"],
    "uploads_unchanged": before_uploads == after_uploads,
    "records_unchanged": before_records == after_records,
}, ensure_ascii=False))
