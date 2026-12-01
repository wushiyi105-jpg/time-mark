# Time Mark

**把审片意见钉在具体的视频版本和毫秒位置：旧版意见留在旧片，重剪后不偷偷迁移。**

Time Mark 是一个本地审片工作台。项目里可以有两个或更多视频版本；每次点击时间轴、加一条意见、标处理状态，都会写入 SQLite 快照。导出给剪辑师的 CSV/Markdown 会把版本、起止毫秒、意见类别、状态和旧版/当前版归属一起带走。

## 真实样例

仓库自带两段本地生成的 H.264 样片：

- `static/videos/review-v1.mp4`：12 秒初剪，含旧版结尾镜头。
- `static/videos/review-v2.mp4`：10 秒复剪，结尾镜头已删。

种子项目有 5 条意见：V1 3 条、V2 2 条，其中一条 V1 意见明确指向旧版 9.2 秒的结尾镜头。切换到 V2 后，这条意见保留在旧片，不会被自动搬到 10 秒的新片；要迁移必须人工重新选点。实跑示例在 V2 的 4.2–5.0 秒新增 C6 后，项目共 6 条。

## 跑起来

```powershell
uv sync --locked
uv run python -m time_mark demo
uv run python -m time_mark web --port 8000
```

打开 `http://127.0.0.1:8000/app`。数据库默认 `data/time-mark.db`，可用 `TIME_MARK_DB` 覆盖；上传的视频保存在 `data/uploads/`。

## 主流程

1. **切版本看片**：点 V1 / V2（或导入的 V3）标签，播放器和意见列表一起切换。
2. **在时间轴上加意见**：点时间轴或拖动播放器；用「从播放位置取起点 / 取终点」生成毫秒区间，写类别和原文后加入。
3. **处理、复核、导出**：在右侧把意见标已处理、送复核或重新打开；用「导出修改单」下载当前版本的 CSV 或 Markdown。

每次新增意见、改状态、导入版本都会写一份项目快照，可从「快照」页打开当时的版本、意见和 CSV。

## 关键规则

- 一条意见只能有一个版本；跨版本不自动对齐。
- 时间范围用整数毫秒保存；终点必须晚于起点且不得超过该版本时长。越界会回到表单并保留输入，不写快照。
- 导入视频支持 MP4 / WebM / MOV / M4V，≤ 50 MB；浏览器读取的时长只是线索，服务端会用 ffmpeg 实际解码视频流并读取实际时长。文件必须至少解出一帧视频；纯音频 MP4/WebM、零帧视频、声明时长与实测相差超过 250 ms、或文件不可解码时，拒绝登记并删除临时文件，不新增版本。
- 同一内容哈希不重复登记，避免把一个文件当成两个版本；拒绝或冲突时上传文件会被清理。
- 新增意见、改状态和导入版本都在 SQLite `BEGIN IMMEDIATE` 内读取最新快照再追加记录；表单带 `revision`，过期页面提交返回 409，刷新后可重试，避免两个页面各写一份旧快照。
- CSV 是统一 13 列的宽表（含 UTC 原文时间和 UTC+8 可读时间），直接用 `csv` 可读；没有两段表头或空行。界面中的项目更新时间、意见日期和快照时间均按 UTC+8 显示。

## 页面

| 页面 | 路径 | 用途 |
| --- | --- | --- |
| 落地页 | `/` | 真实 V1 视频、两版本对照、种子意见 |
| 审片台 | `/app` | 播放器、时间轴、版本切换、加意见、状态流转、导入版本 |
| 快照列表 | `/app/records` | 每次操作后的项目快照 |
| 快照详情 | `/app/records/{id}` | 当时的播放器、时间轴、全部意见和导出 |
| 当前导出 | `/app/export.csv?version=v2`、`/app/export.md` | 当前项目修改单 |
| 快照导出 | `/app/records/{id}.csv`、`.md` | 当时修改单 |
| AI 助手 | `/app/assistant` | 原文 → 版本/毫秒/类别/内容候选，人工确认 |
| 设置 | `/app/settings`、`/app/settings/ai` | 本机称呼、默认单位、模型连接 |
| 帮助 | `/help` | 数据位置、导入失败、模型边界 |

## AI 边界

助手只通过 OpenAI 兼容的 `/chat/completions` 提取字段候选，每条标「待确认」；保存仍走时间轴表单的本地校验。未配置、鉴权失败、限流、超时或 JSON 不合法时保留原文，用户可手填继续，不用本地规则假装 AI。模型 Key 以 Fernet 密文本机保存，页面只显示末四位；CI 只用模拟响应，不调用第三方模型。

## 工程

FastAPI + Jinja + SQLite + SQLAlchemy + Alembic + Pydantic + Typer，Python ≥3.10。分层为 `domain/`、`app/`、`ports/`、`adapters/`、`iface/`；Web 与 CLI 共用 `app/review` 的项目用例。

```powershell
uv run ruff check .
uv run mypy time_mark
uv run pytest --cov=time_mark
uv run alembic upgrade head
```

## 已知边界

- 本地单机版，无多用户登录；身份与偏好存 `data/settings.json`。
- 样片是合成的审片测试视频，不包含真实客户素材；真实用户试用与收费假设尚未验证。
- 浏览器原生 `<video>` 播放；暂不做波形图、逐帧步进或多人同时评论。
- 上传会用 ffmpeg 完整解码视频画面，但 50 MB 视频仍需在本机短时间内完成解码；超时按无效文件拒绝。纯音频容器和零帧视频会被拒绝，CI 用 2 秒纯音频 MP4/WebM 与 8–12 秒视频样片覆盖。

## 许可

MIT。

## 界面证据

以下是本机真实服务、Playwright + Microsoft Edge 无头截图的页面，不是效果图。种子视频、意见和 CSV 都来自同一项目快照：

![审片台 1280](assets/shots/time-mark-v0.1.4-workbench-1280.png)

![手机打点](assets/shots/time-mark-v0.1.3-comment-card-390.png)

![旧版回跳](assets/shots/time-mark-v0.1.3-old-jump-390.png)

![纯音频 MP4 被拦下](assets/shots/time-mark-v0.1.4-audio-mp4-1280.png)

![纯音频 WebM 手机端被拦下](assets/shots/time-mark-v0.1.4-audio-webm-390.png)

![过期页面 409](assets/shots/time-mark-v0.1.3-stale-409-1280.png)

全部截图见 `assets/shots/`，量值与边界见 `docs/UI-EVIDENCE.md`，完整自检与 CI 证据见 `docs/V0.1.4-VERIFICATION.md`。

## 作者

shiyi · GitHub [@wushiyi105-jpg](https://github.com/wushiyi105-jpg) · 18384198104
