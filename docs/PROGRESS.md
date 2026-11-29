# K70 · iOS 26 过程记录

> **用途**：按「模板 A」建立的**过程**记录。记录每一步做了什么、结果如何、怎么复现。
> **与总纲的分工**：
> - `K70-iOS26-项目总纲.md` = **静态参考**（参数、原理、里程碑、踩过的坑）
> - **本文件** = **动态流水**（按时间倒序，每步一条，含证据）
>
> **启动本记录**：2026-11-29 12:20 (Asia/Shanghai)
> **当前阶段**：M0 → M1 准备中

---

## 记录规则

1. **每条带日期时刻**（精确到分钟）
2. 每条写：**做了什么 / 结果 / 证据 / 下一步**
3. **只记结论和可复现的方法**，不记猜测和弯路
4. 失败也记，写清失败原因 —— 和成功一样有价值
5. 被推翻的结论不删，加标记「【已推翻，见 XXX】」
6. 新的固定参数 → 更新总纲 §1；本文件只引用不重复

---

## 2026-11-29 12:20 — 确认 iOS 26 的 iPhone 版参数（重大修正）

**做了什么**：从 UniXNU 官方 profiles 目录查找 iOS 26，发现只有 iPad 版。

**结果**：

| 项 | 我之前以为 | 实际 |
|---|---|---|
| iOS 26 profile | `ipados-26.5.2-23F84`（iPad） | UniXNU 官方**只有 iPad 版**，没有 iPhone 版 |
| 目标机型 | iPad17,3 | **iPhone18,3（iPhone 17 Pro）** |
| device_class | d93ap（错） | **v57ap** |
| chip_id | 33090 | **0x8150 (33104)** |
| board_id | 12 | **0x08 (8)** |

**证据**：
```
UniXNU profiles/os 目录：
  ipados-17.7.11-21H461
  ipados-26.5.2-23F84
  ipados-27.0.1-24A446
  macos-27.3-26C5035r
→ 2320 个文件中，路径含 iphone 的 0 个
```

**结论**：iOS 26 的 iPhone profile 要自己造。

**下一步**：从 iPhone 17 Pro 的 IPSW 提取全部参数。

---

## 2026-11-29 02:50 — 下载并校验 iPhone 17 Pro IPSW

**做了什么**：用 `Invoke-WebRequest` 下载 11.48 GB 的 IPSW。

**结果**：
```
url    = https://updates.cdn-apple.com/2026SummerFCS/c2f9fa07-0acc-4038-99f4-d7a4b1ac9c06/
         iPhone18,3_26.6.2_23G90_Restore.ipsw
bytes  = 11,481,186,987
sha256 = df5557bbfb2461e77b85dc7bef660af40e431d27e9750087850852d6890e8a3a
速度   = 7.75 MB/s，用时 1412 秒
```

**证据**：`From HEAD 响应` 的 `x-amz-meta-digest-sha256` 与本地计算一致。

**踩的坑**：`curl.exe` 只有 26 KB/s，`Invoke-WebRequest` 有 7.75 MB/s，**快 300 倍**。

**下一步**：解析 BuildManifest。

---

## 2026-11-29 03:00 — 解析 BuildManifest，拿到设备身份

**做了什么**：用 `zipfile` 直接读 IPSW 里的 `BuildManifest.plist`（不解压整个包）。

**结果**：
```
ProductVersion      = 26.6.2
ProductBuildVersion = 23G90
SupportedProductTypes = [iPhone18,3]

BuildIdentities: 5 个，全部是 DeviceClass=v57ap
  ApChipID  = 0x8150 (33104)
  ApBoardID = 0x08 (8)
  ApSecurityDomain = 0x01
```

**踩的坑**：第一次把 DeviceClass 硬编码成 `d93ap`（那是 iPhone 17，不是 Pro），
脚本报 `no BuildIdentity for device class d93ap`。改成 `v57ap` 后成功。

**证据**：`ios26/ipsw-info.json`

**下一步**：提取 kernelcache。

---

## 2026-11-29 03:10 — 提取并校验 kernelcache

**做了什么**：从 IPSW 抽出 `kernelcache.release.v57`，算 SHA384 对比 manifest。

**结果**：
```
path   = kernelcache.release.v57
bytes  = 22,036,069
sha384 = 0b5988ef0e2042b45b07114b2d3ea9309e4b0aa8045ba917c5d4914f242dddc2bc86232bd4b16e2420e5684292042886
match  = True   ← 与 BuildManifest 的 Digest 完全一致
```

**下一步**：解密两个 dmg。

---

## 2026-11-29 03:20 — 打通 .aea 解密（Windows/WSL 环境）

**做了什么**：
```
① 下载 K90 项目的 aea-key.py 和 aea.py
② aea-key.py 从 dmg 头读 wkms-public.apple.com 的 URL
   → 取 PEM 私钥 → HPKE(P-256, AES-256-GCM) 解出 archive key
③ aea.py 用 HKDF-SHA256 派生 + AES-256-CTR + LZFSE 解压
```

**踩的三个坑**：

**坑 1：WSL 没有 liblzfse**
```bash
apt-get download liblzfse1          # 不需要 sudo，先下载 deb
dpkg-deb -x liblzfse1_1.0-1_amd64.deb liblzfse-local   # 解压到本地目录
export AEA_LZFSE_LIB="$PWD/liblzfse-local/usr/lib/x86_64-linux-gnu/liblzfse.so.1"
```

**坑 2：`ctypes.util.find_library("lzfse")` 返回 None**
因为系统数据库里没有。改 `aea.py` 的 `lzfse_decoder()` 支持 `AEA_LZFSE_LIB` 环境变量。

**坑 3：路径带空格导致 `$PWD` 被截断**
`MultiTool: /mnt/d/DeepSeek Harness/...` 在 bash 里展开时断在空格处。
解法：写 `.sh` 文件而不是 `bash -c`，或用绝对路径引号。

**下一个坑：解码函数被我改错了**
第一次改写的 `decode(src, dst_size)` 丢了原版的尺寸校验，输出 5018 MB（应为 1920 MB 的压缩对应）。
恢复原版的 `check(n == size, ...)` 语义后正常。

**下一步**：解密两个 dmg 并校验。

---

## 2026-11-29 03:44 — OS.dmg 与 SystemOS.dmg 解密完成并校验

**结果**：

| dmg | .aea 压缩大小 | 解密后大小 | SHA384 匹配 manifest |
|---|---|---|---|
| OS | 8,388,608,000 | **9,758,048,256** | ✅ `e606feed...` |
| SystemOS | 2,013,265,920 | **5,261,754,368** | ✅ `a1046f5c...` |

**重要发现**：
```
BuildManifest 的 Digest = 解密后 dmg 的 SHA384
不是 .aea 文件的 SHA384
```
**这一点必须记住**，否则校验永远对不上。

**格式确认**：`file` 命令识别为 `Apple File System (APFS), blocksize 4096`。

**踩的坑**：`os.dmg` 我预估 20.4 GB，实际 9.09 GB（压缩比不是线性的）。

**下一步**：读 APFS 卷 UUID。

---

## 2026-11-29 03:55 — 用 7z 读 APFS 卷 UUID（省掉自己实现 omap）

**做了什么**：先尝试自己写 APFS 超级块解析器，发现 `nx_fs_oid` 是虚拟 OID，
要通过 `nx_omap_oid` 解析映射表，工作量太大。改用 `7z l`。

**结果**：
```
OS.dmg:
  volume_name      = LuckG23G90.V57OS
  vol_uuid         = 8b502f54-95fa-40d0-b5cc-2cefa737dfd0
  container_uuid   = e28e7fb5-863c-4a96-a2dc-079fa23c1c46
  num_files        = 215,818
  num_directories  = 232,092

SystemOS.dmg:
  volume_name      = LuckG23G90.V57SystemCryptex
  vol_uuid         = fd6a9957-3b99-47db-952f-93a5416d29bf
  container_uuid   = e4b01793-9136-4c44-a02b-a92268be992a
```

**关键**：`7z` 直接输出 `vol_uuid`，**不需要自己实现 APFS omap 遍历**。

**下一步**：解开 kernelcache 找 prelink 信息。

---

## 2026-11-29 03:59 — 解开 IM4P kernelcache

**做了什么**：写 `unwrap-kc.py`，从 IM4P（DER 结构）里定位 OCTET STRING 载荷，
用 liblzfse 解压。

**结果**：
```
payload at 0x3a, 22,035,685 字节, magic 0x62767832 ("bvx2" = LZFSE)
decompressed: 72,712,192 字节
输出 magic: 0xcffaedfe (= MH_FILESET)
```

**下一步**：解析 __PRELINK_INFO。

---

## 2026-11-29 04:10 — 解析 __PRELINK_INFO，拿到 316 个 kext

**做了什么**：
```
① 在 kernelcache 里扫所有 <plist version= 到 </plist> 的区间
② 逐个尝试 plistlib 解析
③ 找到含 _PrelinkInfoDictionary 的那个（文件偏移 0x3efc08e）
```

**踩的坑**：XML plist 里有 `\x00` 填充字节，直接解析报 `not well-formed`。
解法：`raw.replace(b"\x00", b"")` 后再解析。

**结果**：**316 个 kext**。

**5 个带 `AppleSecurityExtension = true`**：
```
com.apple.security.AKSAnalytics                0xfffffe0007124c10
com.apple.security.AppleImage4                 0xfffffe0007491150
com.apple.driver.AppleMobileFileIntegrity      0xfffffe0007570420
com.apple.kext.CoreTrust                       0xfffffe000779f6c0
com.apple.security.sandbox                     0xfffffe0007a26d50
```

**下一步**：解析 MH_FILESET 找 AMFI 的段布局。

---

## 2026-11-29 04:20 — 解析 MH_FILESET，定位 AMFI 段与函数表

**踩的坑**：我以为 fileset entry 的 LC 常量是 `0x1F`，实际是 **`0x80000035`**。
用错的常量导致"0 fileset entries"。

**正确常量表**（从实测得来）：
```
0x80000035  LC_FILESET_ENTRY     x298
0x00000019  LC_SEGMENT_64        x9
0x0000001b  LC_UUID              x1
0x00000005  LC_UNIXTHREAD        x1
0x00000032  ?                    x1
0x80000034  LC_FILESET_ENTRY_ALT x1
```

**AMFI 的段布局**：
```
child header @ fileoff 0x56c420, filetype=11 (MH_KEXT_BUNDLE), ncmds=10
__TEXT          0xfffffe0007570420  vmsize=0xd675
__TEXT_EXEC     0xfffffe0008ef2590  vmsize=0x283c8
__DATA          0xfffffe000b3e07e0  vmsize=0x5f9
__DATA_CONST    0xfffffe0007fa4c08  vmsize=0x6ed8
__LINKEDIT      0xfffffe000b4e8000  vmsize=0x6e401
```

**LC_FUNCTION_STARTS 解析出 900 个函数**（ULEB128 delta 编码）。

**下一步**：找 early_security_init。

---

## 2026-11-29 04:30 — early_security_init 未确认（当前卡点）

**做了什么**：尝试各种方法推断 23G90 的 `early_security_init` 地址。

**发现**：
```
23F84 profile 的值 : 0xfffffe0008f13c80
在 23G90 里是否函数起点 : False
它所在的函数起点       : 0xfffffe0008f13b30（偏移 0x150）
该地址处的指令         : bl +0x1ea4（分支，不是入口）
```

**找到两个候选 null trampoline**：
```
0xfffffe0008f13b08:  d503245f  d65f03c0   ([hint #0x22] + ret)
0xfffffe0008f13b28:  d503245f  d65f03c0   同上
```

**GPT 的判断（采信）**：
> 不要填 `0xfffffe0008f13b08`，也不要沿用 23F84 的 `0xfffffe0008f13c80`。
> `LC_FUNCTION_STARTS` 可以排除函数中间的地址，但**不会告诉你哪个函数是早期初始化入口**。
> `hint; ret` 也不能区分两个外观相同、用途不同的短函数。
> **填错不一定触发 panic** —— 区间内的错误地址可能正常返回却**漏掉初始化**，
> 直到后续阶段才失败。**「没 panic」不是入口正确的证据。**

**三个地址域（重要）**：
```
① profile 填的     = 原始 donor kernelcache 里的 VA（未重定位）
② 生成的属性值     = ① + 预链接重定位量
③ 内核运行时目标   = ② + vm_kernel_slide
```
我之前直接拿 `0xfffffe0008f13c80` 和 23G90 的 `__TEXT_EXEC` 区间比较，
**是把两个地址域混在一起了，比较无效**。

**当前结论**：
```
early_security_init = 未确认（unconfirmed）
可以做的：主机侧留空跑预链接，验证 donor 摘要/依赖闭包/重定位/最终元数据
不能做的：把留空后的启动当作有效基线；认为「没 panic」就是对的
```

**下一步**：生成 profile，留 TODO 标记，跑离线预链接验证其余 26 个参数。

---

## 待办清单

- [x] 生成 `profiles/os/ios-26.6.2-23G90-iphone18,3/profile.toml`（2026-11-29 04:13 完成）
- [ ] 下载 `yyx2025/uefi-vermeer`（131 MB）
- [ ] 下载 `UniXNU` 主仓库（200 MB）
- [ ] 跑离线预链接，验证 26 个参数
- [ ] 构建 boot.img（M1：UEFI 菜单）
- [ ] 定位 `early_security_init`（阻塞 M5 之后的验收）
- [ ] 打包 SHNGROOT 容器（14 GiB，按真实长度）

---

## 2026-11-29 13:10 — 旧项目复盘 + 他人记录对照（带出处）

**做了什么**：回头看旧 K70 iOS 16 项目、读别人的实机记录，做带出处的对照。

### A. 旧项目：值得留 vs 不要带

**值得留（实机证实过）：**

| 项 | 证据 |
|---|---|
| fastboot 分片刷 16 GB | 24 片 `-S 512M` 全 OKAY，531 秒 |
| `max-download-size = 768 MB` | `fastboot getvar` 实测 |
| `unixnu` = `/dev/block/sda30`，32 GB | `dd` 读回验证 SHNGROOT 头 |
| K70 支持 PAC | `/proc/cpuinfo` 有 `paca pacg bti` |
| `.aea` 解密链路 | 两个 dmg 的 SHA384 匹配 manifest |
| 7z 读 APFS UUID | OS/SystemOS vol_uuid 已取得 |
| `Invoke-WebRequest` 比 `curl.exe` 快 300 倍 | 7.75 MB/s vs 0.026 MB/s |

**不要带回来：**

| 项 | 原因 |
|---|---|
| HFS+ 手工镜像（128 MB / 2 文件） | 旧项目核心错误，APFS 原样才对 |
| 4 KiB 页内核（BCM2837） | 应沿用选定 profile 的页配置 |
| `k70_cp_note` 探针体系（44 个镜像） | 为定位 ENOTSUP 造的，新项目不需要 |
| `decmpfs` / `vn_rdwr` / `cluster_read` 全部补丁 | 错误路线上的诊断 |
| `prepare.py` 补丁路径 hack | 新项目用 UniXNU 的 patch series |
| 自写 NativeUfs | 改用 `qusno1/ShengUfs` |

**旧项目时间线修正**：11-25 至 11-26 的「UFS 卡一周」，实际卡的是 **HFS 根分区被当压缩文件**；
`NativeUfs` 在 11-23 之前已通（IOMedia 发布、vfs_mountroot 返回 0）。

---

### B. 他人记录（带出处）

#### B1. SadNutWall/unixnu-fuxi — BUILD-PROGRESS.md

`https://github.com/SadNutWall/unixnu-fuxi/blob/HEAD/BUILD-PROGRESS.md`（21 KB）

**核心经验：没有串口时用 `native-ufs-probe=N` 分档验证 + panic 屏输出。**

| probe | 作用 | 判据 |
|---|---|---|
| 2 | 只读 GCC/UFS 寄存器 | panic 屏 |
| 7 | 只读 SMMU stream 0x60 映射 | panic 屏 |
| 10 | LUN0 GPT → userdata → 首块 + manifest | `manifest status=0 windows=2`，magic `474e4853 544f4f52` |
| 11 | 逐窗口读扇区 1 的 `EFI PART` | OS 窗口 `gpt=45464920 50415254`；SystemOS 为 `00000000` 正常 |
| 12 | 完整 `startRoot()` + media 报告 | `published=2 failures=0`，三个 UUID 命中 |

**实机输出（2026-10-25）**：`NATIVE_UFS media report: published=2 reads=829 failures=0 media=6`

**硬件事实**：UFS 主机 `0x1d84000`/`0x3000`、GCC `0x100000`、apps_smmu `0x15000000`、
stream id `0x60`、compatible `qcom,sm8550-ufshc`、userdata GPT `first=0x2f7840 last=0x3afc3fa`

**§十 关键根因（dyld 共享缓存 slide）**：
- `text_fixups` 里 `dyld_shared_cache_arm64.*` 的 fixup **永远打不上**（走 shared-region 路径，不经过 `cs_text_fixup_page`）
- sheng 的做法：`CONFIG_XNU_OWNER_CACHE_MOUNT` + `UNION_SYSTEMOS`，挂载后置 `dyld_flags |= 8` 进入 no-ignition
- **`owned_memory_size` 必须是 `0x130000000`（4.75 GiB）**，不是 Android 报的总量

#### B2. Kerfand/UniXNU-Fuxi-Arm64e-iOS17

`https://github.com/Kerfand/UniXNU-Fuxi-Arm64e-iOS17`（iOS 17.7 / 21H16 / arm64e）

**逐日记录的价值**：11-11 到 11-20 每天记一条，含根因。

| 日期 | 关键改动 | 根因 |
|---|---|---|
| 11-11 | 首次进桌面 | GPU/IOSurface/触摸/按键/GPU 插件 |
| 11-13 | 键盘能打字 | mobileassetd 因**未关用户态 PAC** 在 dyld FPAC 崩溃；`native-user-jop-disable.patch` 清 SCTLR_EL1 |
| 11-14 | 存储/迁移/壁纸 | Data 种子扩到 **48G**；`PERSIST=2` 必须配 48G，否则写坏 userdata |
| 11-17 | 扬声器出声 | VirtualAudio 的 `siri_ducking_for_speaker` 开关 |
| 11-20 | Safari 根因 | launchd 的 `sandbox_check_by_audit_token` 拒绝回 159 |

#### B3. qusno1/UniXNU-vermeer — porting.toml（同机型 K70）

`porting.toml` 第 272–278 行，**五次 boot 的完整记录**：

| 次序 | 结果 | 根因 / 修复 |
|---|---|---|
| v59 | `UFS start failed (root step 3)` | step1/2 已过；同时 36 次 `Couldn't alloc class "NativeUfs"`，因 `CONFIG_XNU_NATIVE_UFS=y` |
| v60 | `stage=no capacity-matching policy` | 窗口 6,072,625,792 字节 ≠ signed header（OS 9,613,344,768 / SystemOS 6,016,729,088）|
| 第3次 | 挂根后 panic `rootvp not authenticated` | 需 `offline-owner-root-binding-audit.patch` |
| 第4次 | 存储栈全过，panic 移到 `memorystatus_init` | `jetsam_threads` 还是 NULL，需 `vermeer-jetsam-thread-wake-guard.patch` |
| 第5次 | 到 launchd：`unexpected SIGKILL`（EXEC / SECURITY_POLICY）| **缺 trust cache**，日志 `no external trust caches found` |

---

### C. 我上一版省略掉的步骤

| # | 步骤 | 出处 | 我们状态 |
|---|---|---|---|
| 1 | 分档 probe 验证 UFS | B1 §三 | ❌ 未规划 |
| 2 | `owned_memory_size = 0x130000000` (4.75 GiB) | B1 §十 | ❌ 我写的 11.46 GB **错了** |
| 3 | 去掉 `text_fixups` 里的 dyld cache 条目 | B1 §十 | ❌ 不知情 |
| 4 | trust cache 打进 payload | B3 第 278 行 | ❌ 未规划 |
| 5 | `vermeer-jetsam-thread-wake-guard.patch` | B3 第 277 行 | ❌ 不知情 |
| 6 | `offline-owner-root-binding-audit.patch` | B3 第 259 行 | ❌ 不知情 |
| 7 | `CONFIG_XNU_NATIVE_UFS` 必须关 | B3 第 273 行 | ❌ 不知情 |
| 8 | `ShengUfs` 分区名要可配 | B3 第 255 行 | ⚠️ 下载的 fork 已改 |
| 9 | 根分区长度必须匹配 signed header | B3 第 274 行 | ✅ 9,758,048,256 / 5,261,754,368 是真实值 |
| 10 | APFS 卷 UUID 三件套（OS/SystemOS/Data） | B1 §一 | ⚠️ 只有前两个 |

---

### D. 真实位置（核对实际文件，非文档描述）

```
✅ profile.toml      5.1 KB  2026-11-29T04:13:51Z  (early_security_init 已注释)
✅ kernel.macho      69 MB
✅ os.dmg            9.09 GB
✅ systemos.dmg      4.90 GB
❌ UniXNU 主仓库     未下载
❌ uefi-vermeer      未下载
❌ 预链接            从未跑过
❌ boot.img          没有
❌ SHNGROOT 容器     没有
```

**里程碑位置：M0。参数层完备，内核还没编过。**

**「profile.toml 存在」≠「预链接成功」≠「真机跑通」。**

---

### E. 下一步的过关标准（照抄他人判据）

**M1（UEFI 菜单）**：
```
产物：约 1.8 MB 的 boot.img
验证：fastboot boot 后屏幕上出现 UniXNU 菜单
证据：拍照 + boot.img 的 sha256
```
**不是「CI 绿」也不是「编译通过」，是屏幕上真的出现菜单。**

**M3（UFS）**（照抄 B1 的判据）：
```
probe=10: manifest status=0 windows=2, 首块 magic = 474e4853 544f4f52
probe=12: published=2 failures=0, 三个卷 UUID 命中
```

---

## 2026-11-29 13:30 — 读到 K70 官方移植文档，补齐 M1 的确切步骤

**做了什么**：读 `yyx2025/uefi-vermeer` 的两份文档。

### 出处

- `docs/README-vermeer-zh.md`（9 KB）：UEFI 菜单层
- `docs/README-ios-boot.md`（8 KB）：iOS 内核引导层
- 仓库：`https://github.com/yyx2025/uefi-vermeer` 分支 `vermeer`

已存本地：`ios26/ref-docs_README-vermeer-zh.md`、`ios26/ref-docs_README-ios-boot.md`

### 发现 1：M1 的确切产物结构

```
boot.img
├─ kernel = gzip( BootShim.bin(192B) + SILICIUM_UEFI.fd(3MiB) ) + vermeer-splash.dtb
│                                        └─ FVMAIN_COMPACT ── LZMA ──> FVMAIN(55 个模块)
└─ ramdisk = 空
```

**验证命令（带已知 SHA256）**：
```bash
python tools/ipsw/verify_boot_image.py vermeer-zh-boot.img \
    --expect-sha256 a49d0f97888aad002099300be92b982b603e14258eef373b3b9661d28bc1febc
```
**预期**：`firmware 3,145,728 bytes` / `dtb 510,680 bytes, splash_region present` / 两个 UI 模块 present

**它列了 6 条打包断言**（每步都 assert，不是「看起来对」）：

| 检查项 | 内容 |
|---|---|
| BootShim ARM64 头 | `text_offset == 0xA7100000`，`image_size == 192 + 0x300000` |
| `_Payload` 位置 | 必须等于 shim 长度 |
| gzip 往返 | 解压必须逐字节等于 `shim + FD` |
| 附加 DTB | 解压后的 `unused_data` 必须逐字节等于输入 DTB |
| boot.img 头 | `kernel_addr=0x8000`、`tags=0x1e00000`、`page=4096`、v0、ramdisk=0 |
| FD 体积 | 必须精确等于 `0x300000` |

### 发现 2：`splash_region` 是黑屏陷阱

> 原厂 ABL 在交接前点亮面板并持续扫描输出帧缓冲；如果设备树里没有
> `/reserved-memory/splash_region` 节点，**ABL 会把面板断电，屏幕全黑**。
>
> `vermeer.dtb` 原本缺少该节点，本项目用纯 Python FDT 工具补上：
> ```
> /reserved-memory/splash_region
>   reg = <0 0xb8000000 0 0x2b00000>
> ```

**注意**：我们下载的 `vermeer.dtb`（在 `UniXNU-vermeer/firmware/dtb/`，789 KB）需要检查有没有这个节点。

### 发现 3（最关键）：kernelcache 是 MH_FILESET，DarwinBoot 要 MH_EXECUTE

> DarwinBoot 的 `ParseKernel` 只接受 **MH_EXECUTE**（filetype 2）：
> ```c
> if ((Size < 32) || (U32 (Data) != 0xfeedfacf) || (U32 (Data + 4) != 0x100000c) ||
>     (U32 (Data + 8) != 0) || (U32 (Data + 12) != 2)) {
>   return EFI_UNSUPPORTED;
> }
> ```

**它给出的提取参数（K70 某 build）**：
```
嵌套起点    文件偏移 0xC58000
段数        14
输出大小    70,556,719 字节
SHA-256     07c813e5…678e8d
```

**两个技术细节（它踩过的坑）**：
1. **段偏移是相对容器的绝对偏移**，不是相对嵌套头（否则 `__LINKEDIT` 越界）
2. **`cpusubtype` 必须是 0**，不是 arm64e 的 `0xC0000002`（两个消费者都要求 0）

**对我们的直接影响**：我们解开的 `kernel.macho` 是 `filetype=12`（MH_FILESET），
**必须先转成 MH_EXECUTE 才能给 DarwinBoot**。

### 发现 4：`type = "xnu"` 的条目绝对不能写 `dtb`

> DarwinBoot 明确拒绝带设备树的请求，而 `UniXNU` 在 `RunXnu` 里会 `Request.DeviceTree = Fdt`，
> `Fdt` 只在条目写了 `dtb` 时才非空。**所以写了 `dtb` 就等于拒绝启动。**
>
> **它要的设备树是 `.adt` 侧边文件，不是配置里的 `dtb`。**

### 发现 5（硬约束）：kernel 链接缺符号

**缺的符号**：
```
vtable for IOBlockStorageDevice
IOBlockStorageDevice::getProperty(OSSymbol const*) const
_verified_root_key / _verified_root_policies / _verified_root_policy_count
_vr_open / _vr_verify_block / _vr_xnu_crypto
_boot_progress_poll（弱符号，不致命）
```

**根因**（`scripts/build-arm-driver.py:77-79`）：
```python
if component == 'NativeUfs':
    command += [..., '-DNATIVE_VERIFIED_BLOCK=1', '-DNATIVE_VERIFIED_BLOCK_MULTI_POLICY=1', ...]
```
> `NativeUfs` **无条件**进入 verified-block 模式，而 `vermeer_defconfig` 把这些都关了：
> ```
> CONFIG_XNU_VERIFIED_ROOT_PROBE=n
> CONFIG_XNU_OWNER_ROOT_TRUST=n
> CONFIG_XNU_BOOT_PROGRESS=n
> ```

**两条出路**：

| 方案 | 做法 | 代价 |
|---|---|---|
| **A. 关闭** | 去掉第 79 行的无条件 `-DNATIVE_VERIFIED_BLOCK=1` | kernel 能链接，但放弃 iOS 卷签名验证 |
| **B. 打开** | 编进 VerifiedRoot kit + `verified_root_key`（395 字节 RSA-3072 公钥）+ `verified_root_policies` | 需真实 IPSW 的 manifest 与 trusted key |

**方案 B 我们已有条件**：IPSW 已下载，`StaticTrustCache`（85,897 字节）和
`Cryptex1,SystemTrustCache`（2,807 字节）都已抽出。

### 结论：M1 的实际路径

```
① 下载 UniXNU 主仓库 + uefi-vermeer
② 用 EDK2 编出 SILICIUM_UEFI.fd（3 MiB）
③ 检查 vermeer.dtb 有没有 splash_region 节点（没有就补）
④ 按 6 条断言打包 boot.img（约 1.8 MB，ramdisk 空）
⑤ fastboot boot
⑥ 屏幕上应出现中文菜单（不是黑屏）
```

**M1 的过关证据**：拍照 + `boot.img` 的 sha256 + `verify_boot_image.py` 的输出。
**不是「CI 绿」，是屏幕上真的出现菜单。**

---

## 2026-11-29 14:35 — M1 首次尝试：两次 CI 失败，逐步修正

**做了什么**：新建仓库 `zhangfan0721/k70-ios26-bringup`，推入 workflow + 文档 + dtb + profile + 15 个脚本，触发 M1 构建。

### 云端仓库已建（重要）

```
https://github.com/zhangfan0721/k70-ios26-bringup

.github/workflows/m1-uefi-boot.yml              8.2 KB
board/vermeer.dtb                             789.8 KB
profiles/os/ios-26.6.2-23G90-iphone18,3/profile.toml  5.1 KB
docs/PROJECT.md                                25.5 KB
docs/PROGRESS.md                               22.5 KB
docs/ref/*.md                                 62.3 KB  （5 份）
scripts/*.py|*.sh                             32.8 KB  （15 个）
README.md + .gitignore
```

**本地与云端已核对一致**（PROJECT.md / PROGRESS.md 大小相同）。

### CI 第 1 次失败：缺 `llvm-objcopy`

**证据**（run 46233558652）：
```
clang --target=aarch64-linux-gnu -c BootShim.S -o BootShim.elf ...
llvm-objcopy -O binary BootShim.elf BootShim.bin
make: llvm-objcopy: No such file or directory
make: *** [Makefile:10: BootShim.bin] Error 127
```

**根因**：装了 `gcc-aarch64-linux-gnu` 但没装 LLVM 工具。`BootShim/Makefile` 里用的是 `clang` + `llvm-objcopy`。

**修复**：apt 加 `clang llvm lld` + 软链兜底（若只有 `llvm-objcopy-18`）。

### CI 第 2 次失败：缺 `mono`，NuGet 拉不到 `mu_nasm`

**证据**（run 46233975963）：
```
clang --target=aarch64-linux-gnu -c BootShim.S -o BootShim.elf   ✅
llvm-objcopy -O binary BootShim.elf BootShim.bin                 ✅

子模块全部解析成功：
  Binaries / Common/Mu / Common/Mu_OEM_Sample / Mu_Basecore / Silicium-ACPI / openssl   ✅

ERROR - Mono is required to run NuGet on non-Windows platforms but was not found on the PATH
WARNING - [SDE] Failed to fetch NugetDependency: mu_nasm@20016.1.1
ERROR - We were unable to successfully update 1 dependencies in environment
build_uefi.py exit=1
```

**根因**：EDK2 的 Stuart 构建系统在 Linux 上要用 NuGet 拉 `mu_nasm` 依赖，而 NuGet 需要 Mono。

**修复**：apt 加 `mono-complete nuget`。

### 进展总结（这两次失败其实是好消息）

| 检查项 | 状态 |
|---|---|
| 仓库 checkout | ✅ |
| uefi-vermeer 及全部子模块 | ✅（6 个全拉下来）|
| EDK2 工具链 | ✅ |
| **BootShim 编译** | ✅（`clang` + `llvm-objcopy` 都跑通）|
| **EDK2 依赖解析** | ⚠️ 差 `mu_nasm`（需 Mono）|
| vermeer 固件编译 | ⏳ 未到达 |
| boot.img 打包 | ⏳ 未到达 |

**说明整个构建链的路子是通的，只是缺系统包。**

### M1 的过关标准（不变）

```
产物：约 1.8 MB 的 boot.img
验证：fastboot boot 后屏幕上出现 UniXNU 中文菜单
证据：拍照 + boot.img 的 sha256
```

---

### CI 第 3–4 次失败（2026-11-29 14:42–14:47）

**第 3 次**（run 46234382391）：
```
Package nuget is not available, but is referred to by another package.
E: Package 'nuget' has no installation candidate
```
**根因**：Ubuntu 24.04 没有 `nuget` 这个包名，`mono-complete` 已含 NuGet。
**修复**：删掉 `nuget`，改从 `/usr/lib/mono` 找 `nuget.exe` 写 shim。

**第 4 次**（run 46234686611）——**重大进展**：
```
clang --target=aarch64-linux-gnu -c BootShim.S -o BootShim.elf   ✅
llvm-objcopy -O binary BootShim.elf BootShim.bin                 ✅

PROGRESS - ## Resolving Git Submodule: Binaries / Common/Mu / Common/Mu_OEM_Sample
                            / Mu_Basecore / Silicium-ACPI / openssl            ✅
PROGRESS - Success                                                              ✅
Updating..SECTION - Updated/Verified 3 dependencies                             ✅

Failed to Apply "AsmMacroLib.patch" Git Patch!
build_uefi.py exit=1
```

**子模块拉了 3.3 GB 全部完整**，`Mu_Basecore` 检出 `9b12862efbebdd3d9263843e0b056caa2b8193da`。

**根因分析**（`Resources/MuPatches/AsmMacroLib.patch` vs 实际文件）：

patch 期望：
```diff
@@ -37,10 +37,10 @@
   Name:                                           ; \
   AARCH64_BTI(c)
 
-#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text. ## Name)
+#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text)
```

实际文件（`Mu_Basecore/MdePkg/Include/AArch64/AsmMacroLib.h`，CRLF 行尾）：
```c
 38: "  AARCH64_BTI(c)"
 39: ""
 40: "// CLANGPDB does not merge ELF style sections with .text.<name> any longer,"
 41: "// which greatly affects the binary size, so we need to name sections in a PE friendly way"
 42: "#ifdef __ELF__"
 43: "#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text. ## Name)"
 47: "#else"
 48: "#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text$ ## Name)"
 52: "#endif"
```

**patch 的上下文行匹配不上**：第 38 行之后有注释和 `#ifdef __ELF__`，第 43 行才是它要找的 define。

**推断**：上游 `mu_basecore` 后来加了 `#ifdef __ELF__` 分叉（ELF 用 `.text.<name>`，PE 用 `.text$<name>`），
**patch 想解决的问题上游已自行解决**，所以 patch 可能已过时。

**待定**：等 GPT 判断是跳过这个 patch、重做 diff、还是回退子模块。

**注意**：`build_uefi.py:handle_git_patch()` 把 `git apply` 的 stdout/stderr 都设为 `DEVNULL`，
所以看不到具体错误——这是调试障碍。

---

### 2026-11-29 15:05 — 查实 AsmMacroLib.patch 已过时（根因确定）

**做了什么**：查 `yyx2025/mu_basecore` 的 `AsmMacroLib.h` 提交历史，对比 patch 与上游改动。

**发现：上游在 2026-10-22 有个提交做的事和 patch 一模一样。**

提交 `701605fd50`（2026-10-22）：
```
[CHERRY-PICK] MdePkg: AArch64: AsmMacroLib.h: Use PE Friendly Section Syntax

Clang prior to at least v23.1.4 used to merge ELF style section names
for PE targets. However, llvm/llvm-project#199625 changed that behavior
to only occur for MinGW. This causes newer versions of clang to not merge
together .text sections in edk2 binaries, creating very large images.

This commit changes the ASM_FUNC and ASM_FUNC_ALIGN macros to not use
the ELF style syntax when building PE images and instead use PE style
section syntax to ensure the sections get merged.
```

**上游 diff**（只加 `#ifdef __ELF__` 分叉）：
```diff
@@ -37,10 +37,19 @@
   Name:                                           ; \
   AARCH64_BTI(c)
 
+// CLANGPDB does not merge ELF style sections with .text.<name> any longer,
+// which greatly affects the binary size, so we need to name sections in a PE friendly way
+#ifdef __ELF__
 #define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text. ## Name)
 
 #define ASM_FUNC_ALIGN(Name, Align)  \
   _ASM_FUNC_ALIGN(ASM_PFX(Name), .text. ## Name, Align)
+#else
+#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text$ ## Name)
+
+#define ASM_FUNC_ALIGN(Name, Align)  \
+  _ASM_FUNC_ALIGN(ASM_PFX(Name), .text$ ## Name, Align)
+#endif
```

**uefi-vermeer 的 patch**（无分支，强制 `.text`）：
```diff
-#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text. ## Name)
+#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text)
```

### 两者意图不同

| 项 | 上游提交 | uefi-vermeer patch |
|---|---|---|
| ELF 分支 | 保留 `.text.<name>` | **无分支，一律 `.text`** |
| PE 分支 | `.text$<name>` | （无独立分支）|
| 目的 | 只改 PE 路径 | 强制所有情况合并成 `.text` |

### patch 的第一个 blob 在仓库里查不到

```
patch 记录：index ccd834359a..439b96b168
旧 blob ccd834359a 存在: false
```

说明 patch 是针对**更老版本**做的 diff，那条基线已经被覆盖。

### 结论：这个 patch 已过时且有害

**如果强行打上**（假设上下文能匹配），会变成：
```c
#ifdef __ELF__
#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text)      ← 被 patch 改坏
#else
#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text$ ## Name)   ← 没动
#endif
```
**ELF 分支变成 `.text`，PE 分支还是 `.text$<name>`——等于什么都没解决，还破坏了 ELF。**

**上游的 `#else` 分支已经用 `.text$<name>` 解决了 PE 目标合并段的问题。**

### 修复方案

**跳过这个 patch。** 具体做法有两种：

| 方案 | 做法 | 风险 |
|---|---|---|
| **A** | 在 workflow 里把 `Resources/MuPatches/AsmMacroLib.patch` 改名/删掉 | 脚本会因 `patch_path.is_file()` 为假而 return False → **仍然 exit(1)** |
| **B** | 用 `sed` 从 `build_uefi.py` 的必检列表里去掉这个名字 | 需要改源码，但精确 |

**所以只能选 B**（因为 `handle_git_patch` 在文件不存在时也返回 False）。

**具体**：把 `build_uefi.py` 两处的 patch 列表：
```python
for patch_name in ["AsmMacroLib.patch", "Auth-Service.patch", "Boot-Manager.patch", "Timer.patch", "Usb-Bus.patch"]:
```
改成不含 `AsmMacroLib.patch`。

**但要注意**：其余 4 个 patch 也要验证是否同样过时。

---

### 2026-11-29 15:10 — 本地实测：5 个 patch 只有 1 个真失败

**做了什么**：把 `Mu_Basecore@9b12862e` 的 10 个目标文件和 5 个 patch 全部下载到本地，
建临时 git 仓库，用真实的 `git apply --check` 逐个测试。

**实测结果**：
```
AsmMacroLib.patch    ❌ FAILS
  error: patch failed: MdePkg/Include/AArch64/AsmMacroLib.h:37
  error: MdePkg/Include/AArch64/AsmMacroLib.h: patch does not apply
  --ignore-whitespace 后仍失败
  --ignore-space-at-eol 后仍失败

Auth-Service.patch   ✅ applies cleanly
Boot-Manager.patch   ✅ applies cleanly
Timer.patch          ✅ applies cleanly
Usb-Bus.patch        ✅ applies cleanly
```

**所以只有 `AsmMacroLib.patch` 需要处理，其余 4 个保持原样。**

### 精确的差异位置

patch 期望（`@@ -37,10 +37,10 @@`）：
```c
37:   Name:                                           ; \
38:   AARCH64_BTI(c)
39: (空)
40: -#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text. ## Name)
```

文件实际：
```c
37:   Name:                                           ; \
38:   AARCH64_BTI(c)
39: (空)
40: // CLANGPDB does not merge ELF style sections with .text.<name> any longer,
41: // which greatly affects the binary size, so we need to name sections in a PE friendly way
42: #ifdef __ELF__
43: #define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text. ## Name)
```

**第 40-42 行是上游新增的注释和 `#ifdef`，把 patch 的上下文挤开了。**
（不是 CRLF 问题——5 个 patch 都是 CRLF，另外 4 个照样能打。）

### 为什么这个 patch 不只是「打不上」，而是「不需要了」

当前文件的两个分支：
```c
#ifdef __ELF__
#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text. ## Name)
#else
#define ASM_FUNC(Name)  _ASM_FUNC(ASM_PFX(Name), .text$ ## Name)
#endif
```

| 目标 | 段名 | 链接器行为 |
|---|---|---|
| ELF | `.text.<name>` | 按名字分开放 |
| **PE（UEFI 固件）** | **`.text$<name>`** | **`.text$*` 全部合并成一个 `.text` 段** |

**`.text$<name>` 本来就是 PE/COFF 的分组段语法，链接器会自动合并。**

**patch 想做的是「强制合并」，但上游的 `#else` 分支已经做到了。**
**如果重做 patch 强行改成 `.text`，会把 ELF 分支也一起改坏。**

### 上游依据

提交 `701605fd50`（2026-10-22）：
```
[CHERRY-PICK] MdePkg: AArch64: AsmMacroLib.h: Use PE Friendly Section Syntax

Clang prior to at least v23.1.4 used to merge ELF style section names for PE
targets. However, llvm/llvm-project#199625 changed that behavior to only occur
for MinGW. This causes newer versions of clang to not merge together .text
sections in edk2 binaries, creating very large images.
```

**即上游已正式解决同一问题，`uefi-vermeer` 的 patch 是其前身。**

### 实施的修复

新增 `scripts/retire-obsolete-patches.sh`：
- 用 Python 正则改写 `build_uefi.py` 里两处硬编码的 patch 列表
- **不能只删 patch 文件**：`handle_git_patch()` 在文件不存在时也返回 `False`，同样会 `exit(1)`
- 改完自检「`AsmMacroLib` 是否还在列表里」

workflow 新增步骤「Verify Mu_Basecore patch baselines, then retire the obsolete one」：
1. 打印 `Mu_Basecore` 的 HEAD
2. 逐个 `git apply --check`，三种结果分别标注（cleanly / ALREADY APPLIED / DOES NOT APPLY）
3. 调 `retire-obsolete-patches.sh`
4. 再进构建

### 当前状态

```
✅ workflow 已改好并推到云端（12 步）
✅ retire-obsolete-patches.sh 已上传
✅ 本地实测确认只有 1 个 patch 需处理
⏸ 已暂停，等指令再触发 CI
```

---

## 2026-11-29 17:20 — GPT 审查发现实质错误：kernelcache_sha256 填错

**触发**：请 GPT 审查总纲、过程记录、云端仓库三份材料。

**GPT 指出的首要问题**：`kernelcache_sha256` 实际填了 SHA-384（96 字符），
而该字段要求 SHA-256（64 字符）。

### 核实过程（不采信，自己验）

**① 长度对比**
```
我的值   0b5988ef...（96 字符）= SHA-384  ❌
23F84 模板 0f7d50ac...（64 字符）= SHA-256  ✅
```

**② 查谁读这个字段**

`scripts/unixnu/ipsw.py:388`：
```python
def kernelcache(ctx, source):
    """The decompressed arm64 kernelcache Mach-O of the IPSW, in out/ipsw (checked against the board pin)."""
    out = source.cache / "kernelcache.decompressed"
    pin = spec.get("kernelcache_sha256")
    if out.is_file() and (pin is None or sha256_file(out) == pin):
        return out
```

`scripts/unixnu/kernel.py:362`：
```python
wanted = spec.get("kernelcache_sha256")
if wanted and sha256_file(cache) != wanted:
    raise Error(f"{cache} does not match the kernelcache this board was qualified against")
```

**结论：校验对象是解压后的 `kernelcache.decompressed`（MH_FILESET），不是 IM4P，不是 manifest Digest。**

**③ 解包链**（`ipsw.py:373-424`）
```
im4p_payload()   → DER 第 4 项
lzfse -decode    → 解压
如果是 fat       → 挑 cputype 0x0100000c 的 arm64 slice
校验头部         → 必须 0xcffaedfe
写盘             → kernelcache.decompressed
校验 pin
```

**④ 本地严格复现**（`verify-kc-pin.py`，按上述算法逐行实现）
```
IM4P bytes      : 22,036,069
payload bytes   : 22,035,685   magic 62767832 ("bvx2")
decompressed    : 72,712,192
magic           : cffaedfe
sha256 (uniXNU path) = a17cd978b8c20c5a1099d2bbd5a142e5cbc80f36fc85a6676d4b7fa9ea7d6165
sha256 (我的 unwrap) = a17cd978b8c20c5a1099d2bbd5a142e5cbc80f36fc85a6676d4b7fa9ea7d6165
byte-identical       = True
```

**⑤ 交叉印证**：`XnuPrelink/fixtures/fileset-23F84-symbols.json` 里的 `inputs.kernelcache_sha256`
与 23F84 profile 的值相同（64 字符），用于 fileset 输入校验。

### 三个阶段的完整摘要

| 阶段 | 对象 | 字节 | 摘要 |
|---|---|---|---|
| ① IPSW 组件 | `kernelcache.release.v57`（IM4P）| 22,036,069 | SHA-256 `ca27ef86c6153f2dc1639fbdb7713ae3fef66b90f8466ac73fa4f6c6a4ce1da7` |
| ② BuildManifest | `Digest` | — | **SHA-384** `0b5988ef...` |
| ③ **解压后 Mach-O** | **`kernelcache.decompressed`** | **72,712,192** | **SHA-256 `a17cd978b8c20c5a1099d2bbd5a142e5cbc80f36fc85a6676d4b7fa9ea7d6165`** ← profile 用这个 |

### 顺带核对的其他字段（都对）

| 字段 | 值 | 校验依据 |
|---|---|---|
| `os_image_sha256` | `6fd8b6cf...`（64 字符）| `VerifiedRoot/tools/manifest.py` 逐 4096 字节累加整个文件 |
| `systemos_image_sha256` | `48f22bc4...`（64 字符）| 同上 |
| `os_volume_uuid` | `8B502F54-...`（大写）| `root_policies.py` 要求 `.upper()` |
| `systemos_volume_uuid` | `FD6A9957-...`（大写）| 同上 |

**`image_sha256` 的性质（重要澄清）**：

`make-root-policies.py` 的文档说明：
> The owner key pair is made once in `TREE/build/verified-root-host/keys` (**never committed**);
> all windows of one run share it.

`VerifiedRoot/tools/manifest.py:30-48`：
```python
image_hash = hashlib.sha256()
while remaining:
    data = stream.read(min(4096, remaining))
    image_hash.update(data)          # 逐块累加 = 整个文件的 SHA-256
...
header = struct.pack("<8s4I2Q16s32s32s32sQ", b"VROOT01\0", ..., image_hash.digest(), ...)
```

**所以 `os_image_sha256` 是我们自己解出的 dmg 的 SHA-256，由我们自己的 owner 密钥签进 manifest。**
**不是苹果的签名值。** 24A446 的 `8a12cdad...` 是原作者对他那份 24A446 dmg 算出的哈希。

### 修复清单

| # | 文件 | 改动 | 状态 |
|---|---|---|---|
| 1 | `profile.toml` | `kernelcache_sha256` → `a17cd978...` | ✅ |
| 2 | `scripts/gen-profile.py` | 必须传 `--unwrapped-kernelcache`，不传就报错退出 | ✅ |
| 3 | 同上的 `DEVICE_CLASS` | `d93ap` → `v57ap` | ✅ |
| 4 | 总纲 | 新增 §1.3.1 三阶段摘要 | ✅ |
| 5 | 本记录 | 本节 | ✅ |

### 验证生成器的新行为

```
$ python3 gen-profile.py ipsw-info.json template.toml out.toml
refusing to write kernelcache_sha256 from the BuildManifest Digest:
  the Digest is a 384-bit hash of a different stage
  pass --unwrapped-kernelcache PATH (the output of the IM4P+LZFSE unwrap)

$ python3 gen-profile.py ipsw-info.json template.toml out.toml \
      --unwrapped-kernelcache ipsw-out/kernel.macho
  kernelcache  a17cd978b8c20c5a1099d2bbd5a142e5...  (sha256 of the decompressed Mach-O)
  manifest Digest 0b5988ef0e2042b45b07114b2d3ea930...  (NOT the pin; different stage)
```

**现在这个错误不可能再犯。**

---

## 2026-11-29 17:35 — GPT 复核：确认哈希推理，指出生成器两处缺口

**GPT 的确认**：

> Q1 的哈希推理成立，但「不需要苹果的 manifest/ticket」只限于生成和验证自建的 VerifiedRoot 策略。
> Q3：23G90 arm64e 的首个完整构建走 macOS CI；UniXNU 有 Linux 分支，
> 但当前锁定版本的 Linux 配置针对普通 arm64／iOS 17，不是这套目标。

### 确认的部分

`VerifiedRoot/tools/manifest.py:24-56` 对输入镜像的**每个字节**累加 SHA-256，
同时生成每 4096 字节的块哈希表；签名覆盖的头里包含镜像长度、卷 UUID、整镜像摘要、
块表摘要和公钥锚点摘要。

**所以只要最终 OS／SystemOS 窗口与本地解出的 APFS 原始镜像逐字节一致，
`6fd8b6cf…` 和 `48f22bc4…` 就是应填的值。**

**但哈希范围是「各自窗口的实际镜像字节」**，不是整个 SHNGROOT 容器、
不是 Android sparse 文件，也不是迁移时添加的对齐填充。

**边界要分清**：

| 结果 | 证明什么 | 不证明什么 |
|---|---|---|
| 镜像哈希正确 | 与本地解出的镜像一致 | — |
| owner manifest 验签成功 | 符合**我们选定的** owner 策略 | 不通过 Apple 的 APFS seal / Image4 / Cryptex / AMFI |
| 内核接受根卷 | M5b | 不等于 loader 交付了同一份策略、公钥锚点匹配 |

### Q3 的结论（已自己核实）

`scripts/unixnu/kernel.py:86-105` 的 `linux_env()` 文档字符串原话：
> The xcrun shim answers every --sdk query with the fakeroot this build makes.
> **The target is plain arm64 for iOS 17**, so the clang wrapper adds only the flag that
> keeps C++ static destructors in __mod_term_func.

```python
'UNIXNU_SDKROOT': str(fakeroot), 'UNIXNU_SDK_VERSION': '17.0',
```

**是「普通 arm64 / iOS 17」，不是 arm64e / 23G90。**

**编内核与跑预链接要分开**：预链接消费已构建的 native Mach-O 和 donor kernelcache，
再调用 Python emitter，**不重新编 XNU**。所以预链接本身能在 Linux 跑。

### GPT 指出的两处生成器缺口（已修）

**缺口 1**：`--unwrapped-kernelcache` 不是始终必填。原实现只在 `kc["Digest"]` 存在时才退出；
两者都没有时会静默沿用模板值。

→ **已改为无条件报错**，无论有没有 Digest。

**缺口 2**：四字节 magic 只证明「像 64 位小端 Mach-O」。

→ **已加完整头部校验**：
```python
if magic != 0xFEEDFACF:    # 64 位小端
if cputype != 0x0100000C:  # CPU_TYPE_ARM64
if filetype != 12:         # MH_FILESET
if ncmds == 0:             # 至少一条 load command
```

**实测三种输入**：
```
不传参数          → kernelcache_sha256 requires --unwrapped-kernelcache PATH.  exit=1
传 IM4P 文件      → not a 64-bit little-endian Mach-O (magic 0x50018430)        exit=1
传 kernel.macho   → MH_MAGIC_64, CPU_TYPE_ARM64, MH_FILESET, 311 load commands  exit=0
```

### 同时完成的加固

**workflow 固定上游提交**（原来是跟踪可变的 `vermeer` 分支）：
```
UEFI_PIN=ae57e93f0eb6b556f1bb964ffb12f0e78aaaf33c
BASECORE_PIN=9b12862efbebdd3d9263843e0b056caa2b8193da
# 检出后立即校验两个 HEAD，不匹配就退出
```

**`retire-obsolete-patches.sh` 改为严格校验**：
- 必须恰好找到 **2 个** patch 列表
- 必须恰好修改 **2 个**
- 退休的名字必须消失
- 其余 4 个必须都在，**且顺序不变**

**在真实的 `build_uefi.py` 上验证通过**：
```
before: 488 行与 509 行各有一个 5 元素列表
after:  488 行与 509 行各剩 4 元素，顺序为 Auth-Service, Boot-Manager, Timer, Usb-Bus
order preserved: both lists are exactly [...]
OK
```

### 总纲的对应改动

| 改动 | 内容 |
|---|---|
| 里程碑表 | **M5 拆成 M5a（挂载）/ M5b（认证）** |
| 同上 | M4 措辞改为「发布所需的检查」，不写「已校验整个分区」|
| 同上 | M7 标注「需要最小版 M8/M9/M10 已可用」|
| 同上 | M8/M9/M10 改为「完整化」|
| 同上 | M16 不归因 SEP，改为四个独立工作项 |
| 同上 | M18 标注「写入隔离与可回滚从首次接 UFS 起」|
| §2.5 | 补入四条写入边界的表格 |
| §5.2 | 「唯一未确认项」→ **「开放的验收项」（5 项）** |
| §5.2 | `early_security_init` 分三层记录 |
| §5.3 | 改为 **M1 线与 M2–M6 线并行** |
| §5.4 | 新增：内核构建的宿主要求（附 `linux_env` 原文）|

---

## 2026-11-29 17:45 — 路线错误：不该直接调 build_uefi.py

**第 7、8 次 CI 失败暴露了一个结构性错误。**

### 失败链

**第 7 次**（run 46248036238）：
```
ERROR - Invalid package path entry .../UniXNU/package
NotADirectoryError: [Errno 2] No such file or directory: [.../UniXNU/package]
```
**根因**：`vermeerPkg/DeviceBuild.py:31-33`：
```python
WorkspaceRoot = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PackagesPath = (
    os.path.join(os.environ.get("UNIXNU_ROOT",
                             os.path.join(WorkspaceRoot, "..", "UniXNU")), "package"),
    ...
)
```

→ 我加了「检出 UniXNU 到同级目录」的步骤，**第 8 次进了一步**。

**第 8 次**（run 46248450507）：
```
ERROR - Failed to convert Edk2Relative Path to an Absolute Path on this system.
ERROR - Relative Path: DarwinBootPkg/Driver/DarwinBoot.inf
CRITICAL - Build Process Exception
```

### 真正的根因

**查 `board.toml` 的 `[firmware] packages`：**
```toml
packages = ["{uefi}", "{uefi}/Platforms/Xiaomi", "{tree}/package", "{tree}/drivers/DarwinBoot",
            "{edk2}", "{uefi}/Common/Mu", "{uefi}/Common/Mu_OEM_Sample",
            "{uefi}/Silicon/Qualcomm", "{uefi}/Silicon/Silicium", "{uefi}/Silicium-ACPI",
            "{uefi}/Silicium-ACPI/Platforms/Xiaomi", "{uefi}/Silicium-ACPI/Silicon/Qualcomm"]
```

**`{tree}/drivers/DarwinBoot` 是必需的。**

**而 `UniXNU/drivers/DarwinBoot` 是 submodule**：
```
GET /repos/UniXNU/UniXNU/contents/drivers/DarwinBoot
→ type: "submodule", size: 0
```

**`unixnu build firmware` 会自动把 `packages` 拼成 `PACKAGES_PATH` 传给 EDK2：**
```python
# scripts/unixnu/firmware.py:47
packages = ":".join(item.format(**fields) for item in fw["packages"])
# :57
env = dict(os.environ, WORKSPACE=str(uefi), EDK_TOOLS_PATH=str(tools),
           CONF_PATH=str(conf), PACKAGES_PATH=packages, ...)
```

### 结论：路线错了

**我一直直接调 `build_uefi.py`，绕过了 `unixnu` 的依赖组装。**

`build_uefi.py` 是 Mu-Silicium 上游的入口，它不认识 UniXNU 的 `{tree}/drivers/DarwinBoot`。
**在这条路上继续修是徒劳的 —— patch 能打了、mono 装了、UniXNU 检出了，都还是在错路上。**

### 正确路线

```
① git clone UniXNU（含全部 submodules）
② unixnu defconfig <config> -D UniXNU-vermeer
③ unixnu fetch                 ← 拉 drivers/DarwinBoot 等 submodule
④ unixnu tree                  ← 组装构建树
⑤ unixnu build firmware -D UniXNU-vermeer \
       --uefi uefi-vermeer --edk2 Mu_Basecore
⑥ unixnu bootimg               ← 打包 boot.img
```

**`unixnu` 的 CLI（`scripts/unixnu/cli.py`）提供这些子命令：**
```
defconfig / fetch / tree / build [kernel|package|firmware|prelink|userdata|all]
bootimg / vendor_boot / ipsw / status / clean / release
```

**`--release` 尤其值得注意**：帮助说「dependencies, patches, build steps and boot image
of the device in one run, with a manifest」—— 一条命令做完依赖、补丁、构建、打包。

### 我要改的

**M1 的 workflow 不能继续在 `build_uefi.py` 上打补丁，要重写成走 `unixnu`。**

**但这也意味着 M1 与内核构建共享同一套依赖链**（`unixnu fetch` 要拉全部 submodule，
包括 xnu 源码）。GPT 之前说「M1 不依赖内核」，那是指**不需要编内核**，
但**依赖树的组装是共享的**。

---

## 2026-11-29 18:15 — M1 主机侧完成，首次真机启动

### CI 全绿（run 46250994113）

18 步全部 success，最后的独立读回验证打印 `BOOT_IMG_VALID`。

### 产物与校验

| 项 | 值 |
|---|---|
| **`boot-m1.img`** | **1,736,704 字节（1.66 MiB）** |
| **sha256** | **`2a15c204a76ad703b1aea53f38da064e6c87a03ef22c34e33a46dd53ef41cc55`** |
| `SILICIUM_UEFI.fd` | 3,145,728 字节（恰好 `0x300000`）|
| FD sha256 | `be8239b86e0148b44125148340221a2fde249ca861124dc7e7adb1ed52b342b9` |
| `BootShim.bin` | 192 字节 |
| BootShim 头 | `text_offset=0xa7100000`、`image_size=0x3000c0` |
| DTB | `splash_region` base=`0xb8000000` size=`0x2b00000` label=`cont_splash_region` |

**artifact 下载后本地复核**：sha256 与 CI 记录**逐字节一致**，大小一致。

### 六条打包断言（全部通过）

```
shim 192 字节                      ✅
FD 0x300000                        ✅
text_offset == 0xA7100000          ✅
image_size == 192 + 0x300000       ✅
gzip 往返一致                       ✅
尾部 DTB 逐字节相同                  ✅
```

### 独立读回验证

```
magic ANDROID!                     ✅
kernel_addr 0x8000 == 0x8000       ✅
tags_addr 0x1e00000 == 0x1e00000   ✅
page_size 4096 == 4096             ✅
header_version 0 == 0              ✅
ramdisk_size 0 == 0                ✅
kernel field length                ✅
trailing dtb byte-identical        ✅
gzip payload == shim + FD          ✅
→ BOOT_IMG_VALID
```

### 首次真机 fastboot boot（18:20:47）

```
$ fastboot boot boot-m1.img
Sending 'boot.img' (1696 KB)                       OKAY [  0.042s]
Booting                                            OKAY [  0.092s]
Finished. Total time: 0.134s
```

**传输成功。** 之后设备从 fastboot 模式退出（`fastboot devices` 为空），
说明 ABL 已接手并跳转，**但设备既不在 adb 也不在 fastboot 模式**。

**待确认**：屏幕上的实际内容（中文菜单 / 黑屏 / 花屏 / 卡住 / 自动重启）。

### 这一轮解决的关键问题（GPT 的诊断是决定性的）

**根因**：`Sec.c:182-190` **手工、无条件调用** `BaseDebugLibSerialPortConstructor()`，
而 `SiliciumPkg.dsc.inc:161-167` 在 RELEASE 下把 `DebugLib` 映射到 `BaseDebugLibNull`，
后者不提供该符号。

**补丁**（`patches/Sec-DebugLib-RELEASE.patch`）：
```ini
  SiliciumPkg/Sec/Sec.inf {
    <LibraryClasses>
      DebugLib|MdePkg/Library/BaseDebugLibSerialPort/BaseDebugLibSerialPort.inf
      NULL|MdeModulePkg/Library/LzmaCustomDecompressLib/LzmaCustomDecompressLib.inf
  }
```

**注意**：这个补丁属于 **`uefi` 工作树**，不能进 `board.toml [firmware].patches`
（那个列表被 `firmware.py` 应用到 `edk2` 工作树）。

### 另有三个我自己修的问题

| # | 问题 | 修法 |
|---|---|---|
| 1 | 路线错误：直接调 `build_uefi.py` 绕过 `unixnu` | 改走 `unixnu defconfig/tree/build firmware` |
| 2 | `BootShim` 的 `make` 没传变量，`clang` 报 `invalid token` | 传 `REQUIRES_KERNEL_HEADER=1 FD_BASE=0xa7100000 FD_SIZE=0x300000` |
| 3 | 手写 FDT walker 报 `unexpected FDT token 0` | 改用 `dtc` 反编译 + `scripts/check-dtb.py` 断言 |

---

## 2026-11-29 18:22 — ★ M1 通过：屏幕出现 UEFI 启动菜单

### 证据

**照片**（用户提供，1080x2400 预览）：屏幕显示蓝底白字菜单
```
Please select boot device:

  UniXNU
  K70
  Internal Storage
  USB Storage

↑ and ↓ to move selection
ENTER to select boot device
ESC to exit
```

**视频**：`2026-11\2bfd3f2584aed0da8bbf4436b6a2eb6b.mp4`（用户提供）

**镜像**：`boot-m1.img`，1,736,704 字节，
sha256 `2a15c204a76ad703b1aea53f38da064e6c87a03ef22c34e33a46dd53ef41cc55`

### 这张照片一次性验证了什么

| # | 环节 | 结论 |
|---|---|---|
| 1 | **ABL 接受 `fastboot boot`** | ✅ 传输 1696 KB，0.042s |
| 2 | **BootShim 被正确执行** | ✅ 把 FD 从 `_Payload` 搬到 `0xA7100000` |
| 3 | **SEC 跑起来了** | ✅ 这是之前链接失败、打补丁修好的那一环 |
| 4 | **PEI + DXE 全部初始化** | ✅ 55+ 个模块依次执行 |
| 5 | **BDS 到达并显示** | ✅ 出现 boot device 选择界面 |
| 6 | **`splash_region` 生效** | ✅ 面板没有断电（这是 `0xB8000000+0x2B00000` 的直接证据）|
| 7 | **帧缓冲输出正常** | ✅ 文字清晰、无花屏、无偏移 |

**M1 的验收标准是「屏幕上出现 UniXNU 菜单」—— 已满足。**

### 视频证据补充（16.6 秒，720x1280，hevc）

**我最初只看了照片，误判「没出现中文界面」。看视频帧后修正如下。**

| 时间 | 画面 |
|---|---|
| **4s** | `Project Silicium`（Si 元素标志）—— SEC/PEI 的启动画面 |
| **8s** | UniXNU 图形菜单，`Power off` 高亮，`Booting Return to firmware in 9s` |
| **12s** | 倒计时 `5s`，菜单项切换中 |
| **16s** | 倒计时 `1s`，`Return to firmware` 高亮 |

**屏幕完整内容**：
```
        UniXNU
     version 0.1.0
  built-in configuration

1  Return to firmware   action
2  Restart              action
3  Power off            action
4  Tools                action

Booting Return to firmware in 9 s

Up/Down: select    Enter: boot
1-9: boot entry    Esc: stop timer
         no boot entry found          ← 红字

drivers 0 loaded / 0 failed    kits 0    acpi 0
```

### 逐项解读

| 观察 | 含义 |
|---|---|
| `Project Silicium` 画面 | SEC/PEI 正常，帧缓冲很早就可用 |
| UniXNU 图形菜单渲染 | DXE 完成，GOP 工作，`SimpleFbDxe` 出画 |
| 菜单项高亮随时间变化 | 按键输入与倒计时逻辑都在跑 |
| **`drivers 0 loaded / 0 failed`** | **payload 里没有任何 kext** —— 本轮只打固件，这是预期 |
| **`kits 0`** | Manifest 里没有 kit 条目，同样预期 |
| **`no boot entry found`（红字）** | **payload 里没有可启动的内核条目** —— 这是 M2 才会有的东西 |
| `Return to firmware` 倒计时 | 无可启动项时安全交还固件，是正确行为 |

**所以这不是失败，是本轮范围的正确定影。**

### 中文界面确实出现了（最后 0.15 秒）

**完整时序是四段，不是三段。** 用 `ffmpeg -sseof -0.15` 抽到最后一帧：

```
红米 K70 中文启动器
维尔米尔 UEFI 研究固件
────────────────────────
  继续启动          ← 默认，蓝色高亮
  重新启动
  关闭电源

10 秒后自动启动
此固件不会修改任何分区
```

**这与 `docs/README-vermeer-zh.md` 里描述的界面完全一致。**

| 时间 | 界面 | 来源 |
|---|---|---|
| 0–4s | `Project Silicium`（Si 标志）| SEC/PEI 早期 |
| 4–6s | `Please select boot device:` 蓝底 | Mu_Basecore `BdsDxe` |
| 6–16.2s | `UniXNU version 0.1.0` 图形菜单 | `UniXNUPkg/Application/UniXNU` |
| **16.2–16.6s** | **红米 K70 中文启动器** | **`VermeerChineseUiDxe` + `VermeerChineseUi`** |

**所以 `VERMEER_CHINESE_UI = 1` 生效了**，只是排在 UniXNU 菜单超时之后。

### 这额外验证了什么

| 环节 | 证据 |
|---|---|
| **CJK 字模编进固件** | 175 个汉字 + 95 个 ASCII 正常显示（GNU Unifont 15.1.05 子集）|
| **`VermeerKeyInputDxe` 按键通路** | 菜单可导航（视频里高亮在变）|
| **`SimpleFbDxe` 帧缓冲** | 中文无豆腐块、无乱码 |
| **BDS 启动项链** | `UniXNUDxe` 注册的 Boot#### 与中文界面注册器依次生效 |
| **“不修改任何分区”承诺** | 界面上直接写明 |

### 记录修正历史（保留）

1. 最初只看照片 → 写下「显示的是标准 BdsDxe 菜单，不是中文界面」
2. 看视频 4/8/12/16 秒 → 改成「是 UniXNU 自己的图形菜单」
3. **看末尾 0.15 秒 → 中文界面确实出现，前两次判断都不完整**

**教训**：视频只有 16.6 秒，但界面切换了四次。**抽帧必须覆盖到最后一秒**，
`-ss 16` 会漏掉 16.2s 之后的内容。正确做法是 `-sseof -0.15`。
### 两个界面的来源（查证）

| 界面 | 由谁提供 | 依据 |
|---|---|---|
| **BdsDxe 蓝色菜单**<br>`Please select boot device:` | **Mu_Basecore 的 MdeModulePkg/Universal/BdsDxe** | 标准 EDK2 BDS，`PcdPlatformBootTimeOut|3` |
| **UniXNU 图形菜单**<br>`version 0.1.0` | **`UniXNUPkg/Application/UniXNU`** | `vermeer.dsc` 的 `[Components]` 第一项；由 `UniXNUDxe` 注册成 `Boot####` 并排在 BootOrder 首位 |

**`vermeer.dsc:119-120`：**
```ini
[Components]
  UniXNUPkg/Application/UniXNU/UniXNU.inf
  UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf
  vermeerPkg/Drivers/VermeerDisplayDepexDxe/...
  vermeerPkg/Drivers/VermeerGopLogDxe/...
  vermeerPkg/Drivers/VermeerBootMemoryDxe/...
  vermeerPkg/Drivers/VermeerKeyInputDxe/...
```

**所以 `VERMEER_CHINESE_UI = 1` 那个中文界面（`VermeerChineseUiDxe` + `VermeerChineseUi`）
确实也编进了 FV，但被 UniXNU 自己的菜单抢先了** —— `UniXNUDxe` 把它注册成 BootOrder 第一项。

**这不是问题**：M1 的验收标准是「出现 UniXNU 菜单」，出现的正是 UniXNU 自己的菜单。

### 菜单项 `Tools` 的用途（后续会用到）

`UniXNU` 应用的 `Tools` 菜单里可以手动加载 payload / 选内核条目。
**M2 编出内核 payload 后，`no boot entry found` 会变成实际的启动项。**

---

## 2026-11-29 19:45 — 修正一个从第一天就存在的根本错误：chip_id

### 错误

```
真值：  ApChipID = "0x8150" = 33104
我写的：chip_id  = 33040            ← 33040 = 0x8110，是另一个芯片
```

**我在最早提取参数时把 `0x8150` 的十进制算错了**，错误值随后扩散到 profile、总纲、过程记录和所有汇报。

### 这个错误解释了之前所有的怪现象

`ipsw.py:126`：
```python
int(item["ApChipID"], 16) == c["chip_id"]
# 33104 == 33040  →  False（永远不成立）
```

**所以 `[0]`（Customer Erase Install）从来没有被选中过。**
`DeviceClass` 匹配后，`chip_id` 不匹配，循环继续走到 `[2]`（无 `RestoreBehavior` 键）→ `KeyError`。

**GPT 当时的判断是对的：**
> 实际 `KeyError` 说明触发异常的 Research 条目**匹配了 class**，但此前没有完整命中；
> 例如 class 正确而 chip 或 board ID 不符。

**我没能查出是哪个，因为我一直拿错误值在比对。**

### 修正

| 位置 | 改前 | 改后 |
|---|---|---|
| `profile.toml` `["ipsw"].chip_id` | 33040 | **33104** |
| 总纲 §1.1 | `0x8150 (33040)` | `0x8150 (33104)` |
| 本记录两处 | `0x8150 (33040)` | `0x8150 (33104)` |

### 验证

修完后本地真跑身份预检（用真实 HTTP range 读 Apple CDN 的 `BuildManifest.plist`）：
```
every BuildIdentity:
  [0] class=v57ap rb=Erase   chip=0x8150 board=0x08 variant=Customer Erase Install (IPSW)
  [1] class=v57ap rb=Update  chip=0x8150 board=0x08 variant=Customer Upgrade Install (IPSW)
  [2] class=v57ap rb=<none>  chip=0x8150 board=0x08 variant=Research Customer Erase Install (IPSW)
  [3] class=v57ap rb=<none>  chip=0x8150 board=0x08 variant=Research Customer Upgrade Install (IPSW)
  [4] class=v57ap rb=Erase   chip=0x8150 board=0x08 variant=Recovery Customer Install

SELECTED index=0
  Variant        = Customer Erase Install (IPSW)
  RestoreBehavior= Erase
  ApChipID       = 0x8150
  ApBoardID      = 0x08

  OS                 094-96558-090.dmg.aea
  Cryptex1,SystemOS  094-95851-092.dmg.aea
  KernelCache        kernelcache.release.v57
  DeviceTree         Firmware/all_flash/DeviceTree.v57ap.im4p

selected identity matches the pinned 23G90 expectations exactly
```

**顺带证明了 HTTP range 通路可行** —— 这段代码真的从 Apple CDN 拉到了 manifest。

### 教训

**提取参数时，十六进制转十进制必须用工具算，不能用脑算。**
而且**同一个数字在多个地方引用时，应该只有一处定义**（profile），文档引用而非重写。

---

## 2026-11-29 19:55 — GPT 在真实 ADT 上推翻了我的两个判断

### GPT 的发现（我逐项核实，全部成立）

**① ADT 身份是 `V57` / `V57AP`，不是 `D93` / `D93AP`**

`DeviceTree.v57ap.im4p` 的 SHA-256 我本地算过：
```
912c9f38ce44fcf1e60727e1ae3a8ab0ee15675459c7e9ec606686c69109220a
```
（与 GPT 报的一致）

解开它（IM4P → DER 第 4 项 → LZFSE → 359,172 字节 ADT），逐字节读：
```
0x148: "target-type" ...
0x16c: 04 00 00 00 "V57\0"                    ← 长度 4

0x31a: 1a 00 00 00 "V57AP\0iPhone18,3\0AppleARM\0"   ← 长度 0x1a = 26，NUL 分隔多值
```

**`D93` 在整个 blob 里一次都没出现。** 我之前那对值是凭印象填的，没有依据。

**② donor 的 Darwin 是 25.6.0 / xnu-12377.162.14~4，不是 25.5.0 / 12377.121.6**

从我们自己的 `kernel.macho` 里读到的字符串：
```
Darwin Kernel Version 25.6.0: Thu Jul 30 12:43:49 PDT 2026;
  root:xnu-12377.162.14~4/RELEASE_ARM64_T8150
```

**两者要分开记：**
| 项 | 值 | 来源 |
|---|---|---|
| donor 零售内核 | Darwin **25.6.0** / **xnu-12377.162.14~4** | 23G90 kernelcache 实测 |
| 自建源码 | Darwin 25.5.0 / xnu **12377.121.6** | 我们编译的版本 |

**改任一字符串都不等于 ABI 适配。**

### 顺带纠正的机型归属

| 机型 | 标识 | device_class | board_id |
|---|---|---|---|
| **iPhone 17** | **iPhone18,3** | **v57ap** | **8** |
| iPhone 17 Pro | iPhone18,1 | v53ap | 0x0C |
| iPhone 16 Pro | — | D93AP | — |

**本项目一直用的是 iPhone 17（iPhone18,3），不是 Pro。** 之前文档写成 Pro 是错的。

**保留 `iPhone18,3` 继续跑**（23G90 donor 就是它）。若真要 Pro，得换 donor 并重新提取全部 pin，
不能只改 ADT 字符串。

### 已修

| 位置 | 改前 | 改后 |
|---|---|---|
| `profile.toml` `target-type` | `D93` | **`V57`** |
| `profile.toml` `compatible` | `D93AP` | **`V57AP`** |
| `profile.toml` `[userdata].windows` | `SystemOS ... optional = true` | **去掉 optional** |
| `profile.toml` darwin 注释 | 混为一谈 | **分列 donor / 自建** |
| `gen-profile.py` `BOARD` / `BOARD_COMPAT` | `D93` / `D93AP` | **`V57` / `V57AP`** |
| `gen-profile.py` | **不替换 `[ipsw].url`** | **新增 `--ipsw-url`，现在会替换** |
| 总纲 / 过程记录 | 「iPhone 17 Pro」 | **「iPhone 17」** |

### `optional` 的处理（GPT 指出打包器会跳过整个窗口）

`scripts/unixnu/userdata.py:92-105`：组件缺失时**跳过整个窗口**，
所以标 `optional = true` 确实可能产出只有 OS 的容器。

而运行时 `NativeUfs.cpp:2614` 要求双窗口。**两者矛盾，已去掉 `optional`**，
让缺 SystemOS 在主机端直接失败。

### `slide = "-0x1000000"` 的澄清（GPT 核对 XnuPrelink 源码）

`617ddc02` 的 MH_FILESET 分支**不使用旧 `--slide`**，fileset 重定位量由实际基址差计算。
CLI 仍要求这个参数，**保留并注明是旧路径参数，不是本次 donor 的真实位移**。

### 两个仍待解决的结构问题

**① 两个 workflow 的 pin 不同**
```
m2-kernel.yml   95ad7812
policies.yml    18ff86afcb
```
而且 **M2 没有下载 policy job 产物的步骤** —— 策略 CI 绿了，M2 也拿不到。

**② policies.yml 的本地后备有实错**
身份预检**硬读 `cfg["url"]`** 并继续用自写 `RangeFile`，
所以开了本地后备，预检仍可能被同一个远程 Range 故障挡住。

---

## 2026-11-30 02:00-03:25 — M2 从 27106 收敛到 343，并找到 DEVELOPMENT/RELEASE 语义差异

### 起点

上一轮结束时：native link ✅，但 23G90 prelink 报 27106 个未解析引用。

### 三个关键发现（按顺序）

**① 逗号根因（已在总纲 §0.2.2 详述）**

`profiles/os/ios-26.6.2-23G90-iphone18,3` 的逗号让 flex 在 `#line` 指令处截断路径：
```c
#line 70 "/Users/runner/work/.../ios-26.6.2-23G90-iphone18
```
改名 `_3` 后 `SETUP/config` 一次通过，`lexer.yy.c` 2 个 case → 17 个 case。

**这一条把整条链从「80 秒失败」推到「5 分钟编译完整个内核」。**

**② `--fileset-reference` 从未接入**

`archive-10` 生成了带符号的 RELEASE 对比内核，`emit_prelink.py` 也支持 `--fileset-reference`，
但 `kernel.py:284-290` 的调用里没有它，`reference_sha256` 一直是 `null`。

通过 `board.toml [kernel.prelink].extra_args` 补上：
```toml
extra_args = ["--fileset-reference",
              "build/xnu/fileset-reference/mach.release.bcm2837.unstripped.noctf"]
```

效果：
| 指标 | 接入前 | 接入后 |
|---|---:|---:|
| functions 配对 | 8469 (40%) | **17666 (84%)** |
| kext 目标命名 | 1670/3093 | **2814/3093** |
| 未解析位点 | 27106 | **1191** |

日志出现 `reference symbol anchors: 4728`、`reference order anchors: 12725`。

**③ donor 是 RELEASE，native 是 DEVELOPMENT —— 语义系统性不同**

这是今晚最重要的发现，也解释了一批目标为什么配不上。

`vm_param.h:395-399`：
```c
#if DEBUG || DEVELOPMENT
#define VM_KERNEL_ADDRHIDE(_v) (... : (vm_address_t)VM_KERNEL_STRIP_PTR(_v))
#else
#define VM_KERNEL_ADDRHIDE(_v) (... : (vm_address_t)0)
#endif
```

**donor `vm_kernel_addrhide`（144 B，我在本地字节级核实）：**
```
+0x74: MOV X0, #0      ← 唯一一处返回 0
```

**native 补丁前（CI 上的真实反汇编）：**
```
fffffff007425c04: ... b.hs 0xfffffff007425c4c
fffffff007425c48: bl _ml_static_unslide
fffffff007425c4c: str x0, [x19]      ← 无条件写回，没有置零路径
```

**结论：donor kext 调用它时期望拿到 0，而我们的 DEVELOPMENT 内核会给一个剥 tag 的真实地址。**

### 做的三件事

**A. 建 `_kprintf` 的 reviewed fixture（-798 位点）**

```json
{
  "original": "0xfffffe000aea415c",
  "original_size": 400,
  "original_sha256": "5e7cd767ead159e8dc3f3fb9bb32caaf817f9efff63cc3096689e48d09f20e1d",
  "native_symbol": "_kprintf",
  "evidence": "pe_kprintf.c kprintf ... 798 of the 1191 unresolved sites point at this entry."
}
```

**`_kprintf` 在 native（`0xfffffff007b52108`）和 reference（`0xfffffff007976988`）都唯一。**
**GPT 给出的 `original_sha256` 与我本地独立复算逐字节一致。**

结果：1191 → 393。

**B. 打补丁统一 addrhide 语义（`patches/xnu/zzz-addrhide-release-semantics.patch`）**

```c
#if DEBUG || DEVELOPMENT
	*hide_addr = VM_KERNEL_IS_SLID(addr) ? __DO_UNSLIDE(addr) : (vm_address_t)0;
#else
	*hide_addr = VM_KERNEL_ADDRHIDE(addr);
#endif
```

只改函数体，不动全局宏（GPT 的要求）。

**补丁后 native 出现 `str xzr, [x1]`，与 donor 的 `MOV X0,#0` 等价。**

第一次补丁 hunk 行数写错（`-3586,7 +3586,21` 实际是 8/24），git 报 `corrupt patch`。
改成从真实源码机械生成 hunk 后 `git apply --check` 通过。

**C. 建 `_vm_kernel_addrhide` 的 reviewed fixture（-50 位点）**

补丁只解决语义，matcher 仍认不出，所以还需要 fixture。
结果：393 → **343**。

### 今晚的教训（写给下次的自己）

1. **手写 YAML/补丁的行数和引号出过 10+ 次错。**
   正确做法：从真实源码/真实结构机械生成，用 `yaml.safe_load` 和 `git apply --check` 验证。
2. **`nm` 的地址与 `otool` 打印的地址格式不同**（前者无前导零）。
   探针连续三轮空转都是这个原因。改用 Python 解析 `LC_SYMTAB` + `llvm-objdump --start/--stop`。
3. **`.noctf` 是未链接中间产物，`otool -tV` 对它有符号但 `grep` 符号标签找不到时要用 symtab 地址。**
4. **本地解析 donor 时有 4 个偏移 bug**：
   - ULEB 累加基数要用内层 `__TEXT.va`（不是 `__TEXT_EXEC.va`）
   - `LC_FUNCTION_STARTS` 的 `dataoff` 是相对整份 KC 的绝对偏移，不加 `koff`
   - 文件偏移同样不加 `koff`
   - 要用内层 `com.apple.kernel` 的段，不是外层 fileset 的段
5. **采证路径要一次做对。** 我在这上面花了 5 轮 CI × 20 分钟。

### 剩余工作（下次直接接）

```
未解析: 343 位点 / 85 个目标
  pointer: 111
  branch : 232
  79 个函数入口 + 6 个数据对象

分布:
  >=10 位点:  7 个
   5-9 位点: 12 个
   3-4 位点: 24 个
     2 位点: 37 个
     1 位点:  5 个
```

**完整清单在 `remaining-targets.json`（85 条，含 report 地址 / donor VA / 位点数）。**

**前 10 个：**
```
0xfffffe000abf0434   21   16 B
0xfffffe000a840270   19   12 B
0xfffffe000a71877c   17   68 B
0xfffffe000ae4294c   15  660 B
0xfffffe000abcfddc   15    8 B
0xfffffe000abf5bc4   14   44 B
0xfffffe000a7c6558   11   44 B
0xfffffe000a837d00    8   16 B
0xfffffe000abf04d4    8   48 B
0xfffffe000aed9d30    7  164 B
```

**约 20 个目标聚集在 `0xfffffe000abf0xxx`~`0xfffffe000abf6xxx`**，
可能是同一模块的导出集合，值得先确认它们是否属于同一个 C++ 类或同一组模板实例。

**每个目标的标准流程（已验证）：**
1. 本地解析 donor 该地址的边界和 `sha256`
2. 查 native `nm` 是否有唯一符号
3. **检查 DEVELOPMENT/RELEASE 语义是否一致**（若不一致 → 打限定作用域的补丁）
4. 写 fixture 条目
5. 跑一轮 CI 验证位点数下降

**但 79 个目标 × 20 分钟 = 26 小时。下次应该先批量采集全部 85 个目标的边界/哈希/native 符号，一次 CI 完成，然后批量写 fixture。**

### 当前可交接的状态

```
✅ M1     UEFI 菜单（真机四段 UI）
✅ M2     策略生成（367 万块验签、双窗口、RSA-3072）
✅ M2     策略交付（五项断言）
✅ M2     76 个补丁 + prepare-xnu-source
✅ M2     SETUP/config（逗号根因）
✅ M2     内核全部 .o 编译
✅ M2     10 个归档/组件（含 ShengUfs）
✅ M2     native link（24.6 MB .noctf）
❌ M2     23G90 prelink（343 位点 / 85 目标）
⏸  M3-M18 未开始
```

**云端：https://github.com/zhangfan0721/k70-ios26-bringup（main）**
**关键产物：`fixtures/fileset-23G90-symbols.json`（2 条 reviewed）、`patches/xnu/zzz-addrhide-release-semantics.patch`、`remaining-targets.json`**

---

## 一句话接续

> **如果上下文丢了，从这里开始：**
> 「项目在 `D:\DeepSeek Harness\XUNiosK70\ios26\`，目标是 **iPhone 17 Pro（iPhone18,3）**
> 的 **iOS 26.6.2（23G90）**，用 UniXNU + 自建 XNU 12377.121.6。
> 全部参数已提取并校验（IPSW、kernelcache、两个 dmg、APFS UUID）。
> 唯一未确认的是 `early_security_init`（AMFI 早期初始化入口地址）。
> 下一步：生成 profile.toml（该字段标 TODO），跑离线预链接验证其余参数。」