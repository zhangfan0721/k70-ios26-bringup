# V108：固定 V107 固件，检查原生 SUB SP 后可达性（已上机，未见宽青带）

2026-12-03 15:58（Asia/Shanghai）。遵照用户要求，仅完成打包及改动相关检查，没有设备命令。

## 单一检查点

V107 已有黄带照片，积极边界在 `_arm_init` 的 PACIBSP 之后、SUB SP 之前。V108 使用同一 V107 固件，搭配已有 V106 内核：

- `0xfffffff007c03fbc`：保留 PACIBSP。
- `0xfffffff007c03fc0`：恢复原生 `sub sp,sp,#0xd0`。
- `0xfffffff007c03fc4`：第一条 STP 改为分支，进入既有见证槽；不执行真正栈存储。
- 见证槽两条选色指令改为青色。相对 V107 的全部内核差异严格限定为这四个指令字。

第三条**宽青带**表示到达原生 SUB SP 之后、首笔 STP 之前；它不同于固件顶部那条细青线。无宽青带仅代表未取得本轮见证，不直接判定 SUB SP 异常。没有 AT 查询、计时器、自动复位或页表修改。

## 打包与针对性验证

固件字节与 V107 完全相同，包含四份高内存边界修正、低区 Reserved、BootShim 和附加 DTB。FAT 独立 mtools 回读确认仅内核改变，配置/ADT/root-policy 等文件不变；Android boot ID 重算正确，镜像长度与 V107 相同，入口反汇编与四字差分均已核对。启动工具只运行了离线计划，未接触设备。没有重复旧整套回归、模型或分类器测试。

- 镜像 SHA256：`cd2ea7abdb1448453a44064bffcd466210550612f33f7f92689d676f48700890`
- XNU SHA256：`22ba94eb71e977169b0acf09aecfd893ad37212bfb9dfeb003695e498dfdb6c7`
- 固件 SHA256：`b52d67a41bcc50ad0b33bb62a5157e0f531eee34c6e6a9a1eb5fb2591f57d3c1`
- 镜像字节数：68,841,472。

[构建器](<../../scripts/prepare-mmu-qualified-before-store.py>) · [清单](<controls/qualified-before-store-manifest.json>) · [入口反汇编](<controls/V108-qualified-before-stack-store-entry-disassembly.txt>) · [见证槽反汇编](<controls/V108-qualified-before-stack-store-cave-disassembly.txt>) · [离线启动计划](<v108-offline-plan.json>)

如本轮出现宽青带，下一检查可保留第一条真实 STP 并在其后观测；尚不宣称真实栈写入成功。真机临时启动仍需现场录屏/手动恢复就绪，无 flash、分区写入或 slot 修改。
