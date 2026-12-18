# ReSukiSU_CI

[下载最新管理器合集](https://github.com/JiuGeFaCai/ReSukiSU_CI/releases/latest)

本仓库自动同步六款 Android Root 管理器的 CI 构建。每个 Release 都包含六个独立的 APK，按需下载即可。

| 管理器 | 上游分支 | APK 来源 |
| --- | --- | --- |
| [BakaSU](https://github.com/Baka-SU/BakaSU)（原 ReSukiSU） | `main` | `Manager-release` 中的 `arm64-v8a` 版 |
| [KowSU](https://github.com/KOWX712/KernelSU) | `master` | Build Manager 的 `manager` 完整版 |
| [SukiSU Nova](https://sukisu.org/) | `main` | 优先在 [Forgejo](https://git.zako.shirkneko.top:20004/shirkneko/SukiSU) 查询构建，从 [Codeberg](https://codeberg.org/zako_nya/SukiSU-CI/releases) 下载 `Manager.zip` |
| [FinaSU](https://github.com/LyraVoid/FinaSU/actions/workflows/build-manager.yml) | `master` | Build Manager 的 `manager` 完整版 |
| [KernelSU CI](https://github.com/tiann/KernelSU/actions/workflows/build-manager.yml) | `main` | 官方 Build Manager 的 `manager` 完整版 |
| [KernelSU Next](https://github.com/KernelSU-Next/KernelSU-Next/actions/workflows/build-manager-ci.yml) | `dev` | Build Manager CI 的 `manager` 普通版，排除 `spoofed` 版 |

[Sync Manager APKs](https://github.com/JiuGeFaCai/ReSukiSU_CI/actions/workflows/CI.yml) 每天在北京时间 04:17、08:17、13:17、18:17 和 23:17 检查更新，也支持手动运行。合集标题也使用北京时间（UTC+8）。

每次同步选取各应用最新可用的构建。没有新包时，沿用已发布的 APK，前三款也可从旧的三款合集复用。收齐六个 APK 并核对附件大小后，工作流将合集设为 Latest。

如果 Forgejo 连接失败或返回 HTTP 404、5xx，工作流会改查 Codeberg 的发布列表，按构建号从大到小查找目标为 `main` 且包含非空 `Manager.zip` 的 `run-<构建号>`。如果两个查询都不可用，工作流会告警并沿用已发布的 SukiSU Nova。没有可复用的 APK 时停止发布。

标签按上表顺序记录构建 ID，格式为 `Managers_<BakaSU>_<KowSU>_<SukiSU>_<FinaSU>_<KernelSU>_<KernelSUNext>`。同一组合只发布一次。

运行回归测试需要 Python 3.10+ 和 jq。

```sh
python3 -m unittest discover -s tests -v
```
