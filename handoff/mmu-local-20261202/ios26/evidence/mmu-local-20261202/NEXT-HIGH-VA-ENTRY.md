# V103：真机确认原生 RET 到达高地址 `_arm_init`

V102 已真机读回 `SCTLR_EL1.M=1`，并确认 `AT S1E1R` 对原生返回地址的读翻译未报错；它没有真正执行该高地址上的指令。V103 专门检查这一差异，不继续测试延迟。

## 镜像与差异

- 镜像 SHA256：`979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107`；内核 SHA256：`439e7959fe82cdcd095f941b0d527986d81f03f453d4282eb07ddf7a34f98122`。[镜像清单](<controls/high-va-entry-manifest.json>)。
- 以 V99-on-5s 为基线，恢复 `0xfffffff007533438` 的原生 MOV，保留后面的 CPACR、TPIDR、启动参数地址换算及 `0xfffffff007533450` 的 `RET`。[原生返回路径反汇编](<controls/V103-high-va-entry-ret-disassembly.txt>)。
- `_arm_init` 的首条 `PACIBSP`（`0xfffffff007c03fbc`）保持原样，仅将第二条、原 `sub sp,sp,#0xd0` 改为直跳诊断槽。[入口反汇编](<controls/V103-high-va-entry-entry-disassembly.txt>)。
- 诊断槽先检查实际执行 PC 的高位，再以 `VA - x22 + x23` 计算绘图分支的 PA 相等别名；从该低地址别名开始执行、确认 `M=1` 后才清 M，执行屏障并访问 boot_args/帧缓冲。不在高 VA 关闭 MMU，不在探针中访问栈。不新装异常向量，不调用 PSCI。[诊断槽反汇编](<controls/V103-high-va-entry-cave-disassembly.txt>)。

## 离线验证

`python3 scripts/prepare-mmu-high-va-entry.py` 以基线哈希和指令字校验前置条件。首轮体积断言在写出前发现实际汇编是 132 字节而非预计的 128 字节，修正为经字节验证的 144 字节窗口；实际机器码 132 字节，剩余填零，镜像大小未改变。重建逐字节一致，差异限于两个指令位置和已检查的诊断槽；mtools 独立读回证实 FAT 内仅 `kernel.macho` 改变。15 项回归全过，包括 V103 的无设备 dry-run、录屏就绪门槛、原生返回路径、分支目标和绘图前指令顺序。[离线日志](<offline-tests.txt>)。

## 真机与判读

- 预期在蓝、品红之后出现**一条黄色带**，而不是 V102 的两条绿带。黄色证实本轮受测镜像经原生 RET 实际取指到达高 VA `_arm_init` 的前两条指令，并在栈序言之前进入终止探针。它不证明原栈序言、`arm_vm_init` 或 M2-full 已完成。
- 无黄色仍是不确定：可因高 VA 未到达、PAC/分支、高低别名切换或绘图未完成等任一环节造成。ADB 缺席或回 Android 的时间均不代替画面。
- 12-03 02:35:30（Asia/Shanghai）单次 `fastboot boot` 后，照片出现完整黄带，确认原生 RET 到达 `_arm_init` 高地址并越过 `PACIBSP`。[照片判读与日志时间线](<VIDEO-REVIEW.md>)。镜像清单的 `NOT RUN` 是构建时快照，真机状态以试验记录为准。
- 下一步只移动第二个探针：恢复 `_arm_init+4` 的 `sub sp,sp,#0xd0`，保留六对 `stp` 原生栈保存和 `add x29,sp,#0xc0`，在 `0xfffffff007c03fe0`（原 `mov x19,x0`，第一次全局读之前）设置终止见证。若通过，便确认整个原生栈序言成功；若没有标记，才缩小到序言/观测路径做成对对照。不启动下一版前先完成离线检查。
