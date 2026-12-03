# V106：原生 SUB SP 后、首笔 STP 前的最小可达性对照（离线通过，未上机）

## 为什么暂不改页表

V103 有高地址入口黄带；V104 没有栈序言完成白带；V105 没有红/绿写翻译结果。[真实录像及边界](<VIDEO-REVIEW.md>)。这使入口后早期栈序言成为排查候选区，但没有读数证实具体栈映射故障。直接修改页表会把未确定的假设带入下一轮，故本轮先剥离查询逻辑。

## 四个指令字的最小变化

直接以真机出现过黄带的 V103 镜像为基线：

1. `_arm_init+4` 恢复原生 `sub sp,sp,#0xd0`。
2. `_arm_init+8` 的第一条真实 STP 替换成通向既有见证槽的直接分支。
3. 只改原见证槽两条选色指令，黄色变为**青色（cyan）**，高地址检查、PA 相等别名切换、M=1 检查和关 M 后绘图全部与 V103 相同。

不调用 AT，不读 PAR，不执行真实栈存储，不访问探针栈，不引入向量、计时器或 PSCI。编译后的见证代码 132 字节；相对 V103 内核差异严格限定在上述四个指令字，机器码与改色后重新汇编结果一致。

## 已验证

镜像 SHA256 `da73cc254b517c86eb7469936c75e173252e85f33ae5007f775ff8a479393b11`，内核 SHA256 `22ba94eb71e977169b0acf09aecfd893ad37212bfb9dfeb003695e498dfdb6c7`。独立 mtools 全文件回读只有内核变动，固件保持原样，boot ID 正确，逐字节重建相同，18 项离线回归全部通过。

[构建脚本](<../../scripts/prepare-mmu-before-store.py>) · [清单](<controls/before-store-manifest.json>) · [入口](<controls/V106-before-stack-store-entry-disassembly.txt>) · [见证槽](<controls/V106-before-stack-store-cave-disassembly.txt>) · [原生 RET](<controls/V106-before-stack-store-ret-disassembly.txt>) · [离线日志](<offline-tests.txt>)

## 追加：独立机器码路径核验

使用单独的 Mach-O 段解析与受限指令解释器，不复用构建器的地址转换逻辑，核对了 V106 的原生 SUB SP、条件分支、高低地址切换，以及首次显式数据加载发生在清 M 并执行 ISB 之后。4 组离线模型情形通过：正常高地址/M=1、虚拟与物理基址共同偏移 2 MiB、低地址入口、高地址但 M=0。后两种停在绘图之前，前两种到达绘图资格点。

LLVM 符号表独立读出 `_intstack_top=0xfffffff007ed8000` 与 `_excepstack_top=0xfffffff007ee0000`。按链接地址作为模型输入，SUB 后 SP 为 `0xfffffff007ed7f30`，首个写目标 `0xfffffff007ed7fa0`，最后一个 8 字节写目标 `0xfffffff007ed7ff8`。这些是静态推导，不是设备读回；模型不模拟页表、真实取指、PAC/BTI 验证、异常或显示行为，也不代替真机试验。

[独立审计源码](<../../scripts/audit-mmu-before-store-path.py>) · [四组模型轨迹](<v106-path-audit.json>)

## 真机判读与下一分支

- **一条青带**：本轮已执行原生 SUB SP 并到达首笔 STP 之前。V105 的查询路径另查，下一次可在保留第一条真实 STP 后观测；仍不宣称 AT 或真实存储已通过。
- **没有青带**：未得到这个控制点的积极证据；先用同环境 V103 入口正对照检查非确定性交接/观测，不认定 SUB SP 本身失败。
- 如果 V103 入口控制也未复现，暂停沿函数前后移动探针，转查交接一致性；不能用跨时段单次正结果为其他轮担保。

单次临时启动前需现场录屏及手动恢复就绪；如停屏，拍照后手动重启。此版尚未上机，无新设备结果。
