"""Local OpenAI-compatible test double for Time Mark UI evidence only.

It is NOT a language model. It exercises the real HTTP adapter, tool planning,
judgment, explanation, memo save and revision-conflict paths without a key.
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def _review_response(system: str, payload: dict) -> dict | None:
    if "Time Mark 审片复核规划器" in system:
        history = payload.get("history") or []
        context = payload.get("context") or {}
        last = history[-1] if history else {}
        counts = context.get("counts") or {}
        if last.get("tool") == "project_context":
            action = "pending_comments" if counts.get("problems", 0) else "finish"
        elif last.get("tool") == "pending_comments":
            open_items = [c for c in context.get("comments", []) if c.get("status") != "已处理"]
            if open_items:
                action = "comment_context"
            else:
                action = "review_basis"
        elif last.get("tool") == "comment_context":
            action = "review_basis"
        else:
            action = "finish"
        args: dict[str, object] = {}
        if action == "comment_context":
            open_items = [c for c in context.get("comments", []) if c.get("status") != "已处理"]
            first = open_items[0] if open_items else None
            args = {"comment_id": first["id"]} if first else {}
        return {"action": action, "args": args, "reason": f"根据 {last.get('tool')} 的真实返回继续"}

    if "Time Mark 审片影响判断" in system:
        context = payload.get("context") or {}
        counts = context.get("counts") or {}
        open_items = [c for c in context.get("comments", []) if c.get("status") != "已处理"]
        first = open_items[0] if open_items else {}
        source = f"comment:{first.get('id', '')}.text" if first else "metric:当前版未结"
        return {
            "severity": "high" if counts.get("problems", 0) else "low",
            "categories": ["待处理意见" if counts.get("problems", 0) else "意见已处理"],
            "rationale": (
                f"共 {counts.get('total', 0)} 条意见，{counts.get('open', 0)} 条未结"
                f"（{counts.get('pending', 0)} 条待处理、{counts.get('review', 0)} 条待复核）；"
                + ("未确认前不要关闭审片单。" if counts.get("problems", 0) else "意见均已处理。")
            ),
            "citations": [
                {"source": "metric:当前版未结", "label": "当前版未结"},
                {"source": source, "label": "未结意见"},
                {"source": "tool:2", "label": "待处理清单工具"},
            ],
            "uncertainties": ["画面与配音待人工回看"],
        }

    if "Time Mark 审片解释" in system:
        context = payload.get("context") or {}
        counts = context.get("counts") or {}
        open_items = [c for c in context.get("comments", []) if c.get("status") != "已处理"]
        first = open_items[0] if open_items else {}
        return {
            "summary": "审片清单按领域层规则完成复核，未结意见需改片回执后再关闭。",
            "points": [
                f"共 {counts.get('total', 0)} 条意见，{counts.get('open', 0)} 条未结，"
                f"{counts.get('old', 0)} 条属于其他版本。",
                (f"未结意见 {first.get('id', '')}（{first.get('kind', '')}）。" if first
                 else "未发现未结意见。"),
            ],
            "citations": [
                {"source": "metric:当前版未结", "label": "当前版未结"},
                {"source": "tool:3", "label": "单条意见工具"},
            ],
            "uncertainty": "",
        }

    if "Time Mark 审片处置备忘录" in system:
        context = payload.get("context") or {}
        counts = context.get("counts") or {}
        return {
            "title": "审片复核处置备忘录（草稿）",
            "body": (
                f"一、当前状态：{counts.get('total', 0)} 条意见，{counts.get('open', 0)} 条未结"
                f"（{counts.get('pending', 0)} 条待处理、{counts.get('review', 0)} 条待复核）。\n"
                "二、提交前必须先处理：逐条改片并回执，待复核意见由复核人确认。\n"
                "三、交接给下一班：旧版意见复用前需在新片重新选点。\n"
                "四、边界：不核验视频画面、配音质量、字幕校对或用户未录入的口头意见。"
            ),
            "citations": [{"source": "metric:当前版未结", "label": "当前版未结"}],
        }
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "TimeMarkLocalStub/0.0"
    log_path: Path | None = None

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
            messages = payload.get("messages") or []
            system = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
            user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        except (json.JSONDecodeError, AttributeError):
            self.send_error(400, "bad json")
            return
        if "只回复 ok" in user:
            content = "ok"
        else:
            try:
                review = _review_response(system, json.loads(user))
            except (json.JSONDecodeError, AttributeError):
                review = None
            content = json.dumps(
                review if review is not None else {"fields": {}, "missing": [], "notes": []},
                ensure_ascii=False,
            )
        body = json.dumps({"choices": [{"message": {"content": content}}]}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        if self.log_path:
            with self.log_path.open("a", encoding="utf-8") as out:
                out.write(json.dumps({"user": user, "returned": json.loads(content)}, ensure_ascii=False) + "\n")

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8799)
    parser.add_argument("--log", default="")
    args = parser.parse_args()
    Handler.log_path = Path(args.log) if args.log else None
    if Handler.log_path:
        Handler.log_path.parent.mkdir(parents=True, exist_ok=True)
        Handler.log_path.write_text("", encoding="utf-8")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
