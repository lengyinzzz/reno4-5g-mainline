#!/system/bin/sh
# 在 Reno4 上用 recovery 分区做主线试验槽（不动 boot，正常开机不受影响）
# 用法（root）：
#   sh flash-recovery.sh backup            # 备份原厂 recovery/boot 到 /sdcard/Download/DSH-Go/backup
#   sh flash-recovery.sh flash  file.img   # 把 img 写进 recovery
#   sh flash-recovery.sh restore           # 从备份还原 recovery
#   sh flash-recovery.sh hash              # 校验三个分区当前 sha256
set -u
D=/sdcard/Download/DSH-Go/backup
BY=/dev/block/by-name
mkdir -p "$D"
case "${1:-}" in
  backup)
    dd if=$BY/recovery of="$D/recovery_stock.img" bs=1M
    dd if=$BY/boot     of="$D/boot_stock.img"     bs=1M
    sha256sum "$D"/recovery_stock.img "$D"/boot_stock.img
    ;;
  flash)
    IMG=${2:?缺少镜像路径}
    echo "写入 $IMG -> recovery"
    dd if="$IMG" of=$BY/recovery bs=1M
    echo "完成；进 recovery 的办法：关机后 电源+音量下（或 adb reboot recovery）"
    echo "正常开机仍走 boot，坏了只需 restore"
    ;;
  restore)
    dd if="$D"/recovery_stock.img of=$BY/recovery bs=1M
    echo "recovery 已还原"
    ;;
  hash)
    sha256sum $BY/recovery $BY/boot $BY/bootbak 2>/dev/null | sed 's#/dev/block/by-name/##'
    ;;
  *) sed -n '2,8p' "$0" ;;
esac
