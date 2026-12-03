# V104：原生栈序言后的白带未观察到

## 本机构建与校验

在 Windows 工作区 `D:\DeepSeek Harness\XUNiosk70\ios26` 上，通过 WSL 的 `/mnt/d/DeepSeek Harness/XUNiosk70/ios26` 运行 `python3 scripts/prepare-mmu-high-va-entry.py --stack-prologue`。这是基于已固定哈希的 V99-on-5s 镜像，只汇编 AArch64 诊断探针并重封装，不是重新编译完整 XNU 或调用 GitHub Actions。

构建前校验基线镜像与内核 SHA256、原生指令字和空闲区；构建后重新反汇编，逐指令对照 V103（恢复 `sub sp`、移动分支、黄改白三个指令字变化），独立用 mtools 回读完整 FAT 文件树，确认只替换 `kernel.macho`；验证 boot header ID、重建逐字节相同和 16 项离线回归。临时启动前再次哈希校验设备将接收的镜像。镜像 SHA256 `27ab1cad06f73e3e70de4ee27bb4ccbeedf831fee7b1d5e82297a4214f4b4c2e`。见 [清单](<controls/arm-init-stack-manifest.json>)、[入口反汇编](<controls/V104-arm-init-stack-entry-disassembly.txt>) 和 [构建脚本](<../../scripts/prepare-mmu-high-va-entry.py>)。

## 真机结果

12:02:59（Asia/Shanghai）单次临时启动：Sending/Booting OKAY、启动前只读查询 slot a、30 秒内未见 ADB。录像见 UniXNU、转暗、Redmi；未观察到预期白带，重启原因和窗口外 ADB 状态未核实。未执行 flash、分区写入或 slot 修改。详见 [录像判读](<VIDEO-REVIEW.md>)。

V103 的高地址入口见证仍成立。V104 阴性将原生栈序言列为首查方向，不等于故障已定位到 `stp`；本轮也未观察到早期稳定蓝/品红组合。下一步拟在第一条实际 `stp` 之前，用当前 `SP` 计算 `SP+0x70` 至 `SP+0xc8`（此时已执行 `sub sp`），以 `AT S1E1W` 读取 EL1 写翻译结果而不真正写栈。先验证前置到达，再依据结果选择检查映射或保留原生首笔存储做之后的检查点。AT 成功不能代替实际存储成功。
