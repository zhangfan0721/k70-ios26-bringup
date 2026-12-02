# K70 · iOS 26 项目总纲

> **本文件的用途**：项目主记录。按「模板 A」建立，随进度更新。
> 上下文被压缩后，从这里读起就能接上。
>
> **建立时间**：2026-11-29 02:30 (Asia/Shanghai)
> **状态（2026-12-03 02:09 更新，Asia/Shanghai）**：官方第 5 阶段「内核入口」。V102 真机照片及视频确认两条新绿色诊断带：原生 ISB 后 `SCTLR_EL1.M=1`，实际 x30 高 VA 的 `AT S1E1R` 查询返回 `PAR_EL1.F=0`。这证明此次启动开启 MMU 并在 ISB 后继续执行，且该地址的 EL1 读翻译未报错；高 VA 实际取指、`RET` 到达 `_arm_init`、`arm_vm_init` 及 M2-full 仍待证。[录像判读](<evidence/mmu-local-20261202/VIDEO-REVIEW.md>)。

---

## 0. 项目目标与完整路线

### 0.1 终极目标

**在 Redmi K70（vermeer, SM8550）上完整运行 iOS 26，并保持 Android 可用（双系统）。**

这不是「跑到某个点就停」，而是把整条路走完。下面按**里程碑**排列，
每个里程碑都有自己的验收标准；**没有哪个是「本轮不做」**，只有「还没轮到」。

### 0.2 里程碑阶梯（全部在范围内）

| # | 里程碑 | 验收标准 | 依赖 |
|---|---|---|---|
| **M1** ✅ | UEFI 菜单 | 屏幕上出现 UniXNU 菜单；`boot.img` 的主机侧读回校验通过 | 已完成 2026-11-29 |
| **M2** | 内核启动 | XNU 日志滚动，页粒度确认 | M1 |
| **M3** | 存储识别 | 控制器/LUN 可读、GPT 匹配、清单可读 | M2 |
| **M4** | 根盘发布 | **发布所需**的检查通过（窗口/策略/块按读验证），介质按 UUID 发布 | M3 |
| **M5a** | **挂载** | XNU 按根匹配条件选中正确 IOMedia，APFS **挂载成功** | M4 |
| **M5b** | **根认证** | 根卷**认证接受**（与 M5a 是两个不同结果）| M5a |
| **M6** | **PID 1** | `launchd` 进 EL0 并保持运行，**至少一个子进程完成映像激活与用户态执行** | M5b |
| **M7** | 主屏 | `backboardd` + SpringBoard 稳定运行，能交互开系统应用，冷启动复现两次（**需要最小版 M8/M9/M10 已可用**）| M6 |
| **M8** | 显示合成（完整化）| 帧缓冲路径下的完整 UI 刷新 | M7 |
| **M9** | 输入（完整化）| 触摸 + 电源/音量键 | M7 |
| **M10** | Data 卷（完整化）| 可写 `/private/var` 布局，服务能持久化状态（**最小可写 Data 可能早于 M6**）| M7 |
| **M11** | GPU 加速 | Adreno 740 通过 Metal→Vulkan→Turnip 出帧 | M8 |
| **M12** | Wi-Fi | WCN 系列固件 + 驱动，能扫能连 | M7 |
| **M13** | 蓝牙 | HCI 就绪，能配对 | M7 |
| **M14** | 音频 | 扬声器 + 麦克风 | M7 |
| **M15** | 相机 | 至少主摄能出图 | M7 |
| **M16** | 基带 | 能识别 SIM。基带固件、传输链路、CommCenter 接口、运营商能力是**独立工作项**，逐项验收 | M7 |
| **M17** | 日常可用 | 连续使用不崩，续航可接受 | M11–M16 |
| **M18** | 双系统切换 | 开机菜单可选 Android / iOS，互不破坏。**写入隔离与可回滚从首次接 UFS 起就是验收条件** | M7 |
### 0.2.1 M2 实际进度（2026-11-30 03:20 结账）

**一句话：native link PASS；23G90 strict prelink FAIL，343 个未解析位点（85 个目标）。**

| 环节 | 状态 | 证据 |
|---|---|---|
| 策略生成（23G90 owner policies）| ✅ | 367 万块 C verifier 全验签；双窗口；RSA-3072；544 B 头 + 395 B 锚点 |
| 策略交付到 M2 | ✅ | `gh run download` + UUID/哈希/块数/锚点/头摘要五项断言全绿 |
| 76 个 XNU 补丁 | ✅ | 全部按序应用 |
| `prepare-xnu-source.py` | ✅ | Restored 5 omitted public headers |
| 宿主工具链（SETUP/config）| ✅ | 见 §0.2.2 的逗号根因 |
| 内核全部 `.o` 编译 | ✅ | bsd / iokit / osfmk / libkern 全编完 |
| 10 个归档 / 组件 | ✅ | corecrypto×2、ArmDTPlatform、ArmCpu、libpthread、AppleKeyStoreState、VirtioMmioBlock、**ShengUfs**、RamBlock、fileset-reference |
| native link | ✅ | `mach.development.bcm2837.unstripped.noctf`，24.6 MB |
| 23G90 prelink | ❌ **343 位点** | 111 pointer + 232 branch，85 个目标（79 函数 + 6 数据）|

**收敛轨迹：**
```
27106  未接入 --fileset-reference
 1191  接入 reference（-96%）
  393  + reviewed fixture: _kprintf（-798 位点）
  343  + 补丁统一语义 & reviewed fixture: _vm_kernel_addrhide（-50 位点）
```

### 0.2.2 两个根因（都已修，都值得记住）

**① profile 目录名的逗号（`ios-26.6.2-23G90-iphone18,3`）**

flex 生成动作块的 `#line` 指令时把路径写进 C 源，**在逗号处截断**：
```c
#line 70 "/Users/runner/work/.../out/vermeer/ios-26.6.2-23G90-iphone18
              ↑ 引号未闭合，20 个连锁 "function definition is not allowed here"
```
**改成 `ios-26.6.2-23G90-iphone18_3` 后 `SETUP/config` 一次通过。**
**`lexer.yy.c` 从 44,201 B / 2 个 case 变成 51,943 B / 17 个 case。**

**② `--fileset-reference` 从未被传入**

`archive-10-build-fileset-release-reference` 生成了带符号的对比内核，
但 `emit_prelink.py` 的调用里没有 `--fileset-reference`，`reference_sha256` 一直是 `null`。

**在 `board.toml [kernel.prelink].extra_args` 补上后：**
```
functions 配对      8469 → 17666  (40% → 84%)
kext 目标命名       1670/3093 → 2814/3093
未解析位点          27106 → 1191
map 里出现          reference symbol anchors: 4728
```

### 0.2.3 reviewed fixture 方法论（已验证）

**`fileset_match.py:327` 只加载 `kits/XnuPrelink/fixtures/fileset-*-symbols.json` 中
`inputs.kernelcache_sha256` 与 `entry` 精确匹配的记录。**

**每条记录需要：**
```json
{
  "original": "0xfffffe000aea415c",
  "original_size": 400,
  "original_sha256": "5e7cd767...",   // 函数字节哈希，防篡改
  "native_symbol": "_kprintf",         // 必须在 native 唯一
  "evidence": "..."                    // 反汇编对照 + 源码行号
}
```

**`anchor_reviewed()` 会校验 `original_sha256`，不符就 `ValueError`。**

**已建两条（`fixtures/fileset-23G90-symbols.json`）：**

| 目标 | 位点 | 手段 |
|---|---:|---|
| `_kprintf` | 798 | fixture（两侧行为本就一致）|
| `_vm_kernel_addrhide` | 50 | **补丁统一语义 + fixture** |

### 0.2.4 donor 与 native 的语义差异（重要发现）

**23G90 零售 kernelcache 是 RELEASE；我们的 native 是 DEVELOPMENT。**

`osfmk/mach/vm_param.h:395-399`：
```c
#if DEBUG || DEVELOPMENT
#define VM_KERNEL_ADDRHIDE(_v) (VM_KERNEL_IS_SLID(_v) ? __DO_UNSLIDE(_v) : (vm_address_t)VM_KERNEL_STRIP_PTR(_v))
#else
#define VM_KERNEL_ADDRHIDE(_v) (VM_KERNEL_IS_SLID(_v) ? __DO_UNSLIDE(_v) : (vm_address_t)0)
#endif
```

**donor 的 `vm_kernel_addrhide` 反汇编（144 B）：**
```asm
+0x74: MOV X0, #0        ← 非 slid 地址返回 0（RELEASE 语义）
```

**native 补丁前：**
```asm
fffffff007425c4c: str x0, [x19]   ← 无条件写回（bfxil 或 unslide 的结果）
```
**没有置零路径 —— donor kext 会读到非 NULL，而契约要求 0。**

**补丁 `patches/xnu/zzz-addrhide-release-semantics.patch` 只改这一个函数体：**
```c
#if DEBUG || DEVELOPMENT
	*hide_addr = VM_KERNEL_IS_SLID(addr) ? __DO_UNSLIDE(addr) : (vm_address_t)0;
#else
	*hide_addr = VM_KERNEL_ADDRHIDE(addr);
#endif
```
**补丁后 native 出现 `str xzr, [x1]`，与 donor 的 `MOV X0,#0` 等价。**

**`functions_native: 51396` vs `functions_original: 21134` —— DEVELOPMENT 比 RELEASE 多 3 万个函数（断言、调试、测试代码）。这个差异是系统性的，后续每个 reviewed 目标都要检查语义。**

### 0.2.8 根因定案 — BdsDxe Windows 兼容 PE 扫描（2026-11-30 16:45）

**经过 14 轮取证，故障根因已由 GPT 实物解包 + 反汇编定案。**

**直接从 boot-v10.img（SHA 2922e31d）的 FV 解出的证据：**
```
故障 PE = BdsDxe, FFS GUID 6d33944a-ec75-4855-a54d-809c75241f6c, PE SHA ff664b63
SizeOfImage = 0x5C000, 加载基址 0xC6924000

RVA 0x3f48: blr x8                    (调用四参分配例程)
RVA 0x3f4c: tbnz x0,#63,0x41b0        (检查 EFI_STATUS) ← LR
RVA 0x3fd8: ldrh w9,[x19]             (故障指令)       ← ELR
RVA 0x3fdc: cmp w9,w26                (w26=0x5a4d "MZ" PE 魔数)
RVA 0x56f98: 字串 "winload.sys"        (Windows 引导加载器!)，另比对 ".text"
```

**根因链：**
```
1. BdsDxe 有一段 Windows 兼容 PE 扫描逻辑（找 winload.sys 的 export name）
2. 它在 XNU 启动路径上分配一块内存（0xE6804000，处于 DRAM gap 段）
3. 然后回头扫这块内存的 PE 头（读 MZ = 0x5a4d）
4. 该地址读回 Synchronous External Abort → 无 backing
5. MemoryMapLib 把 [0xE671D000,0xFF800000) 声明为 SYS_MEM/WRITE_BACK，实际不可读 → 矛盾
```

**为什么 14 轮标记全在 DarwinBoot 内却都能通过：**
**fault 发生在 BdsDxe 层，早于且独立于 DarwinBoot —— 那些标记根本不覆盖故障路径。**

**修复方向（明确，不再加标记）：**
```
① 让 vermeer 的 XNU 路径不注册 Windows-only 扫描兼容功能
   （编译配置隔离，保留通用分配、Secure Boot、认证、内存保护）
② 验证同一 FAT 过 ALLOC / COPY / HANDOFF
③ 不扩大/删除整个 DRAM gap（那是板级声明，不是根因）
```

**关键教训：外部 abort on read + FAR 落在"声明 SYS_MEM 却无 backing"的区间，
根因是软件扫了一个不该扫的地址，不是页表/内存声明本身错。**

### 0.2.9 ★ M2 内核执行闭环达成（2026-12-01 12:50）

**一句话：自建 XNU 内核已在 K70 上真实执行 —— 每一步都有像素级证据。**

#### 完整执行链（每步独立可证）

| # | 环节 | 证据 | 版本 |
|---|---|---|---|
| 1 | 内核字节正确拷贝到内存 | 读回 EntryPa=0x1400001e、cave=0xf9401401，双绿块 | V12 |
| 2 | cache 维护（CIVAC）完成 | 黄条 | V13 |
| 3 | x1 入口地址正确 | x1 == pa+0x52d488，绿块 | V14 |
| 4 | MMU 关闭后 CPU 继续执行 | 顶部青色线 y 22-24（屏幕 4.6-5.0%）| **V25** |
| 5 | `br x1` 成功 | 后续 cave 执行 | **V25** |
| 6 | XNU `__start` 执行 | 同上 | **V25** |
| 7 | stage-1 cave 执行 | 品红矩形 y 133-245（屏幕 27.7-51.0%），与代码 [size/4,size/2) 精确吻合 | **V25** |
| 8 | 私有寄存器 x14/x15/w17 送达 | cave 正确使用三者画色 | V25 |
| 9 | MMU-off 后 framebuffer 写入正常 | 所有色块 | 全部 |

#### 根因：SCTLR_EL1 的 C/I 位不能一起清

```asm
// ❌ V24（失败）：CPU 停止，什么都画不出
bic x4, x4, #1       // M: MMU
bic x4, x4, #4       // C: data cache    ← 不能清
bic x4, x4, #0x1000  // I: instruction cache ← 不能清

// ✅ V25（成功）：全部正常
bic x4, x4, #1       // 只清 M
```

**这是从 fuxi 的 Entry.S 抄代码时多清了 C/I 两位，属自引入 bug。**
之前所有「无蓝条」「无异常色」「cave 不执行」的困惑，根源都是它。

#### 诊断方法论（已验证，可复用）

**用颜色编码代替读屏文字。** 手机屏幕摩尔纹严重，hex 值读不出来；但大色块的颜色可以
用 ffmpeg 取平均 RGB 精确判定。关键原则：

1. **一轮只验证一个边界** —— 多层色带会互相覆盖，导致误判（V12/V13/V17/V18 叠在一起时曾误读）
2. **色块位置必须能从代码精确算出** —— 按 `rowBytes`/`height` 换算逻辑行，再映射到照片像素
3. **判读前先做像素级测量** —— `ffmpeg -vf "crop=...,scale=1:1"` 取平均色，不靠肉眼
4. **注意屏幕边缘遮挡** —— 钢化膜会挡住最顶部几行；本次青色线仅占 4.6-5.0% 高度，一开始被膜挡住
5. **正对照必要时做** —— `udf #0` 可验证异常捕获路径本身是否可用

#### 已撤回的错误结论（记录以免重蹈）

- ❌「cave 已画红块」（V19/V20）→ 实为 V12 的 cave 读回判定变红（cave 字节已改，读回值不匹配）
- ❌「boot_args 读取中止」（V20）→ 坐标映射算错，青块位置根本没采样到
- ❌「MMU-off 后高地址不可取指」→ 已被 V25 证伪（cave 在 0x880531500 正常执行）
- ❌「handler 不可取指」→ 未证实；V22 正对照因色块位置太靠边缘（仅 11 行扫描线）无法判定

---
### 0.2.6 首次真机启动（2026-11-30 11:10）

**`fastboot boot boot-64mi.img`（65.66 MiB）→ 启动链全通 → XNU `__start` 执行 → SystemException**

**屏幕时间线（视频逐帧）：**

| 时间 | 画面 |
|---|---|
| 0s | 小米 fastboot 兔子 |
| 2s | UniXNU 菜单 + **"UniXNU / xnu" 条目**（不再是 no boot entry）|
| 4s | 倒计时 "Booting UniXNU in 2s" |
| ~6s | "in 1s" + **红字 `Synchronous Exception at 0xfffffff0075315c0`** |

**`Synchronous Exception at 0x%llx` 来自 UEFI 固件的 SEC 异常处理器**
（Mu Basecore `ArmPlatformPkg/Sec/AArch64/ArchSec.c:29`），打印的是 **ELR**（`Exception.S:21` 的 `mrs x1, elr_el1`）。**

**ELR = `0xfffffff0075315c0` = `__start` + 0x138 = padding 区域（已核实文件该处全零 → UDF #0）。**

**含义：CPU 执行了 padding 里的全零字节，而不是 `__start` 的 `b _start_first_cpu`。**

**三个候选原因（GPT 审查中）：**
a) 加载偏移错 —— CPU 执行的字节不是我们以为的 `__start`
b) icache 残留
c) `DarwinEnter` 关 MMU 后 PC 仍在虚拟地址上取指，fault 后落到 padding

### 0.2.7 真机交付物（2026-11-30）

| 文件 | 大小 | 说明 |
|---|---:|---|
| `boot-64mi.img` | 68,845,568 | ANDROID! v0，kernel 1,730,611 @ 0x8000，ramdisk 64 MiB @ 0x1000000 |
| `kernel.macho` | 24,621,192 | MH_EXECUTE，LC_UNIXTHREAD PC=0xfffffff007531488（`__start`）|
| `SILICIUM_UEFI.fd` | 3,145,728 | sha256 `be8239b8…`，**与 M1 真机固件逐字节一致** |
| `BootShim.bin` | 192 | text_offset=0xa7100000，image_size=0x3000c0 |
| `root-policies.bin` | 1,152 | VROOTB01，从签名头拼装（不依赖归档编译）|

### 0.2.5 剩余 343 位点的完整清单

**已存 `remaining-targets.json`（85 个目标的 report 地址、donor VA、位点数）。**

**按位点分组：**
```
>=10 位点:  7 个目标
 5-9 位点: 12 个目标
 3-4 位点: 24 个目标
   2 位点: 37 个目标
   1 位点:  5 个目标
```

**前 10 个（占 39%）：**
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

**约 20 个目标聚集在 `0xfffffe000abf0xxx`~`0xfffffe000abf6xxx`** —— 可能是同一模块的导出集合。


**关于 M5 的拆分**：同机型记录里出现过「已经挂上，随后 `rootvp not authenticated`」，
那是 **M5a 通过、M5b 未通过**。合并成一个里程碑会把这两件事记混。

**关于 M4 的措辞**：块校验是按读执行的，不应写成「已校验整个分区」。

**关于 M16**：当前没有证据把 SEP 定为主阻塞点，所以不预先归因。
### 0.3 当前所处的里程碑

```
已完成：M1（UEFI 菜单）；XNU 入口执行与开启 MMU 前探针可达。
现在：官方第 5 阶段「内核入口」，M2-full 未完成。
待证：MSR SCTLR_EL1 → 原生 ISB 后的活性、bootstrap 映射和平台专家等阶段 5 验收。
已测：V99 off-5/off-15/off-5/on-5 四轮；off-5 录像见约 4.76 秒条带保持。
接续：V100/V101 调用前/后试验及录像已核对；下一步为 MMU M 位与高 VA 翻译的直接状态观测，尚未构建，不再重复延迟档位。
后续：阶段 6 存储与根卷、阶段 7 用户态，均未在本轮推进。
```

**M2 达成证据**（2026-12-01 12:50，`boot-V25.img` sha256 `978c92b9...`）：

| 项 | 值 |
|---|---|
| 内核 | 24.6 MB `kernel.macho`（MH_EXECUTE，`--skip-prelink`）|
| 打包 | `boot.img` 65.66 MiB（`size_mib=64`）|
| 加载窗口 | `pa=0x880004000`，`owned=0x10000000`（256 MiB）|
| 入口 | `entry=0x880531488`（= pa + 0x52d488）|
| 执行证据 | cave 覆写 `[size/4,size/2)` 的品红矩形，位置与代码精确吻合 |
| MMU 切换 | `SCTLR_EL1` **只清 M 位**（清 C/I 会导致 CPU 停止 —— 见 §0.2.9）|

**M1 的完成证据**（2026-11-29）：

| 项 | 值 |
|---|---|
| `boot.img` | 1,736,704 字节 |
| sha256 | `2a15c204a76ad703b1aea53f38da064e6c87a03ef22c34e33a46dd53ef41cc55` |
| 固件卷 | 3,145,728 字节（`0x300000`）|
| 屏幕 | 四段：`Project Silicium` → BdsDxe 蓝底菜单 → UniXNU 图形菜单（`0.1.0`）→ **红米 K70 中文启动器** |
| 菜单项 | Return to firmware / Restart / Power off / Tools |
| 状态行 | `drivers 0 loaded / 0 failed    kits 0    acpi 0` |
| 提示 | `no boot entry found`（红字，**预期**：本轮只打固件，未放内核 payload）|

**M1 一次性验证的环节**：ABL 接受 `fastboot boot` → BootShim 搬运 FD 到 `0xA7100000` →
SEC（打过 DebugLib 补丁的那一环）→ PEI → DXE → BDS → `splash_region` 生效（面板未断电）→
帧缓冲输出（文字清晰、无花屏）。

**额外收益**：显示通路可用，这是 M7（主屏）、M8（显示合成）的前置验证。

### 0.4 关于「先做到哪里」的说法

**里程碑是排序，不是缩小范围。** 之所以按 M1→M18 排，是因为：

1. 后面的里程碑**需要**前面的产物（没有内核就谈不上挂根）
2. 每一步都能独立验收，失败时能精确定位到一层
3. 顺序执行不等于放弃后面的项 —— 每一项都在表里

**如果某个里程碑被证明在当前硬件上不可行**（比如基带受 SEP 限制），
会在表里明确标注原因和证据，而不是从大纲里删掉。

## 1. 固定参数（查一次就够）

### 1.1 目标系统（已锁定）

```toml
profile      = "ios-26.6.2-23G90-iphone18,3"   # 要自己造，UniXNU 官方只有 iPad 版
xnu_version  = "12377.121.6"
xnu_revision = "ac9718fb1af618d5ce8678d0dc6e8a58f252216f"
arch         = "arm64e"
# 两个不同的东西：
#   donor（23G90 零售 kernelcache，实测）: Darwin 25.6.0 / xnu-12377.162.14~4/RELEASE_ARM64_T8150
#   自建源码（我们要编的）:              xnu 12377.121.6, Darwin 25.5.0
# 预链接把我们的内核与 donor 的 kext 配对，两者都重要；改任一版本字符串都不等于 ABI 适配。
darwin       = "25.5.0"
product      = "iPhone18,3"        # iPhone 17
device_class = "v57ap"             # iPhone 17（不是 Pro：Pro 是 iPhone18,1 / v53ap）
chip_id      = 0x8150  (33104)   ← 注意：0x8150 十进制是 33104，不是 33040
board_id     = 0x08    (8)
security_domain = 0x01
```

**ADT 身份（从 donor 的 `DeviceTree.v57ap.im4p` 实测，sha256 `912c9f38...`）：**

```
/target-type   = "V57"                                    (4 字节，NUL 结尾)
/compatible    = "V57AP\0iPhone18,3\0AppleARM\0"          (NUL 分隔多值，标量取首项)
/model         = "iPhone18,3"
```

**该 blob 里不存在 `D93` 或任何 `D93AP`。** 之前的 `D93/D93AP` 是未经验证的猜测，已修正。

| 机型 | 标识 | device_class | board_id |
|---|---|---|---|
| iPhone 17 | iPhone18,3 | v57ap | 8 |
| iPhone 17 Pro | **iPhone18,1** | **v53ap** | **0x0C** |
| iPhone 16 Pro | D93AP | — | — |

**本项目用的是 iPhone 17（iPhone18,3）。**

**这是 iPhone 用户态，不是 iPad。**

### 1.2 IPSW（已下载并校验）

```
url   = https://updates.cdn-apple.com/2026SummerFCS/c2f9fa07-0acc-4038-99f4-d7a4b1ac9c06/
        iPhone18,3_26.6.2_23G90_Restore.ipsw
bytes = 11,481,186,987
sha256= df5557bbfb2461e77b85dc7bef660af40e431d27e9750087850852d6890e8a3a
```

### 1.3 内核 prelink 参数

```toml
kernelcache_path   = "kernelcache.release.v57"
kernelcache_size   = 22,036,069          # IM4P 包装后的字节数
kernelcache_sha384 = "0b5988ef0e2042b45b07114b2d3ea9309e4b0aa8045ba917c5d4914f242dddc2bc86232bd4b16e2420e5684292042886"
  # 已实测，与 BuildManifest 的 Digest 完全一致

# 解开后
unwrapped_size  = 72,712,192     # 69.3 MB Mach-O
unwrapped_magic = 0xcffaedfe     # MH_FILESET (filetype=12)
```

**kernelcache 的段布局（解开后实测）：**

```
__TEXT            vmaddr=0xfffffe0007004000  vmsize=0x8000
__PRELINK_TEXT    vmaddr=0xfffffe000700c000  vmsize=0xc70000
__DATA_CONST      vmaddr=0xfffffe0007c7c000  vmsize=0x624000
__DATA_SPTM       vmaddr=0xfffffe00082a0000  vmsize=0x3c000
__TEXT_EXEC       vmaddr=0xfffffe00082dc000  vmsize=0x2c1c000
__TEXT_BOOT_EXEC  vmaddr=0xfffffe000aef8000  vmsize=0x8000
__PRELINK_INFO    vmaddr=0xfffffe000af00000  vmsize=0x278000
__DATA            vmaddr=0xfffffe000b178000  vmsize=0x324000
__LINKEDIT        vmaddr=0xfffffe000b49c000  vmsize=0xc0000
```

**`__PRELINK_INFO` 里解析出 316 个 kext**（文件偏移 0x3efc08e，去掉 0x00 填充后可 plistlib 解析）。

**5 个带 `AppleSecurityExtension = true` 的 kext：**

| kext | _PrelinkExecutableLoadAddr |
|---|---|
| com.apple.security.AKSAnalytics | 0xfffffe0007124c10 |
| com.apple.security.AppleImage4 | 0xfffffe0007491150 |
| **com.apple.driver.AppleMobileFileIntegrity** | **0xfffffe0007570420** |
| com.apple.kext.CoreTrust | 0xfffffe000779f6c0 |
| com.apple.security.sandbox | 0xfffffe0007a26d50 |

**AMFI 详情：**

```
_PrelinkExecutableLoadAddr = 0xfffffe0007570420   (在 __PRELINK_TEXT 内)
_PrelinkExecutableSize     = 0xd675
DTPlatformVersion          = 26.6.1
MinimumOSVersion           = 26.6
```

### 1.3.1 三个不同的摘要（最容易填错的地方）

**同一个 kernelcache，在三个处理阶段有三个不同的摘要。填错会直接阻塞预链接。**

| 阶段 | 对象 | 字节 | 摘要 |
|---|---|---|---|
| ① IPSW 里的组件 | `kernelcache.release.v57`（IM4P）| 22,036,069 | SHA-256 `ca27ef86c6153f2dc1639fbdb7713ae3fef66b90f8466ac73fa4f6c6a4ce1da7` |
| ② BuildManifest | `Digest` 字段 | — | **SHA-384** `0b5988ef0e2042b45b07114b2d3ea9309e4b0aa8045ba917c5d4914f242dddc2bc86232bd4b16e2420e5684292042886` |
| ③ **解压后的 Mach-O** | **`kernelcache.decompressed`** | **72,712,192** | **SHA-256 `a17cd978b8c20c5a1099d2bbd5a142e5cbc80f36fc85a6676d4b7fa9ea7d6165`** |

**`["kernel"."prelink"] kernelcache_sha256` 填的是第 ③ 个。**

**代码依据**（`UniXNU/scripts/unixnu/ipsw.py:388`）：
```python
def kernelcache(ctx, source):
    """The decompressed arm64 kernelcache Mach-O of the IPSW, in out/ipsw (checked against the board pin)."""
    out = source.cache / "kernelcache.decompressed"
    pin = spec.get("kernelcache_sha256")
    if out.is_file() and (pin is None or sha256_file(out) == pin):
        return out
```

以及 `scripts/unixnu/kernel.py:362`：
```python
wanted = spec.get("kernelcache_sha256")
if wanted and sha256_file(cache) != wanted:
    raise Error(f"{cache} does not match the kernelcache this board was qualified against")
```

**解包链**（同一文件里）：
```
im4p_payload()        → DER 第 4 项（LZFSE 压缩载荷）
lzfse -decode         → 解压
如果 fat              → 挑出 cputype 0x0100000c 的 arm64 slice
校验头部              → 必须 0xcffaedfe（64 位小端 Mach-O）
写 kernelcache.decompressed
校验 pin              → sha256_file(out) == kernelcache_sha256
```

**已实测复现**（本地严格按上述流程重解一遍）：
```
IM4P bytes      : 22,036,069
payload bytes   : 22,035,685   magic 62767832 ("bvx2" = LZFSE)
decompressed    : 72,712,192
magic           : cffaedfe    (单架构 arm64，非 fat)
sha256          : a17cd978b8c20c5a1099d2bbd5a142e5cbc80f36fc85a6676d4b7fa9ea7d6165
byte-identical  : 与独立实现的 unwrap-kc.py 输出完全相同
```

**生成器已修**（`scripts/gen-profile.py`）：
- 必须显式传 `--unwrapped-kernelcache PATH`
- 不传就报错退出，并说明 `Digest` 是 384 位、属于另一个阶段
- **不再可能**把 manifest Digest 写进这个字段

**待解决：`early_security_init` 的确切地址**

- 23F84 profile 用 `com.apple.driver.AppleMobileFileIntegrity=0xfffffe0008f13c80`
- 该地址落在 `__TEXT_EXEC` 区间（0x82dc000..0xaf88000）
- 而 `_PrelinkExecutableLoadAddr` 是 `__PRELINK_TEXT` 的基址
- **说明 `early_security_init` 指向 `__TEXT_EXEC` 里的具体函数（文档说是 `__realmain` trampoline），不是 kext 加载基址**
- 下一步：从 AMFI 的 `__TEXT_EXEC` 段里定位 `__realmain`
### 1.4 根分区（已解密并校验）

```toml
[OS]
volume_name   = "LuckG23G90.V57OS"
volume_uuid   = "8B502F54-95FA-40D0-B5CC-2CEFA737DFD0"
container_uuid= "E28E7FB5-863C-4A96-A2DC-079FA23C1C46"
bytes         = 9,758,048,256
sha256        = "6fd8b6cfea6cdca8b3ef6e6e5847cd12f7a301207cd8c31b1877600d3dfcb2e7"
sha384        = "e606feed815c06ce7c14648f640107f035d7c6b35b5b7b2ad309f3652a9deae20466c18057fcb29bea8b61afd2b72b08"
  ↑ sha384 与 BuildManifest Digest 一致（已校验）
files / dirs  = 215,818 / 232,092

[SystemOS]
volume_name   = "LuckG23G90.V57SystemCryptex"
volume_uuid   = "FD6A9957-3B99-47DB-952F-93A5416D29BF"
container_uuid= "E4B01793-9136-4C44-A02B-A92268BE992A"
bytes         = 5,261,754,368
sha256        = "48f22bc4e265db11d42f5604f36e77cbac94b5ab372ecf9dceb88079a1aa346d"
sha384        = "a1046f5c886b812f62ae1331ba16fc87bc2a393ad400fa819a86bd6aa35c30058990037480b803c9032ebfe135578668"
  ↑ sha384 与 BuildManifest Digest 一致（已校验）

[AppOS]
bytes = 14,680,064
path  = 094-96441-094.dmg（未加密）

**容器总长** = 4096 (头) + 9,758,048,256 + 5,261,754,368 = 15,019,806,720 字节（约 14 GiB）
**⚠️ `optional` 的语义（2026-11-29 查证，已按结论改配置）**

**打包器**（`scripts/unixnu/userdata.py:92-105`）在找不到该 IPSW 组件时**会跳过整个窗口**，
所以标 `optional = true` 确实可能产出只有 OS 的容器。

**而运行时**（`drivers/ShengUfs/NativeUfs.cpp:2614`）要求双窗口：
```cpp
if (!ufsBuildRootPlan(names, layout->windows, gPublicationPlan)) {
    rootDiagnosticFailure("root windows require distinct OS and SystemOS");
```

**两者矛盾。** 对当前要求双窗口的板级路径，**已去掉 `optional = true`**，
让缺 SystemOS 在主机端直接失败，而不是产出一个装到手机上才炸的容器。

**现在的写法：**
```toml
windows = [{ name = "OS", component = "OS" },
           { name = "SystemOS", component = "Cryptex1,SystemOS" }]
```

### 1.4.1 解密方法（已验证可行）

**IPSW 里的 `OS.dmg` 和 `SystemOS.dmg` 是 `.aea` 加密的，Windows/WSL 下解密的完整方案：**

```bash
# ① 取 archive key（向苹果 wkms 服务器做 HPKE 解密）
python3 aea-key.py ipsw-out/094-96558-090.dmg.aea      # → base64 key

# ② 解密（需要 LZFSE）
apt-get download liblzfse1 && dpkg-deb -x liblzfse1_*.deb liblzfse-local
export AEA_LZFSE_LIB="$PWD/liblzfse-local/usr/lib/x86_64-linux-gnu/liblzfse.so.1"
python3 aea.py ipsw-out/094-96558-090.dmg.aea ipsw-out/os.dmg
```

**关键点**：
- `aea-key.py` 从 dmg 头读 `wkms-public.apple.com` URL → 取 PEM 私钥 → HPKE(P-256, AES-256-GCM) 解出 key
- `aea.py` 用 HKDF-SHA256 派生 + AES-256-CTR 解密 + LZFSE 解压
- **BuildManifest 的 `Digest` 是解密后 dmg 的 SHA384，不是 `.aea` 的**

### 1.4.2 读取 APFS 卷 UUID 的方法

**不需要自己实现 APFS omap 遍历，用 7z 就行：**

```bash
7z l ipsw-out/os.dmg | head -30
# 输出里直接有 vol_uuid / volume_name / num_files / fs_alloc_count
```

### 1.5 设备实测（2026-11-29）

```
CPU Features   = ... paca pacg bti      (支持 arm64e / PAC)
CPU part       = 0xd46 (Cortex-X3) / 0xd4d (Cortex-A715)
核心           = 8 (1x3.19 + 3x2.80 + 2x2.80 + 2x2.02 GHz)
RAM            = 11.46 GB
Android 内核   = 5.15.194, CONFIG_ARM64_4K_PAGES=y
unixnu 分区    = /dev/block/sda30, 32 GB, partition-type: raw
userdata       = /dev/block/by-name/userdata -> sda29
                 first_lba=2570304 last_lba=115933951 lba_bytes=4096
boot 分区      = 192 MB (0xC000000)
adb root       = 可用
fastboot       = 可用（boot / flash / -S 分片都已验证）
max-download-size = 768 MB
```

### 1.5.1 内存窗口（关键，容易填错）

**`owned_memory_size` 不是 Android 报的总内存，也不能照抄别人的值。**

| 概念 | K70 的值 | 来源 |
|---|---|---|
| Android 看到的 RAM | 11.46 GB | `/proc/meminfo` |
| **`owned_memory_size`（首轮）** | **`0x10000000` = 256 MiB** | `qusno1/UniXNU-vermeer` 的 `board.toml` |
| DT 内存窗口 `dram-base` / `dram-size` | 待从 `dts/vermeer.dts` 核对 | — |

**出处引文**（`https://github.com/SadNutWall/unixnu-fuxi/blob/HEAD/BUILD-PROGRESS.md` §十）：

> `owned_memory_size` → fuxi `0x100000000` 改为 sheng 的 `0x130000000`（4.75 GiB，
> fuxi 6 GiB conventional bank 放得下）。

> **`owned_memory_size` 只进 ADT/payload，不改变 `kernel.macho`**，因此只重建 payload + bootimage。

**为什么这个值重要**（同文档）：

> 日志反复出现 `unnest ... DYLD shared region 0x1fdc00000-0x203000000`（非标准基址，slide 偏约 1.98GB）
> ... slide 保持错误，dyld/SpringBoard 反复 crash → corpse loop

**所以填错会导致**：dyld 共享缓存 slide 错误 → SpringBoard 崩溃循环 → 到不了主屏。

**三个项目的实际取值对比：**

| 项目 | `owned_memory_size` | 说明 |
|---|---|---|
| vermeer（K70 板仓库） | **`0x10000000` = 256 MiB** | board.toml 注释：DarwinBoot 默认值 |
| sheng（小米 Pad 6S Pro） | `0x130000000` = 4.75 GiB | fuxi 照抄了这个 |
| fuxi（小米 13，改前） | `0x100000000` = 4 GiB | 改成 sheng 的值后修好了 slider |

**K70 首轮用 vermeer 的 256 MiB，理由是算过账：**

```
kernel.macho（自建+预链接）   95,797,248   ← v59 实测记录
ADT                           10,956
trust cache bundle            69,096
root policies bundle           1,878
boot_args                      4,096
--------------------------------------
合计                          95,883,274 = 91.4 MiB

256 MiB 窗口 → 余量 164.6 MiB   ✅ 放得下
```

**vermeer 的 board.toml 注释（原话）：**

> 256 MiB is DarwinBoot's default and holds this image, the ADT and boot_args while fitting in
> the low range. **Raise it only together with a larger DTS memory node** and a device-tree that
> still describes one contiguous range.

**所以 256 MiB 不能随便调大** —— 必须同时改 DTS 的 memory node。
**如果 iOS 26 的 kernel.macho 超过 256 MiB，那时才需要连同 DTS 一起改。**

**fuxi 调大的原因不同**：它是为了修 dyld 共享缓存 slide（见 §1.5.1 上方引文），
不是为了装下更大的 payload。**K70 目前没有这个症状，不要照抄 4.75 GiB。**

### 1.6 工具与环境

```
项目工作区   = D:\DeepSeek Harness\XUNiosK70\ios26
board repo   = qusno1/UniXNU-vermeer @ 2b350fb0（已下载 62 文件）
UniXNU 主仓库 = 待下载，用 95ad7812（确认含 23F84 profile）
uefi-vermeer = yyx2025/uefi-vermeer（131 MB，待下载）
adb / fastboot = D:\Desktop\adb-fastboot\
GitHub token = C:\Users\gwnan\.70\gh_token.txt
CI 仓库      = zhangfan0721/k70-unixnu-build-20261022（公开）
D 盘可用     = 52 GB
```

---

## 2. 原理（M1–M6 的实现路径）

### 2.1 启动链

```
① ABL (Android bootloader)
② boot.img 里的 BootShim (192 字节)
③ UEFI 固件卷 (3 MiB @ 0xa7100000)   ← Mu-Silicium，造出假的苹果启动环境
④ DarwinBoot（随 UEFI 固件提供，不是 payload 先跑）从 payload 介质取内核 + ADT
⑤ 把控制权交给 XNU
⑥ XNU 内核执行

**注意**：有两棵不同的树
  - 给 ABL / UEFI 的板级 DTB（vermeer.dtb）
  - DarwinBoot 传给 XNU 的 ADT（Apple Device Tree）
```

### 2.2 内核来源：自建 + 预链接

```
xnu-12377.121.6 源码
  → 打板级补丁（平台、页粒度、arm64e/PAC、framebuffer console）
    ※ 页粒度以选定的 23F84 参考配置为准，不在这里预设 16 KiB
  → 编译成 arm64e Mach-O
  → 依赖解析的起点是 profile 的 31 个 roots；实际预链接集合 = roots + 传递依赖 + 源码构建组件
  → emit_prelink.py 预链接
  → 可启动内核
```

**不是**直接用苹果的 kernelcache（那里面全是 Apple SoC 专用驱动）。

**纠正一个常见误解**：31 个 roots **不是**最终 31 个 kext。roots 只是依赖解析的起点，
最终预链接产物还包括传递依赖与源码构建的组件。具体数量以预链接报告为准。

### 2.3 根分区：APFS 原样，不转格式

```
unixnu 分区 (32 GB)
┌────────────────────────────────┐
│ 0x0000  SHNGROOT 头 (4 KB)      │ magic + 窗口表 + SHA256
├────────────────────────────────┤
│ 0x1000  OS 窗口                 │ OS.dmg 的原始字节（APFS）
├────────────────────────────────┤
│ X       SystemOS 窗口            │ SystemOS.dmg 的原始字节（APFS）
└────────────────────────────────┘
```

**关键**：窗口里放的是**解封装后的 APFS 原始镜像字节**，一个字节不改。

**但注意三点（修订）**：

1. `0x1000` 不是通用格式承诺 —— 首窗口偏移、窗口长度、对象位置**以最终清单为准**
2. 该实现可能还要求 **`.vroot` 对象和配套策略**，不是「两个镜像 + 一页头」那么简单
3. **UUID 只是选卷条件，不是挂根的充分条件** —— ver meer 已记录反例：
   `SHNGROOT 头合法，但窗口长度与策略不匹配，根介质仍未发布`
4. 「从 IPSW 拿 dmg」不等于「dmg 里的字节可直接用」—— `.dmg` 条目可能仍有包装或加密，
   要先解封装

### 2.4 分层验证：三个独立判据

**即使同一次启动内通过，也要分开验收，不能用前者证明后者。**

| 判据 | 通过标准 | **不能**用来证明 |
|---|---|---|
| **① UFS 传输** | 控制器与 LUN 可读、GPT 匹配实际 `unixnu`、清单可读 | ❌ 不是 IOMedia 已发布的证据 |
| **② 根盘** | 窗口/策略/块校验通过、介质按预期 UUID 发布、APFS 挂载、根认证接受 | ❌ 不是 `launchd` 能执行的证据 |
| **③ 用户态** | `launchd` 真正进入 EL0、保持运行、**至少一个子进程完成映像激活与用户态执行** | ❌ 仅看到 exec 日志或分配到子 PID 都不够 |

**可以合并开机轮次，不能合并验收。**

### 2.5 临时启动 ≠ 不写盘

**`fastboot boot` 只是不写 boot 分区，不代表运行中的驱动不会写别的地方。**

必须独立明确四个边界：

| 区域 | M1–M6 阶段的写入策略 |
|---|---|
| `boot` 分区 | ❌ 不写（只用 `fastboot boot`） |
| `unixnu` 分区 | ⚠️ 第 4 层才写，且写前保留回滚 |
| Android `userdata` | ❌ 绝不碰 |
| 后续可写 Data | ⏸ M10 才做（现在不动） |

---

**分区写入隔离与可回滚从首次接 UFS 起就是验收条件**，不是 M18 才考虑的事：

| 边界 | 约束 |
|---|---|
| `boot` 分区 | 永不写。只用 `fastboot boot` |
| `unixnu` 分区 | 只在 M4+ 写入，且保留回滚 |
| Android `userdata` | 永不触碰 |
| 可写 Data | 尚未启用 |

**每次真机验证后都要确认 Android 仍能正常启动。**

## 3. 时间线

**详细流水已独立成文件：`K70-iOS26-过程记录.md`（按时间倒序，每条含证据）。**

本文件只保留**里程碑级**的节点：

| 日期时刻 | 事件 | 结果 |
|---|---|---|
| 2026-11-29 04:30 | 确认 `early_security_init` 未确认 | 阻塞 M5+ 验收，不阻塞离线预链接 |
| 2026-11-29 04:20 | 解析 MH_FILESET | AMFI 段布局 + 900 个函数 |
| 2026-11-29 04:10 | 解析 `__PRELINK_INFO` | **316 个 kext** |
| 2026-11-29 03:55 | 7z 读 APFS UUID | OS/SystemOS 的 vol_uuid 已拿到 |
| 2026-11-29 03:44 | 两个 dmg 解密完成 | SHA384 全部匹配 manifest |
| 2026-11-29 03:20 | 打通 `.aea` 解密 | Windows/WSL 可行 |
| 2026-11-29 03:10 | kernelcache 提取 | SHA384 匹配 |
| 2026-11-29 03:00 | BuildManifest 解析 | 设备身份确认（v57ap） |
| 2026-11-29 02:50 | IPSW 下载完成 | 11.48 GB，SHA256 匹配 |
| 2026-11-29 12:20 | **确认 iOS 26 只有 iPad profile** | 需自造 iPhone 版 |
| 2026-11-29 02:20 | K70 设备实测 | PAC 支持、unixnu 分区就绪 |

## 4. 已证实的 / 已排除的 / 待验证的

### 已证实

| 事实 | 证据 |
|---|---|
| K70 支持 PAC | `/proc/cpuinfo` 有 `paca pacg` |
| K70 能跑 16 KiB 页 | Cortex-X3/A715 支持；Android 的 4K 只是编译选择 |
| 32 GB unixnu 分区存在 | `partition-size:unixnu: 0x800000000` |
| fastboot 能刷 16 GB（分片） | 24 片 `-S 512M` 全部 OKAY |
| iOS 26 profile 存在（iPad 版） | UniXNU `profiles/os/ipados-26.5.2-23F84` |
| iPhone 版 iOS 26 profile 需自造 | UniXNU 2320 个文件中，路径含 iphone 的 0 个 |
| iPhone 17 身份 | `iPhone18,3` / `v57ap` / chip_id 0x8150 / board_id 8（从 BuildManifest 实测） |
| kernelcache 是 IM4P+LZFSE | `kernelcache.release.v57` 22,036,069 字节 → 解压 72,712,192 字节 |
| BuildManifest 的 Digest 指解密后 dmg | 不是 `.aea` 文件的哈希（实测验证） |
| 根分区必须用 APFS 原样 | UUID 是苹果生成、写进 APFS 元数据的 |
| `.aea` 可在 Windows/WSL 解开 | aea-key.py（wkms+HPKE）+ aea.py（HKDF+AES-CTR+LZFSE）|
| 缺 `liblzfse` 可绕过 | `apt-get download` + `dpkg-deb -x` + `AEA_LZFSE_LIB` 环境变量 |
| 读 APFS UUID 不用自己写 omap | `7z l <dmg>` 直接输出 vol_uuid |
| MH_FILESET 的 LC 常量 | `0x80000035`（不是 0x1F）|

### 已排除（不要再试）

| 做法 | 为什么不行 |
|---|---|
| HFS+ 手工镜像 | 丢 UUID、丢元数据，HFS 驱动走未定义路径 |
| 直接从 kernelcache 启动 | 里面全是 Apple SoC 专用驱动 |
| ~~4 KiB 页一律不可行~~ **（已撤回）** | ver meer 的 24A446 板配置明确记录了 4 KiB 内核页 + pmap 适配。**首次复现应以选定的 23F84 参考配置为准，不把切换页表模式与换 donor 混在一起。** 另外：Android 的 4 KiB 配置 / XNU 内核页 / 用户 VM 与 dyld fixup 粒度 / UFS 物理块大小，是四个不同参数 |
| 一次性塞完所有层 | 失败了无法定位 |

### 待验证

| 项 | 怎么验 |
|---|---|
| K70 能否出 UEFI 菜单 | 第 1 层上机 |
| 12377 能否在 SM8550 上启动 | 第 2 层上机 |
| 16 KiB 页是否正常工作 | 第 2 层日志 |
| ShengUfs 能否认出 unixnu | 第 3 层日志 |
| 23F84 根能否挂载 | 第 4 层日志 |
| launchd 能否 exec | 第 4 层之后 |

---

## 5. 当前状态与下一步

### 5.1 已完成（26 个参数全部提取并校验）

| 项 | 结果 |
|---|---|
| IPSW | ✅ 11,481,186,987 字节，SHA256 `df5557bb...` 匹配 |
| BuildManifest | ✅ product=iPhone18,3 / build=23G90 / device_class=v57ap / chip_id=0x8150 / board_id=8 |
| kernelcache | ✅ 22,036,069 字节，SHA384 `0b5988ef...` 匹配 |
| kernelcache 解开 | ✅ 72,712,192 字节 MH_FILESET |
| `__PRELINK_INFO` | ✅ 316 个 kext，5 个 AppleSecurityExtension |
| OS.dmg | ✅ 9,758,048,256 字节，SHA384 `e606feed...` 匹配 |
| SystemOS.dmg | ✅ 5,261,754,368 字节，SHA384 `a1046f5c...` 匹配 |
| APFS UUID | ✅ OS=`8b502f54...` / SystemOS=`fd6a9957...` |
| **profile.toml** | ✅ **已生成** `ios26/profiles/os/ios-26.6.2-23G90-iphone18,3/` |

### 5.2 开放的验收项（不是「唯一未确认项」）

**之前的写法「唯一未确认项」不准确。下面每一项都需要本项目自己实证。**

| # | 开放项 | 已知 / 未知 | 阻塞什么 |
|---|---|---|---|
| 1 | **23G90 的 `early_security_init`** | 未确认。函数内偏移已排除；合法入口未确认；正常策略初始化未验收 | M5b 之后的验收 |
| 2 | **M2 内核装载** | 未验证。需要第一次真正启动 | M2 |
| 3 | **M4 介质发布** | 未验证。同板 UFS 有实证，但容器/策略/介质组合是新的 | M4 |
| 4 | **M5b 根认证** | 未验证。需要 owner manifest + 匹配的公钥锚点 | M5b |
| 5 | **M6 用户态执行** | 未验证。trust cache、映像激活、dyld 都在这条线上 | M6 |

**关于 `early_security_init` 的分层记录**：

| 层次 | 状态 |
|---|---|
| 函数内偏移已排除 | ✅ 23F84 的值在 23G90 里落在函数中间 |
| 合法入口未确认 | ❌ 两个 `hint; ret` 候选都不足以证明身份 |
| 正常策略初始化未验收 | ❌ **「留空无 panic」不计为通过** |

**「AMFI 静默失效」目前是待排除风险，不是诊断结果。**
需要先分清：映像未获准执行 / 获准后异常 / 内存压力导致终止。

### 5.3 下一步（两条线并行，不是一个长串行队列）

**GPT 审查指出：M1 不依赖 iOS 内核构建，可以并行。**

**M1 线**（不依赖 donor 预链接、根容器、AMFI 回调）：

| 顺序 | 做什么 | 阻塞 |
|---|---|---|
| 1 | 固定 uefi-vermeer 与 Mu_Basecore 的提交 | 已做 |
| 2 | 退休已过时的 `AsmMacroLib.patch` | 已做 |
| 3 | 编 `SILICIUM_UEFI.fd`（3 MiB）+ 打包 `boot.img` | M1 |
| 4 | `fastboot boot` → 屏幕出现中文菜单 | M1 |

**M2–M6 线**（依赖 macOS 内核构建）：

| 顺序 | 做什么 | 阻塞 |
|---|---|---|
| 1 | 修 `kernelcache_sha256` | 已做 |
| 2 | macOS CI：自建 XNU → 链接 → 完整预链接 | M2 |
| 3 | 同期开清根容器策略与 23G90 信任输入的需求 | M4/M5b |
| 4 | 确认正常策略初始化路径 | M5b |

**不必等 M1 才做离线验证，也别等刷完 15 GB 容器才查这些前置条件。**

### 5.4 关于内核构建的宿主要求（已查实）

**`unixnu build kernel` 的 Linux 分支不是本轮的等价替代。**

`scripts/unixnu/kernel.py:86-105`（`linux_env`）：
```python
"""Environment of the kernel step on a Linux host, with the toolchain of scripts/linux/setup-toolchain.py.

The xcrun shim answers every --sdk query with the fakeroot this build makes.
**The target is plain arm64 for iOS 17**, so the clang wrapper adds only the flag that
keeps C++ static destructors in __mod_term_func.
"""
...
'UNIXNU_SDKROOT': str(fakeroot), 'UNIXNU_SDK_VERSION': '17.0',
```

**它是「普通 arm64 / iOS 17」，不是 arm64e / 23G90。**

**结论**：23G90 arm64e 的首个完整构建走 macOS CI（固定 Xcode / iPhoneOS SDK）。
WSL2 继续做解包、摘要、静态结构检查；等有通过的产物，再验证哪些检查能移回 WSL2。

**编内核与跑预链接要分开说**：预链接入口消费已构建的 native Mach-O 和 donor kernelcache，
再调用 Python emitter，**不重新编 XNU**。所以预链接本身可以在 Linux 上跑。

## 6. 踩过的坑（本项目历史，勿重蹈）

| 坑 | 现象 | 原因 | 怎么避免 |
|---|---|---|---|
| HFS+ 手工镜像 | `execve` 返回 `ENOTSUP(45)` | 丢 APFS 元数据，HFS 驱动走未定义路径 | 根分区必须 APFS 原样 |
| 4 KiB 页内核 | 与 iOS 用户态不匹配 | BCM2837 配置是 Broadcom 开发板的 | 用 16 KiB |
| 一次性全塞 | 一个错误查了一个月 | 多个变量同时变，无法定位 | 分层验证 |
| 二进制 HFS kext | 行为与开源版不一致 | 预链接的 kext 与源码版本不同 | 优先用同一源码树编出的组件 |

### 工程细节坑（来自上一个项目）

| 坑 | 说明 |
|---|---|
| GitHub workflow 要在 main 分支 | 推到其它分支 `dispatch` 会 404 |
| 补丁 hunk 必须前后都有上下文 | 否则 git apply 要求匹配到文件末尾 |
| `prepare.py` 补丁失败不中断 | 后续补丁照常应用，静默失效 |
| 探针要用常量 id + `volatile` | 运行时计算的 id 会被编译器优化掉 |
| `VATTR_INIT()` 不清 `va_fileid`/`va_flags` | 忽略 `vnode_getattr` 返回值会读到未初始化内存 |
| `curl.exe` 下载 GitHub artifact 极慢 | 用 `Invoke-WebRequest`（实测 6.9 MB/s vs 0.026 MB/s）|
| zip 分段下载要完整解压 | 部分解压会得到截断文件，哈希对不上 |

---

## 6.5 已犯过的错误清单（每次开工前读一遍）

### ⛔ 致命级：会把整轮实验引向错误方向

| # | 错误 | 正确做法 | 日期 |
|---|---|---|---|
| 1 | 绕过官方工具链自己写 cave 探针 | **先查 `UniXNU/scripts/`**：`patch-xnu-entry-probe.py` 提供 stage1/2/3 + panic screen | 12-02 |
| 2 | 把 `0x...533418` 记成 `0x...534418`（差一页） | 用**指令序列扫描**定位，不靠手抄：`D5181000` + `D5033FDF` + `D2A00600` + `D5181040` | 12-02 |
| 3 | 算 padding 时把异常向量 `0x14000000` 的前 3 个零字节算进去 | padding 边界是 `0x...532000`（异常向量基址），可用 2816 字节 | 12-02 |
| 4 | 把「panic_screen 差 7 字节」当成不可改变的结论 | **实际可解**：`0x...531ff0` 到 `0x...532000` 还有 16 字节全零，把 `PANIC_CAVE_END` 改到 `0x...532000` 就装下了（实测通过） | 12-02 |
| 5 | 用串联探针（画完继续执行）判断可达性 | **只有停住式（`b .`）结论可信**；串联色块可能被面板扫描前复位 | 12-02 |
| 6 | 加了缓存但没处理「缓存命中时源和目标同路径」 | `cp $FD dst` 前用 `realpath` 比较；命中时跳过。**V70/V72 连挂两次才修** | 12-02 |
| 7 | 只改了缓存路径，没验证整条流程能否跑通 | **改 workflow 后先在本地把 shell 逻辑 dry-run 一遍**，不要靠 CI 试错（一次 20 分钟）| 12-02 |
| 8 | `set -u` 下用 `MISSING=$((MISSING+1))` 但没先初始化 | 计数器变量一律在循环前显式赋 0 | 12-02 |
| 9 | 为省 2 分钟做了「缓存命中只装部分工具」的优化，连挂 4 轮 | **不要在验证阶段做性能优化**。先让流程稳定跑通，再谈加速 | 12-02 |
| 9b | 把官方脚本第一次就直接推 CI，连挂 3 轮 | **官方脚本要本地跑一遍**：`export UNIXNU_UEFI=<有Font.h>; python3 <script> <kernel> --panic-screen --no-reset`。每轮 CI 至少 2 分钟 | 12-02 |
| 9c | 假设 `nm` 能读 Mach-O | **GNU nm 不认 Mach-O**（`file format not recognized`, exit 1, stdout 空）。只认 `llvm-nm`，且要试版本后缀 `llvm-nm-19/18/17` | 12-02 |
| 10 | `find ... \| head -1` 在 `set -o pipefail` 下返回 141（SIGPIPE）| 一律写 `$(find ... 2>/dev/null \| head -1 \|\| true)` | 12-02 |

### ⚠️ 方法论级

| # | 错误 | 正确做法 |
|---|---|---|
| 11 | 花一整天调条码位置避开菜单文字 | 用**定时复位**（等 N 秒后 PSCI SYSTEM_RESET）代替画色块，不需要屏 |
| 12 | 反复猜「启动间差异」 | 先冻结唯一镜像 + 固定 ADT 输入，再谈差异 |
| 13 | 拿不同 cave 的两个版本比较「同一位置」的结果 | 比较前先 diff 两版 cave 的**逐条指令** |
| 14 | 假设官方脚本的常量适用于我们的内核 | 官方 `MMU_ENABLE - ENTRY = 0x1EA8`，我们 `0x1F90`，**必须序列扫描** |

### 📋 开工前必查三处（硬性）

```bash
# 1. 本地记录：这事试过吗？为什么失败？
grep -n "<关键词>" ios26/PROGRESS.md | tail -30

# 2. 官方脚本：有现成工具吗？
ls ios26/UniXNU/scripts/ ios26/UniXNU-vermeer/scripts/ | grep -i "<关键词>"

# 3. 板级配置：配置怎么说的？
grep -n -A5 -B5 "<关键词>" ios26/UniXNU-vermeer/board.toml
```

**三步都查完才能动手写代码。** 12-02 一次都没执行，代价是一整天。

### 🚫 铁律：地址不许凭记忆写

**12-02 把 `0x...533418` 记成 `0x...534418`，差一页，导致一整天实验全废。**

写任何地址之前，必须做其中一件：
```bash
# 1. 从 kernel.macho 直接读指令验证
python3 -c "
import struct
kd=open('<kernel.macho>','rb').read()
VMADDR=0xfffffff0072c8000; FILEOFF=0x2c4000
def w(va): return struct.unpack_from('<I',kd,FILEOFF+(va-VMADDR))[0]
print(hex(w(0xfffffff007533418)))   # 应为 0xd5181000 = msr SCTLR_EL1, x0
"

# 2. 或跑指令序列扫描
# 3. 或从 nm 符号表读
```

**写完地址后，再把实际字节打出来确认一次。**

### 🔑 已核实的关键事实（别再搞错）

```
kernel.macho 段布局:
  __TEXT        vm=0xfffffff007004000  size=0x1a4000   file=0x0
  __DATA_CONST  vm=0xfffffff0071a8000  size=0x120000   file=0x1a4000
  __TEXT_EXEC   vm=0xfffffff0072c8000  size=0x9c0000   file=0x2c4000  ← 代码在这

关键地址（指令序列扫描确认）:
  LC_UNIXTHREAD pc   = 0xfffffff007531488   (b start_first_cpu)
  _start_first_cpu   = 0xfffffff00753305c
  msr SCTLR_EL1, x0  = 0xfffffff007533418   ← MMU 开启
  isb                = 0xfffffff00753341c
  mov x0, #0x300000  = 0xfffffff007533438   (AFTER_MMU 锚点)
  ret (arm_init 末)  = 0xfffffff007533450

已验证可达的探针点（停住式）:
  0xfffffff0075318c   V40, V52
  0xfffffff007531d4   V45, V46, V59, V64
  0xfffffff007532b8   V60

cave 空间:
  0xfffffff007531500 .. 0xfffffff007532000 = 2816 字节 (0xB00)
  stage1+2 标准实现占 0xfffffff0075315c0 .. 0xfffffff007531ff0 = 0xA30
  panic_screen 需要 0xA37 → 差 7 字节，开不了

未注入我们内核的功能（字符串搜索确认）:
  "boot-progress"  0 次
  "panic_screen"   0 次
  "build-tag"      0 次
```

## 7. 参考资源

### 7.1 代码仓库

| 资源 | 用途 | 状态 |
|---|---|---|
| `UniXNU/UniXNU` | 框架主体，含 profiles | ❌ 待下载 |
| `UniXNU/UniXNU-sheng` | SM8550 参考板（小米 Pad 6S Pro） | 📖 参考 |
| `UniXNU/XnuPrelink` | 预链接工具（含 23F84/24A446 fixtures） | 📖 参考 |
| `qusno1/UniXNU-vermeer` | **K70 板级配置**（commit 2b350fb0） | ✅ 已下载 62 文件 |
| `qusno1/ShengUfs` | UFS 驱动 fork（分区名可配） | 由 feeds.toml 拉 |
| **`yyx2025/uefi-vermeer`** | **K70 的 UEFI 固件**（分支 `vermeer`，131 MB） | ❌ 待下载 |
| `yyx2025/UniXNU-vermeer` | 另一个 K70 配置（UFS 未验证） | 📖 参考 |

### 7.2 已保存的参考文档（`ios26/ref/`）

| 文件 | 内容 | 来源 |
|---|---|---|
| `uefi-vermeer-中文UEFI说明.md` | **M1 的确切步骤**：boot.img 结构、6 条打包断言、`splash_region` 黑屏陷阱、字模来源 | `yyx2025/uefi-vermeer/docs/README-vermeer-zh.md` |
| `uefi-vermeer-iOS内核引导说明.md` | **MH_FILESET → MH_EXECUTE 转换**、`cpusubtype` 必须为 0、`type="xnu"` 不能写 `dtb`、kernel 链接缺符号 | `docs/README-ios-boot.md` |
| `uefi-vermeer-iOS链接诊断.md` | 链接问题的诊断方法 | `docs/README-ios-link-diagnosis.md` |
| `uefi-vermeer-触摸说明.md` | 触摸相关（Novatek/Goodix） | `docs/README-vermeer-touch.md` |
| `unixnu-fuxi-BUILD-PROGRESS.md` | **probe 分档验证 UFS**、`owned_memory_size` 陷阱、dyld slide 根因 | `SadNutWall/unixnu-fuxi` |

### 7.3 他人实机记录（在线，未存本地）

| 项目 | URL | 价值 |
|---|---|---|
| Kerfand/UniXNU-Fuxi-Arm64e-iOS17 | `https://github.com/Kerfand/UniXNU-Fuxi-Arm64e-iOS17` | 小米13 iOS17.7 arm64e，**11-11 到 11-20 逐日根因**（含 `native-user-jop-disable.patch` 关用户态 PAC） |
| qusno1/UniXNU-vermeer `porting.toml` | 已下载本地 | **五次 boot 的完整失败链**（第 272–278 行） |
| scyx2611/fuxi-ios | `https://github.com/scyx2611/fuxi-ios` | 小米13，`records/items/` 下有 300+ KB 的 K-kernel 记录；**CI 运行数 0，声明无法验证** |
| superboyyy/hakios-arm64e-dada | `https://github.com/superboyyy/hakios-arm64e-dada` | 小米15（SM8750）iOS26 到主屏，**不同 SoC** |
| iola1999/hackios-redmi-k90-annibale | `https://github.com/iola1999/hackios-redmi-k90-annibale` | K90（SM8750）iOS26.6.2 **iPhone18,3 用户态** |
| Project-Silicium/Mu-Silicium | `https://github.com/Project-Silicium/Mu-Silicium` | `uefi-vermeer` 的上游 |

### 7.4 关键外部资源

| 资源 | 用途 |
|---|---|
| `https://unixnu.com/porting/` | UniXNU 官方移植指南 |
| `https://unixnu.com/porting/ufs` | UFS 专项指南 |
| `https://unixnu.com/xnu/four-k-page-tables` | 4 KiB 页表说明 |
| `https://github.com/sgan81/apfs-fuse` | APFS 读取（需源码编译） |
| GNU Unifont 15.1.05 | 中文界面字模来源 |

---
> **2026-12-02 一整天都花在「让寄存器值显示出来」上，零功能进展。**
> 错误：自造探针画色块/条码 + 相机拍照 + Python 解码 + 反复调位置。
> 正确：先用官方 `boot-progress=1`（改一行 toml），需要跨重启就上持久化日志，需要读内存就上 memagent-kpm。
> **先查官方文档和社区，再动手造轮子。**

### 7.9 官方调试工具（2026-12-02 调研，重要）

#### 7.9.1 四类证据源（官方 docs/zh/guide/debugging.md）

| 来源 | 通道 | 用途 | 我们能否用 |
|---|---|---|---|
| UEFI 串口 | UART | 固件、UniXNU、DarwinBoot | ❌ K70 无 UART 引出 |
| 内核串口 | `serial=` 参数 | XNU 控制台与 panic | ❌ 同上 |
| **诊断页 boot-progress** | **framebuffer** | **控制台停止后的实时状态** | ✅ **首选** |
| **持久化日志** | **存储预留区 + Linux reader** | **内核消息与诊断快照** | ✅ 需移植 |
| 固件日志导出 | OneSend 二维码 | UEFI Advanced Logger 缓冲 | ✅ 可能可用 |
| panic 屏幕 | framebuffer | panic 文本与寄存器 | ✅ |
| QEMU 日志 | 文件 | UniXNU 和加载器测试 | ✅ 可离线 |

#### 7.9.2 boot-progress 诊断页（立即可用）

改 `unixnu.toml`：
```toml
[payload]
kernel_args = ["boot-progress=1"]   # 级别1：启动监视器
# kernel_args = ["boot-progress=2"]  # 级别2：连续运行
```

行为：全屏文本覆盖层，48 行 × 120 列；30 秒无进展或达 120 秒上限 → **冻结并保留屏幕**；
级别 2 连续运行，超时只报告不冻结。

显示内容：
```
标题     构建标签、live/stop 状态、原因
第 1 行   时间、空闲、IRQ 计数、monitor 计数、root 状态、进程数、空闲页
第 2 行   存储请求、已验证块、失败、完整性计数
3-30     阶段历史、进程状态、存储细节、最后 PC 和寄存器   ← 关键
31-47    缓存存储输出、UFS 计时、内存、进程采样、UI trace、触控
第 47 行  独立脉冲条（心跳）
```

辅助参数：
```
build-tag=ks-001        标题栏显示 [ks-001]，拍照后确认构建
boot-diag-resume=10     用户态接管显示后，10 秒无 scanout 则重绘
```

#### 7.9.3 持久化日志（跨重启，需移植）

参考实现：**`UniXNU/UniXNU-sheng`**（https://github.com/UniXNU/UniXNU-sheng）

关键文件：
```
package/BootLog.c              内核侧写入器
package/BootReset.c            复位控制（PMIC + watchdog 超时返回 fastboot）
package/BootResetCore.h
package/linux-log/             Linux 读取器
scripts/read-sheng-log.py      主机侧解码器
```

工作流程：
```
1. 在存储布局预留日志区域（分区或 userdata 内部），记录分区/偏移/大小/块单位
2. XNU 内核写入器接入存储驱动，保存消息缓冲 + 诊断快照 + 启动 ID + 写入状态
   写入量约 7 KiB/s（头版本 5 只写本轮实际使用的块）；panic 时整段写入
3. 重启后启动 Linux 读取器：fastboot -s <serial> boot <reader.img>
   或 recovery：adb reboot recovery
4. 读取器把区域复制到 RAM，通过串口 shell 或 ADB 传输：
   dd if=/dev/block/by-name/<log-partition> of=/tmp/log.bin bs=4M
   adb pull /tmp/log.bin out/logs/log.bin
5. 返回 fastboot 继续实验
```

#### 7.9.4 memagent-kpm（读物理内存，无需编译内核）

仓库：https://github.com/qinghemuyu/memagent-kpm

KernelPatch 模块（KPM），通过 TCP 提供故障安全的物理内存读取，~59 MB/s。
- 不需要 `/dev/mem`、`/proc/kcore`、内核模块签名
- 需要 KernelPatch（我们已有 KPatch-Next）
- 构建：`aarch64-none-elf-gcc` + KernelPatch 头文件（**不需要内核源码**）

```bash
git clone --depth 1 https://github.com/bmax121/KernelPatch
cd memagent-kpm/kpm && make KP_DIR=../KernelPatch
adb push memagent.kpm /data/local/tmp/
adb shell "su -c 'kpatch <superkey> kpm load /data/local/tmp/memagent.kpm \"key=KEY\"'"
adb forward tcp:9847 tcp:9847
python3 client/memagent-cli.py --key KEY read 0xA7000000 256
```

可验证：ramoops 区（0xA7000000，4 MB）是否跨复位保留。

#### 7.9.5 Android 侧观察结果（2026-12-02）

```
✅ KernelSU root 可用（su 0 id → uid=0, context=u:r:ksu:s0）
✅ ramoops 驱动已加载：using 0x400000@0xa7000000, ecc: 0
✅ /dev/pmsg0 存在，写入返回 0
✅ /proc/iomem 中 a7000000-a73fffff 标记 reserved
❌ /sys/fs/pstore/ 始终为空（Android→Android 往返测试失败）
❌ /dev/mem 不存在（CONFIG_DEVMEM 未开）
❌ /proc/kcore 不存在（CONFIG_PROC_KCORE 未开）
⚠ devmem 工具存在但依赖 /dev/mem
⚠ dmesg 有 "Failed to get pstore mem"（0.52s）
```

### 7.10 _arm_init 结尾的真实地址（2026-12-02 核实）

**这是本项目最容易被搞错的地方，务必以此为准。**

```asm
0x...7533418  d5181000  msr  SCTLR_EL1, x0     ← MMU 从这里开启（M=1,C=1,I=1）
0x...753341c  d5033fdf  isb                    ← 同步
0x...7533420  f2e00001  movk x1, ...           ← MMU 后第一条（PC 仍是低地址）
0x...7533424  f2c00001  movk
0x...7533428  f2bf8a81  movk
0x...753342c  f28f27a1  movk
0x...7533430  eb01001f  cmp  x0, x1          ← 2026-12-02 实物复核；不是 SCTLR 读回
0x...7533434  54000001  b.ne
0x...7533438  d2a00600  mov  x0, #0x300000     ← AFTER_MMU 锚点
0x...753343c  d5181040  msr  CPACR_EL1, x0
0x...7533440  d518d09f
0x...7533444  b5000095  cbnz
0x...7533448  8b160280  add  x0, x20, x22
0x...753344c  cb170000  sub  x0, x0, x23
0x...7533450  d65f03c0  ret                    ← arm_init 返回，之后才真正用高 VA
```

**⚠️ 常见错误**：写成 `0x...534418`（多一个 4）。那是 `0xdac10230`，完全无关的指令。

**正确的定位方法**（本地板级脚本的做法）：指令序列扫描，不假设固定偏移
```python
for va in range(START_FIRST_CPU, START_FIRST_CPU + 0x1000, 4):
    if (instr(va)     == 0xD5181000 and   # msr SCTLR_EL1, x0
        instr(va + 4) == 0xD5033FDF and   # isb
        instr(va + 0x20) == 0xD2A00600 and # mov x0, #0x300000
        instr(va + 0x24) == 0xD5181040):   # msr CPACR_EL1, x0
        matches.append(va)
```

**验证结果**：在我们的 kernel.macho 上唯一匹配 `0x...7533418` ✅

### 🛠 改 workflow 的验证流程（12-02 教训）

**CI 一次 20 分钟，本地 dry-run 只要 1 分钟。**

```
1. 改完 workflow 后，把新增的 shell 逻辑单独抽成 .sh
2. 在 wsl 里跑一遍（模拟成功/失败两个分支）
3. 用 verify-yaml2.py 检查 YAML 结构
4. 才推送
```

**已踩过的坑**：
```
- cp $FD dst 在缓存命中时源==目标 → 用 realpath 比较
- set -u 下 MISSING=$((MISSING+1)) 未初始化 → 循环前 MISSING=0
- 缓存路径包含构建输出目录 → 只缓存不会冲突的子目录
- 缓存 key 含 hashFiles(patches/**) → 每改探针就新 key，永不命中
```

### 📜 看 CI 日志的正确方法（2026-12-02 新增）

**问题**：GitHub 的 job log 把「脚本源码」和「执行输出」混在一起：
```
##[group]Run set -euo pipefail
（整个 run: 脚本逐行打印）        ← 源码，含 echo "..." 字样
shell: /usr/bin/bash ...
env:
  KEY: VALUE
##[endgroup]
（这里才是真正的执行输出）        ← 结果
```
直接 grep 原始日志会大量命中源码，真实输出反而被淹没。
**12-02 连续 3 轮没查出 bug，就是这个原因。**

**工具：`ios26/gha-log.py`**
```bash
# 列出所有步骤及各自的有效输出行数
python3 gha-log.py <run_id> --list

# 只看某个步骤的输出
python3 gha-log.py <run_id> --step "Install the V72"

# 按正则过滤（只匹配执行输出，不匹配源码）
python3 gha-log.py <run_id> --grep "trig:|staged sha|AssertionError"

# 只看错误
python3 gha-log.py <run_id> --errors-only
```

**原理**：按 `##[group]Run ...` / `##[endgroup]` 切分，只保留 endgroup 之后的内容。
源码在 group 内部，输出在 group 之外。

**直接用 curl 会失败**：GitHub 返回 302 到预签名 blob URL，urllib 跟随后会丢 Authorization 头。
用 `curl -sSL -H "Authorization: token ..."` 可以正常跟随。

### 7.11 官方 entry probe + panic screen（2026-12-02 实测可装上）

**命令**（本地验证通过）：
```bash
export UNIXNU_UEFI=/path/to/uefi-with-Font.h
python3 UniXNU-vermeer/scripts/patch-xnu-entry-probe.py <kernel.macho> \
    --panic-screen --no-reset
```

**输出**：
```
patched kernel.macho: stage 1 blue bar, stage 2 magenta bar,
  no reset probe, panic screen (0xa37 bytes at 0xfffffff0075315c0;
  common funnel at 0xfffffff007319d48)
```

**两个前提**：

1. **`PANIC_CAVE_END` 必须改**
   ```python
   # 原值（对官方内核够，对我们差 7 字节）
   PANIC_CAVE_END = 0xFFFFFFF00B9D0FF0
   # 改成
   PANIC_CAVE_END = 0xFFFFFFF00B9D1000   # 后面 16 字节也是零
   ```
   已核实：`0x...531ff0` 到 `0x...531fff` 全零，`0x...532000` 才是异常向量。

2. **需要 Mu-Silicium 的字体头文件**
   ```
   <uefi>/Silicon/Silicium/SiliciumPkg/Library/FrameBufferSerialPortLib/Font.h
   <uefi>/Silicon/Silicium/SiliciumPkg/Library/FrameBufferSerialPortLib/FrameBuffer.h
   ```
   用 `UNIXNU_UEFI=<那个 uefi 目录>` 环境变量指向。

3. **需要 `xnu-panic-screen.c`** 放在 `<脚本所在目录>/xnu-panic-screen.c`

**脚本支持的参数**：
```
--reset-delay N      stage3 等 N 秒后 PSCI SYSTEM_RESET（默认 6）
--no-reset           不装复位探针，只留 stage1/2 + panic screen
--panic-screen       panic 时画格式字符串到 framebuffer
--reset-after SYMBOL 在指定函数第 N 次调用后复位（--occurrence）
--in FUNCTION        --reset-after 的目标函数（默认 _arm_init）
--watchdog-wait      在 kernel entry 等看门狗，带定时 PSCI 兜底
```

**它怎么定位 SCTLR**：指令序列扫描，不假设固定偏移
```python
for va in range(START_FIRST_CPU, START_FIRST_CPU + 0x1000, 4):
    if (instr(va)     == 0xD5181000 and   # msr SCTLR_EL1, x0
        instr(va + 4) == 0xD5033FDF and   # isb
        instr(va + 0x20) == 0xD2A00600 and # mov x0, #0x300000
        instr(va + 0x24) == 0xD5181040):   # msr CPACR_EL1, x0
```

## 8. 记录规则（本文件怎么更新）

1. **每完成一个有结果的步骤**，在 §3 时间线顶部加一条，带日期时刻
2. 每条写「现象 + 证据 + 结论」
3. **只记结论和可复现的方法**，不记猜测和弯路
4. 新踩的坑补进 §6
5. 新的固定参数补进 §1
6. 推翻旧结论时**不删除**，加标记「已推翻，见 XXX」

---

## 9. 一句话状态

> **2026-12-02 23:10：官方阶段 5「内核入口」，M2-full 待证。** stage1/2 到达 SCTLR 前已有证据，静态色带不证明 MSR/ISB 后活性。
> V87/V96/V97/V98 已按实际镜像回读、哈希和反汇编复核；旧 ADB CRLF 时间线待重测。运行中 FDT 声明 19.2 MHz、PSCI SMC，尚非 CNTFRQ 寄存器或 PSCI 实测。
> V99 off/on × 5/15 秒最小对照与精确序列号采集器已准备，12 项离线测试通过；未真机启动、未推送、未写分区或修改 slot。详见 [审查与执行顺序](<evidence/mmu-local-20261202/REVIEW.md>)、[镜像清单](<evidence/mmu-local-20261202/controls/manifest.json>)。
> 先 off-5/off-15 校准，再 on-5/on-15。积极证据需要实际复位时刻随延迟平移；ADB 上线单独记，阴性结果不直接定位 fault。