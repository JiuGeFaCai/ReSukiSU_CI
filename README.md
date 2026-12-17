# ReSukiSU_CI

[下载最新管理器合集](https://github.com/JiuGeFaCai/ReSukiSU_CI/releases/latest)

本仓库自动同步六款 Android Root 管理器的 CI 构建。每个 Release 都包含六个独立的 APK，按需下载即可。

| 管理器 | 上游分支 | APK 来源 |
| --- | --- | --- |
| [BakaSU](https://github.com/Baka-SU/BakaSU)（原 ReSukiSU） | `main` | `Manager-release` 中的 `arm64-v8a` 版 |
| [KowSU](https://github.com/KOWX712/KernelSU) | `master` | Build Manager 的 `manager` 完整版 |
| [SukiSU Nova](https://git.zako.shirkneko.top:20004/shirkneko/SukiSU) | `main` | 在 Forgejo 查询构建，从 [Codeberg](https://codeberg.org/zako_nya/SukiSU-CI/releases) 下载 `Manager.zip` |
| [FinaSU](https://github.com/LyraVoid/FinaSU/actions/workflows/build-manager.yml) | `master` | Build Manager 的 `manager` 完整版 |
| [KernelSU CI](https://github.com/tiann/KernelSU/actions/workflows/build-manager.yml) | `main` | 官方 Build Manager 的 `manager` 完整版 |
| [KernelSU Next](https://github.com/KernelSU-Next/KernelSU-Next/actions/workflows/build-manager-ci.yml) | `dev` | Build Manager CI 的 `manager` 普通版，排除 `spoofed` 版 |

[Sync Manager APKs](https://github.com/JiuGeFaCai/ReSukiSU_CI/actions/workflows/CI.yml) 每天在 UTC 00:17、05:17、10:17、15:17 和 20:17 检查更新，也支持手动运行。

每次同步选取各应用最新可用的构建。没有新包时，沿用已发布的 APK，前三款也可从旧的三款合集复用。收齐六个 APK 并核对附件大小后，工作流将合集设为 Latest。

标签按上表顺序记录构建 ID，格式为 `Managers_<BakaSU>_<KowSU>_<SukiSU>_<FinaSU>_<KernelSU>_<KernelSUNext>`。同一组合只发布一次。

运行回归测试需要 Python 3.10+ 和 jq。

```sh
python3 -m unittest discover -s tests -v
```
