"""产品配置：文案、字段、样例和主题只在这里改。"""

PRODUCT = {
  "name": "Time Mark",
  "scope": "local",
  "slug": "time-mark",
  "pkg": "time_mark",
  "cn": "时间点意见",
  "kicker": "按视频版本落点的审片意见",
  "headline": "这条意见，属于旧版第 12 秒。",
  "deck": "每条意见绑定视频版本和毫秒位置；超过时长或落了旧版就先标出，不跨版本偷偷对齐。",
  "action": "校验时间点",
  "steps": [
    "绑定视频版本",
    "录入时间点意见",
    "导出修改单"
  ],
  "fields": [
    {
      "name": "videos",
      "label": "视频版本（version,duration_ms）",
      "rows": 3
    },
    {
      "name": "comments",
      "label": "意见（id,version,start,end,kind,text）",
      "rows": 8
    }
  ],
  "sample": {
    "videos": "version,duration_ms\nv1,60000\nv2,54000",
    "comments": "id,version,start,end,kind,text\nC1,v1,12000,15000,画面,主角左手出画\nC2,v1,30000,32000,声音,背景音乐压过台词\nC3,v2,50000,53000,字幕,错字\nC4,v2,55000,59000,画面,结尾多两秒\nC5,v1,61000,62000,画面,超出时长"
  },
  "theme": {
    "bg": "#1c2026",
    "surface": "#262c33",
    "ink": "#eef2f4",
    "muted": "#9aa6ae",
    "line": "#3a444d",
    "accent": "#e07b39",
    "accent2": "#56a3b8",
    "radius": "6px",
    "font": "system-ui, sans-serif",
    "serif": "Georgia, serif"
  },
  "layout": "queue"
}
