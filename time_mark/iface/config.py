"""产品配置：文案、字段、样例和主题只在这里改。"""
from typing import Any

PRODUCT: dict[str, Any] = {
  "name": "Time Mark",
  "scope": "local",
  "slug": "time-mark",
  "pkg": "time_mark",
  "version": "0.1.4",
  "cn": "时间点意见",
  "kicker": "视频审片 · 按版本落点",
  "headline": "这条意见，属于旧版第 9.2 秒。",
  "deck": "视频版本、毫秒区间和修改状态绑在一起。切到复剪版时，旧意见留在旧片；要迁到新片，必须人工重新选点。",
  "action": "打开审片台",
  "steps": [
    "切版本看片",
    "在时间轴上加意见",
    "处理、复核、导出修改单"
  ],
  "fields": [
    {"name": "version", "label": "视频版本", "rows": 1, "placeholder": "v2"},
    {"name": "start_ms", "label": "起点（整数毫秒）", "rows": 1, "placeholder": "4000"},
    {"name": "end_ms", "label": "终点（整数毫秒）", "rows": 1, "placeholder": "5400"},
    {"name": "kind", "label": "类别（画面/声音/字幕/剪辑）", "rows": 1, "placeholder": "字幕"},
    {"name": "text", "label": "意见原文", "rows": 4, "placeholder": "第二行字幕断句太碎"}
  ],
  "sample": {
    "version": "v2",
    "start_ms": "4000",
    "end_ms": "5400",
    "kind": "字幕",
    "text": "第二行字幕断句太碎，改成「他没有回头，只是把灯关了」。"
  },
  "theme": {
    "bg": "#15191d",
    "surface": "#20262b",
    "ink": "#eef1f2",
    "muted": "#95a1a7",
    "line": "#39434a",
    "accent": "#e28a3b",
    "accent2": "#5eb5c6",
    "radius": "4px",
    "font": "system-ui, sans-serif",
    "serif": "Georgia, 'Times New Roman', serif"
  },
  "layout": "review"
}
