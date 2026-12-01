# Time Mark v0.1.4 Release 证据

## 代码与 CI

- 代码提交：`2b16d8634b3f470a5ccf3609ac01b1e215db7211`
- 证据/文档提交与 tag target：`2a4643da022ae0befdcb85a6954cb533471edda8`（tag `v0.1.4` 指向该提交）
- Annotated tag object：`7886653f81fcff1121087084f78ed197ac7c0fb0`；target commit：`2a4643da022ae0befdcb85a6954cb533471edda8`。
- 代码提交 Actions：run [`46626145241`](https://github.com/wushiyi105-jpg/time-mark/actions/runs/46626145241)，job `142568272283`，head `2b16d86`，attempt 1，conclusion success。
- tag Actions：run [`46626904273`](https://github.com/wushiyi105-jpg/time-mark/actions/runs/46626904273)，job `142570917550`，head `2a4643d`，attempt 1，conclusion success；artifact `pytest-report` ID `15474128389`，5,088 bytes，digest `sha256:a61385d4e25233275e152a26d39e3401e21993479a0109952ac2e161c3dbc56d`。
- JUnit：24 tests / 0 failures / 0 errors / 0 skipped；`pytest.xml` 3,027 bytes，SHA-256 `0db9085ecde10babecd566f243a35667e6547152eddadea74bab68c86c74d68c`。
- Coverage：`line-rate=0.7665`（663/865），`coverage.xml` 34,635 bytes，SHA-256 `fc14ff2b64dd670b4881ae4a9840d4a72abdbee816eb74720004bd2e3a4c314e`。
- Artifact `pytest-report` ID `15475181613`，5,088 bytes，GitHub digest `sha256:0fccacfedfab61c13994f85008a5af529db0eef7f612978e52d28157b3cf90d9`；含 `pytest.xml`、`pytest.log`、`coverage.xml`、`legacy-upgrade.log`。

## Release 资产（上传前本地摘要）

仓库 Release 地址：`https://github.com/wushiyi105-jpg/time-mark/releases/tag/v0.1.4`。9 个附件：

| 文件 | bytes | SHA-256 |
| --- | --- | --- |
| `time-mark-v0.1.4-audio-only.mp4` | 17,610 | `d690a88d9899349dbf6b80627b9bcebdbb7046d31dc01bad171dea538c7cda0f` |
| `time-mark-v0.1.4-audio-only.webm` | 11,009 | `961a569215d27883e0246dc8ce60b4d3b1dfb5c64542c2269572c57ff2c9eef4` |
| `time-mark-v0.1.4-ci-coverage.xml` | 34,635 | `fc14ff2b64dd670b4881ae4a9840d4a72abdbee816eb74720004bd2e3a4c314e` |
| `time-mark-v0.1.4-ci-evidence.json` | 1,525 | `84fab3bf7461cde6302d794cb146c408f14841d0b3050798700ee1e4ad3e5931` |
| `time-mark-v0.1.4-ci-pytest.xml` | 3,027 | `0db9085ecde10babecd566f243a35667e6547152eddadea74bab68c86c74d68c` |
| `time-mark-v0.1.4-screenshots.zip` | 680,193 | `2f2d4e9daa6a2691d875a24c7c3b449eee5116b0d7e58859711bae2cf59ede8d` |
| `time-mark-v0.1.4-sha256.txt` | 852 | `c1b63892234385d6d4c0ba32ea44284b1205adca080dc44f8abcb6093132fa8b` |
| `time-mark-v0.1.4-ui-evidence.json` | 4,931 | `91a9f1c585644b55e893d35cc2455e61096e9add79e3ef77b95980c0de9d2020` |
| `time-mark-v0.1.4-verification.md` | 6,135 | `99a47b1be4f70933ab744c6a3324378b08112fc596a70f4a6f21af2735d8a1a5` |

- 截图 ZIP 含 4 个条目：桌面 1280 工作台、桌面纯音频 MP4 400、手机 390 工作台、手机纯音频 WebM 400。
- 纯音频样本由 ffmpeg 生成，只用于媒体类型边界验证；不是客户素材。
- `time-mark-v0.1.4-sha256.txt` 是除自身外 8 个资产的文件名、字节数与 SHA-256 清单。

## Release 发布与下载核验

- Release ID `464604385`，页面 `https://github.com/wushiyi105-jpg/time-mark/releases/tag/v0.1.4`，published `2026-12-01T10:29:25Z`，非 draft、非 prerelease。
- 9 个资产全部 `state=uploaded`；GitHub API 的 `digest` 与上表 9 个 SHA-256 全部一致。
- 实际下载 9/9 个资产并重算 SHA-256：9 个文件与本地 staging 一致；其中 8 个清单内文件与 `time-mark-v0.1.4-sha256.txt` 一致，清单自身与 API digest 一致（清单不包含自身，属预期）。
- 下载的 `time-mark-v0.1.4-ci-pytest.xml` 复算 24 tests / 0 failures / 0 errors / 0 skipped；`time-mark-v0.1.4-ci-coverage.xml` 复算 663/865、`line-rate=0.7665`。
- 下载的 `time-mark-v0.1.4-screenshots.zip` 有 4 个条目，逐项 SHA-256 与 UI JSON 一致；手机截图是 390×844 浏览器视口模拟。

## 标签与边界

- tag `v0.1.4` 创建在本文所在的 docs 提交上，不移 `v0.1.3`。
- 手机为 Playwright + Edge 模拟，不是真机；真实用户 0、真实模型 Key 0；本机无 Docker。
- 本仓不宣称 UI 24/30 或 85/100 已签收，等待批次复核。
