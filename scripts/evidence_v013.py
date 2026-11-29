"""v0.1.3 UI evidence: real server + Edge headless; mobile/weak-net are simulated by Playwright/CDP."""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import struct
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8044"
DB = ROOT / "data" / "evidence-v0.1.3.db"
SHOTS = ROOT / "assets" / "shots"
EVIDENCE = ROOT / "assets" / "evidence"
VIDEO_CAPTURE = ROOT / "data" / "time-mark-v013-video"
CORRUPT = ROOT / "data" / "corrupt-ftyp.mp4"
SAMPLE = ROOT / "assets" / "time-mark-import-demo-v3.mp4"

for folder in (SHOTS, EVIDENCE, VIDEO_CAPTURE):
    folder.mkdir(parents=True, exist_ok=True)
for old in SHOTS.glob("time-mark-v0.1.3-*"):
    old.unlink()
shutil.rmtree(VIDEO_CAPTURE, ignore_errors=True)
VIDEO_CAPTURE.mkdir(parents=True, exist_ok=True)
CORRUPT.write_bytes(b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isomiso2" + b"\x00" * 48)

shots: list[dict[str, object]] = []
recordings: list[dict[str, object]] = []


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return 0, 0
    return struct.unpack(">II", data[16:24])


def shot(page, name: str, full_page: bool = False) -> Path:
    path = SHOTS / f"time-mark-v0.1.3-{name}.png"
    page.screenshot(path=str(path), full_page=full_page)
    width, height = png_size(path)
    shots.append({"name": path.name, "bytes": path.stat().st_size, "sha256": sha256(path), "width": width, "height": height})
    return path


def contrast_data(page) -> dict[str, object]:
    return page.evaluate("""
    () => {
      function rgb(value) {
        const m = value.match(/[\\d.]+/g);
        return m ? m.slice(0,3).map(Number) : [0,0,0];
      }
      function lum(c) {
        const v = c.map(x => { x /= 255; return x <= 0.03928 ? x/12.92 : Math.pow((x+0.055)/1.055, 2.4); });
        return 0.2126*v[0] + 0.7152*v[1] + 0.0722*v[2];
      }
      function bgOf(el) {
        let node = el;
        while (node) {
          const c = getComputedStyle(node).backgroundColor;
          if (c && !c.endsWith(', 0)') && c !== 'transparent' && c !== 'rgba(0, 0, 0, 0)') return rgb(c);
          node = node.parentElement;
        }
        return rgb(getComputedStyle(document.body).backgroundColor);
      }
      function ratio(el) {
        const fg = rgb(getComputedStyle(el).color), bg = bgOf(el);
        const a = lum(fg), b = lum(bg);
        return Math.round(((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05))*100)/100;
      }
      const sel = ['.deck', '.fine', '.text-btn', '.note-card p', '.open-count', '.btn', '.old-link', '.alert'];
      return Object.fromEntries(sel.map(s => {
        const el = document.querySelector(s);
        return [s, el ? {fg: getComputedStyle(el).color, bg: getComputedStyle(el).backgroundColor, ratio: ratio(el)} : null];
      }));
    }
    """)


def touch_targets(page) -> list[dict[str, object]]:
    return page.evaluate("""
    () => [...document.querySelectorAll('.btn, .text-btn, button[type="submit"]')].map(el => {
      const r = el.getBoundingClientRect();
      return {text: (el.textContent || '').trim().slice(0, 30), width: Math.round(r.width*10)/10,
              height: Math.round(r.height*10)/10, cls: el.className};
    })
    """)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    browser_version = browser.version
    desktop = browser.new_context(viewport={"width": 1280, "height": 1000}, device_scale_factor=1)
    page = desktop.new_page()
    page.request.post(BASE + "/app/reset")
    page.goto(BASE + "/", wait_until="networkidle")
    shot(page, "landing-1280")
    page.goto(BASE + "/app?version=v2", wait_until="networkidle")
    shot(page, "workbench-1280")
    page.goto(BASE + "/app/settings", wait_until="networkidle")
    shot(page, "settings-1280")

    # 过期提交：两个页面拿同一个 revision，A 先提交，B 必须被 409 拦下并可刷新重试。
    page.goto(BASE + "/app?version=v2", wait_until="networkidle")
    old_revision = page.locator('input[name="base_revision"]').first.input_value()
    page2 = desktop.new_page()
    page2.goto(BASE + "/app?version=v2", wait_until="networkidle")
    page.fill('input[name="start_ms"]', "6100")
    page.fill('input[name="end_ms"]', "6900")
    page.select_option('select[name="kind"]', "声音")
    page.fill('input[name="text"]', "并发页面 A 先提交")
    with page.expect_response(lambda r: r.request.method == "POST" and "/app/comments" in r.url) as response_a:
        page.click('#comment-form button[type="submit"]')
    page.wait_for_selector(".notice-bar", timeout=10000)
    status_a = response_a.value.status
    page2.fill('input[name="start_ms"]', "6100")
    page2.fill('input[name="end_ms"]', "6900")
    page2.select_option('select[name="kind"]', "声音")
    page2.fill('input[name="text"]', "旧页面 B 应该被拦下")
    with page2.expect_response(lambda r: r.request.method == "POST" and "/app/comments" in r.url) as response_b:
        page2.click('#comment-form button[type="submit"]')
    page2.wait_for_selector("#client-error:not([hidden])", timeout=10000)
    stale_text = page2.locator("#client-error").inner_text()
    status_b = response_b.value.status
    page2.wait_for_timeout(500)
    shot(page2, "stale-409-1280")
    page2.reload(wait_until="networkidle")
    new_revision = page2.locator('input[name="base_revision"]').first.input_value()
    page2.fill('input[name="start_ms"]', "6100")
    page2.fill('input[name="end_ms"]', "6900")
    page2.select_option('select[name="kind"]', "声音")
    page2.fill('input[name="text"]', "刷新后重试成功")
    with page2.expect_response(lambda r: r.request.method == "POST" and "/app/comments" in r.url) as response_retry:
        page2.click('#comment-form button[type="submit"]')
    page2.wait_for_selector(".notice-bar", timeout=10000)
    status_retry = response_retry.value.status
    page2.close()

    # 正常导入：浏览器先读 8 秒，服务端 ffmpeg 再实测 8 秒。
    page.goto(BASE + "/app?version=v2", wait_until="networkidle")
    page.locator(".import-box summary").click()
    page.set_input_files("#video-file", str(SAMPLE))
    page.wait_for_function("document.getElementById('duration-ms').value === '8000'", timeout=10000)
    with page.expect_response(lambda r: r.request.method == "POST" and "/app/versions" in r.url) as response_import:
        page.click("#import-submit")
    page.wait_for_function("location.search.includes('version=v3')", timeout=10000)
    page.wait_for_selector(".notice-bar", timeout=10000)
    status_import = response_import.value.status
    v3_url = page.url
    shot(page, "version-import-1280")
    desktop.close()

    # 手机主流程，连同录屏。
    mobile = browser.new_context(
        viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
        device_scale_factor=1, record_video_dir=str(VIDEO_CAPTURE), record_video_size={"width": 390, "height": 844},
    )
    mp = mobile.new_page()
    mp.goto(BASE + "/app?version=v2", wait_until="networkidle")
    shot(mp, "workbench-390")
    touch = touch_targets(mp)
    contrast = contrast_data(mp)

    # 打点：加一条 6.1–6.9 秒意见。
    mp.fill('input[name="start_ms"]', "6100")
    mp.fill('input[name="end_ms"]', "6900")
    mp.select_option('select[name="kind"]', "声音")
    mp.fill('input[name="text"]', "手机打点：对白尾音被切，延长 80 ms。")
    with mp.expect_response(lambda r: r.request.method == "POST" and "/app/comments" in r.url) as mobile_comment_resp:
        mp.click('#comment-form button[type="submit"]')
    mp.wait_for_selector(".notice-bar", timeout=10000)
    mobile_comment_status = mobile_comment_resp.value.status
    shot(mp, "comment-390")
    mp.locator(".note-card").filter(has_text="手机打点：对白尾音被切").scroll_into_view_if_needed()
    shot(mp, "comment-card-390")

    # 状态变更：C4 送复核。
    with mp.expect_response(lambda r: r.request.method == "POST" and "/status" in r.url) as mobile_status_resp:
        mp.locator('.note-card[data-id="C4"] button[value="待复核"]').click()
    mp.wait_for_selector(".notice-bar", timeout=10000)
    mobile_status_status = mobile_status_resp.value.status
    mobile_status_notice = mp.locator(".notice-bar").inner_text()
    shot(mp, "status-390")
    mp.locator('.note-card[data-id="C4"]').scroll_into_view_if_needed()
    shot(mp, "status-card-390")

    # 旧版回跳：V2 点 C3 回 V1，视频应跳到 9.2 秒。
    mp.locator('.old-note[href*="anchor=C3"]').first.click()
    mp.wait_for_load_state("networkidle")
    mp.wait_for_function("document.querySelector('video')?.currentTime >= 9.0", timeout=10000)
    old_jump = {
        "url": mp.url,
        "current_time": round(mp.locator("video").evaluate("v => v.currentTime"), 3),
        "anchor_flash": mp.locator('.note-card[data-id="C3"]').evaluate("el => el.classList.contains('flash')"),
    }
    shot(mp, "old-jump-390")

    # 异常：声明时长与服务端实测不一致。
    uploads_before_errors = sorted(path.name for path in (ROOT / "data" / "uploads").glob("upload-*"))
    mp.goto(BASE + "/app?version=v2", wait_until="networkidle")
    mp.locator(".import-box summary").click()
    mp.set_input_files("#video-file", str(SAMPLE))
    mp.wait_for_function("document.getElementById('duration-ms').value === '8000'", timeout=10000)
    mp.evaluate("document.getElementById('duration-ms').value = '5000'")
    with mp.expect_response(lambda r: r.request.method == "POST" and "/app/versions" in r.url) as mismatch_resp:
        mp.click("#import-submit")
    mp.wait_for_selector("#client-error:not([hidden])", timeout=10000)
    mismatch_text = mp.locator("#client-error").inner_text()
    mismatch_status = mismatch_resp.value.status
    mp.wait_for_timeout(600)
    shot(mp, "upload-mismatch-390")

    # 异常：文件头带 ftyp，但内容不能被 ffmpeg 解码。
    mp.set_input_files("#video-file", str(CORRUPT))
    mp.wait_for_timeout(300)
    mp.evaluate("document.getElementById('duration-ms').value = '3000'; document.getElementById('import-submit').disabled = false")
    with mp.expect_response(lambda r: r.request.method == "POST" and "/app/versions" in r.url) as corrupt_resp:
        mp.click("#import-submit")
    mp.wait_for_selector("#client-error:not([hidden])", timeout=10000)
    corrupt_text = mp.locator("#client-error").inner_text()
    corrupt_status = corrupt_resp.value.status
    mp.wait_for_timeout(600)
    shot(mp, "upload-corrupt-390")
    uploads_after_errors = sorted(path.name for path in (ROOT / "data" / "uploads").glob("upload-*"))
    rejected_uploads_unchanged = uploads_before_errors == uploads_after_errors

    # 回访快照详情。
    mp.goto(BASE + "/app/records", wait_until="networkidle")
    shot(mp, "records-390")
    mp.locator(".record-row").first.click()
    mp.wait_for_load_state("networkidle")
    revisit_url = mp.url
    shot(mp, "record-revisit-390")

    # 真实导出 CSV / Markdown。
    mp.goto(BASE + "/app?version=v2", wait_until="networkidle")
    csv_path = ROOT / "assets" / "time-mark-review-v0.1.3.csv"
    md_path = ROOT / "assets" / "time-mark-review-v0.1.3.md"
    with mp.expect_download() as csv_dl:
        mp.click('a[href="/app/export.csv?version=v2"]')
    csv_dl.value.save_as(str(csv_path))
    with mp.expect_download() as md_dl:
        mp.click('a[href="/app/export.md?version=v2"]')
    md_dl.value.save_as(str(md_path))

    # CDP 慢网：900ms 延迟下显示“正在保存…”，不是真机/真运营商网络。
    cdp = mp.context.new_cdp_session(mp)
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", {
        "offline": False, "latency": 900, "downloadThroughput": 200_000, "uploadThroughput": 100_000,
    })
    mp.goto(BASE + "/app?version=v2", wait_until="domcontentloaded")
    mp.fill('input[name="start_ms"]', "3000")
    mp.fill('input[name="end_ms"]', "3800")
    mp.select_option('select[name="kind"]', "字幕")
    mp.fill('input[name="text"]', "慢网下提交，按钮应保持忙态。")
    with mp.expect_response(lambda r: r.request.method == "POST" and "/app/comments" in r.url) as slow_resp:
        mp.click('#comment-form button[type="submit"]')
        mp.wait_for_timeout(350)
        busy_text = mp.locator('#comment-form button[type="submit"]').inner_text()
        shot(mp, "busy-slow-390")
    mp.wait_for_selector(".notice-bar", timeout=15000)
    slow_status = slow_resp.value.status
    cdp.send("Network.emulateNetworkConditions", {
        "offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1,
    })

    video_path = mp.video.path() if mp.video else None
    mobile.close()
    if video_path and Path(video_path).exists():
        target = ROOT / "assets" / "time-mark-v0.1.3-flow-390.webm"
        shutil.copyfile(video_path, target)
        recordings.append({"name": target.name, "bytes": target.stat().st_size, "sha256": sha256(target), "kind": "mobile-flow-390"})

    # 键盘焦点 + details 键盘展开，390×520 视口。
    focus_ctx = browser.new_context(viewport={"width": 390, "height": 520}, is_mobile=True, has_touch=False, device_scale_factor=1)
    fp = focus_ctx.new_page()
    fp.goto(BASE + "/app?version=v2", wait_until="networkidle")
    fp.locator("#start-ms").scroll_into_view_if_needed()
    fp.locator("#start-ms").click()
    fp.keyboard.press("Tab")
    fp.keyboard.press("Shift+Tab")
    focus = fp.evaluate("""
    () => { const el = document.activeElement; const s = getComputedStyle(el);
      return {id: el.id, outline: s.outline, outlineOffset: s.outlineOffset,
              viewport: document.querySelector('meta[name=viewport]')?.content, innerHeight: window.innerHeight}; }
    """)
    shot(fp, "focus-390")
    fp.locator(".import-box summary").focus()
    fp.keyboard.press("Enter")
    expanded = fp.locator(".import-box").evaluate("el => el.open")
    shot(fp, "keyboard-import-390")
    focus_ctx.close()

    # 最窄 360。
    narrow_ctx = browser.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True, device_scale_factor=1)
    np = narrow_ctx.new_page()
    np.goto(BASE + "/app?version=v2", wait_until="networkidle")
    narrow = np.evaluate("() => ({docWidth: document.documentElement.scrollWidth, bodyWidth: document.body.scrollWidth})")
    shot(np, "workbench-360")
    narrow_ctx.close()

    browser.close()

# 从证据库读记录 ID / 评论数，不伪造 UI 记录。
conn = sqlite3.connect(DB)
try:
    rows = conn.execute(
        "SELECT id, fields, result, created_at FROM records WHERE kind='review-project' ORDER BY created_at DESC, rowid DESC LIMIT 8"
    ).fetchall()
finally:
    conn.close()
latest_fields = json.loads(rows[0][1]) if rows else {}
latest_result = json.loads(rows[0][2]) if rows else {}
record_ids = [row[0] for row in rows]
latest_comments = latest_fields.get("comments", [])
latest_versions = latest_fields.get("versions", [])
export_csv = (ROOT / "assets" / "time-mark-review-v0.1.3.csv").read_text(encoding="utf-8")
export_md = (ROOT / "assets" / "time-mark-review-v0.1.3.md").read_text(encoding="utf-8")

evidence = {
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "base_url": BASE,
    "db": str(DB),
    "db_bytes": DB.stat().st_size,
    "browser": {"engine": "Microsoft Edge", "version": browser_version, "headless": True},
    "playwright": {"mobile": "390x844 CDP simulated", "weak_network": "CDP latency 900ms", "not_real_device": True},
    "screenshots": shots,
    "recordings": recordings,
    "records": {"latest_ids": record_ids, "count": len(rows), "latest_revision": latest_fields.get("revision")},
    "latest": {
        "selected_version": latest_fields.get("selected_version"),
        "versions": len(latest_versions),
        "comments": len(latest_comments),
        "summary": latest_result.get("summary"),
    },
    "stale_submit": {
        "old_revision": old_revision,
        "first_status": status_a,
        "stale_status": status_b,
        "stale_text": stale_text,
        "new_revision": new_revision,
        "retry_status": status_retry,
    },
    "upload": {
        "success_status": status_import,
        "v3_url": v3_url,
        "mismatch_status": mismatch_status,
        "mismatch_text": mismatch_text,
        "corrupt_status": corrupt_status,
        "corrupt_text": corrupt_text,
        "uploads_before_errors": uploads_before_errors,
        "uploads_after_errors": uploads_after_errors,
        "rejected_uploads_unchanged": rejected_uploads_unchanged,
    },
    "mobile_comment_status": mobile_comment_status,
    "mobile_status_change_status": mobile_status_status,
    "mobile_status_notice": mobile_status_notice,
    "old_jump": old_jump,
    "revisit_url": revisit_url,
    "export": {
        "csv_bytes": len(export_csv.encode("utf-8")), "csv_sha256": sha256(ROOT / "assets" / "time-mark-review-v0.1.3.csv"),
        "csv_lines": len(export_csv.splitlines()),
        "md_bytes": len(export_md.encode("utf-8")), "md_sha256": sha256(ROOT / "assets" / "time-mark-review-v0.1.3.md"),
    },
    "touch_targets": touch,
    "minimum_primary_touch": {
        "comment_submit": min((t["width"] for t in touch if "加入意见" in str(t["text"])), default=0),
        "comment_submit_height": min((t["height"] for t in touch if "加入意见" in str(t["text"])), default=0),
    },
    "contrast": contrast,
    "focus": focus,
    "keyboard_details_expanded": expanded,
    "narrow": narrow,
    "busy_network": {"latency_ms": 900, "button_text": busy_text, "status": slow_status},
    "artifacts": {
        "csv": "assets/time-mark-review-v0.1.3.csv",
        "md": "assets/time-mark-review-v0.1.3.md",
        "recording": "assets/time-mark-v0.1.3-flow-390.webm",
    },
    "boundaries": [
        "手机、键盘和弱网为 Playwright + Microsoft Edge + CDP 模拟，不是真机或真实运营商网络。",
        "真实用户 0、真实模型 Key 0；未调用模型。",
        "本机无 Docker，本轮不声明 Docker。",
        "慢网截图使用 CDP 900ms 延迟，不是实际手机网络测速。",
    ],
}
(EVIDENCE / "time-mark-v0.1.3-ui.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "screenshots": len(shots), "recordings": len(recordings), "records": len(rows),
    "stale": [status_a, status_b, status_retry], "upload": [status_import, mismatch_status, corrupt_status],
    "touch": evidence["minimum_primary_touch"], "focus": focus,
}, ensure_ascii=False))
