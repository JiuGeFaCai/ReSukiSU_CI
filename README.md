# ReSukiSU_CI

本仓库同步三款 Android Root 管理器的 CI 构建，每个合集在 GitHub Releases 提供三款应用的 APK。

- BakaSU（原 ReSukiSU）从 GitHub Actions 的 `Manager-release` 取 `arm64-v8a` 版 APK。[BakaSU](https://github.com/Baka-SU/BakaSU)
- KowSU 使用 GitHub Actions 的 `Build Manager` 构建中的完整版管理器 APK。[KowSU](https://github.com/KOWX712/KernelSU)
- SukiSU Nova 在 Forgejo 查询构建，从 Codeberg 的 `Manager.zip` 取完整版管理器 APK。[Forgejo](https://git.zako.shirkneko.top:20004/shirkneko/SukiSU) · [Codeberg](https://codeberg.org/zako_nya/SukiSU-CI/releases)

`Sync Manager APKs` 在 UTC 00:17、05:17、10:17、15:17 和 20:17 检查更新，也可以在 Actions 页面手动运行。

每次取各应用最新可用的构建。某款应用没有新包时，沿用已有 Release 中的 APK。三款应用的构建 ID 组成 `Managers_<BakaSU>_<KowSU>_<SukiSU>` 标签，同一组合只发布一次。合集收齐 APK 并核对附件大小后设为 Latest。

运行回归测试需要 Python 3.10+ 和 jq。

```sh
python3 -m unittest discover -s tests -v
```
