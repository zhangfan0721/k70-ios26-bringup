# k70-ios26-bringup

**Redmi K70**（`vermeer` / SM8550）运行 **iPhone 17 Pro**（`iPhone18,3`）的 **iOS 26.6.2**（`23G90`）。

基于 [UniXNU](https://github.com/UniXNU/UniXNU)，内核用自建的 `xnu-12377.121.6`（arm64e）。

## 当前状态

**M0（框架与参数）** — 全部输入已提取并校验，内核尚未编译。

| 里程碑 | 状态 |
|---|---|
| M1 UEFI 菜单 | ⏳ 下一步 |
| M2 内核启动 | ❌ |
| M3 存储识别 | ❌ |
| M4 根盘发布 | ❌ |
| M5 挂根 | ❌ |
| M6 PID 1 | ❌ |

## 已校验的输入

| 项 | 值 |
|---|---|
| IPSW | `iPhone18,3_26.6.2_23G90_Restore.ipsw`，11,481,186,987 字节，SHA256 `df5557bb...` |
| kernelcache | `kernelcache.release.v57`，22,036,069 字节，SHA384 `0b5988ef...`（与 BuildManifest 一致）|
| OS.dmg | 9,758,048,256 字节，SHA256 `6fd8b6cf...`，卷 UUID `8B502F54-95FA-40D0-B5CC-2CEFA737DFD0` |
| SystemOS.dmg | 5,261,754,368 字节，SHA256 `48f22bc4...`，卷 UUID `FD6A9957-3B99-47DB-952F-93A5416D29BF` |
| 设备身份 | `device_class=v57ap`，`chip_id=0x8150`，`board_id=8` |

## 仓库结构

```
.github/workflows/m1-uefi-boot.yml    M1 的固件与 boot.img 构建
board/vermeer.dtb                     K70 设备树（含 splash_region）
profiles/os/ios-26.6.2-23G90-iphone18,3/profile.toml
docs/PROJECT.md                       项目总纲
docs/PROGRESS.md                      过程记录
docs/ref/                             参考文档 5 份
scripts/                             提取/解密/分析脚本
```

## 未确认项

**`early_security_init`** — AMFI 早期初始化入口地址，23G90 上没有可靠来源。
- profile 里已注释，标 `TODO(unconfirmed)`
- 不阻塞离线预链接与 M1–M4
- **阻塞 M5+ 的验收**：留空不 panic，但「没 panic」不等于初始化完成

## 关键参考

- [UniXNU](https://github.com/UniXNU/UniXNU) / [XnuPrelink](https://github.com/UniXNU/XnuPrelink)
- [qusno1/UniXNU-vermeer](https://github.com/qusno1/UniXNU-vermeer) — K70 板级配置
- [yyx2025/uefi-vermeer](https://github.com/yyx2025/uefi-vermeer) — K70 的 UEFI 固件
- [SadNutWall/unixnu-fuxi](https://github.com/SadNutWall/unixnu-fuxi) — UFS probe 分档验证经验
- [Kerfand/UniXNU-Fuxi-Arm64e-iOS17](https://github.com/Kerfand/UniXNU-Fuxi-Arm64e-iOS17) — arm64e 逐日 bring-up 记录

## 安全边界

- 只用 `fastboot boot` 临时启动，**不写任何分区**
- Android 的 `userdata` 绝不触碰
- 根分区放在独立的 `unixnu` 分区（32 GB）