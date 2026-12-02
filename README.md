# ReSukiSU_CI
这里自动同步 BakaSU（原 ReSukiSU）、KowSU 和 SukiSU Nova 的管理器 CI 构建并发布到 Releases，无需 fork。

BakaSU 使用 `17 */5 * * *` 定时同步（UTC 00:17、05:17、10:17、15:17、20:17）。

## KowSU
本仓库同时自动同步 [KowSU](https://github.com/KOWX712/KernelSU)（KernelSU 的 Material 主题分支）Build Manager 的 manager 完整版管理器 APK。
同步任务见 `.github/workflows/kowsu.yml`，Release tag 前缀为 `KowSU_`（BakaSU 为 `ReSukiSU_`），使用 `43 */10 * * *` 定时检查上游构建（UTC 00:43、10:43、20:43）。
cron 按天重置小时范围，因此这两个任务的跨天间隔均为 4 小时。
运行摘要会列出新增发布、补传附件、已同步和上游失败的数量。API 请求失败、成功构建缺少 manager 产物或 APK 不符合预期时，任务会明确失败；已有 Release 缺少 APK 时会尝试补传。

同步脚本的回归测试：`python3 -m unittest discover -s tests -v`（需要 Python 3、Bash、jq 和 unzip）。

## SukiSU Nova

工作流读取 Forgejo 上 `main` 分支的 `ci.yml` 运行记录，从 Codeberg 的 `run-<run_id>` 发布下载 `Manager.zip` 中的完整版管理器 APK。[Forgejo 源码仓库](https://git.zako.shirkneko.top:20004/shirkneko/SukiSU) · [Codeberg 构建产物](https://codeberg.org/zako_nya/SukiSU-CI/releases)

`.github/workflows/sukisu.yml` 按 `17 */5 * * *` 定时同步，也可手动检查最近 10 次构建。可回填的范围取决于 Codeberg 仍保留的归档。

Forgejo 构建使用 `SukiSU_Forgejo_<run_id>` 标签去重，旧 GitHub 构建使用 `SukiSU_<run_id>`。发布后会核验附件名称与大小，已有 Release 缺少 APK 时会补传。
