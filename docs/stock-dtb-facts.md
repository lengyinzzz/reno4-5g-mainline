# 原厂 dtb 取证结果（PDPM00 / lito）

来源：`boot_Reno4_5G_4.19.157_stockcfg.img`（96 MiB，原厂 boot 分区镜像）
方法：`python3 tools/fdt_dump.py --scan stock_boot.img --out stock_dtb`（纯 python，无需 dtc）
结果：镜像里有 **7 个 FDT 块**，全部解析成功；完整树见 `docs/stock-pdpm00.dts`（17703 行）。

## 关键数值

| 项 | 值 | 用途 |
|---|---|---|
| root compatible | `qcom,lito` | 板级 dts 的 fallback compatible |
| `qcom,msm-id` | `0x190 0x20000 0x1b8 0x20000`（另一 dtb 为 `0x190 0x10000 0x1b8 0x10000`） | ABL 挑 dtb；主线板级 dts 用 `0x1b8 0x20000` |
| `qcom,board-id` | 全 0（8 字节） | 同上 |
| ramoops | `0xb7e00000 +0x400000`，record/console/ftrace 各 `0x40000`，pmsg `0x200000` | 首启无串口时唯一的 log 通道 |
| TLMM | `/soc/pinctrl@f000000`，`qcom,lito-pinctrl`，`reg 0xf000000+0x1000000`，SPI 208，wakeup-parent = pdc | 引脚控制器节点 |
| debug UART（真） | `/soc/qcom,qup_uart@888000`（wrapper0 SE2），`status="ok"`，SPI 603，clocks `<&gcc 63/85/86>`；原厂 cmdline `earlycon=msm_geni_serial,0x888000` | `console=ttyMSM0` |
| 干扰项 | `/soc/qcom,qup_uart@988000`（wrapper1 SE2 = qup12），原厂 `status="disabled"`，SPI 355 | **不要**用它当 console |
| UART 引脚 | `gpio36`, `gpio37`，function `qup02`（组 `qupv3_se2_2uart`） | TLMM 里写 pinmux |
| QUP wrapper 1 | `/soc/qcom,qupv3_1_geni_se@9c0000` | geni-se-qup 节点基址 |
| UFS | `/soc/ufshc@1d84000`，reg `ufs_mem 0x3000` + `ufs_ice 0x8000`，SPI 265，2 lanes，PHY `@0x1d87000` | M3 阶段 |
| PMIC | `pm7250b@2` / `pm7250b@3`（SPMI 0xc440000，单 PMIC 双 USID） | regulator/充电 |
| USB | `dwc3@a600000` | M4 阶段 |
| WiFi/BT | `qca,wcn3990` + `pil_wlan_fw_region@8ba00000` | 远期 |
| msm-rtb | `qcom,msm-rtb`，1 MiB | boot 期 trace |
| ABL 日志区 | `kboot_uboot_logmem@0xB8200000` | 拿 bootloader 日志 |

## 真机运行态（SSH 取）

```
kernel        4.19.157-perf+ (#1 SMP PREEMPT Tue Nov 24 12:20:21 UTC 2026)
system        TrebleDroid GApps / Android 13
cmdline       androidboot.hardware=qcom androidboot.bootdevice=1d84000.ufshc
              androidboot.boot_devices=soc/1d84000.ufshc androidboot.serialno=5e2f6f6
分区          A-only（boot=sde11，bootbak=sde38），boot 分区 100663296 字节
su            可用（su -c 生效）
pstore        当前为空
```

## 回退方案（A-only 机型的保命点）

```bash
# 手机里（root）直接还原原厂 boot，不需要 PC
su -c 'dd if=/dev/block/by-name/bootbak of=/dev/block/by-name/boot bs=1M'
# 或 PC + fastboot
fastboot flash boot boot_Reno4_5G_4.19.157_stockcfg.img
```

## 没有 PC 怎么试主线内核（safe slot 方案）

这台机没有 A/B 双槽，但 `recovery` 分区是**标准 Android boot 镜像**（实测 magic `ANDROID!`），
ABL 会独立加载它的内核。所以可以把主线刷进 `recovery`，`boot` 保持原厂：

```bash
# 1) 备份（已做，96MB x2，在 /sdcard/Download/DSH-Go/backup/）
sh tools/flash-recovery.sh backup
# 2) 刷主线进 recovery
sh tools/flash-recovery.sh flash /sdcard/Download/mainline-pdpm00.img
# 3) 进 recovery：关机后 电源+音量下，或 adb reboot recovery
#    - 屏幕有字 = simplefb 成了
#    - 黑屏也可能内核在跑：回 Android 后看 ramoops
su -c 'cat /sys/fs/pstore/console-ramoops* 2>/dev/null | tail -50'
# 4) 还原
sh tools/flash-recovery.sh restore
```

好处：主线把 recovery 搞坏也只是"recovery 不可用"，`boot` 完好，随时能恢复；
不需要 fastboot/PC，也不会因为刷坏 boot 变成砖。
