"""FastAPI + Jinja 页面装配：审片台、版本导入、意见流转与导出。"""
from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from time_mark.adapters.db import RevisionConflict, init_db, store
from time_mark.adapters.media import MediaError, probe_video
from time_mark.adapters.model_api import OpenAICompatibleClient
from time_mark.app import review_task
from time_mark.app.ai_review import ReviewError, review_markdown
from time_mark.app.assistant import generate_draft
from time_mark.app.review import (
    DomainError,
    add_project_comment_atomic,
    change_status_atomic,
    current_result,
    ensure_project,
    import_project_version_atomic,
    reset_project,
    view,
)
from time_mark.domain.anchors import STATUSES, local_time, timecode
from time_mark.iface.config import PRODUCT
from time_mark.iface.settings_store import SettingsError, SettingsStore
from time_mark.ports.model_client import ModelClient, ModelError

ROOT = Path(__file__).resolve().parents[2]
SETTINGS_PATH = Path(os.environ.get("TIME_MARK_SETTINGS", str(ROOT / "data" / "settings.json")))
UPLOAD_DIR = ROOT / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
SLUG = PRODUCT.get("slug") or "time-mark"
KIND = "review-project"
MAX_UPLOAD = 50 * 1024 * 1024
ALLOWED = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".m4v": "video/mp4"}
settings_store = SettingsStore(SETTINGS_PATH)
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))
TEMPLATES.env.globals["config_fingerprint"] = (
    lambda: review_task.config_fingerprint(settings_store.ai_config() or {})
)
TEMPLATES.env.globals["current_destination"] = lambda: review_task.destination_label(settings_store.ai_config() or {})
TEMPLATES.env.globals["current_model"] = lambda: (settings_store.ai_config() or {}).get("model", "")
TEMPLATES.env.globals["p"] = PRODUCT
try:
    _dist_version = __import__("importlib.metadata", fromlist=["version"]).version
    PRODUCT["version"] = _dist_version(PRODUCT.get("slug") or PRODUCT["name"].lower())
except Exception:
    pass
TEMPLATES.env.globals["timecode"] = timecode

app = FastAPI(title=PRODUCT["name"])
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
init_db()


def load_settings() -> dict[str, Any]:
    return settings_store.read()


def save_settings(display_name: str, unit: str) -> None:
    settings_store.save_profile(display_name, unit)


def build_model_client(config: dict[str, str]) -> ModelClient:
    return OpenAICompatibleClient(
        config["base_url"],
        config["model"],
        config["api_key"],
        ROOT / "prompts" / f"{SLUG}_extract.md",
    )


def _save_draft(text: str) -> dict[str, Any]:
    config = settings_store.ai_config()
    if config is None:
        raise SettingsError("尚未保存完整的 Base URL、模型名和 Key")
    draft = generate_draft(text, build_model_client(config), PRODUCT["fields"], config["model"])
    draft_id = uuid4().hex[:12]
    store.save("assistant-draft", "draft", draft["fields"], draft, draft_id)
    draft["draft_id"] = draft_id
    return draft


def _values(overrides: dict[str, Any] | None = None) -> dict[str, str]:
    values = {item["name"]: "" for item in PRODUCT["fields"]}
    values.update({"start_ms": "2000", "end_ms": "3000", "kind": "画面"})
    if overrides:
        for key in values:
            if key in overrides:
                values[key] = str(overrides.get(key, ""))
    return values


def _recent(limit: int = 8) -> list[dict[str, Any]]:
    records = store.list(KIND, limit)
    for record in records:
        record["created_local"] = local_time(record["created_at"])
    return records


def _render_workbench(
    request: Request,
    project: dict[str, Any],
    *,
    selected: str | None = None,
    values: dict[str, Any] | None = None,
    error: str = "",
    notice: str = "",
    anchor: str = "",
    draft: dict[str, Any] | None = None,
    status_code: int = 200,
):
    data = view(project, selected)
    if not values:
        values = _values({"version": data["selected_id"]})
    return TEMPLATES.TemplateResponse(
        request,
        "index.html",
        {
            "data": data,
            "project": project,
            "values": values,
            "error": error,
            "notice": notice,
            "anchor": anchor,
            "draft": draft,
            "records": _recent(8),
        },
        status_code=status_code,
    )


@app.get("/", response_class=HTMLResponse)
def landing(request: Request):
    project = ensure_project()
    data = view(project, "v1")
    result = current_result(project, "v1")
    return TEMPLATES.TemplateResponse(request, "landing.html", {"data": data, "result": result})


@app.get("/app", response_class=HTMLResponse)
def workbench(request: Request):
    project = ensure_project()
    selected = request.query_params.get("version")
    anchor = request.query_params.get("anchor", "")
    notice = request.query_params.get("notice", "")
    draft = None
    values = None
    draft_id = request.query_params.get("draft")
    if draft_id:
        rec = store.get(draft_id)
        if rec and rec["kind"] == "assistant-draft":
            draft = rec
            values = _values(rec["fields"])
            candidate = str(rec["fields"].get("version", ""))
            if any(v["id"] == candidate for v in project["versions"]):
                selected = candidate
    if selected and not any(v["id"] == selected for v in project["versions"]):
        return _render_workbench(request, project, selected=None, error=f"未知版本：{selected}", status_code=400)
    return _render_workbench(request, project, selected=selected, values=values, draft=draft, notice=notice, anchor=anchor)


@app.post("/app/comments")
def create_comment(
    request: Request,
    version: str = Form(""),
    start_ms: str = Form(""),
    end_ms: str = Form(""),
    kind: str = Form(""),
    text: str = Form(""),
    base_revision: str = Form(""),
):
    project = ensure_project()
    form_values = {"version": version, "start_ms": start_ms, "end_ms": end_ms, "kind": kind, "text": text}
    try:
        project = add_project_comment_atomic(version, start_ms, end_ms, kind, text, base_revision)
    except DomainError as exc:
        code = 409 if "页面已更新" in str(exc) else 400
        return _render_workbench(request, project, selected=version, values=form_values, error=str(exc), status_code=code)
    return RedirectResponse(f"/app?version={version}&notice=已加入一条意见", status_code=303)


@app.post("/app/comments/{comment_id}/status")
def comment_status(
    request: Request,
    comment_id: str,
    status: str = Form("待处理"),
    version: str = Form(""),
    base_revision: str = Form(""),
):
    project = ensure_project()
    if status not in STATUSES:
        return _render_workbench(request, project, selected=version, error="未知意见状态", status_code=400)
    try:
        project = change_status_atomic(comment_id, status, base_revision)
    except DomainError as exc:
        code = 409 if "页面已更新" in str(exc) else 400
        return _render_workbench(request, project, selected=version, error=str(exc), status_code=code)
    return RedirectResponse(f"/app?version={version}&notice={comment_id} 已标为{status}", status_code=303)


@app.post("/app/versions")
async def upload_version(
    request: Request,
    file: UploadFile = File(...),
    duration_ms: int = Form(...),
    note: str = Form(""),
    base_revision: str = Form(""),
):
    project = ensure_project()
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        return _render_workbench(request, project, error="只接受 MP4、WebM、MOV 或 M4V 视频", status_code=400)
    raw = await file.read()
    if not raw:
        return _render_workbench(request, project, error="视频文件为空", status_code=400)
    if len(raw) > MAX_UPLOAD:
        return _render_workbench(request, project, error="视频超过 50 MB，请先压缩再导入", status_code=413)
    if suffix == ".webm" and raw[:4] != b"\x1aE\xdf\xa3":
        return _render_workbench(request, project, error="文件内容不是可播放的 WebM", status_code=400)
    if suffix != ".webm" and b"ftyp" not in raw[:32]:
        return _render_workbench(request, project, error="文件内容不是可播放的 MP4/MOV", status_code=400)

    digest = hashlib.sha256(raw).hexdigest()
    probe_path = UPLOAD_DIR / f"probe-{uuid4().hex[:12]}{suffix}"
    stored_name = f"upload-{uuid4().hex[:12]}{suffix}"
    path = UPLOAD_DIR / stored_name
    probe_path.write_bytes(raw)
    try:
        actual_ms = probe_video(probe_path)
    except MediaError as exc:
        probe_path.unlink(missing_ok=True)
        return _render_workbench(request, project, error=str(exc), status_code=400)
    if abs(actual_ms - duration_ms) > 250:
        probe_path.unlink(missing_ok=True)
        actual_time = timecode(actual_ms)
        declared_time = timecode(duration_ms)
        return _render_workbench(
            request, project,
            error=f"表单时长 {declared_time} 与服务端实测 {actual_time} 不一致，未登记版本；请按实际时长重新填写。",
            status_code=400,
        )
    probe_path.replace(path)
    try:
        project = import_project_version_atomic(
            filename=file.filename or stored_name,
            url=f"/media/{stored_name}",
            duration_ms=actual_ms,
            sha256=digest,
            note=note,
            base_revision=base_revision,
        )
    except DomainError as exc:
        path.unlink(missing_ok=True)
        code = 409 if ("已作为" in str(exc) or "页面已更新" in str(exc)) else 400
        return _render_workbench(request, project, error=str(exc), status_code=code)
    new_id = project["versions"][-1]["id"]
    return RedirectResponse(f"/app?version={new_id}&notice=新版本已导入并绑定视频哈希", status_code=303)


@app.post("/app/reset")
def reset():
    reset_project()
    return RedirectResponse("/app?notice=已恢复种子审片项目", status_code=303)


@app.get("/media/{name}")
def media(name: str):
    if not re.fullmatch(r"upload-[0-9a-f]{12}\.(mp4|webm|mov|m4v)", name):
        return PlainTextResponse("文件不存在", status_code=404)
    path = UPLOAD_DIR / name
    if not path.exists():
        return PlainTextResponse("文件不存在", status_code=404)
    return FileResponse(path)


@app.get("/app/export.csv", response_class=PlainTextResponse)
def export_current_csv(version: str | None = None):
    project = ensure_project()
    result = current_result(project, version)
    filename = result["artifact"]["filename"]
    return PlainTextResponse(result["artifact"]["content"], media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/app/export.md", response_class=PlainTextResponse)
def export_current_md(version: str | None = None):
    project = ensure_project()
    result = current_result(project, version)
    return PlainTextResponse(_markdown(result), media_type="text/markdown; charset=utf-8",
                             headers={"Content-Disposition": 'attachment; filename="time-mark-review.md"'})


@app.get("/app/records", response_class=HTMLResponse)
def record_list(request: Request):
    return TEMPLATES.TemplateResponse(request, "list.html", {"records": _recent(40)})


@app.get("/app/records/{record_id}.md", response_class=PlainTextResponse)
def export_record_md(record_id: str):
    rec = store.get(record_id)
    if rec is None:
        return PlainTextResponse("记录不存在", status_code=404)
    return PlainTextResponse(_markdown(rec["result"]), media_type="text/markdown; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{record_id}.md"'})


@app.get("/app/records/{record_id}.csv", response_class=PlainTextResponse)
def export_record_csv(record_id: str):
    rec = store.get(record_id)
    if rec is None:
        return PlainTextResponse("记录不存在", status_code=404)
    content = rec["result"].get("artifact", {}).get("content", "")
    return PlainTextResponse(content, media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{record_id}.csv"'})


@app.get("/app/records/{record_id}", response_class=HTMLResponse)
def record_detail(request: Request, record_id: str):
    rec = store.get(record_id)
    if rec is None:
        return PlainTextResponse("记录不存在", status_code=404)
    project = rec["fields"]
    try:
        data = view(project, project.get("selected_version"))
    except DomainError:
        data = None
    return TEMPLATES.TemplateResponse(request, "record.html", {"rec": rec, "data": data, "project": project})


def _project_record(record_id: str) -> dict[str, Any] | None:
    rec = store.get(record_id)
    if rec is None or rec["kind"] != KIND:
        return None
    if not rec["fields"].get("comments"):
        return None
    return rec


def _review_view(request: Request, rec: dict[str, Any] | None, review: dict[str, Any] | None,
                 error: str = "", saved: bool = False, status_code: int = 200) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(request, "ai_review.html", {
        "rec": rec,
        "review": review,
        "ai": settings_store.ai_view(),
        "error": error,
        "saved": saved,
    }, status_code=status_code)


@app.get("/app/records/{record_id}/review", response_class=HTMLResponse)
def review_page(request: Request, record_id: str):
    rec = _project_record(record_id)
    if rec is None:
        return PlainTextResponse("审片记录不存在", status_code=404)
    return _review_view(request, rec, None)


@app.post("/app/records/{record_id}/review")
def review_run(request: Request, record_id: str, confirm_send: str = Form(""), config_fingerprint: str = Form("")):
    rec = _project_record(record_id)
    if rec is None:
        return PlainTextResponse("审片记录不存在", status_code=404)
    if confirm_send != "1":
        return _review_view(request, rec, None, error="请先勾选确认发送范围，再让模型复核。", status_code=400)
    config = settings_store.ai_config()
    if config is None or config_fingerprint != review_task.config_fingerprint(config):
        return PlainTextResponse("确认页已过期；请重新打开确认页后再发送。", status_code=409)
    if config is None:
        return _review_view(
            request, rec, None,
            error="尚未保存完整的 Base URL、模型名和 Key；请先到模型设置，或继续手工审片。",
        )
    try:
        token = str(rec.get("created_at") or record_id)
        state = review_task.new_task(rec, config, f"review:{record_id}:{token}", token)
        state, _created = review_task.create_task(state)
        if state["status"] != "done":
            state = _drive_task(state, rec, config)
        if state["status"] != "done":
            return RedirectResponse(f"/app/review-tasks/{state['task_id']}", status_code=303)
        return RedirectResponse(f"/app/reviews/{_save_completed_review(state)}", status_code=303)
    except (ModelError, ReviewError, SettingsError) as exc:
        message = exc.message if isinstance(exc, ModelError) else str(exc)
        return _review_view(request, rec, None, error=message, status_code=400)


def _drive_task(state: dict[str, Any], rec: dict[str, Any], config: dict[str, str]) -> dict[str, Any]:
    def save(st: dict[str, Any], expected: int) -> None:
        review_task.save_task(st, expected)

    state = review_task.drive(state, rec, build_model_client(config), config, save)
    if state["status"] == "done" and not state.get("review_id"):
        _save_completed_review(state)
        return state
    expected = int(state["version"])
    state["version"] = expected + 1
    review_task.save_task(state, expected)
    return state


def _save_completed_review(state: dict[str, Any]) -> str:
    if state.get("review_id"):
        return str(state["review_id"])
    review = dict(state.get("result") or {})
    review_id = store.save_review(str(state["run_id"]), review, f"review-{state['task_id']}")
    expected = int(state["version"])
    state["version"] = expected + 1
    state["review_id"] = review_id
    review_task.save_task(state, expected)
    return review_id


@app.get("/app/review-tasks/{task_id}", response_class=HTMLResponse)
def review_task_page(request: Request, task_id: str):
    state = review_task.get_task(task_id)
    if state is None:
        return PlainTextResponse("复核任务不存在", status_code=404)
    return TEMPLATES.TemplateResponse(request, "review_task.html", {"task": state})


@app.post("/app/review-tasks/{task_id}/advance")
def review_task_advance(task_id: str):
    state = review_task.get_task(task_id)
    if state is None:
        return RedirectResponse("/app/records", status_code=303)
    rec = _project_record(str(state["run_id"]))
    config = settings_store.ai_config()
    if rec is None or config is None:
        return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)
    if state["status"] == "done":
        return RedirectResponse(f"/app/reviews/{_save_completed_review(state)}", status_code=303)
    if state["status"] in ("paused", "failed"):
        try:
            review_task.resume_task(state)
        except review_task.TaskConflict:
            pass
        state = review_task.get_task(task_id) or state
    try:
        state = _drive_task(state, rec, config)
    except review_task.TaskConflict:
        state = review_task.get_task(task_id) or state
    if state["status"] == "done":
        return RedirectResponse(f"/app/reviews/{_save_completed_review(state)}", status_code=303)
    return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)


@app.post("/app/review-tasks/{task_id}/cancel")
def review_task_cancel(task_id: str):
    state = review_task.get_task(task_id)
    if state is not None and state["status"] in ("running", "paused", "failed"):
        try:
            review_task.cancel_task(state, int(state["version"]))
        except review_task.TaskConflict:
            pass
    return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)


@app.post("/app/review-tasks/{task_id}/reconfirm")
def review_task_reconfirm(task_id: str, config_fingerprint: str = Form("")):
    state = review_task.get_task(task_id)
    if state is None:
        return RedirectResponse("/app/records", status_code=303)
    config = settings_store.ai_config()
    if config is None:
        return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)
    if state["status"] != "config_changed":
        return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)
    if config_fingerprint != review_task.config_fingerprint(config):
        return PlainTextResponse("确认页已过期；请重新打开任务页后再确认。", status_code=409)
    expected = int(state["version"])
    state["version"] = expected + 1
    state["status"] = "running"
    state["config_fingerprint"] = review_task.config_fingerprint(config)
    state["destination"] = review_task.destination_label(config)
    state["model_label"] = config["model"]
    state["deadline_at"] = (datetime.now(timezone.utc) + review_task.TASK_TTL).isoformat()
    state["last_error"] = ""
    review_task.save_task(state, expected)
    return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)


@app.post("/app/review-tasks/{task_id}/resume")
def review_task_resume(task_id: str):
    state = review_task.get_task(task_id)
    if state is not None:
        try:
            review_task.resume_task(state)
        except review_task.TaskConflict:
            pass
    return review_task_advance(task_id)


@app.get("/app/reviews/{review_id}.md", response_class=PlainTextResponse)
def review_export_md(review_id: str):
    review = store.get_review(review_id)
    if review is None:
        return PlainTextResponse("AI 复核记录不存在", status_code=404)
    return PlainTextResponse(review_markdown(review), media_type="text/markdown; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{review_id}.md"'})


@app.get("/app/reviews/{review_id}", response_class=HTMLResponse)
def review_detail(request: Request, review_id: str, saved: int = 0):
    review = store.get_review(review_id)
    if review is None:
        return PlainTextResponse("AI 复核记录不存在", status_code=404)
    rec = _project_record(str(review["result"].get("source_record_id", "")))
    if rec is None:
        return PlainTextResponse("原审片记录不存在", status_code=404)
    return _review_view(request, rec, review, saved=bool(saved))


@app.post("/app/reviews/{review_id}/memo")
def review_save_memo(request: Request, review_id: str, memo_body: str = Form(""),
                      expected_revision: int = Form(...)):
    review = store.get_review(review_id)
    if review is None:
        return PlainTextResponse("AI 复核记录不存在", status_code=404)
    body = memo_body.strip()
    if not body:
        return PlainTextResponse("复核备忘录不能为空", status_code=400)
    result = review["result"]
    result["memo"]["body"] = body[:6000]
    result["memo"]["edited_at"] = datetime.now(timezone.utc).isoformat()
    try:
        store.update_review(review_id, body, expected_revision, result["memo"]["edited_at"])
    except RevisionConflict as exc:
        current = store.get_review(review_id)
        if current is None:
            return PlainTextResponse("AI 复核记录不存在", status_code=404)
        rec = _project_record(str(current["result"].get("source_record_id", "")))
        if rec is None:
            return PlainTextResponse("原审片记录不存在", status_code=404)
        current["result"]["memo"]["body"] = body[:6000]
        return _review_view(
            request, rec, current,
            error=f"{exc}；你刚才的编辑已保留，可直接再次保存。",
            status_code=409,
        )
    return RedirectResponse(f"/app/reviews/{review_id}?saved=1", status_code=303)


def _markdown(result: dict[str, Any]) -> str:
    lines = [f"# {result['title']}", "", result["summary"], ""]
    for m in result.get("metrics", []):
        lines.append(f"- **{m['label']}**：{m['value']}")
    for section in result.get("sections", []):
        lines += ["", f"## {section['heading']}"]
        if section.get("type") == "table":
            lines.append("| " + " | ".join(section["columns"]) + " |")
            lines.append("| " + " | ".join("---" for _ in section["columns"]) + " |")
            for row in section["rows"]:
                lines.append("| " + " | ".join(str(v) for v in row) + " |")
        elif section.get("type") == "list":
            for item in section.get("items", []):
                lines.append(f"- {item}")
        else:
            lines.append(section.get("text", ""))
    return "\n".join(lines) + "\n"


@app.get("/app/assistant")
def assistant_page(request: Request):
    return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "text": "", "proposal": None, "draft_id": "", "error": ""})


@app.post("/app/assistant")
def assistant_run(request: Request, text: str = Form("")):
    ai = settings_store.ai_view()
    try:
        draft = _save_draft(text)
    except SettingsError as exc:
        return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": ai, "text": text, "proposal": None, "draft_id": "", "error": str(exc)})
    except ModelError as exc:
        return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": ai, "text": text, "proposal": None, "draft_id": "", "error": exc.message})
    return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": ai, "text": text, "proposal": draft, "draft_id": draft["draft_id"], "error": ""})


@app.get("/app/me", response_class=HTMLResponse)
def me(request: Request):
    return TEMPLATES.TemplateResponse(request, "me.html", {"settings": load_settings()})


@app.get("/app/settings")
def settings_page(request: Request):
    return TEMPLATES.TemplateResponse(request, "settings.html", {"p": PRODUCT, "settings": load_settings(), "ai": settings_store.ai_view()})


@app.post("/app/settings")
def save_profile(display_name: str = Form("本机用户"), unit: str = Form("条")):
    save_settings(display_name, unit)
    return RedirectResponse("/app/settings", status_code=303)


@app.get("/app/settings/ai")
def ai_settings_page(request: Request, saved: int = 0):
    return TEMPLATES.TemplateResponse(request, "settings_ai.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "error": "", "saved": bool(saved)})


@app.post("/app/settings/ai")
def save_ai(base_url: str = Form(""), model: str = Form(""), api_key: str = Form("")):
    settings_store.save_ai(base_url, model, api_key)
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.post("/app/settings/ai/test")
def test_ai(request: Request):
    config = settings_store.ai_config()
    if config is None:
        return TEMPLATES.TemplateResponse(request, "settings_ai.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "error": "先保存 Base URL、模型名和 Key，再测试", "saved": False})
    try:
        build_model_client(config).test_connection()
    except (ModelError, SettingsError) as exc:
        message = exc.message if isinstance(exc, ModelError) else str(exc)
        settings_store.mark_test(False, message)
        return TEMPLATES.TemplateResponse(request, "settings_ai.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "error": message, "saved": False})
    settings_store.mark_test(True)
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.post("/app/settings/ai/delete-key")
def delete_ai_key():
    settings_store.delete_key()
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.get("/help", response_class=HTMLResponse)
def help_page(request: Request):
    return TEMPLATES.TemplateResponse(request, "help.html", {})



