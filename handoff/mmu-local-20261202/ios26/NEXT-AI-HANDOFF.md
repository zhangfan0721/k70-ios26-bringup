# Redmi K70 iOS 26 主项目接续入口

**交接时间：2026-12-03 17:21，Asia/Shanghai。用户要求整理后交由其他 AI 推进；本会话到此停止新增设备试验。**

## 1. 先看结论，不从头重复计时探针

- 主项目目标仍是 Redmi K70/vermeer、SM8550 上的 iOS 26 移植；当前 profile 为 `ios-26.6.2-23G90-iphone18_3`，原生 XNU 基线 `12377.121.6`。
- 当前不是完整系统已启动。M2-full、真实滚动日志、实际页粒度、后续 pmap/BSD/设备驱动等仍未完成。
- 已推进到 **V109 异常捕获器实机校准通过**。下一步运行已打包的 **V109-exception-repro**，而不是重做 V99 的 5/10/15 秒计时层。
- 用户要求减少繁杂步骤：只做实际改动相关检查、待发镜像哈希、一次临时启动和真实画面归档，不重复旧整套模型/分类器/回归，也不在每个检查点重新审查全项目。
- 自动目标当前保持 paused/disarmed；没有运行中的后台试验。整个移植目标没有标记完成。

## 2. 最新真实证据

### V109 校准：已通过，不是未知故障

17:02:31 单次临时启动校准版，Sending/Booting OKAY。用户照片附件 SHA256：
`94263f3c6c8bb5c19e44105bee094629cae51310df7f1d3eefec8aba0d22ceb1`。

```text
01 FFFFFFF007C03FC0   ELR_EL1
02 00000000F2000109   ESR_EL1：主动 BRK #0x109，EC=0x3C
03 0000000000000000   FAR；对本轮 BRK 无故障地址意义
04 00000000620003C4   SPSR_EL1，M=4：EL1t
05 00000000FC54793D   异常入口 SCTLR_EL1，M=1
06 FFFFFFF007ED8000   SP_EL0，吻合 intstack_top
07 FFFFFFF007EE0000   异常处理器入口 SP，吻合 excepstack_top
08 0000000000000004   CurrentEL 原始编码
09 0000000000000000   当前 EL、SP0 同步异常槽
0A FFFFFFF00752C000   安装前 VBAR_EL1
```

**01/02 与注入位置及立即数精确对应，异常送达/寄存器保存/无栈输出路径本轮现场校准通过。** 不把这次主动 BRK 当作旧重启的故障原因。SP 地址吻合也不证明栈页可写。

原图在当前对话附件；已落盘 SHA、人工抄录和判读，没有伪造本地原图路径。[校准及外部参考记录](<evidence/mmu-local-20261202/V109-CALIBRATION-AND-REFERENCE.md>) · [照片/试验关联](<evidence/mmu-local-20261202/video-associations.json>)。

### 之前的边界

- V107：修正四份固件高区长度后，照片取得蓝/品红/黄带，证明该轮原生 RET 到高 VA `_arm_init` 并通过 PACIBSP；SUB SP 在该版被探针分支替代，没有执行。
- V108：固定 V107 固件，恢复 SUB SP、首笔 STP 前画青带；录像未取得宽青带，后续出现 Redmi。读回 Android 的粗粒度启动原因是 `bootloader`，不是具体复位根因，也不证明故障就在 bootloader。
- 更早的原样 V103 对照曾有黄带，也曾未复现。因此 V107 单次恢复没有将高区缺口因果定案；V108 阴性也没有定位到 SUB SP。

[全局分析](<evidence/mmu-local-20261202/GLOBAL-HANDOFF-REVIEW.md>) · [V107 结果](<evidence/mmu-local-20261202/V107-RESULT-AND-DIRECTION.md>) · [V108 结果](<evidence/mmu-local-20261202/V108-RESULT.md>)。

## 3. 下一步：已有镜像直接复现，不先混入外部补丁

两版均为 **68,841,472 字节**。本次交接重新计算哈希，与清单一致：

| 镜像 | SHA256 | 状态 |
| --- | --- | --- |
| [V109-exception-calibration.img](<evidence/mmu-local-20261202/controls/V109-exception-calibration.img>) | `401a140ccf65222fbf456cd74958fa6df2545e6ac005562a9bdb20302c1a448c` | 已上机并校准通过 |
| [V109-exception-repro.img](<evidence/mmu-local-20261202/controls/V109-exception-repro.img>) | `92b615b2ab6236b689519dc6594f7dd5ba96ee057bb2cc659df729d2438bae5d` | 已打包，**尚未上机** |

两版内核严格只差一个指令字：`0xfffffff007c03fc0` 的 BRK 换为原生 `sub sp,sp,#0xd0`。第一条 STP（`0xfffffff007c03fc4`）仍被分支替换，没有真实栈存储。

本地 WSL 工作目录与命令：

```sh
cd '/mnt/d/DeepSeek Harness/XUNiosk70/ios26'
# 离线计划：核对镜像，不执行设备命令
python3 scripts/boot-mmu-control.py V109-exception-repro

# 仅在用户现场录屏及手动恢复准备好后，单次临时启动
python3 scripts/run-mmu-trial-cycle.py V109-exception-repro --screen-ready
```

复现结果：

1. **橙带＋数字表**：保存完整表，先解 ELR/ESR，再按异常类型判断 FAR 是否有效；按当前镜像反汇编故障地址。
2. **宽青带**：到达原生 SUB SP 后、首笔 STP 前；尚不证明栈写入成功。
3. **无记录而重启**：不宣称没有异常。考虑安装点以前、其他异常级别、被屏蔽 SError、外部复位、捕获器映射/显示路径等覆盖边界；不要直接记为 SUB SP 失败。

[实现与覆盖边界](<evidence/mmu-local-20261202/V109-EXCEPTION-CAPTURE.md>) · [清单](<evidence/mmu-local-20261202/controls/exception-capture-manifest.json>) · [构建器](<scripts/prepare-exception-capture.py>)。清单中的 `device_execution: NOT RUN` 是构建当时快照；最新校准事实以本交接、照片关联和实机结果文档为准。

## 4. 固件与源代码的关键区别

V107 及 V108/V109 使用的固件，是以实际旧固件为基础做**数据修改后重封装**，不是全量 UEFI 重编译：

- 四份高区表（SEC、BdsDxe、SimpleFbDxe、IortDtDxe）的长度由 `0x3B300000` 收紧为 `0x39D00000`，止于 `0x8B9D00000`。
- 捕获 live memory/reg 未列入 `[0x8B9D00000,0x8B9F00000)` 2 MiB。保守实验也暂不发布其后原声明范围内的20 MiB有效尾段。
- 当前 XNU owned 256 MiB 窗口 `[0x880004000,0x890004000)` 自身不跨这个缺口；尚无实际分配命中该缺口的证据。
- 四份低地址 `0xE671D000` 区间在实际固件里已经 Reserved，**本地旧 MemoryMapLib 源副本仍有过时声明**。重建时保留现有 CI 低区修正，再应用高区候选，避免倒退。
- BootShim 192 字节和 gzip 后附加的808,716字节 DTB 已完整保留。固件不是只有一个 gzip 流；重封装不得丢弃附加 DTB。

[高区源候选补丁](<evidence/mmu-local-20261202/global-handoff-20261203/qualify-highbank-live-fdt.patch>)未应用到本地旧源副本；实际镜像四份表已修改。[固件构建器](<scripts/prepare-mmu-highbank.py>) · [实际内存对比](<evidence/mmu-local-20261202/global-handoff-20261203/memory-map-comparison.json>)。

## 5. 用户指定外部仓库：能参考，但不要照抄配置

已只读核对 [qusno1/UniXNU-vermeer](<https://github.com/qusno1/UniXNU-vermeer>) 提交 `2b350fb0ed773978e59f5fceb595ca0edf93648a`，12份来源通过 Git blob SHA 核对，**没有执行或应用下载代码**。[来源清单](<evidence/mmu-local-20261202/reference-qusno1/reference-manifest.json>)。

最相关线索：其 [porting.toml:58–63](<https://github.com/qusno1/UniXNU-vermeer/blob/2b350fb0ed773978e59f5fceb595ca0edf93648a/porting.toml#L58-L63>) 记录过 early DRAM/owned window/页表范围不一致和内存空洞上的同步外部 Abort。多轮记录的阶段描述有前后变化，不拼成同一次现场。

我们的[已核对 ADT 记录](<evidence/mmu-local-20261202/adt-entry-inputs.json>)仍为 `dram-base=0x80000000`、`dram-size=0x80000000`、owned size `0x10000000`。应核对它与当前高地址实际加载窗口、XNU读取逻辑的关系；这是 **ADT/启动页表层**，不是 V107 所修改的 **UEFI 分配表层**。先抓复现异常，再做最小修正。

其 framebuffer-console 补丁和真实滚动日志报告适合越过当前汇编启动阶段后参考。stack-shift 补丁解决动态线程栈guard对齐，不等于当前 boot intstack 的 SUB SP；BootWatchdogPolicy/BootReset 是占位或空实现，不是当前重启的现成修复。其当前 profile 为 iPadOS27.0.1，我们为 iOS26.6.2，地址和整份ADT/配置不直接覆盖。

## 6. 记录、发布与现场约束

- 总纲：[PROJECT](<PROJECT.md>)；流水：[PROGRESS](<PROGRESS.md>)；原始命令日志在 [trials目录](<evidence/mmu-local-20261202/trials/>)。
- 工作区为 `D:/DeepSeek Harness/XUNiosk70`，WSL 对应 `/mnt/d/DeepSeek Harness/XUNiosk70`。大镜像和原始视频在本地，不在公开分支；仅克隆分支并不包含完整试验输入。保留当前工作区和controls里的全部历史产物。
- 设备：serial `1f35b0a7`，product `vermeer`。工具路径由现有启动脚本提供；没有从 UEFI/XNU 到主机的可用串口日志。
- 设备最后有校准停屏照片，交接时未额外查询设备状态；不假定用户已手动恢复。
- 只允许既有单次 `fastboot boot` 流程；flash、分区写入、slot修改仍需用户明确确认。不要自动重试失败启动或自动恢复。
- 发布仓库：`zhangfan0721/k70-ios26-bringup`，独立分支 `bringup/mmu-v99-local-20261202`；文档/源码发布前缀 `handoff/mmu-local-20261202/ios26/`。本轮不改 main。
- 当前快照没有依赖本地 Git 提交来发布。使用现有[Git Data 发布器](<scripts/publish-mmu-review.py>)维护白名单、基于远端最新树保留远端改动，不初始化新仓库或强推覆盖。大镜像、原始个人画面、提取固件流和私有凭据不发布。
- 最终交付提交见交付消息和本地[发布回执](<evidence/mmu-local-20261202/publish-receipt.json>)。本交接整理不代表主项目或 M2 完成。
