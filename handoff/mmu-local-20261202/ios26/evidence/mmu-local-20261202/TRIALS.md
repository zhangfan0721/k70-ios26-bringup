# V99 首轮真机对照（2026-12-02 23:26，Asia/Shanghai）

代码与离线证据已发布到独立分支 `bringup/mmu-v99-local-20261202`，提交 `a8dabf2236f5b780e2d970b1e41e55a7caaf825e`；main 保持 `33ef0699bbec75c30518cca7114165d9e5246725`。本地重建及 12 项离线回归再次通过。

## 实际执行

设备序列号 `1f35b0a7`，model=vermeer，初始 Android 已完成启动。每次执行 `adb reboot bootloader`，只读确认 product/current-slot，随后一次 `fastboot boot`；两轮 fastboot 均 Sending/Booting OKAY、exit=0，设备均重新出现在 ADB，boot ID 各不相同。首轮前后 slot 均 a；第二轮前后值见原始 cycle 日志。没有 flash、分区写入或 slot 修改。

| 试验 | 镜像 SHA256 | boot 发送后 ADB 首见 | uptime 推算 Android kernel start |
|---|---|---:|---:|
| off-5s | `f3306c0eee8efaa5ed9c0a3224e7f6db2ce2ec28df98312f9309a578050ba61d` | 41.341 s | 23.689 s |
| off-15s | `17b8016706a6c93102b673f6fa40764d0d4a9d445e4bc5dd3ff91a07f8ef9d27` | 36.457 s | 20.512 s |

第二轮减第一轮：ADB 首见 -4.883 s；kernel start 估计 -3.177 s，**未出现预期 +10 s 平移**。两指标都不是直接复位时间，未取得屏幕录像；因此 timer/PSCI 正对照未成立，尚不进入 MMU-on 测试，不升级任何 MMU/阶段 5 结论。也不据此断言 fault 在 MMU 前、watchdog 复位或 CNTFRQ=0。

## 第三轮 off-5s 复跑与用户录像

用户确认录像就绪后，23:29:12 再次执行同一 off-5s 镜像；fastboot Sending/Booting OKAY。ADB 首见 39.847 秒，uptime 推算 Android kernel start 23.708 秒；boot ID 再次变化，slot 前后仍 a。与第一轮 off-5 的 kernel start 估计相差约 0.020 秒，但未将此重复性当作 timer 正对照已验收。

用户提交视频 SHA256 `2894bc70ea5127c786210ab319d92924f9eedc880600318cd0292b875890f558`。已逐帧检查：19.896556 秒完整蓝/品红带出现，24.655167 秒出现显示清除过渡，约 4.758611 秒；随后画面暗，30 秒帧出现 Redmi。细节、边界和精度见 [录像判读](<VIDEO-REVIEW.md>)。完整视频与个人画面只留本地。

## 用户调整后的下一步：on-5s 已执行

用户明确要求不再重复延迟档位、直接推进下一步，因此未继续录 off-15 或制作 10 秒变体。23:40:35 启动 V99-on-5s：相对 off-5s 内核只将 NOP 恢复为 `msr SCTLR_EL1,x0`，原生 ISB 和计时器保持不变。

on-5s 镜像 SHA256 `5051ede44fc3602cf953b34aa16d0b1b4d8967bd2d9624b510eecdd89947e2d6`。fastboot Sending/Booting OKAY、exit=0；ADB 首见 39.497 秒，uptime 推算 Android kernel start 23.663 秒，boot ID 改变，slot 前后 a。与最近 off-5s 的 kernel start 估计相差约 -0.045 秒。其录像已核实：12.862067 秒完整蓝/品红带，17.310344 秒转暗，25 秒帧 Redmi，屏幕条带间隔约 4.448277 秒。仍不用时序接近直接宣称 MMU/ISB 活性已证。

后续按用户要求不再安排多档延迟复测。两段录像均已判读，原 off 正对照未充分验收的边界保留，不把用户调整实验顺序当作证据补齐。

## V100 离线打包记录（12-02 23:53 当时未上机）

V100-after-arm-vm-init 恢复 `0xfffffff007533438` 的原生 `mov x0,#0x300000`，使内核继续经过 CPACR/返回路径进入 `_arm_init`；从符号和真实 BL 解出 `_arm_vm_init` 调用点 `0xfffffff007c04a2c`、callee `0xfffffff007527b64`。只把该 BL 转到已有 cave，cave 第一条 BL 重放原 callee，callee 返回后才进入同一个 5 秒计时器。调用前参数与 SP 保持不变，不新增向量或 framebuffer 访问。

新 boot SHA256 `4c027c6fdd9818585c6f4ff55d46dff93218799ea7e8b7077fbcd2be0552e65d`，kernel SHA256 `3f492ffa182bda8a747f311fe9abcb8a1c9f2bc84f84fedb1f16f7767efab249`。84 字节 cave、三处差分白名单、原生 ISB/入口不变、v0 ID、独立 mtools 全文件回读均通过；采集器 12 项回归及 V100 默认离线预览通过。清单见 [native-checkpoint manifest](<controls/native-checkpoint-manifest.json>)。截至该记录 V100 未启动。

这一轮问的是是否通过真实 `_arm_vm_init` 返回，不是再次测试延迟档位。阴性结果仍不等于精确 fault 定位。

## 12-03 恢复记录与 V101 准备

首次 V100 在 12-02 23:59 已实际 boot OKAY，用户暂停只中断观测；以 [中断旁注](<interrupted-trials.json>) 保留，不计成功/失败。12-03 00:55 用户要求继续后检查无遗留项目采集进程；ADB 服务就绪后再次执行 V100。

恢复后 00:59:29 的同一 V100 boot OKAY，ADB 首见 38.257 秒，uptime 推算 kernel start 20.378 秒，boot ID 更新且 slot 前后 a。视频 SHA256 `e0ce24e14d2d4dec9fd88c666ca430197063edae28873d12d185ce6a1ec8de42`：5.483 秒仍见菜单，6 秒扫描纹理、6.483 秒暗、15 秒 Redmi；1007 帧没有检出持续蓝/品红带，未取得真实 arm_vm_init 返回证据。详见 [录像复核](<VIDEO-REVIEW.md>)。

下一步 V101-before-arm-vm-init，boot SHA256 `744e77c2b752e2506727bb8016f91fdacee091730595315ea134391fd5b78042`，kernel SHA256 `089894361dc4127ed6da4fd1552037f8a3458763c02aa78a8587651651770311`。相对 V100 仅将 cave 首条 BL callee 改 NOP，一个指令字、4 字节，其他执行路径/5 秒计时/入口探针不变。离线差分、ID、独立内核回读、12 项回归与 dry-run 通过；截至 01:10 未上机。[V101 清单](<controls/before-vm-init-manifest.json>)。

## 01:15 V101 已完成：调用前对照也未取得积极信号

V101 临时启动 fastboot OKAY，ADB 首见 38.281 秒，uptime 推算 Android kernel start 20.222 秒，boot ID 更新、slot 前后 a。镜像仍为 `744e77c2b752e2506727bb8016f91fdacee091730595315ea134391fd5b78042`。和 V100 的 20.378 秒估计相近，不将该时序当作调用点可达证明。

用户短片 SHA256 `64c2f28fdecf0d907b1b960deba1a1b0be6fc7df09c1d85c76baa4799fdeebab`，331 帧，横屏头部在左。按正确方向计算后全帧未检出蓝/品红组合，原始帧见 Silicium→菜单/扫描过渡→暗；片段在 Redmi 之前结束。视频与后来的 ADB 返回分别记录。横屏 ROI 误用已修正，旧不适用扫描保留不采信。

调用前和返回后两版都未获得积极信号，暂不归因 callee 内部。静态核对还确认 `_start_first_cpu` 先由原生指令构造高 VA `_arm_init` 的 x30，`common_start` 在 MMU 后以 RET 转过去；因此仅 V99 身份映射下的定时探针表现，不足以代替高 VA 后续路径验证。下一步拟将 SCTLR.M 与针对实际 x30 的 AT/PAR 结果转成终止诊断色带；这是直接状态证据方案，不再增加延迟档位，尚未构建/上机。

## 02:07 V102 已取得直接状态证据

V102（SHA256 `adc51f22f816b9894cec717d678368d4f6f764820b4bd3b79a56f7a835135ba7`）单次临时启动获 fastboot OKAY；启动前 slot a 为只读查询，主机 30 秒内未见 ADB，未执行分区或 slot 变更。供图及视频第 290 帧均见蓝、品红之后双倍高度的绿色。两个绿色条带分别确认原生 ISB 后 `SCTLR_EL1.M=1` 和实际 x30 高地址读翻译 `PAR_EL1.F=0`；显示前探针主动清 M。见[帧测量与哈希](<VIDEO-REVIEW.md>)。高 VA 取指和原生 RET 到达仍未证实，也未记录本轮手动重启后的结果。

## 02:35 V103：高地址 `_arm_init` 入口已证实

镜像 SHA256 `979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107` 单次临时启动 OKAY；只读查询 slot a、30 秒内未见 ADB。用户照片证实蓝、品红后出现 V103 专用黄带：原生 RET 已跳到高地址 `_arm_init`，越过 `PACIBSP`，在原生栈序言前有意终止。照片哈希见[画面判读](<VIDEO-REVIEW.md>)。

## 12:02 V104：未取得原生栈序言通过的见证

镜像 SHA256 `27ab1cad06f73e3e70de4ee27bb4ccbeedf831fee7b1d5e82297a4214f4b4c2e` 单次临时启动 OKAY；只读查询 slot a、30 秒内未见 ADB。用户视频 484 帧未见预期白带，画面从 UniXNU 菜单转暗，14.500 秒帧出现 Redmi。重启触发原因未核实，不视为某条 `stp` 已失败的证据。见 [构建与后续诊断](<V104-STACK.md>)。[录像判读](<VIDEO-REVIEW.md>)。

## 13:01 V105：未取得写翻译读数；V106 最小对照待测

V105 镜像 SHA256 `5db80ad3c1db8c2313b9c7b0ad06dc7809b9d8933922324e0aa6d0e831a1d18b` 单次临时启动 Sending/Booting OKAY，启动前只读 slot a，30 秒观察未见 ADB。用户视频 413 帧无红/绿见证，13.733333 秒末帧出现 Redmi；重启原因未核实。V105 没有提供栈写翻译报错证据，V104/V105 阴性也不能直接定位到具体指令。[完整判读](<VIDEO-REVIEW.md>)。

V106 以真机正例 V103 为基线，恢复 SUB SP，将见证移至第一条 STP 前，去掉 AT，仅改四个指令字（含两条改色），青带代表到达。镜像 SHA256 `da73cc254b517c86eb7469936c75e173252e85f33ae5007f775ff8a479393b11`，18 项离线检查通过，尚未上机。[差分与后续分支](<V106-BEFORE-STORE.md>)。

## 13:51 V106：未见青带，待原样 V103 同环境正对照

镜像 SHA256 `da73cc254b517c86eb7469936c75e173252e85f33ae5007f775ff8a479393b11` 单次临时启动 Sending/Booting OKAY，启动前只读 slot a，30 秒内未见 ADB。用户视频 281 帧无青带见证：4.833333 秒暗，9.333333 秒 Redmi，重启触发未核实。不将此解释为 SUB SP 已异常。下一轮只复跑原样 V103，成对试验结束后统一同步。[证据与精简流程](<V106-BEFORE-STORE.md>)。

## 14:01 原样 V103 正对照：本轮未复现黄带

同一镜像 SHA256 `979d2dba942c83a9b3ed68a633dd88b7218f37c9b38188da57eea11cd4a34107` 单次临时启动 Sending/Booting OKAY，30 秒内未见 ADB。用户视频 SHA256 `2f4c9875bed675984d05f2986786e3928ef20ccf05acfcd9cfafab1e61f1ed7a`，434 帧未见黄带。过去积极证据保留，但本轮未证实相同入口路径，不再将问题定在栈序言；转查实际固件与板级内存输入。[全局分析及新发现](<GLOBAL-HANDOFF-REVIEW.md>)。

## 15:36 V107：本轮照片取得黄带见证

单次临时启动镜像 SHA256 `93ead53c4c81ba27005ad54c42e854aa3214467a8fbb1c7babb9e7bd13589e7b` Sending/Booting OKAY。用户照片附件 SHA256 `de21f9fab11e5b4a54888b7c0334cbd67ccfb7f2ba3e996d920f2787c50365a5` 可见蓝/品红/黄色宽带，支持本轮原生高 VA 入口/PACIBSP 后的可达性。原生 SUB SP 在此版本被探针分支替代，尚未执行。单次恢复不将内存缺口定为唯一根因。[完整结果与下一方向](<V107-RESULT-AND-DIRECTION.md>)。

## 16:08 V108 与 17:02 V109 校准

V108 录像未见宽青带，后续 Redmi；只读 Android 启动原因是粗粒度 bootloader，不作为故障 PC 或看门狗证据。[V108 完整结果](<V108-RESULT.md>)。

V109-exception-calibration 单次临时启动 Sending/Booting OKAY，用户照片附件 SHA256 `94263f3c6c8bb5c19e44105bee094629cae51310df7f1d3eefec8aba0d22ceb1` 取得 ELR=`0xfffffff007c03fc0`、ESR=`0xf2000109`。与主动 BRK #0x109 精确对应，校准通过；复现版尚未启动，原未知重启原因未定案。[完整读数与外部参考](<V109-CALIBRATION-AND-REFERENCE.md>) · [新AI接续](<../../NEXT-AI-HANDOFF.md>)。

完整机器摘要与日志哈希：[trial-summary](<trial-summary.json>)。原始日志保留在本目录 trials 子目录；不以推算值冒充屏幕现象。
