"""审片意见：绑定版本、整数毫秒、区间边界。"""
from __future__ import annotations

from typing import Any

from ._base import DomainError, finish, list_section, rows, table_section


def ms(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise DomainError(f"时间必须是整数毫秒：{value!r}") from None


def run(fields: dict[str, Any]) -> dict[str, Any]:
    videos = rows(str(fields.get("videos", "")), ("version", "duration_ms"), "视频版本")
    comments = rows(str(fields.get("comments", "")), ("id", "version", "start", "end", "kind", "text"), "意见")
    durations = {v["version"]: ms(v["duration_ms"]) for v in videos}
    out, issues = [], []
    for c in comments:
        if c["version"] not in durations:
            raise DomainError(f"意见指向未知版本：{c['version']}")
        start, end = ms(c["start"]), ms(c["end"])
        if end <= start:
            issues.append(f"{c['id']}：结束必须晚于开始")
            state = "区间无效"
        elif end > durations[c["version"]]:
            issues.append(f"{c['id']}：{end}ms 超出 {c['version']} 时长 {durations[c['version']]}ms")
            state = "超时长"
        else:
            state = "有效"
        out.append([c["id"], c["version"], start, end, c["kind"], c["text"], state])
    status = "partial" if issues else "ok"
    summary = f"{len(comments)} 条意见，{len(issues)} 条需要修正。"
    sections = [table_section("逐条意见", ["ID", "版本", "起点", "终点", "类别", "内容", "状态"], out),
                list_section("修正项", issues or ["全部落在有效版本时长内。"])]
    return finish(status, "时间点意见", summary,
                  [{"label": "意见", "value": str(len(comments))}, {"label": "需修正", "value": str(len(issues)), "tone": "bad" if issues else "good"}],
                  sections, "时间点意见.csv", ["id", "version", "start", "end", "kind", "text", "status"], out)
