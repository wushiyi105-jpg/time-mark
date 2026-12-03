"""AI 审片复核：判断、解释、复核备忘录，以及读取工具结果的有限规划。

模型只读应用层整理过的项目摘要、指标、意见清单和工具返回。意见总数、未结、
待处理、待复核、旧版归属由领域层计算；工具不接受任意 comment_id、文件路径、
网络地址或未登记动作。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field, ValidationError

from time_mark.domain.anchors import DomainError, build_view, timecode
from time_mark.ports.model_client import ModelClient, ModelError

MAX_STEPS = 5
MAX_TEXT = 6000
LIMITS = "只核对当前项目内已登记的意见、版本和状态；不核验视频画面内容、配音质量、字幕校对或用户未录入的口头意见。"
ALLOWED_TOOLS = {
    "project_context": "读取本次审片项目的状态、意见总数、未结/待处理/待复核/旧版计数和指标；无参数。",
    "pending_comments": "读取尚未关闭（待处理/待复核）的意见及其版本、时间区间、类别和内容；无参数。",
    "comment_context": "读取一条清单内意见的版本、时间区间、类别、内容、状态和版本归属；参数只能是本次清单中的 comment_id。",
    "review_basis": "按领域层结果汇总待处理、待复核、旧版意见和可关闭前置条件；无参数。",
}


class ReviewError(ValueError):
    """用户可读的复核失败；页面保留原记录并给重试/手工处理入口。"""


class Citation(BaseModel):
    source: str = Field(default="", max_length=120)
    label: str = Field(default="", max_length=160)
    value: str = Field(default="", max_length=240)


class Judgment(BaseModel):
    severity: Literal["none", "low", "medium", "high"]
    categories: list[str] = Field(default_factory=list, max_length=8)
    rationale: str = Field(min_length=1, max_length=2000)
    citations: list[Citation] = Field(default_factory=list, max_length=12)
    uncertainties: list[str] = Field(default_factory=list, max_length=8)


class Explanation(BaseModel):
    summary: str = Field(min_length=1, max_length=2000)
    points: list[str] = Field(default_factory=list, max_length=8)
    citations: list[Citation] = Field(default_factory=list, max_length=12)
    uncertainty: str = Field(default="", max_length=600)


class Memo(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=MAX_TEXT)
    citations: list[Citation] = Field(default_factory=list, max_length=12)


class PlanDecision(BaseModel):
    action: str = Field(min_length=1, max_length=40)
    args: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=600)


def _text(value: Any, limit: int = 240) -> str:
    return str(value if value is not None else "")[:limit]


def _comment_rows(project: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    selected_id = project.get("selected_version")
    try:
        view = build_view(project, selected_id)
        selected_id = view["selected_id"]
    except DomainError:
        view = None
    comments: list[dict[str, Any]] = []
    for comment in project.get("comments", []):
        scope = "current" if comment.get("version") == selected_id else "old"
        comments.append(
            {
                "id": _text(comment.get("id"), 40),
                "version": _text(comment.get("version"), 20),
                "start_ms": int(comment.get("start_ms", 0) or 0),
                "end_ms": int(comment.get("end_ms", 0) or 0),
                "start": timecode(int(comment.get("start_ms", 0) or 0)),
                "end": timecode(int(comment.get("end_ms", 0) or 0)),
                "kind": _text(comment.get("kind"), 20),
                "text": _text(comment.get("text"), 500),
                "status": _text(comment.get("status"), 20),
                "scope": scope,
            }
        )
    pending = sum(1 for c in comments if c["status"] == "待处理")
    review = sum(1 for c in comments if c["status"] == "待复核")
    open_count = sum(1 for c in comments if c["status"] != "已处理")
    old = sum(1 for c in comments if c["scope"] == "old")
    counts = {
        "total": len(comments),
        "open": open_count,
        "pending": pending,
        "review": review,
        "old": old,
        "problems": open_count,
    }
    return comments, counts


def build_context(record: dict[str, Any], *, include_notes: bool = False) -> dict[str, Any]:
    """只发送复核所需的业务字段；视频原文件、上传目录、Key 和设置不进模型。"""
    result = record.get("result") or {}
    fields = record.get("fields") or {}
    comments, counts = _comment_rows(fields)
    open_comments = [c for c in comments if c["status"] != "已处理"]
    metrics = [
        {"label": _text(item.get("label"), 40), "value": _text(item.get("value"), 80)}
        for item in result.get("metrics", [])
    ]
    versions = [
        {"id": _text(v.get("id"), 20), "label": _text(v.get("label"), 60), "timecode": _text(v.get("timecode"), 20)}
        for v in fields.get("versions", [])
    ]
    return {
        "record_id": _text(record.get("id"), 40),
        "title": _text(result.get("title", "审片意见"), 160),
        "project_name": _text(fields.get("name", "审片项目"), 160),
        "status": _text(result.get("status"), 20),
        "summary": _text(result.get("summary"), 2000),
        "versions": versions,
        "comments": comments,
        "open_comments": open_comments,
        "metrics": metrics,
        "counts": counts,
        "allowed_tools": ALLOWED_TOOLS,
        "limits": LIMITS,
        "notes_included": include_notes,
    }


def _tool_project_context(context: dict[str, Any]) -> dict[str, Any]:
    counts = context["counts"]
    return {
        "summary": context["summary"],
        "project_name": context["project_name"],
        "counts": counts,
        "metrics": context["metrics"],
        "quick_summary": (
            f"共 {counts['total']} 条意见：{counts['open']} 条未结"
            f"（{counts['pending']} 条待处理、{counts['review']} 条待复核），"
            f"{counts['old']} 条属于其他版本。"
        ),
    }


def _tool_pending_comments(context: dict[str, Any]) -> dict[str, Any]:
    items = context["open_comments"]
    by_status: dict[str, int] = {}
    for item in items:
        by_status[item["status"]] = by_status.get(item["status"], 0) + 1
    return {
        "items": items,
        "count": len(items),
        "by_status": by_status,
        "summary": f"{len(items)} 条未结意见" if items else "没有未结意见，清单内意见均已处理",
    }


def _tool_comment_context(context: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    if set(args) - {"comment_id"}:
        raise ReviewError("comment_context 只接受 comment_id 参数")
    comment_id = _text(args.get("comment_id"), 40).strip()
    if not comment_id:
        raise ReviewError("comment_context 需要本次清单中的 comment_id")
    item = next((c for c in context["comments"] if c["id"] == comment_id), None)
    if item is None:
        raise ReviewError("意见不在本次清单中，不能读取任意记录")
    scope_label = "当前版" if item["scope"] == "current" else "其他版本"
    range_text = f"{item['start']} – {item['end']}"
    return {
        "id": item["id"],
        "version": item["version"],
        "range": range_text,
        "kind": item["kind"],
        "text": item["text"],
        "status": item["status"],
        "scope": scope_label,
        "meaning": f"{scope_label} · {item['kind']}意见，状态为{item['status']}",
        "summary": f"{item['id']} · {item['version'].upper()} {range_text} · {item['status']}",
    }


def _tool_review_basis(context: dict[str, Any]) -> dict[str, Any]:
    counts = context["counts"]
    actions: list[str] = []
    if counts["pending"]:
        actions.append("待处理意见需逐条改片并回执；未改完前不要关闭审片单。")
    if counts["review"]:
        actions.append("待复核意见需由复核人确认；确认前不要标记为已处理。")
    if counts["old"]:
        actions.append("旧版意见位置不随版本迁移，复用前需人工在新片重新选点。")
    if counts["problems"] == 0:
        actions.append("全部意见已处理；导出修改单前仍建议逐条回看对应片段。")
    return {
        "safe_to_close": counts["problems"] == 0,
        "pending": [c for c in context["open_comments"] if c["status"] == "待处理"],
        "review": [c for c in context["open_comments"] if c["status"] == "待复核"],
        "actions": actions,
        "limits": LIMITS,
        "summary": (
            f"未结 {counts['pending']} 条待处理、{counts['review']} 条待复核；不建议直接关闭审片单。"
            if counts["problems"]
            else f"清单内 {counts['total']} 条意见均已处理；可进入导出前回看。"
        ),
        "note": "意见总数、未结、待处理、待复核和旧版归属由领域层计算；模型只解释和起草备忘录。",
    }


def execute_tool(name: str, args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    if name not in ALLOWED_TOOLS:
        raise ReviewError(f"未登记的工具：{name}")
    if not isinstance(args, dict):
        raise ReviewError("工具参数必须是对象")
    if name != "comment_context" and args:
        raise ReviewError(f"{name} 不接受参数")
    if name == "project_context":
        return _tool_project_context(context)
    if name == "pending_comments":
        return _tool_pending_comments(context)
    if name == "comment_context":
        return _tool_comment_context(context, args)
    if name == "review_basis":
        return _tool_review_basis(context)
    raise ReviewError(f"未登记的工具：{name}")


def _resolve_source(
    context: dict[str, Any],
    history: list[dict[str, Any]],
    source: str,
) -> tuple[str, str] | None:
    source = source.strip()
    if source == "summary":
        return "审片摘要", context["summary"]
    if source.startswith("metric:"):
        label = source.split(":", 1)[1]
        metric = next((item for item in context["metrics"] if item["label"] == label), None)
        if metric is None:
            return None
        return f"指标 · {label}", metric["value"]
    if source.startswith("comment:"):
        rest = source.split(":", 1)[1]
        if "." not in rest:
            return None
        comment_id, field = rest.rsplit(".", 1)
        item = next((row for row in context["comments"] if row["id"] == comment_id), None)
        if item is None or field not in item:
            return None
        return f"意见 {comment_id} · {field}", str(item[field])
    if source.startswith("tool:"):
        try:
            step_no = int(source.split(":", 1)[1])
        except ValueError:
            return None
        step = next((item for item in history if int(item.get("step", 0)) == step_no), None)
        if step is None or step.get("error"):
            return None
        return f"工具 {step['tool']} 第 {step_no} 步", str(step.get("summary") or "")[:200]
    return None


def _normalize_citations(
    context: dict[str, Any],
    history: list[dict[str, Any]],
    raw: list[Citation],
) -> tuple[list[dict[str, str]], list[str]]:
    citations: list[dict[str, str]] = []
    dropped: list[str] = []
    seen: set[str] = set()
    for citation in raw:
        source = citation.source.strip()
        if not source or source in seen:
            continue
        resolved = _resolve_source(context, history, source)
        if resolved is None:
            dropped.append(source)
            continue
        label, value = resolved
        citations.append({"source": source, "label": label, "value": value})
        seen.add(source)
    return citations, dropped


SEVERITY_RANK = {"none": 0, "low": 1, "medium": 2, "high": 3}


def _floor(counts: dict[str, int]) -> str:
    if counts["pending"]:
        return "high"
    if counts["review"]:
        return "medium"
    return "none"


def _parse_judgment(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        judgment = Judgment.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型判断字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, judgment.citations)
    counts = context["counts"]
    floor = _floor(counts)
    severity: str = judgment.severity
    if counts["problems"] and SEVERITY_RANK[severity] < SEVERITY_RANK[floor]:
        severity = floor
    uncertainties = [str(item)[:400] for item in judgment.uncertainties] + [f"来源未定位：{item}" for item in dropped]
    if counts["problems"]:
        note = f"本次有 {counts['pending']} 条待处理、{counts['review']} 条待复核，另有 {counts['old']} 条旧版意见"
        if not any("待处理" in item or "未结" in item for item in uncertainties):
            uncertainties.append(note)
    if not any(LIMITS in item for item in uncertainties):
        uncertainties.append(LIMITS)
    return {
        "severity": severity,
        "categories": [str(item)[:60] for item in judgment.categories],
        "rationale": judgment.rationale,
        "citations": citations,
        "uncertainties": uncertainties,
    }


def _parse_explanation(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        explanation = Explanation.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型解释字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, explanation.citations)
    counts = context["counts"]
    fact = (
        f"领域层结果：共 {counts['total']} 条意见，{counts['open']} 条未结"
        f"（{counts['pending']} 条待处理、{counts['review']} 条待复核），"
        f"{counts['old']} 条属于其他版本。"
    )
    points = [fact] + [str(item)[:500] for item in explanation.points]
    uncertainty = explanation.uncertainty
    if dropped:
        uncertainty = (uncertainty + "；" if uncertainty else "") + f"来源未定位：{', '.join(dropped)}"
    if not uncertainty:
        uncertainty = LIMITS
    return {
        "summary": explanation.summary,
        "points": points,
        "citations": citations,
        "uncertainty": uncertainty,
    }


def _parse_memo(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        memo = Memo.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型生成字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, memo.citations)
    body = memo.body.strip()
    if not body:
        raise ReviewError("模型没有生成可保存的复核备忘录")
    counts = context["counts"]
    pending_notice = ""
    if counts["problems"]:
        pending_notice = (
            f"待核实：本次仍有 {counts['pending']} 条待处理、{counts['review']} 条待复核；未确认前不要关闭审片单。"
        )
        if pending_notice not in body:
            body = (body[: MAX_TEXT - len(pending_notice) - 2].rstrip() + "\n\n" + pending_notice).strip()
    boundary = f"复核边界：{LIMITS}"
    if boundary not in body:
        body = (body[: MAX_TEXT - len(boundary) - 2].rstrip() + "\n\n" + boundary).strip()
    return {
        "title": memo.title,
        "body": body,
        "citations": citations,
        "dropped_sources": dropped,
        "pending_notice": pending_notice,
        "saved_at": "",
        "edited_at": "",
    }


def run_review(
    record: dict[str, Any],
    client: ModelClient,
    model_label: str = "",
    *,
    include_notes: bool = False,
    tool_executor: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    tool_call = tool_executor or execute_tool

    context = build_context(record, include_notes=include_notes)
    first = tool_call("project_context", {}, context)
    history: list[dict[str, Any]] = [
        {
            "step": 1,
            "tool": "project_context",
            "args": {},
            "summary": first["quick_summary"],
            "result": first,
        }
    ]
    stop_reason = "step_limit"
    for step_no in range(2, MAX_STEPS + 1):
        try:
            raw = client.plan_trace(context, history)
            decision = PlanDecision.model_validate(raw)
        except ModelError:
            raise
        except ValidationError:
            stop_reason = "invalid_action"
            break
        if decision.action == "finish":
            stop_reason = "finished"
            history.append(
                {
                    "step": step_no,
                    "tool": "finish",
                    "args": {},
                    "summary": decision.reason or "模型判断资料已足够，结束规划",
                    "result": {},
                }
            )
            break
        key = (decision.action, json.dumps(decision.args, ensure_ascii=False, sort_keys=True))
        if any(
            item["tool"] == decision.action
            and json.dumps(item.get("args", {}), ensure_ascii=False, sort_keys=True) == key[1]
            for item in history
        ):
            stop_reason = "duplicate_action"
            history.append(
                {
                    "step": step_no,
                    "tool": decision.action,
                    "args": decision.args,
                    "error": "重复调用同一工具和参数，已停止",
                    "summary": "重复动作，已停止",
                }
            )
            break
        try:
            tool_result = tool_call(decision.action, decision.args, context)
        except ReviewError as exc:
            stop_reason = "tool_error"
            history.append(
                {
                    "step": step_no,
                    "tool": decision.action,
                    "args": decision.args,
                    "error": str(exc),
                    "summary": f"工具失败：{exc}",
                }
            )
            continue
        history.append(
            {
                "step": step_no,
                "tool": decision.action,
                "args": decision.args,
                "summary": str(tool_result.get("summary") or "工具返回结果"),
                "result": tool_result,
            }
        )
        stop_reason = "max_steps"
    if stop_reason == "step_limit":
        stop_reason = "max_steps"

    judgment = _parse_judgment(client.judge_trace(context, history), context, history)
    explanation = _parse_explanation(client.explain_trace(context, history, judgment), context, history)
    memo = _parse_memo(client.generate_memo(context, history, judgment, explanation), context, history)
    severity_label = {
        "none": "无风险",
        "low": "低风险",
        "medium": "中风险",
        "high": "高风险",
    }.get(judgment["severity"], judgment["severity"])
    counts = context["counts"]
    return {
        "mode": "time-review",
        "source_record_id": context["record_id"],
        "project_name": context["project_name"],
        "title": f"审片复核 · {context['project_name']}",
        "status": context["status"],
        "revision": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model_label": model_label,
        "sent_scope": {
            "include_notes": include_notes,
            "fields": "记录 ID、项目名、摘要、指标、意见列表（版本/时间区间/类别/内容/状态/版本归属）、版本清单和工具返回",
            "excluded": "视频原文件、上传目录绝对路径、视频画面内容、模型 Key、设置和原始表单",
        },
        "judgment": judgment,
        "explanation": explanation,
        "memo": memo,
        "tool_trace": history,
        "stop_reason": stop_reason,
        "severity_label": severity_label,
        "counts": counts,
        "summary": f"{severity_label} · {judgment['rationale'][:80]}",
    }


def review_markdown(review: dict[str, Any]) -> str:
    result = review.get("result") or {}
    memo = result.get("memo") or {}
    judgment = result.get("judgment") or {}
    explanation = result.get("explanation") or {}
    lines = [
        f"# {memo.get('title', '审片复核处置备忘录')}",
        "",
        f"- 源记录：{result.get('source_record_id', '')}",
        f"- 项目：{result.get('project_name', '')}",
        f"- 判断：{result.get('severity_label', '')}",
        f"- 复核状态：{result.get('status', '')}",
        "",
        "## 判断",
        "",
        str(judgment.get("rationale", "")),
        "",
    ]
    for item in judgment.get("uncertainties", []):
        lines.append(f"- 待核实：{item}")
    lines += ["", "### 判断引用", ""]
    for item in judgment.get("citations", []):
        lines.append(f"- `{item['source']}` · {item['label']}：{item['value']}")
    lines += ["", "## 解释", "", str(explanation.get("summary", "")), ""]
    for item in explanation.get("points", []):
        lines.append(f"- {item}")
    if explanation.get("uncertainty"):
        lines += ["", f"待核实：{explanation['uncertainty']}"]
    lines += ["", "## 工具轨迹", "", "| 步 | 工具 | 返回摘要 | 错误 |", "| --- | --- | --- | --- |"]
    for step in result.get("tool_trace", []):
        lines.append(
            f"| {step.get('step', '')} | `{step.get('tool', '')}` | "
            f"{str(step.get('summary', '')).replace('|', '/')} | {str(step.get('error', '') or '').replace('|', '/')} |"
        )
    lines += ["", "## 复核处置备忘录", "", str(memo.get("body", "")), ""]
    if memo.get("edited_at"):
        lines.append(f"最后编辑：{memo['edited_at']}")
    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "ALLOWED_TOOLS",
    "Citation",
    "Explanation",
    "Judgment",
    "Memo",
    "PlanDecision",
    "ReviewError",
    "build_context",
    "execute_tool",
    "review_markdown",
    "run_review",
]
