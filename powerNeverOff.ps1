# 1. 插電時 (AC)：永不睡眠、永不休眠、硬碟不關閉
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /change disk-timeout-ac 0

# 2. 若是筆電，想連「使用電池時 (DC)」也永不睡眠/休眠，取消下面註解：
# powercfg /change standby-timeout-dc 0
# powercfg /change hibernate-timeout-dc 0

# 3. 徹底關閉 Windows 休眠功能（可同時釋放 C 槽休眠檔空間）
powercfg /hibernate off

# 4. 螢幕自動關閉（設為 15 分鐘，省電且完全不影響背景程式與排程）
powercfg /change monitor-timeout-ac 15

powercfg /change standby-timeout-dc 0
powercfg /change hibernate-timeout-dc 0

powercfg /query SCHEME_CURRENT SUB_SLEEP