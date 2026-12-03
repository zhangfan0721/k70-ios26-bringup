# V109 校准通过；qusno1 同机型参考对照

## 本轮实机校准

2026-12-03 17:02:31 单次临时启动 V109-exception-calibration，镜像 SHA256 `401a140ccf65222fbf456cd74958fa6df2545e6ac005562a9bdb20302c1a448c`，Sending/Booting OKAY。用户随后提供附件 SHA256 `94263f3c6c8bb5c19e44105bee094629cae51310df7f1d3eefec8aba0d22ceb1`，人工读取：

```text
01 FFFFFFF007C03FC0
02 00000000F2000109
03 0000000000000000
04 00000000620003C4
05 00000000FC54793D
06 FFFFFFF007ED8000
07 FFFFFFF007EE0000
08 0000000000000004
09 0000000000000000
0A FFFFFFF00752C000
```

01/02 与主动 BRK #0x109 的地址及 ESR 完全对应，异常捕获/无栈显示路径通过本轮硬件校准。这不是原未知故障。SPSR.M=4、向量号0对应当前 EL 使用 SP0 的同步异常；SP_EL0 对应已知 intstack_top，入口 SP 对应 excepstack_top。SCTLR.M=1 是异常入口读回，随后捕获器清 M 绘图。SP 指针吻合不证明相关页可写。复现版尚未启动。

## 外部参考范围

只读核对 `qusno1/UniXNU-vermeer` 的提交 `2b350fb0ed773978e59f5fceb595ca0edf93648a`，12 份来源通过 Git blob SHA 校验保存在本地，未执行或应用下载的代码。[来源清单](<reference-qusno1/reference-manifest.json>)。

### 与当前问题直接相关

[porting.toml:58–63](<https://github.com/qusno1/UniXNU-vermeer/blob/2b350fb0ed773978e59f5fceb595ca0edf93648a/porting.toml#L58-L63>) 记录多轮早期布局问题：owned window 4.75 GiB 导致高地址分配与声明的 DRAM 范围不匹配；改为256 MiB后仍记录过同 EL 同步外部 Data Abort，FAR `0x218f44000` 在内存空洞；另一轮记录 FAR `0xe8004000` 及低地址声明跨洞。其阶段判断有历史前后变化，不拼成同一轮轨迹，也不据此认定我们有同一故障。

我们已有 ADT 核对记录仍是 dram-base=`0x80000000`、dram-size=`0x80000000`、darwinboot-memory-size=`0x10000000`；与当前高地址实际加载窗口之间的关系值得优先核实。这是 XNU 的 ADT/页表输入层，和 V107 修改的 UEFI 高区分配描述符是不同层。后续先用已校准的复现版取实际 ELR/ESR/FAR，再据异常类型判断这条线索。

### 有用，但阶段更靠后

- [framebuffer console 补丁](<https://github.com/qusno1/UniXNU-vermeer/blob/2b350fb0ed773978e59f5fceb595ca0edf93648a/patches/xnu/vermeer-framebuffer-console.patch>) 在 kernel_bootstrap_thread 切换到 video/text console；其公开实机报告记录滚动内核日志、BSD/IOKit/APFS，适合越过当前启动汇编边界后移植，不是当前 SUB SP 的直接修复。
- `kernel-ctrr-to-be-enabled=0` 解决其后续 bsd_init/dtrace 断言，应按我们的实际 ADT 和版本核对，而非同轮盲目加参数。
- `vermeer-kernel-stack-shift.patch` 是4K页下动态内核线程栈及guard对齐逻辑，不能混同当前 boot intstack 上的 SUB SP。

### 不应误用

BootWatchdogPolicy.c 是 launchd 策略占位，BootReset.c 也是空实现，不是解决早期自动重启的现成补丁。对方当前 board.toml 是 iPadOS27.0.1-24A446，我们是 iOS26.6.2-23G90；地址、版本绑定参数和整份配置不直接覆盖。

## 下一步

固定当前镜像输入，启动已打包 V109-exception-repro。捕获实际 ELR/ESR/FAR 后，再决定检查 ADT/物理窗口、取指/数据页权限或其他路径。外部参考能明显缩小范围，但当前没有把参考案例或主动 BRK 当成我们未知重启的根因。
