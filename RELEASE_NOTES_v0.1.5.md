# Time Mark v0.1.5

补能力版本：落地 AI 审片复核台的判断、解释、生成与工具反馈规划四项能力。

## 变更

- 复核目标为一条真实项目快照；模型只读取已整理的意见清单、版本归属、状态统计和工具返回，不读取视频画面内容。
- 规划：第一步自动 `project_context`，有未结意见走 `pending_comments → comment_context → review_basis → finish`，干净项目 `project_context → finish`；最多 5 步，重复动作/工具失败/非法动作收口。
- 判断：有待处理意见下限 high，仅有待复核意见下限 medium，全部已处理 none/low；引用白名单 `summary`/`metric:*`/`comment:*`/`tool:*`，定位不到写“来源未定位”。
- 解释：意见总数/未结/待处理/待复核/旧版计数由领域层插入，模型点名未结意见与版本时间区间，不改写数字。
- 生成：四段式审片处置备忘录可编辑、可保存、可导出；`expected_revision` 乐观锁，409 保留本次编辑并回填 revision。
- 新增四提示词、复核页模板、本地测试桩与证据采集脚本；dev 依赖补 Playwright。

## 验证

- 本机：28/28 通过，coverage 75%；`ruff check .` 通过；`mypy time_mark` 19 个源文件 0 问题。
- UI 证据：`scripts/capture_review_v015.py` 起真实 uvicorn + 本地桩，Chromium 抓 6 张截图、复核 UI JSON、复核 Markdown 与桩轨迹；见 `docs/V0.1.5-VERIFICATION.md`。
- 代码提交 `1fb74f3`，master CI run [`46902751950`](https://github.com/wushiyi105-jpg/time-mark/actions/runs/46902751950) success：28/28 通过，coverage `line-rate=0.7512`；tag 与 Release 并入整批交付阶段统一处理。
- 边界：手机为 Playwright 视口模拟，不是真机；真实模型 Key、真实用户试用、弱网/旧安卓未验证；本地桩不代表真实模型输出质量。
