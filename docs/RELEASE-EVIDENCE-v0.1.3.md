# Time Mark v0.1.3 Release 证据

## 代码与 CI

- 代码提交：`0134e32945d7d375897452ba79ac3545e2d0de8e`
- 证据/文档提交与 tag target：`8a8735a4854905df3e167f1683cbff7e564a3e4a`（tag `v0.1.3` 指向该提交，可用 `git rev-parse v0.1.3^{commit}` 核验）
- Actions：run [`46308576127`](https://github.com/wushiyi105-jpg/time-mark/actions/runs/46308576127)，job `141489502128`，head `0134e32`，attempt 1，conclusion success。
- JUnit：22 tests / 0 failures / 0 errors / 0 skipped；`pytest.xml` SHA-256 `42d656fe681ad45bd6e4dba9a2d53c57533a8dcb76948f7cc8415eba775e53e7`。
- Coverage：`line-rate=0.7657`（657/858），`coverage.xml` SHA-256 `c6fd5b08d2b1d4b2346c384e59dee0ed028ce8ffcb94700ff7adff6fb270debd`。
- Artifact `pytest-report` ID `15328358453`，5033 bytes，GitHub digest `sha256:7208d3dcb8142191870df0cc12e39c00cb5fbe8d14612520875ef57dec35430c`；含 `pytest.xml`、`pytest.log`、`coverage.xml`、`legacy-upgrade.log`。
- tag 对象 `01bfb6e16fab622f7385d3702738363a7e4b2f98`，target `8a8735a4854905df3e167f1683cbff7e564a3e4a`，即 docs 提交 `8a8735a`。
- tag Actions：run [`46309127130`](https://github.com/wushiyi105-jpg/time-mark/actions/runs/46309127130)，job `141491249881`，head `8a8735a`，success；artifact `15329122377`，5031 bytes，digest `sha256:00b26c8a454cd4736d8b96c47846ea718474775c1e525a1aee72b98ab999c694`；下载件 JUnit 22/22、0 失败/错误/跳过，coverage 657/858=0.7657。

## Release 资产（上传前本地摘要）

仓库 Release 地址：`https://github.com/wushiyi105-jpg/time-mark/releases/tag/v0.1.3`。15 个附件：

| 文件 | bytes | SHA-256 |
| --- | --- | --- |
| `time-mark-review-v0.1.3.csv` | 1440 | `26037681aad6ce081927c400daa7b623b64618271be43a5c50a6046504ba5205` |
| `time-mark-review-v0.1.3.md` | 1917 | `ea7347953f0d3a10d031516d415c7cd5c8b66077da6155fd600c672de6217690` |
| `time-mark-v0.1.3-ci-coverage.xml` | 34390 | `c6fd5b08d2b1d4b2346c384e59dee0ed028ce8ffcb94700ff7adff6fb270debd` |
| `time-mark-v0.1.3-ci-pytest.xml` | 2731 | `42d656fe681ad45bd6e4dba9a2d53c57533a8dcb76948f7cc8415eba775e53e7` |
| `time-mark-v0.1.3-flow-390.webm` | 1794734 | `2af255c83d68457fa413019f3fe3e0a079664e86b510862580763a023f4c54c3` |
| `time-mark-v0.1.3-import-demo-v3.mp4` | 1089141 | `2dfaafb33c486dddcd4cdd275347f9bf6e10bd540b017ef81588089ed9a4313e` |
| `time-mark-v0.1.3-legacy-upgrade.log` | 368 | `f3a5c1df5fe05e34e6571ff311f2fc2e483bca6f57cec735e60c60af67ef9c1b` |
| `time-mark-v0.1.3-legacy-v0.1.2.db` | 20480 | `b73dd9a54282aacf253556b8b390baf72927906acfa7c7c048af58b187a4ec8c` |
| `time-mark-v0.1.3-review-v1.mp4` | 1778521 | `9d736443fb9770c8a61e31168fd7535730430eb90e12010df3ddb2daab64b0cd` |
| `time-mark-v0.1.3-review-v2.mp4` | 1429476 | `97a3db74a858e1d914028d71c7aa5a19e040574876add64158e7316e4c785e07` |
| `time-mark-v0.1.3-screenshots.zip` | 1804377 | `c2e257d77ede97da6dac8f52e930c463637afa95891f3d8031244bf9605b1776` |
| `time-mark-v0.1.3-ui-evidence.json` | 10598 | `44f954b503b560fe36f338dd72e48bc0a5b23d786e32a9940630678eb2b99b49` |
| `time-mark-v0.1.3-ui-evidence.md` | 5238 | `2934ab22f41c7edea937c9298a05f91c0494c3187fa1cfa3c9bb8f2eef868fa0` |
| `time-mark-v0.1.3-verification.md` | 5469 | `9cc33765aa3be715a61cca407a10113c272d8ec10347958c0552c25714afee8a` |
| `time-mark-v0.1.3-sha256.txt` | 1388 | `4635934c85dbaa3c158fd61b0854fa05ecde636024d01e55f4a7cbcf9f895dcd` |

- 截图 ZIP 19 个条目；手机录屏为 Playwright `390×844` 浏览器窗口录制，不是手机系统级录屏。
- 资产中的 `time-mark-v0.1.2.db` 是未经 Alembic 标记的 v0.1.2 样本库；Release 的 `legacy-upgrade.log` 是 CI 升级到 `0001` 后的核对输出。

## Release 发布与下载核验

- Release ID `462660778`，页面 `https://github.com/wushiyi105-jpg/time-mark/releases/tag/v0.1.3`，published，15 个资产，`state=uploaded`。
- 15 个资产的 GitHub API `digest` 与上表 SHA-256 全部一致；`gh release download` 取回 15/15，其中 14 个内容文件重算 SHA-256 与清单零差异，清单自身摘要 `4635934c85dbaa3c158fd61b0854fa05ecde636024d01e55f4a7cbcf9f895dcd`。
- 下载的 `time-mark-v0.1.3-legacy-v0.1.2.db` 复制后经 `alembic upgrade head` 到 `0001`，28672 bytes、1 条记录、2 版本、5 意见、`integrity_check=ok`；`scripts/check_legacy_db.py` 通过。
- 下载的 `pytest.xml` 复算为 22 tests / 0 failures / 0 errors / 0 skipped；`coverage.xml` 为 657/858、0.7657。

## 标签与边界

- 标签 `v0.1.3` 创建在 `8a8735a` 上，不移 `v0.1.2`；annotated tag object 与 target 在 `docs` 提交、Actions tag run 和 Release 页面三处可交叉核验。
- 手机/键盘/慢网为 Edge + CDP 模拟；真实用户 0、真实模型 Key 0；本机无 Docker。
- 本仓不宣称 UI 24/30 或 85/100 已签收，等待批次复核。

