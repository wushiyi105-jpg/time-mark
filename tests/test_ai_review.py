from __future__ import annotations

import copy
import json
import uuid

from fastapi.testclient import TestClient

from time_mark.adapters.db import RevisionConflict
from time_mark.app.ai_review import build_context, run_review
from time_mark.app.review import seed_project
from time_mark.domain.anchors import build_result
from time_mark.iface import web
from time_mark.iface.settings_store import SettingsStore


def _fp() -> str:
    from time_mark.iface import web
    return web.review_task.config_fingerprint(web.settings_store.ai_config() or {})

KIND = "review-project"


def _problem_record() -> dict:
    project = seed_project()
    result = build_result(project, project["selected_version"])
    return {"id": "rec-ai-test", "kind": KIND, "fields": project, "result": result}


def _clean_record() -> dict:
    project = seed_project()
    for comment in project["comments"]:
        comment["status"] = "已处理"
    result = build_result(project, project["selected_version"])
    return {"id": "rec-clean", "kind": KIND, "fields": project, "result": result}


class MemoryStore:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    def save(self, kind, status, fields, result, record_id):
        self.rows[record_id] = {
            "id": record_id,
            "kind": kind,
            "status": status,
            "fields": copy.deepcopy(fields),
            "result": copy.deepcopy(result),
            "created_at": "2026-12-02T00:00:00+00:00",
        }
        return record_id

    def get(self, record_id):
        row = self.rows.get(record_id)
        return copy.deepcopy(row) if row else None

    def list(self, kind, limit=20):
        return [
            {
                "id": row["id"],
                "status": row["status"],
                "summary": row["result"].get("summary", ""),
                "created_at": row["created_at"],
            }
            for row in self.rows.values()
            if row["kind"] == kind
        ][:limit]

    def save_review(self, source_record_id, result, review_id=""):
        review_id = review_id or "rev-" + uuid.uuid4().hex[:12]
        self.rows[review_id] = {
            "id": review_id,
            "kind": "time-review",
            "status": "draft",
            "fields": {"source_record_id": source_record_id, "revision": 1},
            "result": copy.deepcopy(result),
            "created_at": "2026-12-02T00:00:00+00:00",
        }
        return review_id

    def get_review(self, review_id):
        row = self.rows.get(review_id)
        if row is None or row["kind"] != "time-review":
            return None
        return copy.deepcopy(row)

    def update_review(self, review_id, body, expected_revision, edited_at):
        row = self.rows.get(review_id)
        if row is None:
            raise KeyError(review_id)
        current = int(row["fields"].get("revision", 1))
        if current != int(expected_revision):
            raise RevisionConflict(f"当前 revision={current}", current)
        row["result"]["memo"]["body"] = body[:6000]
        row["result"]["memo"]["edited_at"] = edited_at
        row["result"]["revision"] = current + 1
        row["fields"]["revision"] = current + 1
        return current + 1


class FakeReviewModel:
    def plan_trace(self, context, history):
        last = history[-1]
        if last["tool"] == "project_context":
            if context["counts"]["problems"]:
                return {"action": "pending_comments", "args": {}, "reason": "有未结意见"}
            return {"action": "finish", "args": {}, "reason": "资料足够"}
        if last["tool"] == "pending_comments":
            open_items = [c for c in context["comments"] if c["status"] != "已处理"]
            if open_items:
                return {
                    "action": "comment_context",
                    "args": {"comment_id": open_items[0]["id"]},
                    "reason": "读取第一条未结意见",
                }
            return {"action": "review_basis", "args": {}, "reason": "读取关闭依据"}
        if last["tool"] == "comment_context":
            return {"action": "review_basis", "args": {}, "reason": "读取关闭依据"}
        return {"action": "finish", "args": {}, "reason": "资料足够"}

    def judge_trace(self, context, history):
        return {
            "severity": "high",
            "categories": ["待处理意见"],
            "rationale": "本次有 3 条待处理意见，不能直接关闭审片单。",
            "citations": [
                {"source": "metric:当前版未结", "label": "当前版未结"},
                {"source": "comment:C1.text", "label": "待处理意见"},
                {"source": "tool:2", "label": "待处理清单工具"},
            ],
            "uncertainties": ["画面与配音待人工回看"],
        }

    def explain_trace(self, context, history, judgment):
        return {
            "summary": "多条意见仍待处理，先改片并回执再关闭。",
            "points": ["C1 开场灯牌偏灰，需提亮并修掉桌角穿帮。", "旧版意见位置不随版本迁移。"],
            "citations": [
                {"source": "comment:C1.text", "label": "待处理意见"},
            ],
            "uncertainty": "",
        }

    def generate_memo(self, context, history, judgment, explanation):
        if context["counts"]["problems"]:
            body = (
                "一、当前状态：5 条意见，4 条未结（3 条待处理、1 条待复核）。\n"
                "二、提交前必须先处理：逐条改片并回执，待复核意见由复核人确认。\n"
                "三、交接给下一班：旧版意见复用前需在新片重新选点。\n"
                "四、边界：不核验视频画面、配音质量或用户未录入的口头意见。"
            )
        else:
            body = (
                "一、当前状态：全部意见已处理。\n"
                "二、建议：导出修改单前逐条回看对应片段。\n"
                "三、边界：不核验视频画面、配音质量或用户未录入的口头意见。"
            )
        return {
            "title": "审片复核处置备忘录（草稿）",
            "body": body,
            "citations": [{"source": "comment:C1.text", "label": "意见"}],
        }

    def propose_fields(self, text):
        return {"fields": {}}

    def test_connection(self):
        return None


def test_build_context_counts_and_excludes_uploads():
    context = build_context(_problem_record())
    assert context["counts"]["total"] == 5
    assert context["counts"]["open"] == 4
    assert context["counts"]["pending"] == 3
    assert context["counts"]["review"] == 1
    assert context["counts"]["old"] == 3
    dumped = json.dumps(context, ensure_ascii=False)
    assert "uploads" not in dumped
    assert "review-v1.mp4" not in dumped


def test_run_review_uses_tool_results_and_injects_pending_notice():
    review = run_review(_problem_record(), FakeReviewModel(), model_label="fake")
    assert review["counts"]["problems"] >= 1
    assert [step["tool"] for step in review["tool_trace"]] == [
        "project_context",
        "pending_comments",
        "comment_context",
        "review_basis",
        "finish",
    ]
    assert review["judgment"]["severity"] == "high"
    assert any(item["source"] == "comment:C1.text" for item in review["judgment"]["citations"])
    assert "待核实" in review["memo"]["body"]
    assert any("配音" in u for u in review["judgment"]["uncertainties"])
    assert any("画面内容" in u for u in review["judgment"]["uncertainties"])


def test_clean_record_finishes_after_context_without_pending_notice():
    review = run_review(_clean_record(), FakeReviewModel(), model_label="fake")
    assert [step["tool"] for step in review["tool_trace"]] == ["project_context", "finish"]
    assert review["counts"]["problems"] == 0
    assert "待核实：" not in review["memo"]["body"]
    assert "复核边界" in review["memo"]["body"]


def test_review_page_save_conflict_and_markdown(tmp_path, monkeypatch):
    store = MemoryStore()
    settings = SettingsStore(tmp_path / "settings.json")
    settings.save_ai("https://example.com/v1", "fake-model", "sk-test-1234")
    monkeypatch.setattr(web, "store", store)
    monkeypatch.setattr(web, "settings_store", settings)
    monkeypatch.setattr(web, "build_model_client", lambda config: FakeReviewModel())
    record = _problem_record()
    store.save(KIND, record["result"]["status"], record["fields"], record["result"], record["id"])
    client = TestClient(web.app)

    consent = client.get("/app/records/rec-ai-test/review")
    assert consent.status_code == 200
    assert "复核前确认" in consent.text

    response = client.post("/app/records/rec-ai-test/review", data={"confirm_send": "1", "config_fingerprint": _fp()}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/app/reviews/")
    review_id = response.headers["location"].rsplit("/", 1)[-1]

    page = client.get(f"/app/reviews/{review_id}")
    assert page.status_code == 200
    assert "高风险" in page.text
    assert "工具轨迹" in page.text
    assert "复核处置备忘录" in page.text
    assert page.text.count('class="review-table trace"') == 1

    body = "人工复核：先逐条改片回执，再关闭审片单。"
    saved = client.post(
        f"/app/reviews/{review_id}/memo",
        data={
            "memo_body": body,
            "expected_revision": "1",
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    page = client.get(f"/app/reviews/{review_id}?saved=1")
    assert "复核备忘录已保存" in page.text
    assert body in page.text

    stale = client.post(
        f"/app/reviews/{review_id}/memo",
        data={
            "memo_body": "旧页面这次编辑不能丢。",
            "expected_revision": "1",
        },
        follow_redirects=False,
    )
    assert stale.status_code == 409
    assert "旧页面这次编辑不能丢" in stale.text
    assert "可直接再次保存" in stale.text
    assert 'name="expected_revision" value="2"' in stale.text

    recovered = client.post(
        f"/app/reviews/{review_id}/memo",
        data={
            "memo_body": "旧页面这次编辑不能丢。",
            "expected_revision": "2",
        },
        follow_redirects=False,
    )
    assert recovered.status_code == 303

    exported = client.get(f"/app/reviews/{review_id}.md")
    assert exported.status_code == 200
    assert "旧页面这次编辑不能丢" in exported.text
    assert "comment:C1.text" in exported.text


class FeedbackModel(FakeReviewModel):
    """同一条审片项目里按上一步工具的真实返回值改选动作。"""

    def plan_trace(self, context, history):
        last = history[-1]
        if last["tool"] == "project_context":
            return {"action": "pending_comments", "args": {}, "reason": "先读未结意见"}
        if last["tool"] == "pending_comments":
            if last.get("error"):
                return {"action": "finish", "args": {}, "reason": "未结意见读取失败，停止并请人工确认"}
            items = last.get("result", {}).get("items") or []
            if items:
                return {
                    "action": "comment_context",
                    "args": {"comment_id": items[0]["id"]},
                    "reason": "读到未结意见，核对第一条",
                }
            return {"action": "review_basis", "args": {}, "reason": "工具返回无未结，改看复核依据"}
        return {"action": "finish", "args": {}, "reason": "资料足够"}


def test_same_planner_branches_on_controlled_tool_result(monkeypatch):
    import time_mark.app.ai_review as review_mod

    record = _problem_record()
    real = review_mod.execute_tool
    mode = {"value": "dirty"}

    def controlled(name, args, context):
        if name == "pending_comments":
            if mode["value"] == "error":
                raise review_mod.ReviewError("未结意见暂时不可读")
            if mode["value"] == "clean":
                return {"items": [], "count": 0, "by_status": {}, "summary": "没有未结意见"}
        return real(name, args, context)

    monkeypatch.setattr(review_mod, "execute_tool", controlled)
    model = FeedbackModel()

    dirty = run_review(record, model, model_label="fake-model")
    assert dirty["tool_trace"][1]["tool"] == "pending_comments"
    assert dirty["tool_trace"][2]["tool"] == "comment_context"
    assert dirty["tool_trace"][2]["args"]["comment_id"] == dirty["tool_trace"][1]["result"]["items"][0]["id"]

    mode["value"] = "clean"
    clean = run_review(record, model, model_label="fake-model")
    assert clean["tool_trace"][1]["result"]["count"] == 0
    assert clean["tool_trace"][2]["tool"] == "review_basis"

    mode["value"] = "error"
    failed = run_review(record, model, model_label="fake-model")
    assert "不可读" in failed["tool_trace"][1]["error"]
    assert failed["tool_trace"][2]["tool"] == "finish"
    assert "读取失败" in failed["tool_trace"][2]["summary"]
