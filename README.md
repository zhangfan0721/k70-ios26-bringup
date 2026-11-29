# ios26/ 目录索引

目标：K70 (vermeer/SM8550) 跑 **iPhone 17 (iPhone18,3) 的 iOS 26.6.2 (23G90)**

## 文档

| 文件 | 内容 |
|---|---|
| `PROJECT.md` | **项目总纲**（镜像自桌面同名文件）|
| `PROGRESS.md` | **过程记录**（镜像自桌面同名文件）|
| `ref/` | 参考文档 5 份，见下 |

## ref/ 里的参考文档

| 文件 | 来源 | 关键内容 |
|---|---|---|
| `uefi-vermeer-中文UEFI说明.md` | `yyx2025/uefi-vermeer/docs/README-vermeer-zh.md` | M1 的 boot.img 结构、6 条打包断言、splash_region 陷阱 |
| `uefi-vermeer-iOS内核引导说明.md` | `.../README-ios-boot.md` | MH_FILESET→MH_EXECUTE、cpusubtype=0、type=xnu 不能写 dtb |
| `uefi-vermeer-iOS链接诊断.md` | `.../README-ios-link-diagnosis.md` | 链接缺符号的诊断 |
| `uefi-vermeer-触摸说明.md` | `.../README-vermeer-touch.md` | 触摸控制器 |
| `unixnu-fuxi-BUILD-PROGRESS.md` | `SadNutWall/unixnu-fuxi` | probe 分档验证 UFS、owned_memory_size、dyld slide |

## 目录

| 目录 | 内容 |
|---|---|
| `ipsw-out/` | 解密后的镜像（kernel.macho 69MB / os.dmg 9.09GB / systemos.dmg 4.90GB / 其它）|
| `profiles/os/ios-26.6.2-23G90-iphone18,3/` | **生成的 profile.toml** |
| `UniXNU-vermeer/` | K70 板级配置（62 文件）|
| `liblzfse-local/` | 本地 LZFSE 库（解 .aea 用）|

## 工具脚本

| 脚本 | 用途 |
|---|---|
| `aea-key.py` | 从 dmg 取 archive key（苹果 wkms + HPKE）|
| `aea.py` | .aea 解密（已改：支持 AEA_LZFSE_LIB）|
| `extract-iphone18-3-profile.py` | 从 IPSW 提取 profile 参数 |
| `gen-profile.py` | 用模板生成 profile.toml |
| `unwrap-kc.py` | 解 IM4P+LZFSE 的 kernelcache |
| `find-prelink-dict.py` | 解析 `__PRELINK_INFO` 找 316 个 kext |
| `fs2.py` / `lc-types.py` | 解析 MH_FILESET 的段与 LC |
| `fn-locate.py` | 解析 LC_FUNCTION_STARTS |
| `apfs-uuid2.py` | APFS 超级块解析（7z 更简单）|

## 用法提示

**解 .aea 需要设置环境变量：**
```bash
export AEA_LZFSE_LIB="/mnt/d/DeepSeek Harness/XUNiosK70/ios26/liblzfse-local/usr/lib/x86_64-linux-gnu/liblzfse.so.1"
```

**路径带空格时用 .sh 文件，不要用 `bash -c`：**
```
/mnt/d/DeepSeek Harness/... 会在空格处截断
```

**读 APFS 卷 UUID 用 7z，不要自己写 omap：**
```bash
7z l ipsw-out/os.dmg | head -30
```
