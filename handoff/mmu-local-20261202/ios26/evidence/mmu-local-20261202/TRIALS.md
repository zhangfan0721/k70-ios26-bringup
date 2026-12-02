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

on-5s 镜像 SHA256 `5051ede44fc3602cf953b34aa16d0b1b4d8967bd2d9624b510eecdd89947e2d6`。fastboot Sending/Booting OKAY、exit=0；ADB 首见 39.497 秒，uptime 推算 Android kernel start 23.663 秒，boot ID 改变，slot 前后 a。与最近 off-5s 的 kernel start 估计相差约 -0.045 秒。其屏幕录像尚待用户提交，不用时序接近直接宣称 MMU/ISB 活性已证。

后续按用户要求不再安排多档延迟复测；先判读 on-5s 的实际画面，并离线核对恢复原生路径后的下一个内核检查点。仍保留原 off 正对照未完成验收的证据边界，不把用户调整实验顺序当作证据补齐。

完整机器摘要与日志哈希：[trial-summary](<trial-summary.json>)。原始日志保留在本目录 trials 子目录；不以推算值冒充屏幕现象。
