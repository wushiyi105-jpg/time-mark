# UI 证据

## v0.1.4 纯音频拒绝

v0.1.4 用同一套真实服务 + Playwright + Microsoft Edge headless 补了 4 张同提交截图：桌面 1280 工作台、桌面纯音频 MP4 400 页、手机 390 工作台、手机纯音频 WebM 400 页。服务使用本轮临时库 `D:\agent-portfolio\_new24\_tmp\time-mark-v014\time-mark.db`（仓库外，不随仓库提交），完整尺寸、字节数、SHA-256 和上传前后记录数见 `assets/evidence/time-mark-v0.1.4-ui.json`。

| 文件 | 视口 | 页面 / 状态 |
| --- | --- | --- |
| `time-mark-v0.1.4-workbench-1280.png` | 1280×1000 | V2 审片台，真实 10 秒视频 |
| `time-mark-v0.1.4-audio-mp4-1280.png` | 1280×1000 | 纯音频 MP4 上传后 400，显示“纯音频不能作为审片版本” |
| `time-mark-v0.1.4-workbench-390.png` | 390×844 | 手机审片台 |
| `time-mark-v0.1.4-audio-webm-390.png` | 390×844 | 纯音频 WebM 上传后 400，显示“纯音频不能作为审片版本” |

量值：两次上传都返回 400；上传前后 `upload-*` / `probe-*` 集合一致，`review-project` 记录数一致，版本数未增加。纯音频样本是 2 秒 AAC MP4（17,610 bytes）与 Opus WebM（11,009 bytes），不是视频截图伪造。

## v0.1.3 审片流程

v0.1.3 共 19 张真实浏览器截图和 1 段手机流程录屏，均由 Playwright 1.65 驱动 Microsoft Edge 158.0.4370.45 headless，对本机 `http://127.0.0.1:8044` 真实服务截取。服务库为 `data/evidence-v0.1.3.db`，不是静态样张；完整尺寸、字节数和 SHA-256 见 `assets/evidence/time-mark-v0.1.3-ui.json`。

| 文件 | 视口 | 页面 / 状态 |
| --- | --- | --- |
| `time-mark-v0.1.3-landing-1280.png` | 1280×1000 | 落地页 |
| `time-mark-v0.1.3-workbench-1280.png` | 1280×1000 | V2 审片台，真实 10 秒视频和 2 条当前版意见 |
| `time-mark-v0.1.3-settings-1280.png` | 1280×1000 | 桌面设置页 |
| `time-mark-v0.1.3-stale-409-1280.png` | 1280×1000 | 旧页面提交被 409 拦下，表单内容保留 |
| `time-mark-v0.1.3-version-import-1280.png` | 1280×1000 | ffmpeg 实测 8 秒后导入 V3，切到新版本 |
| `time-mark-v0.1.3-workbench-390.png` | 390×844 | 手机审片台，V1/V2/V3 版本标签 |
| `time-mark-v0.1.3-comment-390.png` | 390×844 | 手机加意见成功，顶部 notice |
| `time-mark-v0.1.3-comment-card-390.png` | 390×844 | 手机新意见卡片，含“手机打点”原文 |
| `time-mark-v0.1.3-status-390.png` | 390×844 | 手机状态变更成功，notice 为 C4 已标为待复核 |
| `time-mark-v0.1.3-status-card-390.png` | 390×844 | 手机 C4 卡片，状态已变待复核 |
| `time-mark-v0.1.3-old-jump-390.png` | 390×844 | V2 点旧版 C3 回 V1，C3 高亮 |
| `time-mark-v0.1.3-upload-mismatch-390.png` | 390×844 | 声明 5 秒、服务端实测 8 秒，400 拒绝 |
| `time-mark-v0.1.3-upload-corrupt-390.png` | 390×844 | 带 ftyp 魔数但 ffmpeg 解码失败，400 拒绝 |
| `time-mark-v0.1.3-records-390.png` | 390×844 | 手机快照列表 |
| `time-mark-v0.1.3-record-revisit-390.png` | 390×844 | 手机快照详情回访 |
| `time-mark-v0.1.3-busy-slow-390.png` | 390×844 | CDP 900 ms 延迟下“正在保存…”忙态 |
| `time-mark-v0.1.3-focus-390.png` | 390×520 | 键盘焦点，3 px 橙色 outline |
| `time-mark-v0.1.3-keyboard-import-390.png` | 390×520 | 键盘 Enter 展开导入区，焦点在 summary |
| `time-mark-v0.1.3-workbench-360.png` | 360×800 | 最窄 360，无横向滚动 |

手机流程录屏：`assets/time-mark-v0.1.3-flow-390.webm`，1794734 bytes，SHA-256 `2af255c83d68457fa413019f3fe3e0a079664e86b510862580763a023f4c54c3`。

## 已核对的交互与量值

- **触区**：390 宽下所有 `.btn`、`.text-btn` 和提交按钮都 ≥ 44×44 CSS px；加入意见 `332×44`，送复核 `44×44`，标已处理 `46×44`，恢复种子项目 `72×44`。测量脚本没有发现小于 44 的项。
- **焦点**：390×520 下用键盘从起点输入框按 Tab / Shift+Tab 回到起点，`outline: rgb(226, 138, 59) solid 3px`，`outline-offset: 2px`；键盘 Enter 能展开导入 `<details>`。
- **对比度**：主按钮深字/橙底 6.96:1；`fine` 小字 5.78:1；状态文字按钮 7.93:1；当前版未结数字 6.67:1；旧版蓝链 8.89:1；错误条 11.85:1。均高于普通文本 4.5:1。
- **打点**：手机表单写入 6100–6900 ms，服务端 303，页面 notice；新意见 C8 的原文在卡片可见，CSV 也有该行。
- **状态变更**：C4 从待处理改为待复核，服务端 303，卡片显示“C4 · 待复核”；首轮 JS 提交曾漏掉 submitter 的 `status` 值，已修 `FormData` 追加按钮 name/value，并在此次证据中复核。
- **旧版回跳**：点 V2 的旧版 C3 回链到 `/app?version=v1&anchor=C3`；页面把视频 seek 到 9.2 秒，采集时 `currentTime=9.639–9.654`（不同采集帧，播放已推进），C3 卡片 `flash` 为 true。
- **正常导入**：浏览器读 8000 ms，服务端 ffmpeg 实测 8000 ms，303 切 V3；V3 URL 为 `/media/upload-*`，视频可见 `V3 CLIENT RETURN / 00:00:00.000`。
- **异常导入**：声明 5000 ms 对实测 8000 ms，400 并显示“未登记版本”；带 `ftyp` 的 72 字节坏文件 400 并显示 ffmpeg 解码失败。两次拒绝前后 `data/uploads` 的 `upload-*` 集合一致，没有新增残留文件，也没有新增版本。
- **并发/过期**：两个页面拿同一 revision，A 先提交 303；B 旧页面提交 409，页面显示“页面已更新…”，表单内容保留；刷新拿到新 revision 后重试 303。
- **快照回访**：手机从 `/app/records` 打开最新快照详情，页面 200。
- **导出**：真实下载 `assets/time-mark-review-v0.1.3.csv`（1440 bytes，9 行）与 `.md`（1917 bytes）；CSV 统一 13 列，C1–C8 中 C4 已处理状态为待复核，C6/C7/C8 为本次并发/手机/慢网新增意见。
- **布局**：360 下 `documentElement.scrollWidth=360`、`body.scrollWidth=360`，无横向滚动。

## 边界

- 手机、键盘和弱网均为 Playwright + Edge + CDP 模拟，不是真机人工试用或真实运营商网络；慢网截图使用 900 ms 延迟，不是测速结果。
- 真实用户 0、真实模型 Key 0；本轮未调用第三方模型。AI 助手的模型成功/失败分支只有离线测试，不在本次 UI 截图里。
- 录屏是浏览器窗口的 390×844 捕获，不是手机系统级录屏。
- 截图中的样片是仓库自带的合成审片测试视频，不是客户素材。

## 真实路由截图（D5）

- 截图不是离线模板渲染：同提交启动 uvicorn，SQLite 中创建真实暂停任务，Playwright 访问 `/app/review-tasks/{task_id}`。
- 宽度：1280 / 768 / 390 / 360；证据 JSON 同时记录取消 POST、恢复 POST 与完成态页面检查。
