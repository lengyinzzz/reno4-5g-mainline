# reno4-5g-mainline

OPPO Reno4 5G（PDPM00 / SM7250-AB "lito"）跑 mainline Linux 的板级支持与一键构建。

## 现状（2026-11）

- SM7250 的 SoC 支持仍在 LKML 上推进（Sreeshankar K，`[PATCH RESEND v15]`，含 803 行 `sm7250.dtsi`），**未合并**；设备级支持为零
- 基线改用 `japq7s/sm7250-mainline`（5.19-rc6，含 dtsi/GCC/USB1/SMMU/SPMI/LLCC，`pinctrl` 分支另带 `pinctrl-sm7250.c`）
- 本仓库只加：板级 dts + CI + 取证工具，不改基线树

## 里程碑

| 阶段 | 目标 | 验收 |
|---|---|---|
| M0 | 原厂 dtb 取证 | ✅ 见 `docs/stock-dtb-facts.md` |
| M1 | CI 能编出 Image + sm7250-pdpm00.dtb | Actions 绿 |
| M2 | 首启打到串口 | 串口出现 `Booting Linux` |
| M3 | UFS | 串口看到分区表 |
| M4 | USB gadget | `ssh root@172.16.42.1` |
| M5 | 显示/触摸 | 屏幕出 console |

## 用法

1. Actions → `build-mainline` → Run workflow
   - `base_ref`: `pinctrl`
   - `stock_boot_url`: 有原厂 boot.img 直链就填，才会包成可刷的 boot.img
2. 产物：`Image`、`sm7250-pdpm00.dtb`、`kernel.config`、`build.log`
3. 刷写：先 `fastboot boot mainline-pdpm00.img` 试，别直接 flash

## 回退

```bash
su -c 'dd if=/dev/block/by-name/bootbak of=/dev/block/by-name/boot bs=1M'   # 手机内
fastboot flash boot boot_Reno4_5G_4.19.157_stockcfg.img                     # PC
```

## 工具

```bash
python3 tools/fdt_dump.py --scan stock_boot.img --out stock_dtb   # 扫镜像里的所有 dtb
python3 tools/fdt_dump.py stock_dtb/stock_dtb_0.dtb > stock.dts   # 整树导出
python3 tools/fdt_dump.py x.dtb --grep ufs                        # 只看某部分
```
