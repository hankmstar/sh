$Action = New-ScheduledTaskAction `
    -Execute "C:\Users\user\AppData\Local\Python\pythoncore-3.14-64\python.exe" `
    -Argument "C:\docker\shell\auto_click.py" `
    -WorkingDirectory "C:\docker\shell"

Set-ScheduledTask -TaskName "104自動打卡" -Action $Action
Start-ScheduledTask -TaskName "104自動打卡"