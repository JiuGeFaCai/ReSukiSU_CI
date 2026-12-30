# ReSukiSU_CI

[下载最新管理器合集](https://github.com/JiuGeFaCai/ReSukiSU_CI/releases/latest)

本仓库自动同步六款 Android Root 管理器的 CI 构建。每个 Release 都包含六个独立的 APK，按需下载即可。

| 管理器 | 上游分支 | APK 来源 |
| --- | --- | --- |
| [BakaSU](https://github.com/Baka-SU/BakaSU)（原 ReSukiSU） | `main` | `Manager-release` 中的 `arm64-v8a` 版 |
| [KowSU](https://github.com/KOWX712/KernelSU) | `master` | Build Manager 的 `manager` 完整版 |
| [SukiSU Nova](https://sukisu.org/) | `main` | 从 [Forgejo](https://git.nya.shirkneko.top:20003/shirkneko/SukiSU/actions) 的 `ci.yml` 成功构建下载 `sukisu-manager` 中的通用版 APK |
| [FinaSU](https://github.com/LyraVoid/FinaSU/actions/workflows/build-manager.yml) | `master` | Build Manager 的 `manager` 完整版 |
| [KernelSU CI](https://github.com/tiann/KernelSU/actions/workflows/build-manager.yml) | `main` | 官方 Build Manager 的 `manager` 完整版 |
| [KernelSU Next](https://github.com/KernelSU-Next/KernelSU-Next/actions/workflows/build-manager-ci.yml) | `dev` | Build Manager CI 的 `manager` 普通版，排除 `spoofed` 版 |

[Sync Manager APKs](https://github.com/JiuGeFaCai/ReSukiSU_CI/actions/workflows/CI.yml) 每天在北京时间 04:17、08:17、13:17、18:17 和 23:17 检查更新，也支持手动运行。合集标题也使用北京时间（UTC+8）。

每次同步选取各应用最新可用的构建。没有新包时，沿用已发布的 APK，前三款也可从旧的三款合集复用。收齐六个 APK 并核对附件大小后，工作流将合集设为 Latest。

SukiSU Nova 使用 Forgejo API 的构建 ID 判断新旧，网页链接中的运行序号可能与它不同。工作流会跳过已过期或缺失的产物，继续检查比已发布版本更新的构建。

如果 Forgejo 查询返回 404、连接失败或服务端报错，工作流会改查 [Codeberg 历史镜像](https://codeberg.org/zako_nya/SukiSU-CI/releases) 中 `main` 分支的 `run-<构建 ID>/Manager.zip`。下载时遇到网络或服务端故障也会尝试镜像。两边都不可用时会告警并复用已发布的 SukiSU Nova，没有旧包则停止发布。

标签按上表顺序记录构建 ID，格式为 `Managers_<BakaSU>_<KowSU>_<SukiSU>_<FinaSU>_<KernelSU>_<KernelSUNext>`。同一组合只发布一次。

运行回归测试需要 Python 3.10+ 和 jq。

```sh
python3 -m unittest discover -s tests -v
```
