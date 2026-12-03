# V105：首笔原生栈写入前的 EL1 写翻译诊断（离线通过，未上机）

## 本轮范围

V103 已真机证实原生 RET 到达高 VA `_arm_init`；V104 没有取得完整栈序言通过的白带。V105 只在第一笔真实栈存储之前观察状态，尚不宣称根因已查明或已修复。

以固定哈希 V103 镜像为基线，恢复 `_arm_init+4` 原生 `sub sp,sp,#0xd0`，将 `_arm_init+8`（`0xfffffff007c03fc4`）的第一条 STP 改成终止诊断分支。捕获 `SP+0x70` 与 `SP+0xc8` 的 `AT S1E1W` / `PAR_EL1.F`，分别覆盖六对原生栈保存的首个与最后一个 8 字节写入地址。没有执行或代替真正栈存储。

## 实现与判读

- 必须先在高 VA 到达探针，保留原生 RET、PACIBSP 与 SUB SP。
- 使用实际 SP，而不是按源码常数猜测栈地址；两次 AT 后分别 ISB、读 PAR。
- 分支到 PA 相等别名，确认低地址执行且 SCTLR.M=1 后，仅清 M，再访问物理 boot_args/帧缓冲。
- 品红带下方一条**绿带**：两个端点的 PAR.F 都为 0，且确实执行到了 SUB SP 之后。
- 一条**红带**：至少一个端点的写翻译报错。此版合并两个 F 位，不区分哪个端点。
- 无标记：没有积极见证，不据此断言某条栈指令异常。AT 也不验证 SP 对齐、整段连续映射、实际 STP 完成或后续内核初始化。
- 主动停屏，无定时器或 PSCI 自动复位；取证后手动重启。启动前要求现场录屏/手动恢复就绪。

## 产物与验证

镜像 SHA256 `5db80ad3c1db8c2313b9c7b0ad06dc7809b9d8933922324e0aa6d0e831a1d18b`，内核 SHA256 `32c85f60994a00ddb52c2101c20f84059f7ac439d8840d5a10baed6604394066`。188 字节探针置于 192 字节已校验空间。原生固件及其他 FAT 文件不变，封装 boot ID 已重算。独立 mtools 全树回读、逐字节重建及 17 项离线回归全部通过，包含两次 AT S1E1W 的真实指令字、SP 偏移、条件选色、无栈访存和录屏就绪门槛。

[构建脚本](<../../scripts/prepare-mmu-stack-write.py>) · [镜像清单](<controls/stack-write-manifest.json>) · [入口反汇编](<controls/V105-stack-write-translation-entry-disassembly.txt>) · [探针反汇编](<controls/V105-stack-write-translation-cave-disassembly.txt>) · [离线检查](<offline-tests.txt>)

此记录尚无 V105 真机结果。依结果选择下一分支：红带则进一步显示 PAR 错误码/核对启动页表；绿带则保留第一条原生 STP，并验证其后的可达性，不能把 AT 成功当作实际写入成功。
