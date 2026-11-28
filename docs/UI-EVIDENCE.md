# UI 证据

v0.1.2 共 19 张真实浏览器截图，均由 Playwright 驱动 Chrome、对真实 8025 端口服务截取，不是静态样张。

| 文件 | 视口 | 页面 / 状态 |
| --- | --- | --- |
| `time-mark-landing-1280.png` | 1280×900 | 落地页，V1 样片、版本对照、种子意见 |
| `time-mark-landing-390.png` | 390×854 | 落地页手机 |
| `time-mark-workbench-1280.png` | 1280×1000 | V2 审片台，播放器定位 4.2 秒 |
| `time-mark-workbench-768.png` | 768×900 | 审片台平板 |
| `time-mark-workbench-390.png` | 390×854 | 审片台手机 |
| `time-mark-workbench-360.png` | 360×800 | 审片台窄手机 |
| `time-mark-old-version-1280.png` | 1280×1000 | V1 旧版 C3 定位，V2 意见显示为其他版本 |
| `time-mark-imported-1280.png` | 1280×1000 | 真实导入 8 秒 V3 回片，新版本标签和旧版意见 |
| `time-mark-added-1280.png` | 1280×1000 | 从播放位置取 4.2–5.0 秒，新增 C6 |
| `time-mark-resolved-1280.png` | 1280×1000 | C6 标为已处理，未结数从 3 变 2 |
| `time-mark-blocked-1280.png` | 1280×1000 | 终点 10001 ms 超出 V2 10 秒，400 保留表单 |
| `time-mark-records-1280.png` | 1280×1000 | 操作快照列表 |
| `time-mark-records-390.png` | 390×854 | 快照列表手机 |
| `time-mark-result-1280.png` | 1280×1000 | 快照详情，当时的 V2 播放器、全部意见、版本对照 |
| `time-mark-result-768.png` | 768×900 | 快照详情平板 |
| `time-mark-result-390.png` | 390×854 | 快照详情手机，7 列改为字段卡 |
| `time-mark-result-360.png` | 360×800 | 快照详情窄手机 |
| `time-mark-settings-390.png` | 390×854 | 设置手机 |
| `time-mark-assistant-1280.png` | 1280×900 | AI 助手，未配置模型的手填退路 |

## 已核对的交互

- 浏览器读取 V2 视频 `duration=10.0` 秒；V1 `duration=12.0` 秒。播放器与时间轴数据来自同一版本。
- 点 V1 旧版意见回链 `/app?version=v1&anchor=C3`，播放器定位到 9.2 秒，C3 高亮。
- 点击「从播放位置取起点/终点」写入 4200/5000 ms；提交得到 C6，刷新后仍在，CSV 含 C6 行。
- C6 标已处理后，同一快照显示「已处理」和「重新打开」，当前版未结从 3 变 2。
- 越界 9000–10001 ms 返回 400，页面显示「终点 00:10.001 超出 V2 复剪 时长 00:10.000」，原输入保留，不写新快照。
- 真实导入 8 秒 V3 回片：浏览器探测 8000 ms，页面切到 V3，视频地址为 `/media/upload-*`；导入后再恢复种子项目。
- 快照详情下载当前和当时 CSV 均 200；CSV 统一 13 列，含 UTC `created_at` 与 `created_at_local`（UTC+8）。
- 界面里的项目更新时间、意见日期和快照列表时间按 UTC+8 显示，不再出现 UTC 与本地日期混排。
- 390 / 360 下无横向滚动；快照表改字段卡，按钮全宽，状态带文字。

## 未覆盖

- 真实用户试用、真实模型连接、弱网和手机键盘展开仍未实测。
- 上传视频格式边界只实测 MP4；WebM/MOV 依赖同一内容校验路径和 CI 用例。
