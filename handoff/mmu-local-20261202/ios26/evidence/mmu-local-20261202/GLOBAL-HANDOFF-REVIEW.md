# 全局交接分析：发现高内存声明跨过实机缺口，栈故障未定案

报告时间：2026-12-03 15:08（Asia/Shanghai）。范围：实际发送镜像、嵌入 FAT/config、实际固件压缩内容与 DarwinBoot 机器码、捕获的 K70 live FDT，以及 V106/V103 同环境录像。未进行新设备启动、分区或 slot 变更。

## 1. 当前正对照没有复现，暂停栈序言定位结论

- V106：13:51:13 临时启动 Sending/Booting OKAY，281 帧录像未见青带；9.333333 秒末帧 Redmi，重启原因未核实。
- 原样 V103：14:01:21 临时启动 Sending/Booting OKAY，434 帧录像未见黄带；4.833333 秒菜单，9.666667 秒暗。两轮 30 秒主机窗口均未见 ADB，不作内核结论。
- V103 镜像 SHA256 仍是 `979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107`，与原先黄带正例相同。过去那次积极证据保留，但它不保证当前环境的交接可复现；具体变化因素未查明。

因此现有证据不足以认定 `sub sp`、第一条 STP 或整个栈映射就是故障点。停止继续移动同类栈探针。

## 2. 新发现：实际固件的高内存区声明跨过 live FDT 的 2 MiB 缺口

从当前镜像解开 gzip 和 LZMA，而不是只看源码，定位到三份同样的内存描述符：

| 项目 | 地址范围（右端不含） |
| --- | --- |
| 固件高区声明 | `0x880000000–0x8BB300000` |
| K70 live memory/reg 第一段 | `0x880000000–0x8B9D00000` |
| live memory/reg 未列入的缺口 | `0x8B9D00000–0x8B9F00000`，2 MiB |
| live memory/reg 后续段 | `0x8B9F00000–0x8BBD00000` |

三份固件描述符的资源类型均为 SystemMemory（0）、EFI 类型均为 ConventionalMemory（7）。这不是只存在于注释里的差异，而是实际打包数据与本机已捕获内存视图不一致。

**边界：** Linux memory/reg 未列入不等于物理 DRAM 一定不存在，可能是保留或受保护区域；尚未抓到本轮 UEFI live memory map、实际分配命中或相关 FAR/ESR，所以这不是本次启动根因定案。它是应优先处理的板级输入风险。

本轮 kernel owned window 为 `0x880004000–0x890004000`，完整落在 live RAM 段内，且未发现与捕获树中显式 no-map/reg 区间重叠。因此没有证据说 XNU 当前 256 MiB 窗口本身直接跨过这个洞；若此洞相关，更可能经 UEFI 的其他分配路径影响交接。

[实机内存与固件描述符比较](<global-handoff-20261203/memory-map-comparison.json>)。

## 3. 排除了两个旧方向，且发现源码快照不能代表实际固件

**旧的同时清 SCTLR.C/I 问题没有残留在当前 DarwinEnter。** 实际打包 DarwinBoot SHA256 为 `54f9f0928bfff1427eab8922a9969f5eec5fa239fcf49d2e43cbc12e0c5dfb78`。RVA `0x4898–0x48A4` 读 SCTLR、只清 M、写回并 ISB，C/I 保留。不能因此排除所有缓存问题，但不再把“打包还带旧 C/I 补丁”作为候选。

**旧低地址区 `0xE671D000` 在实际固件中已是 Reserved。** 本地源码快照仍显示 SYS_MEM/Conv，而三份打包描述符实际为资源类型 5、EFI 类型 0；V87 工作流也明确有预留修正步骤。不能看到旧源码就再次认定这段还在被当作可用 RAM，更不能用旧源码全量覆盖构建树而退回该修正。

[实际固件提取记录](<global-handoff-20261203/active-firmware-report.json>) · [选出的交接反汇编](<global-handoff-20261203/packaged-handoff-selected-disassembly.txt>)。

## 4. 仍存在交接观测盲区

实际驱动包含 GetMemoryMap / ExitBootServices 的成功分支到 DarwinEnter，及后续 cache maintenance、清 M、TLBI、`br x1`；但静态存在这些代码，不证明本轮都执行成功。

DarwinEnter 原有 MMU-off 青色标记仅写顶部 32 KiB。按 5760 字节行跨度计算，不足 6 条面板扫描线；普通广色带扫描也不覆盖这种极细顶边标记。因此当前“未见内核大色带”不能区分 ExitBootServices、关 MMU/分支交接、内核取指或显示可见性问题。还缺本轮加载 RAM 代码身份、异常 ELR/ESR/FAR 以及交接后的寄存器实测。

## 5. 已准备的最小修正与下一实验

已生成并通过 `git apply --check` 的候选补丁：仅把高 bank 长度 `0x3B300000` 收紧到 `0x39D00000`，保守停在缺口之前。这个临时实验同时暂不发布缺口后原声明内的 20 MiB 有效尾段；当前 XNU owned 256 MiB 不变。保留现有低地址 Reserved 修正，不改 XNU 栈、页表或 V103 代码。

[候选补丁](<global-handoff-20261203/qualify-highbank-live-fdt.patch>) · [候选状态](<global-handoff-20261203/highbank-qualification-candidate.json>)。

**补丁未应用，固件未重建，尚无修正后真机结果。** 下一轮应将这一个板级输入变化与原样 V103 配对试验；如仍无积极信号，再直接对固件交接边界做稳定的大面积见证，而不是继续逐条移动栈探针。现阶段不宣称根因已解决，也不宣称 M2-full 完成。

按用户要求，后续只做实际改动相关检查、待发镜像哈希与真实启动/画面记录，不重复既有全套模型、分类器及回归套件。

## 15:27 后续实施

已在外层 SEC 另定位到第四份高区表，并在 V107 中与三份压缩 DXE 表同步收紧。使用实际固件的数据修改及重封装，未用旧源副本覆盖构建树；保留 gzip 后附加 DTB、BootShim、完整 FAT 和 V103 XNU。镜像已构建并针对性验证，尚未上机；不改写本报告此前的因果边界。[V107 详情](<V107-HIGHBANK.md>)。
