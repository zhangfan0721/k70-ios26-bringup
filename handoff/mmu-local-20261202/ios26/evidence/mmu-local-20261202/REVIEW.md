# Redmi K70 iOS 26：本地接续审查与最小 MMU 实验

时间：2026-12-02 23:10（Asia/Shanghai；本轮截至离线准备，未启动测试镜像）。

## 当前结论

- **仍在官方第 5 阶段「内核入口」**。已有屏幕证据支持进入 XNU 和到达 SCTLR 写入前；MSR → 原生 ISB 后的活性仍待真机补证。即使日后证明这一边界通过，也不等于阶段 5 的版本/参数输出、页表窗口和平台专家验收全部完成。
- 已读取适用的 [UniXNU AGENTS](<../../UniXNU/AGENTS.md>)、[设备 AGENTS](<../../UniXNU-vermeer/AGENTS.md>)、设备 README/porting 记录，以及本地官方 bring-up、debugging、payload、构建和源码补丁文档；项目根及祖先未找到 AGENTS。可用 skill 目录没有内核移植专用项；本轮使用已有 WSL、LLVM、mtools 和文件工具。
- 根目录、ios26、UniXNU、UniXNU-vermeer、uefi-vermeer、work 的 Git 查询均返回非 Git 仓库。这是当前快照的事实，不等于干净工作树，更没有可报告的本地 HEAD/远端同步状态。未初始化 Git，未 commit、push、拉取覆盖或触发 CI。
- 原探针两份副本一致，SHA256 `a86936484332d0466c80d4c0088900c96d53ffdae14b5869e2dcd9b4edb4c6a4`。本地仍使用固定 `TIMEBASE=19200000`；所述云端新计时/工作流改动没有被假定存在或直接采用。原探针及历史工作流全部保留。

## 历史实物复核

下表为本轮重新计算，不是抄录历史短哈希。镜像均为 68,845,568 字节，FAT 内核与对应独立内核逐字节一致。

| 版本 | boot SHA256 | FAT 内核 SHA256 | 相对 V87 内核的变化 |
|---|---|---|---|
| V87 | `13f282ed44ee9e2bed911efb4da8e0d8969c9725ed8b51230674f52e43e950e7` | `f6e9ecba9f7dd991fed0cdca4d1f8e86b6428fcc1159c1d8adb0341a11af604c` | 基线 |
| V96 | `519c1c55dbf863ff9e00d0b3c0c849283fc125e9b4b69191cfe93a8c64ac7973` | `bc15b1ca31b0c010a0b4c4778fc965535a04599496fc90b773d04b3ea66ba027` | 5 字节，两个指令字：MSR→NOP，回跳→B . |
| V97 | `ec72fb833d86dddc3862e5d32a1b9a924c6e6698f8db5f0276f5159335ae450d` | `d3423161411f67c025f5f2fa72e5e08e75ceb00587d4c532c5333963582ba984` | 2 字节，一个指令字：回跳→B . |
| V98 | `07ba8e9ce3781c0648889702e8a32256ccca999ddf2ec7a5890835b24eb856c0` | `911449c5641ac1259d35c31ec5a385bd81e449be872d2d6ff0dadd6ceb97813b` | 3 字节，一个 64-bit literal：192,000,000→96,000,000 |

四者固件 kernel blob 均 SHA256 `625d0032ec7aeafc4c58aaad629a6e52113a1f9302ec6b73fe633839d70eb5ea`；FAT 中除内核外的配置、ADT、vroot 全部一致。页大小 4096，FAT 偏移 1,736,704，封装对齐实物正确。保留的打包脚本文本并非实物验证的替代。

**额外确认的封装问题**：V96/V97/V98 沿用了 V87 的 Android v0 header ID（SHA1 字段），与各自 payload 不符。V87 自身 ID 正确。新构建器重算 ID；未改写旧镜像。此问题不被当作历史启动异常的已证根因。详见 [旧 ID 核对](<historical-header-ids.json>)。

### 原生控制流

以 [V87 反汇编](<V87-caves-disassembly.txt>) 和 [原生窗口](<V87-native-disassembly.txt>) 为准：

```text
__start 0xfffffff007531488 -> stage1 0xfffffff007531500
SCTLR 原位置 0xfffffff007533418 -> stage2 0xfffffff007531560
stage2 +0x3c / 0xfffffff00753159c = msr SCTLR_EL1,x0
stage2 +0x40 / 0xfffffff0075315a0 = B 0xfffffff00753341c
0xfffffff00753341c = ISB（原生，未移动）
0xfffffff007533430 = cmp x0,x1（不是读回 SCTLR，也不是 cmp x1,x1）
0xfffffff007533438 -> stage3 0xfffffff0075315c0
stage3 -> CNTPCT delay -> w0=0x84000009,x1=x2=x3=0 -> SMC #0
SMC 若返回 -> WFE 自旋
```

V97 在 stage2 自旋，根本没有走原生 ISB。静态品红带和未观察到 ADB 都不足以证明 MMU 后 CPU 活性。原生代码在 SCTLR 前确实写过 VBAR；向量存在并不保证半切换状态的异常处理或 panic 可见。未采用 V93 的 stage5/向量替换路线。

## 计时、PSCI 与 ADT

本轮设备 `1f35b0a7` 正在 Android，型号查询为 vermeer；仅做只读 ADB 查询。读出的 live FDT 808,796 字节，SHA256 `53611cfeb995e70b88b97a73838c626c62e5981862cca3361cb8d2bbfd2c21aa`。

- [live timer 声明](<device-tree-extract.md>)：`arm,armv8-timer`，`clock-frequency=0x124f800=19,200,000`。
- [live PSCI 声明](<device-tree-extract.md>)：`arm,psci-1.0`，`method=smc`；V87 ADT 也为 SMC。
- 这是运行中 **设备树声明**，不是 CNTFRQ 寄存器实测，也没有调用 PSCI 复位来验证通道。dmesg 保留内容未给出可用的启动频率日志。故新计时器在目标 EL1 现场读取 CNTFRQ，先做 MMU-off 对照验证整个计时/SMC 路径。
- [实际 ADT 摘要](<adt-entry-inputs.json>)：payload 的 `dram-base=0x80000000`、`dram-size=0x80000000`、owned request=`0x10000000`。这是包含低地址 holes 的声明窗口，值得后续核对；它尚未经过 DarwinBoot fixup，和屏幕中的高 PA `0x880004000` 也不是同一层数据。未据此宣布页表根因或同时修改内存布局。

## 新准备的最小对照（均未上机）

[构建器](<../../scripts/prepare-mmu-controls.py>) 哈希锁定 V87，从已有官方探针导入 assembler；只替换原 stage3 的 0x60 字节槽，以及 MMU-off 对照的一条 MSR。保留原生 ISB、stage1/2 绘图、固件、ADT、参数和 vroot。

[80 字节计时汇编](<../../scripts/mmu-timer-probe.S>)：`CNTFRQ × seconds`；首次 CNTPCT 前加 ISB；循环用 elapsed subtraction；不读 framebuffer/栈/数据 literal；SMC FID 保持 `0x84000009`。零频率或 SMC 返回均停住，按阴性/不确定处理。

| 镜像 | boot SHA256 |
|---|---|
| off 5s | `f3306c0eee8efaa5ed9c0a3224e7f6db2ce2ec28df98312f9309a578050ba61d` |
| off 15s | `17b8016706a6c93102b673f6fa40764d0d4a9d445e4bc5dd3ff91a07f8ef9d27` |
| on 5s | `5051ede44fc3602cf953b34aa16d0b1b4d8967bd2d9624b510eecdd89947e2d6` |
| on 15s | `3c315c3097511da9dac16e1abe24289e0bc3b140c40325c4af49e900a048bae3` |

完整路径、kernel 哈希、大小与断言结果见 [manifest](<controls/manifest.json>)。同延迟 off/on 内核只差 MSR/NOP 指令；同模式 5/15s 只差一条 MOV immediate。boot header ID 的相应变化是封装校验变化，不是另一个内核实验变量。两档内核原有其他字节全部保留。

## 离线验收与已修问题

1. 历史字节审计、独立 mtools FAT 全文件回读、两档与开关的差分白名单、原生回跳/ISB、timer/SMC 反汇编、v0 ID、精确序列号与 CRLF 回归、默认不执行设备命令、历史源/镜像未变。
2. 新 [采集器](<../../scripts/boot-mmu-control.py>) 默认只打印离线计划；显式 `--execute` 才执行一次临时 boot。只读 product/current-slot，校验 vermeer 和镜像 SHA256；没有 flash/erase/set_active/push/自动重启路径。所有外部查询有超时。
3. 旧 `device$` 对 CRLF 不匹配的问题由按行、按字段、按序列号精确解析修复；不是换成易误命中的子串 `device`。记录 monotonic ns、墙钟、boot send 开始、boot 完成、ADB 状态变化、原始 stdout/stderr；观察器从 boot 发送前就启动。
4. **ADB 首次上线是可用性时刻，不是复位时刻**。新脚本另外读取 uptime/boot ID，估算 Android kernel start 并标明采样及 bootloader gap 误差。仍需录像记录真正 Redmi/黑屏切换时刻。
5. 初次测试错误地假设 5→15 秒 immediate 只变一个字节；实际变同一条 MOV 的两个字节。已保留 [首轮失败](<offline-tests-first.txt>)，改正该断言后重跑；不是修改镜像以迎合测试。
6. 离线验证不等于在 SM8550 执行过指令。本轮没有新的真机启动现象，屏幕证据仍引用历史用户观察，未生成合成屏幕/时间线冒充实测。

最新测试结果见 [机器结果](<offline-tests.json>) 和 [测试日志](<offline-tests.txt>)；独立回读见 [FAT 结果](<independent-fat-readback.json>)。重建输出应逐字节一致。

## 下一轮真机顺序与判据

**先 off-5s → off-15s；off 正对照成立后才 on-5s → on-15s。** 每次单独临时启动，不做自动批量循环。设备保持同一供电/按键/USB/bootloader 状态；全程录像，包括命令发出、菜单倒计时、品红带、实际复位。每轮保存命令日志、镜像 SHA、录像/照片哈希、实际现象、slot 只读值。V96 仅在需要重新确认 pre-MMU 显示时作为停住参考；旧 90 秒 ADB=0 不再作为可信计时证据。

从 ios26 目录在 WSL 运行（四个名字依次替换；省略 `--execute` 是离线预览）：

```bash
python3 scripts/prepare-mmu-controls.py
python3 scripts/test-mmu-controls.py
python3 scripts/boot-mmu-control.py V99-off-5s
# 用户把手机进入 fastboot 并准备录像后：
python3 scripts/boot-mmu-control.py V99-off-5s --execute
```

- off 两档的 **实际复位间隔差**应约 10 秒；这才验证计时与 PSCI 在同一 EL1 路径可工作。
- on 两档在 off 对照成立且视觉交接/菜单基准一致时也约平移 10 秒，才构成通过原生 ISB 后执行计时器的积极证据。结合画面、ADB/uptime 多证据，不只凭一条 ADB=1 下结论。
- 没有平移、没有复位、命令超时、ADB 不在线或只有静态色带：均为阴性/证据不足；不直接归为 MMU 前 fault、平台 watchdog 或 DRAM hole。
- 旧 V98 日志只支持 `22:14:54` 标签至 `22:15:05` ADB 首见的 11 秒，缺精确采样窗口、真实复位边界及同条件 V87 配对。其余旧“42s/46s/90s 未回 Android”按 CRLF 缺陷待重新采样。

涉及 flash、分区写入、slot 修改另行取得用户确认。当前未执行这些操作，也未重启手机。


## Published bundle scope

This is an isolated snapshot, not a replacement of remote main. Original images, complete live FDT, raw Android logs, private backups and credentials are excluded. Local source/integrity hashes refer to the original host evidence; publication may rewrite links in this report. Supply the hash-matching V87 image locally before rebuilding. Original sibling UniXNU references remain local project context.
