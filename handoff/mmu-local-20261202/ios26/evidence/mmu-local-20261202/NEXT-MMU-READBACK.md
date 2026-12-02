# V102：真机确认原生 ISB 后 M=1、目标高 VA 读翻译通过

[V102 清单](<controls/readback-manifest.json>)：镜像 SHA256 `adc51f22f816b9894cec717d678368d4f6f764820b4bd3b79a56f7a835135ba7`，内核 SHA256 `9984af82c754f80dfb30f8a3d4a255917b03aa57c7c3c3a06fca0be7e54ef010`。184 字节探针，复建产物逐字节一致；独立 mtools 检查确认 FAT 中只有内核变动，镜像头 ID 正确。[反汇编](<controls/V102-mmu-readback-disassembly.txt>)与[离线回归](<offline-tests.txt>)（14/14）已核对。02:07:25 单次临时启动后，用户照片和视频显示 band3/band4 均绿；已取得 M=1 和 PAR.F=0 的读回证据。详见 [真机画面判读](<VIDEO-REVIEW.md>)。

目标：直接观测原生 ISB 后 SCTLR_EL1.M，以及原生 RET 目标的 EL1 读地址翻译是否报错。

## 已核对输入

- 以已打包、录像出现过 stage1/2 的 V99-on-5s 为基线，不继承 V100/V101 的 C 调用点补丁。
- 原生 ISB 在 `0xfffffff00753341c`，既有 stage3 分支点 `0xfffffff007533438`、cave `0xfffffff0075315c0`。
- 原生 `start_first_cpu` 从 boot_args +8/+16 装入 x22/x23，后续两者会同时调整，不能直接拿调整后的 x22 当原 kernel VA 基址加静态 offset。
- 原生指令在 `0xfffffff0075330c4..330d0` 构造实际高 VA `_arm_init` 的 x30；`common_start` 调用 set_mmu_ttb 时保存/恢复 x30。因此探针应直接用 x30 作为 AT 查询目标，不另猜基址/slide。

## 预期探针顺序

1. 重放被替换的 `mov x0,#0x300000`。
2. `mrs x7,SCTLR_EL1`，保存实际读回值；`mov x8,x30`。
3. `at s1e1r,x8; isb; mrs x9,PAR_EL1`，只读翻译，不跳转或解引用高 VA，也不读 framebuffer/boot_args。
4. `bic x11,x7,#1; dsb sy; msr SCTLR_EL1,x11; isb`，仅清 M 位，保留 C/I 等其他位。此时仍在原身份映射/物理 PC 的 cave；不先跳到高 VA。
5. MMU 关闭后才复用已核对的物理 boot_args/framebuffer PAINT。两条新增条带：band3 对应之前捕获的 M 位（1 绿、0 红）；band4 对应 PAR.F（0 绿、1 红）。x7/x9 的捕获值不被 PAINT 的 x1..x6 scratch 覆盖。红/绿颜色寄存器可预存在 w12/w13，以 tst+csel 替代原静态颜色加载。
6. WFE 自旋保留画面，无计时器、无 PSCI 自动复位。操作员录像/拍照后需按键重启，启动前应明确说明这一行为。

## 约束与离线验收

- 预计约 184 字节，使用 stage3+原本空闲的 stage4 共 192 字节；必须验证 stage4 原字节全零，实际链接大小不过界，不占向量/其他探针。
- stage1/2、SCTLR 写入、原生 ISB/回跳、VBAR、页表、ADT、固件等保持基线不变。唯一内核差分限定到该 192 字节 cave；封装重算 v0 ID、独立 FAT 回读。
- 反汇编确认 MRS→AT→ISB→PAR→只清 M→ISB→绘图的顺序；首次数据加载/存储在关 MMU 的 ISB 之后。无栈、无 literal pool 数据加载、无 FPU、无新异常向量。
- 核对 csel 的条件：M=1 取绿；PAR.F=0 取绿。每个循环前重新 tst，不沿用前一绘图循环的 NZCV。
- 收集器应识别此镜像“预期停屏，不自动回 ADB”，不能把窗口内 ADB 缺席自动判成失败。

## 结果边界

- band3 绿色是原生 ISB 后读取到 M=1 并继续执行的直接证据（显示发生在主动关 MMU 后，报告必须说明这一点）。
- 仅在 band3 绿色条件下解释 band4；PAR.F=0 只证明该时刻 EL1 读翻译未报错，不证明高 VA 指令执行权限、实际 RET 成功、arm_vm_init 或整阶段 5 已通过。
- 无新增条带仍是不确定：不能区分探针未达、AT/切换异常、显示/采样问题。不要将其变成精确 fault 归因。
