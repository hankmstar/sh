
Set-Alias -Name c -Value Clear-Host
Set-Alias -Name sshsacn -Value sshscan
Set-Alias -Name vm -Value pf

# 1. Appearance & Navigation
if ((-not $PSSenderInfo) -and (Get-Module -ListAvailable -Name Terminal-Icons)) {
Import-Module -Name Terminal-Icons
}

if (-not $PSSenderInfo) {
    Remove-Item Alias:ls -Force -ErrorAction SilentlyContinue
}
function ls {
    if (-not (Get-Command eza -ErrorAction SilentlyContinue)) {
        Get-ChildItem @args
        return
    }

    [string[]]$finalArgs = @('--icons', '--group-directories-first')
    foreach ($arg in $args) {
        $str = [string]$arg
        if ($str -like '-*') {
            $finalArgs += $str
        } elseif ($str -match '[\*\?]') {
            $items = Get-ChildItem -Path $str -Name -ErrorAction SilentlyContinue
            if ($items) {
                $finalArgs += @($items)
            } else {
                $finalArgs += $str
            }
        } else {
            $finalArgs += $str
        }
    }

    & eza @finalArgs
}

if (Test-Path Alias:cd) { Remove-Item Alias:cd -Force }
function Set-LocationWithPrev {
if ($args.Count -eq 1 -and $args[0] -eq '-') {
    if ($global:PrevPath) {
        $current = (Get-Location).Path
        Microsoft.PowerShell.Management\Set-Location $global:PrevPath
        $global:PrevPath = $current
    } else { Write-Warning "No previous directory recorded" }
} else {
    $global:PrevPath = (Get-Location).Path
    Microsoft.PowerShell.Management\Set-Location @args
}
}
Set-Alias -Name cd -Value Set-LocationWithPrev -Option AllScope -Force

function name { $env:COMPUTERNAME }
function n { $env:COMPUTERNAME }

function l { Get-ChildItem @args }

# 2. Linux File Commands
if (Test-Path Alias:rm) { Remove-Item Alias:rm -Force }
function rm {
param([switch]$r, [switch]$f, [switch]$rf, [Parameter(ValueFromRemainingArguments = $true)][string[]]$Paths)
$params = @{}
if ($r -or $rf) { $params['Recurse'] = $true }
if ($f -or $rf) { $params['Force'] = $true }
Remove-Item @params -Path $Paths
}
function ll {
    if (Get-Command eza -ErrorAction SilentlyContinue) {
        eza -la --icons --group-directories-first @args
    } else {
        Get-ChildItem @args
    }
}
function la { Get-ChildItem -Force @args }
function touch {
param([Parameter(Mandatory = $true)][string]$Path)
if (Test-Path $Path) { (Get-Item $Path).LastWriteTime = Get-Date }
else { New-Item -ItemType File -Path $Path | Out-Null }
}

function grep {
param(
    [Parameter(Mandatory = $true, Position = 0)][string]$Pattern,
    [Parameter(Position = 1, ValueFromRemainingArguments = $true)][string[]]$Path,
    [Parameter(ValueFromPipeline = $true)]$InputObject
)
begin { $pipeItems = @() }
process {
    if ($null -ne $InputObject) { $pipeItems += $InputObject }
}
end {
    if ($Path) {
        Select-String -Pattern $Pattern -Path $Path
    } elseif ($pipeItems.Count -gt 0) {
        $pipeItems | Out-String -Stream | Select-String -Pattern $Pattern
    }
}
}
function head {
param([Parameter(Mandatory = $true, Position = 0)][string]$Path, [int]$n = 10)
Get-Content -Path $Path -TotalCount $n
}
function tail {
param([Parameter(Mandatory = $true, Position = 0)][string]$Path, [int]$n = 10, [switch]$f)
if ($f) { Get-Content -Path $Path -Tail $n -Wait }
else { Get-Content -Path $Path -Tail $n }
}
function which {
param([Parameter(Mandatory = $true)][string]$Command)
Get-Command $Command -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
}
function open {
param([string]$Path = ".")
Invoke-Item $Path
}

# 3. Git & GitHub Shortcuts
$OutputEncoding = [System.Text.Encoding]::UTF8
if (-not $PSSenderInfo) {
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
}
# if (Get-Module -ListAvailable -Name posh-git) { Import-Module posh-git }
if ((-not $PSSenderInfo) -and (Get-Module -ListAvailable -Name PSReadLine)) {
Import-Module PSReadLine
if ((Get-Module PSReadLine).Version -ge [version]"2.1.0") {
    try {
        Set-PSReadLineOption -PredictionSource History
        Set-PSReadLineOption -PredictionViewStyle InlineView
    } catch {}
}
Set-PSReadLineOption -HistorySearchCursorMovesToEnd
Set-PSReadLineKeyHandler -Key Tab -Function MenuComplete
Set-PSReadLineKeyHandler -Key UpArrow -Function HistorySearchBackward
Set-PSReadLineKeyHandler -Key DownArrow -Function HistorySearchForward
}
if (Get-Command gh -ErrorAction SilentlyContinue) {
Invoke-Expression -Command $(gh completion -s powershell | Out-String)
}
if (Test-Path Alias:gc) { Remove-Item Alias:gc -Force -ErrorAction SilentlyContinue }
if (Test-Path Alias:gps) { Remove-Item Alias:gps -Force -ErrorAction SilentlyContinue }

function gs { git status -s @args }
function ga { git add @args }
function gaa { git add --all @args }
function gc { git commit -m @args }
function gca { git commit --amend --no-edit @args }
function gd { git diff @args }
function gds { git diff --staged @args }
function gsw { git switch @args }
function gswc { git switch -c @args }
function gpl { git pull --rebase @args }
function gps { git push -u origin HEAD @args }
function gl { git log --oneline --graph --decorate -n 15 @args }
function gst { git stash -u @args }
function gstp { git stash pop @args }
function gclean {
$merged = git branch --merged | Select-String -NotMatch "main|master|\*"
if ($merged) {
    $merged | ForEach-Object { git branch -d $_.ToString().Trim() }
    Write-Host "Cleaned merged branches." -ForegroundColor Green
} else {
    Write-Host "No merged branches to clean." -ForegroundColor Yellow
}
}
function gpr { gh pr create --fill @args }
function gprv { gh pr view --web @args }

# 新電腦一鍵設定 Git 身份 + 綁定 GitHub Token（支援自動讀取 $env:GITHUB_TOKEN）
function gitauth {
param(
    [Parameter(Position = 0)][string]$Token = $env:GITHUB_TOKEN,
    [string]$User = "hankmstar",
    [string]$Email = "hankmstar@gmail.com"
)
if (-not $Token) {
    Write-Host "Token not found! Run: gitauth 'ghp_xxx' or set GITHUB_TOKEN env var." -ForegroundColor Red
    return
}
git config --global user.name $User
git config --global user.email $Email
[Environment]::SetEnvironmentVariable("GITHUB_TOKEN", $Token, "User")
$env:GITHUB_TOKEN = $Token

# 直接將 Token 嵌入當前 Git 專案的 remote origin，徹底避開遠端連線的 wincredman 權限錯誤
if (Test-Path ".git") {
    $remoteUrl = git remote get-url origin 2>$null
    if ($remoteUrl -match "github\.com[:/](.+?)(?:\.git)?$") {
        $repoSlug = $Matches[1]
        git remote set-url origin "https://${User}:${Token}@github.com/$repoSlug.git"
    }
}
Write-Host "Git identity ($User) & Token bound directly to repo & env!" -ForegroundColor Green
}

# 智能同步：優先同步目前所在的 Git 專案；若不在 Git 目錄內則同步系統 Profile
function sync {
param([string]$Message = "chore: update $(Get-Date -Format 'yyyy-MM-dd HH:mm')")
$inGitRepo = git rev-parse --is-inside-work-tree 2>$null
$targetDir = if ($inGitRepo -eq "true") {
    (Get-Location).Path
} elseif ($PROFILE) {
    Split-Path $PROFILE
} else {
    "$HOME\Documents\WindowsPowerShell"
}

Push-Location $targetDir
try {
    if (-not (Test-Path ".git")) {
        Write-Host "Not a git repository: $targetDir" -ForegroundColor Red
        return
    }
    if (-not (git status --porcelain)) {
        Write-Host "Repository is already up to date. Nothing to sync." -ForegroundColor Yellow
        return
    }

    Write-Host "=== Changes in $targetDir ===" -ForegroundColor Cyan
    git status -s
    git diff --stat
    git diff --staged --stat

    $ans = Read-Host "Proceed to commit & push? [Y/n]"
    if ($ans -match '^(n|no)$') {
        Write-Host "Sync cancelled. Working tree unchanged." -ForegroundColor Yellow
        return
    }

    git add --all
    git commit -m $Message
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Commit failed." -ForegroundColor Red
        return
    }

    git pull --rebase
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Pull --rebase failed or conflict occurred. Resolve it in $targetDir first." -ForegroundColor Red
        return
    }

    git push -u origin HEAD
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Synced ($targetDir) to GitHub successfully!" -ForegroundColor Green
    } else {
        Write-Host "Push failed ($targetDir)." -ForegroundColor Red
    }
} finally { Pop-Location }
}

# 4. Remote File Editing & Encoding Helpers (tobom, sed, append, writef)
# 一鍵將指定檔案（或萬用字元如 *.ps1）轉存為 UTF-8 with BOM，解決 PowerShell 5.1 中文亂碼/引號錯位問題
function tobom {
param(
    [Parameter(Position = 0)][string]$Path = ".\Microsoft.PowerShell_profile.ps1"
)
$targets = Get-ChildItem -Path $Path -File -ErrorAction SilentlyContinue
if (-not $targets) {
    Write-Host "File not found: $Path" -ForegroundColor Red
    return
}
foreach ($f in $targets) {
    $content = Get-Content -Path $f.FullName -Raw -Encoding UTF8
    [System.IO.File]::WriteAllText($f.FullName, $content, [System.Text.UTF8Encoding]::new($true))
    Write-Host "Converted to UTF-8 with BOM: $($f.Name)" -ForegroundColor Green
}
}

function sed {
param(
    [Parameter(Mandatory = $true, Position = 0)][string]$Path,
    [Parameter(Mandatory = $true, Position = 1)][string]$Pattern,
    [Parameter(Mandatory = $true, Position = 2)][string]$Replacement
)
$content = Get-Content -Path $Path -Raw -Encoding UTF8
$updated = $content -replace $Pattern, $Replacement
$fullPath = (Resolve-Path $Path).Path
$useBom = $fullPath -match '\.ps1$'
[System.IO.File]::WriteAllText($fullPath, $updated, [System.Text.UTF8Encoding]::new($useBom))
Write-Host "Updated $Path" -ForegroundColor Green
}

function append {
param(
    [Parameter(Mandatory = $true, Position = 0)][string]$Path,
    [Parameter(Mandatory = $true, Position = 1)][string]$Text
)
$fullPath = if (Test-Path $Path) { (Resolve-Path $Path).Path } else { Join-Path (Get-Location) $Path }
$useBom = $fullPath -match '\.ps1$'
[System.IO.File]::AppendAllText($fullPath, "`r`n$Text", [System.Text.UTF8Encoding]::new($useBom))
Write-Host "Appended to $Path" -ForegroundColor Green
}

function writef {
param(
    [Parameter(Mandatory = $true, Position = 0)][string]$Path,
    [Parameter(Mandatory = $true, Position = 1)][string]$Content
)
$fullPath = if (Test-Path $Path) { (Resolve-Path $Path).Path } else { Join-Path (Get-Location) $Path }
$useBom = $fullPath -match '\.ps1$'
[System.IO.File]::WriteAllText($fullPath, $Content, [System.Text.UTF8Encoding]::new($useBom))
Write-Host "Wrote $Path" -ForegroundColor Green
}
# Default Get-Content (cat) encoding to UTF8 for PowerShell 5.1
$PSDefaultParameterValues['Get-Content:Encoding'] = 'UTF8'

# Recursive file search returning FullName (like Linux find)
function findf {
param(
    [Parameter(Mandatory = $true, Position = 0)][string]$Pattern,
    [Parameter(Position = 1)][string]$Path = "."
)
$filter = if ($Pattern -match '[\*\?]') { $Pattern } else { "*$Pattern*" }
Get-ChildItem -Path $Path -Filter $filter -Recurse -File -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName
}

function findk {
    param(
        [Parameter(Mandatory = $true, Position = 0)][string]$Pattern,
        [Parameter(Position = 1)][string]$Path = "."
    )
    Get-ChildItem -Path $Path -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\(node_modules|\.next|\.git|dist|build)\\' } |
        Select-String -Pattern $Pattern -SimpleMatch -List -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Path
}

# Git clone shortcut (supports full URL or "user/repo" or just "repo" under hankmstar)
function gcl {
param(
    [Parameter(Mandatory = $true, Position = 0)][string]$Repo,
    [Parameter(Position = 1, ValueFromRemainingArguments = $true)][string[]]$ExtraArgs
)
$url = if ($Repo -match '^https?://|^git@') {
    $Repo
} elseif ($Repo -match '^[^/]+/[^/]+$') {
    "https://github.com/$Repo.git"
} else {
    "https://github.com/hankmstar/$Repo.git"
}
git clone $url @ExtraArgs 2>&1 | ForEach-Object { "$_" }
}

# Remote/Local OpenSSH Service Toggle (default target: 192.168.0.111)
function sshon {
param([string]$Target = "192.168.0.111")
$script = {
    if (-not (Get-Service sshd -ErrorAction SilentlyContinue)) {
        Write-Host "Installing OpenSSH Server..." -ForegroundColor Yellow
        Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0 | Out-Null
    }
    Set-Service -Name sshd -StartupType Manual
    Start-Service sshd
    Get-Service sshd | Select-Object Name, Status, StartType
}
if ($PSSenderInfo -or $Target -eq "localhost" -or $Target -eq "127.0.0.1") {
    & $script
} else {
    Invoke-Command -ComputerName $Target -ScriptBlock $script
}
Write-Host "SSH is ON ($Target)" -ForegroundColor Green
}

function sshoff {
param([string]$Target = "192.168.0.111")
$script = {
    if (Get-Service sshd -ErrorAction SilentlyContinue) {
        Stop-Service sshd -Force
        Set-Service -Name sshd -StartupType Disabled
        Get-Service sshd | Select-Object Name, Status, StartType
    } else {
        Write-Host "sshd service not installed." -ForegroundColor Yellow
    }
}
if ($PSSenderInfo -or $Target -eq "localhost" -or $Target -eq "127.0.0.1") {
    & $script
} else {
    Invoke-Command -ComputerName $Target -ScriptBlock $script
}
Write-Host "SSH is OFF ($Target)" -ForegroundColor Cyan
}

# Fast 1-second LAN SSH (Port 22) scanner
function sshscan {
param([string]$Subnet = "192.168.0")
Write-Host "Scanning $Subnet.1-254 for SSH (Port 22)..." -ForegroundColor Cyan
$tasks = 1..254 | ForEach-Object {
    $ip = "$Subnet.$_"
    $tcp = [System.Net.Sockets.TcpClient]::new()
    [PSCustomObject]@{ IP = $ip; Tcp = $tcp; Task = $tcp.ConnectAsync($ip, 22) }
}
[System.Threading.Tasks.Task]::WaitAll(($tasks.Task), 400) | Out-Null
$tasks | ForEach-Object {
    if ($_.Tcp.Connected) {
        [PSCustomObject]@{ IP = $_.IP; SSH = "Open (Port 22)" }
    }
    $_.Tcp.Dispose()
} | Format-Table -AutoSize
}


# Generate (if missing), display, and copy local SSH public key to clipboard
function sshkeyget {
$sshDir = "$env:USERPROFILE\.ssh"
$pubFile = "$sshDir\id_ed25519.pub"
if (-not (Test-Path $pubFile)) {
    New-Item -ItemType Directory -Force -Path $sshDir | Out-Null
    ssh-keygen -t ed25519 -N '""' -f "$sshDir\id_ed25519" | Out-Null
}
$key = (Get-Content $pubFile -Raw).Trim()
Set-Clipboard -Value $key
Write-Host "Public key copied to clipboard! Paste it on the target host with sshkeyset:" -ForegroundColor Green
Write-Output $key
}

# Authorize a public key on the current machine (e.g., 192.168.0.111) and enforce key-only auth
function sshkeyset {
param(
    [Parameter(Mandatory=$true)]
    [string]$PublicKey
)
$authFile = "C:\ProgramData\ssh\administrators_authorized_keys"
New-Item -ItemType Directory -Force -Path "C:\ProgramData\ssh" | Out-Null
$existingKeys = if (Test-Path $authFile) { Get-Content $authFile } else { @() }
if ($existingKeys -notcontains $PublicKey.Trim()) {
    Add-Content -Path $authFile -Value $PublicKey.Trim() -Encoding UTF8
}
icacls.exe $authFile /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F" | Out-Null

$cfg = "C:\ProgramData\ssh\sshd_config"
if (Test-Path $cfg) {
    (Get-Content $cfg) -replace '^#?PasswordAuthentication\s+.*', 'PasswordAuthentication no' | Set-Content $cfg
    Restart-Service sshd -ErrorAction SilentlyContinue
}
Write-Host "SSH public key authorized & password login disabled on $env:COMPUTERNAME." -ForegroundColor Green
}

# Quick SSH connect to 192.168.0.111
function ssh111 {
param([string]$User = "user", [string]$Target = "192.168.0.111")
ssh "$User@$Target"
}

# Start headless Ollama server in background (safe for SSH / PSRemoting)
function ollamaon {
$ollamaExe = "$env:USERPROFILE\AppData\Local\Programs\Ollama\ollama.exe"
if (-not (Test-Path $ollamaExe)) {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { $ollamaExe = $cmd.Source }
}
if (-not (Test-Path $ollamaExe)) {
    Write-Host "Ollama executable not found." -ForegroundColor Red
    return
}

# 先檢查 11434 埠是否已啟動，避免中斷正在執行的模型
$tcp = [System.Net.Sockets.TcpClient]::new()
$connected = $tcp.ConnectAsync("127.0.0.1", 11434).Wait(300)
$tcp.Dispose()

if ($connected) {
    Write-Host "Ollama server is already running (Port 11434)." -ForegroundColor Green
    return
}

Stop-Process -Name "ollama*" -Force -ErrorAction SilentlyContinue
Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Hidden
Start-Sleep -Seconds 2
Write-Host "Ollama headless server started in background." -ForegroundColor Green
}

function ollamaoff {
Stop-Process -Name "ollama*" -Force -ErrorAction SilentlyContinue
Write-Host "Ollama server stopped." -ForegroundColor Cyan
}

# Query & Configure Windows Virtual Memory (Pagefile)
function pagefile {
$cs = Get-CimInstance Win32_ComputerSystem
$usage = Get-CimInstance Win32_PageFileUsage -ErrorAction SilentlyContinue
$setting = Get-CimInstance Win32_PageFileSetting -ErrorAction SilentlyContinue

Write-Host "=== Virtual Memory (Pagefile) Status ===" -ForegroundColor Cyan
Write-Host "Auto-Managed by Windows : $($cs.AutomaticManagedPagefile)"

if ($usage) {
    $usage | Select-Object Name,
        @{N='Allocated(GB)';E={[math]::Round($_.AllocatedBaseSize/1024, 1)}},
        @{N='InUse(GB)';E={[math]::Round($_.CurrentUsage/1024, 1)}},
        @{N='Peak(GB)';E={[math]::Round($_.PeakUsage/1024, 1)}} | Format-Table -AutoSize
} else {
    Write-Host "No active pagefile usage detected." -ForegroundColor Yellow
}

if ($setting) {
    Write-Host "Configured Target (Takes effect after reboot):" -ForegroundColor Gray
    $setting | Select-Object Name,
        @{N='Initial(GB)';E={[math]::Round($_.InitialSize/1024, 1)}},
        @{N='Max(GB)';E={[math]::Round($_.MaximumSize/1024, 1)}} | Format-Table -AutoSize
}
}

function pagefileset {
param(
    [Parameter(Mandatory=$true, Position=0)][string]$SizeOrAuto,
    [Parameter(Position=1)][int]$MaxGB = 0
)
$cs = Get-WmiObject Win32_ComputerSystem
if ($SizeOrAuto -eq "auto") {
    $cs.AutomaticManagedPagefile = $true
    $cs.Put() | Out-Null
    Write-Host "Pagefile restored to Windows automatic management (effective after reboot)." -ForegroundColor Green
    return
}
$initMB = [int]$SizeOrAuto * 1024
$maxMB = if ($MaxGB -gt 0) { $MaxGB * 1024 } else { [int]([int]$SizeOrAuto * 1.5 * 1024) }
$cs.AutomaticManagedPagefile = $false
$cs.Put() | Out-Null
$pf = Get-WmiObject Win32_PageFileSetting | Where-Object { $_.Name -like "C:*" }
if (-not $pf) {
    Set-WmiObject -Class Win32_PageFileSetting -Arguments @{ Name = "C:\pagefile.sys"; InitialSize = $initMB; MaximumSize = $maxMB } | Out-Null
} else {
    $pf.InitialSize = $initMB
    $pf.MaximumSize = $maxMB
    $pf.Put() | Out-Null
}
Write-Host "Pagefile set to $($SizeOrAuto)GB - $([math]::Round($maxMB/1024,1))GB (effective after reboot)." -ForegroundColor Green
}
# Quick check Pagefile (Virtual Memory) size in MB & GB
function pf {
Get-CimInstance Win32_PageFileUsage | Select-Object Name, AllocatedBaseSize, @{N='Size(GB)';E={[math]::Round($_.AllocatedBaseSize/1024, 1)}}
}



function w { Set-Location "C:\shell" }
function ww { Set-Location "C:\docker\saturn" }
function www { Set-Location "C:\Program Files\WDD" }
function wwww { Set-Location "c:\users\user\.codex\" }

# Create SMB share only when turning ON; remove it when turning OFF
function sambaon {
    param(
        [string]$Path = "C:\Program Files\WDD",
        [string]$Name = "WDD",
        [string]$Access = "Everyone"
    )
    if (-not (Test-Path $Path)) {
        Write-Host "Path not found: $Path" -ForegroundColor Red
        return
    }
    if (Get-SmbShare -Name $Name -ErrorAction SilentlyContinue) {
        Write-Host "Share '$Name' already exists." -ForegroundColor Yellow
        return
    }
    New-SmbShare -Name $Name -Path $Path -FullAccess $Access | Out-Null
    Write-Host "Share ON: \\$env:COMPUTERNAME\$Name -> $Path" -ForegroundColor Green
}

function sambaoff {
    param(
        [string]$Name = "WDD"
    )
    if (-not (Get-SmbShare -Name $Name -ErrorAction SilentlyContinue)) {
        Write-Host "Share '$Name' is not active." -ForegroundColor Yellow
        return
    }
    Remove-SmbShare -Name $Name -Force
    Write-Host "Share OFF: '$Name' removed." -ForegroundColor Cyan
}

# Concise list of listening TCP ports and their PIDs (use pidinfo <PID> for details)
function portlist {
    param(
        [Parameter(Position = 0)][string]$Filter = ""
    )
    Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object {
            $procName = (Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName
            [PSCustomObject]@{
                Port    = $_.LocalPort
                PID     = $_.OwningProcess
                Process = $procName
                Address = $_.LocalAddress
            }
        } |
        Where-Object {
            if (-not $Filter) { return $true }
            ($_.Process -like "*$Filter*") -or ("$($_.Port)" -eq $Filter) -or ("$($_.PID)" -eq $Filter)
        } |
        Sort-Object Port, Address |
        Format-Table -AutoSize
}

# Inspect process & listening info by Port(s), PID(s), or Process name
function port {
    param(
        [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)]
        [object[]]$Query
    )
    $tokens = @(
        foreach ($item in $Query) {
            foreach ($t in ($item -split '[,\s]+')) {
                $trimmed = $t.Trim()
                if ($trimmed) { $trimmed }
            }
        }
    ) | Select-Object -Unique

    $listeners = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue
    $procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue
    $procMap = @{}
    foreach ($pr in $procs) {
        $procMap[[int]$pr.ProcessId] = $pr
    }

    foreach ($tok in $tokens) {
        $matchedPorts = @()
        $targetPids = @()

        if ($tok -match '^\d+$') {
            $num = [int]$tok
            $matchedPorts = @($listeners | Where-Object { $_.LocalPort -eq $num })
            if ($matchedPorts.Count -gt 0) {
                $targetPids = @($matchedPorts.OwningProcess | Select-Object -Unique)
            } else {
                $targetPids = @($num)
            }
        } else {
            $matchedProcs = @($procs | Where-Object { $_.Name -like "*$tok*" -or $_.CommandLine -like "*$tok*" })
            $targetPids = @($matchedProcs.ProcessId | Select-Object -Unique)
            $matchedPorts = @($listeners | Where-Object { $_.OwningProcess -in $targetPids })
        }

        if ($matchedPorts.Count -gt 0) {
            $matchedPorts | Sort-Object LocalPort, LocalAddress | ForEach-Object {
                $connPid = [int]$_.OwningProcess
                $p = $procMap[$connPid]
                $exePath = if ($p -and $p.ExecutablePath) { $p.ExecutablePath } else {
                    (Get-Process -Id $connPid -ErrorAction SilentlyContinue).Path
                }
                [PSCustomObject]@{
                    Port        = $_.LocalPort
                    Address     = $_.LocalAddress
                    PID         = $connPid
                    Name        = if ($p) { $p.Name } else { "" }
                    Path        = if ($exePath) { $exePath } else { "(access denied or system)" }
                    CommandLine = if ($p -and $p.CommandLine) { $p.CommandLine } else { "" }
                }
            } | Format-List
        } elseif ($targetPids.Count -gt 0) {
            $targetPids | Sort-Object | ForEach-Object {
                $p = $procMap[[int]$_]
                if ($p) {
                    [PSCustomObject]@{
                        ProcessId      = $p.ProcessId
                        Name           = $p.Name
                        Path           = $p.ExecutablePath
                        CommandLine    = $p.CommandLine
                    }
                }
            } | Format-List
        } else {
            Write-Host "No listening port or process found for: $tok" -ForegroundColor Yellow
        }
    }
}

# Stop process(es) listening on a given TCP port
function portkill {
    param(
        [Parameter(Mandatory = $true, Position = 0)][int]$Port,
        [switch]$Force
    )
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) {
        Write-Host "No listening process found on port $Port." -ForegroundColor Yellow
        return
    }

    $pids = $conns.OwningProcess | Select-Object -Unique
    foreach ($targetPid in $pids) {
        if ($targetPid -le 4) {
            Write-Host "Skip system PID $targetPid on port $Port (use service/firewall instead)." -ForegroundColor Yellow
            continue
        }
        $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
        $procName = if ($proc) { $proc.ProcessName } else { "PID $targetPid" }
        if ($Force) {
            Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped $procName (PID $targetPid) on port $Port." -ForegroundColor Green
        } else {
            $ans = Read-Host "Stop $procName (PID $targetPid) listening on port $Port? [y/N]"
            if ($ans -match '^(y|yes)$') {
                Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
                Write-Host "Stopped $procName (PID $targetPid) on port $Port." -ForegroundColor Green
            } else {
                Write-Host "Skipped PID $targetPid." -ForegroundColor Cyan
            }
        }
    }
}

# Block inbound connections to port(s) via Windows Firewall without stopping the process
function porton {
    param(
        [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)]
        [object[]]$Ports,
        [ValidateSet("TCP", "UDP")][string]$Protocol = "TCP"
    )
    $nums = @(
        foreach ($item in $Ports) {
            foreach ($tok in ($item -split '[,\s]+')) {
                $t = $tok.Trim()
                if ($t -match '^\d+$') { [int]$t }
            }
        }
    ) | Select-Object -Unique

    if (-not $nums) {
        Write-Host "Please provide valid port number(s), e.g.: porton 8766" -ForegroundColor Yellow
        return
    }

    foreach ($p in $nums) {
        $ruleName = "ProfileBlock-$Protocol-$p"
        Remove-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
        New-NetFirewallRule -Name $ruleName `
            -DisplayName "Block $Protocol Port $p (Profile)" `
            -Direction Inbound `
            -Protocol $Protocol `
            -LocalPort $p `
            -Action Block `
            -Enabled True | Out-Null
        Write-Host "Port ON (Blocked): $Protocol $p [$ruleName]" -ForegroundColor Green
    }
}

# Remove firewall block rule(s) added by porton to allow connections again
function portoff {
    param(
        [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)]
        [object[]]$Ports,
        [ValidateSet("TCP", "UDP")][string]$Protocol = "TCP"
    )
    $nums = @(
        foreach ($item in $Ports) {
            foreach ($tok in ($item -split '[,\s]+')) {
                $t = $tok.Trim()
                if ($t -match '^\d+$') { [int]$t }
            }
        }
    ) | Select-Object -Unique

    if (-not $nums) {
        Write-Host "Please provide valid port number(s), e.g.: portoff 8766" -ForegroundColor Yellow
        return
    }

    foreach ($p in $nums) {
        $ruleName = "ProfileBlock-$Protocol-$p"
        $existing = Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
        if ($existing) {
            Remove-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
            Write-Host "Port OFF (Unblocked): $Protocol $p [$ruleName]" -ForegroundColor Cyan
        } else {
            Write-Host "No block rule found for $Protocol $p." -ForegroundColor Yellow
        }
    }
}
# 一鍵切回 PowerShell Profile 目錄
function cdps { Set-Location (Split-Path $PROFILE) }

# 或直接指定只同步 Profile（不論目前在哪個資料夾都安全）
function pssync {
    Push-Location (Split-Path $PROFILE)
    try { sync } finally { Pop-Location }
}

# 1. 找出最近修改的檔案（預設看當前目錄，加 -r 連子目錄一起翻）
function recent {
    param(
        [int]$Count = 15,
        [Alias('r')][switch]$Recurse
    )
    Get-ChildItem -File -Force -Recurse:$Recurse |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First $Count LastWriteTime, @{N='Size(KB)';E={[math]::Round($_.Length/1KB,1)}}, @{N='Path';E={ if ($Recurse) { $_.FullName } else { $_.Name } }}
}

# 2. 專屬快捷別名：直接遞迴找出所有子資料夾中最新的 15 個檔案
function recentall {
    param([int]$Count = 15)
    Get-ChildItem -File -Recurse -Force |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First $Count LastWriteTime, FullName
}

function showRecent {
    param([int]$Count = 25)
    Get-ChildItem "$env:APPDATA\Microsoft\Windows\Recent" |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First $Count LastWriteTime, @{N='Name';E={if($_.Name.Length -gt 55){$_.Name.Substring(0,55)+'...'}else{$_.Name}}} |
        Format-Table -AutoSize
}

function findPath {
    param([string]$Keyword)
    $shell = New-Object -ComObject WScript.Shell
    Get-ChildItem "$env:APPDATA\Microsoft\Windows\Recent\*$Keyword*" |
        Sort-Object LastWriteTime -Descending |
        Select-Object LastWriteTime, Name, @{N='TargetPath';E={
            if ($_.Extension -eq '.lnk') { $shell.CreateShortcut($_.FullName).TargetPath }
            else { $_.FullName }
        }} |
        Format-Table -AutoSize
}

function listThreadType {
    param(
        [Parameter(Position = 0)]
        [string]$Path = "."
    )

    Get-ChildItem -LiteralPath $Path -Filter "*.jsonl" -File | ForEach-Object {
        $firstLine = Get-Content -LiteralPath $_.FullName -TotalCount 1 -Encoding UTF8
        if (-not $firstLine) { return }
        try {
            $first = $firstLine | ConvertFrom-Json
            $type = $first.payload.thread_source
        } catch {
            $type = "(parse error)"
        }

        [PSCustomObject]@{
            Name       = $_.Name
            ThreadType = if ($type) { $type } else { "(unknown)" }
            SizeKB     = [math]::Round($_.Length / 1KB, 1)
        }
    } | Format-Table -AutoSize
}

function listUserChats {
    param([int]$Top = 10)
    Get-ChildItem "$env:USERPROFILE\.codex\sessions" -Recurse -Filter "*.jsonl" | ForEach-Object {
        $firstLine = Get-Content -LiteralPath $_.FullName -TotalCount 1 -Encoding UTF8
        if (-not $firstLine) { return }
        try { $type = ($firstLine | ConvertFrom-Json).payload.thread_source } catch { return }
        if ($type -eq 'user') {
            [PSCustomObject]@{
                LastWrite = $_.LastWriteTime.ToString("yyyy-MM-dd HH:mm")
                SizeKB    = [math]::Round($_.Length / 1KB, 1)
                Path      = $_.FullName
            }
        }
    } | Sort-Object LastWrite -Descending | Select-Object -First $Top | Format-Table -AutoSize
}

function parseJSONL {
    param(
        [Parameter(Mandatory = $true, Position = 0)]
        [string]$Path,
        [int]$MaxLen = 300,
        [switch]$Full,
        [switch]$OnlyOutcome
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        Write-Host "找不到檔案：$Path" -ForegroundColor Red
        return
    }

    Get-Content -LiteralPath $Path -Encoding UTF8 | ForEach-Object {
        if (-not $_.Trim()) { return }
        try {
            $row = $_ | ConvertFrom-Json
        } catch {
            return
        }

        if ($row.type -eq 'response_item' -and $row.payload.type -eq 'message') {
            $role = $row.payload.role
            $t = ([datetime]$row.timestamp).ToLocalTime().ToString("yyyy-MM-dd HH:mm:ss")
            $text = ($row.payload.content | ForEach-Object {
                $_.text, $_.input_text, $_.output_text
            } | Where-Object { $_ }) -join "`n"

            if (-not $text) { return }
            if ($OnlyOutcome -and $text -notmatch '"outcome"\s*:') { return }

            if (-not $Full -and $text.Length -gt $MaxLen) {
                $text = $text.Substring(0, $MaxLen) + "..."
            }

            Write-Host "[$t] [$role]" -ForegroundColor Cyan
            Write-Host $text
            Write-Host "---" -ForegroundColor DarkGray
        }
    }
}

function note {
    param(
        [string]$title,
        [string]$body,
        [Parameter(ValueFromPipeline=$true)] $pipeInput
    )
    begin {
        $buffer = @()
    }
    process {
        if ($null -ne $pipeInput) {
            $buffer += $pipeInput
        }
    }
    end {
        $vaultDir = obsidian vault info=path
        $now = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

        # 模式 A：從管線接收資料（例如 cat $PROFILE | note "備份設定檔"）
        if ($buffer.Count -gt 0) {
            $noteTitle = if ($title) { $title } else { "終端機輸出_" + (Get-Date -Format "yyyyMMdd_HHmmss") }
            $text = ($buffer | Out-String).Trim()
            $outFile = Join-Path $vaultDir "$noteTitle.md"
            "建立時間：$now`n`n``````text`n$text`n``````" | Out-File -FilePath $outFile -Encoding UTF8
            Write-Host "📝 已將管線內容存為筆記：$noteTitle.md" -ForegroundColor Cyan
            return
        }

        # 模式 B：維持原本直接傳入參數的用法（例如 note "標題" "內容"）
        if ($title) {
            $outFile = Join-Path $vaultDir "$title.md"
            "建立時間：$now`n`n$body" | Out-File -FilePath $outFile -Encoding UTF8
            Write-Host "📝 已建立筆記：$title.md" -ForegroundColor Cyan
        }
    }
}

function todo {
    param(
        [Parameter(ValueFromRemainingArguments=$true)]
        [string[]]$text
    )
    if (-not $text) {
        Write-Host "⚠️ 請輸入待辦內容，例如：todo 重啟 line-tunnel 容器" -ForegroundColor Yellow
        return
    }
    $joinedText = $text -join " "
    $timestamp = Get-Date -Format "HH:mm"
    obsidian daily:append content="- [ ] [$timestamp] $joinedText" silent
    Write-Host "✅ [$timestamp] 已新增待辦至今日 Daily Note：$joinedText" -ForegroundColor Green
}

function status {
    param(
        [string]$target = "處理中"
    )
    # 直接指定 path="專案追蹤.base"，不依賴目前開啟的分頁，並合併標準錯誤輸出以利檢查
    $raw = obsidian base:query path="專案追蹤.base" format=json 2>&1 | Out-String

    if ($raw -match "^Error:" -or [string]::IsNullOrWhiteSpace($raw)) {
        Write-Host "⚠️ 無法讀取資料庫（請確認 Obsidian App 已開啟，且存在「專案追蹤.base」）：`n$($raw.Trim())" -ForegroundColor Yellow
        return
    }

    $items = $raw | ConvertFrom-Json
    $matched = $items | Where-Object { $_.狀態 -eq $target }

    if (-not $matched) {
        Write-Host "✅ 目前沒有狀態為「$target」的筆記。" -ForegroundColor Green
        return
    }

    Write-Host "📋 狀態為「$target」的筆記清單：" -ForegroundColor Cyan
    $matched | Select-Object @{Name="筆記名稱";Expression={$_.name}}, @{Name="服務類型";Expression={$_.服務類型}}, @{Name="路徑";Expression={$_.path}} | Format-Table -AutoSize
}

function done {
    param([string]$fileName)
    if (-not $fileName) {
        Write-Host "⚠️ 請輸入要結案的筆記名稱，例如：done '2026-12-16 除錯紀錄'" -ForegroundColor Yellow
        return
    }
    $now = Get-Date -Format "yyyy-MM-dd HH:mm"
    obsidian property:set file="$fileName" name="狀態" value="已完成"
    obsidian append file="$fileName" content="`n- [$now] ✅ 已結案完成" silent
    Write-Host "🎉 「$fileName」已標記為已完成！" -ForegroundColor Green
}

function logerr {
    param(
        [string]$title = "終端機異常紀錄",
        [Parameter(ValueFromPipeline=$true)] $inputData
    )
    begin { $buffer = @() }
    process { $buffer += $inputData }
    end {
        $now = Get-Date -Format "yyyy-MM-dd_HHmm"
        $fileName = "${now}_${title}"
        $logText = ($buffer | Out-String).Trim()
        $content = "# $title`n`n發生時間：$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')`n`n``````text`n$logText`n``````"
        
        obsidian create name="$fileName" content="$content" silent
        obsidian property:set file="$fileName" name="狀態" value="處理中"
        obsidian property:set file="$fileName" name="服務類型" value="除錯追蹤"
        Write-Host "🚨 已建立除錯筆記並列入追蹤：$fileName" -ForegroundColor Red
    }
}

function fnote {
    param([string]$keyword)
    if (-not $keyword) { return }
    Write-Host "🔍 搜尋關鍵字：$keyword" -ForegroundColor Cyan
    obsidian search:context query="$keyword"
}

# 可以直接加進你的 $PROFILE 裡
function clip2note {
    param([string]$title = "剪貼簿速記_$(Get-Date -Format 'HHmm')")
    $clip = Get-Clipboard -Raw
    if (-not $clip) { Write-Host "⚠️ 剪貼簿是空的" -ForegroundColor Yellow; return }
    
    $vaultDir = obsidian vault info=path
    $outFile = Join-Path $vaultDir "$title.md"
    "# $title`n`n建立時間：$(Get-Date -Format 'yyyy-MM-dd HH:mm')`n`n$clip" | Out-File -FilePath $outFile -Encoding UTF8
    Write-Host "📋 已將剪貼簿存為筆記：$title" -ForegroundColor Cyan
}

# 在 111 主機的 $PROFILE 加入此函式
function clip {
    param([Parameter(ValueFromPipeline=$true)] $pipeInput)
    begin { $buffer = @() }
    process { if ($null -ne $pipeInput) { $buffer += $pipeInput } }
    end {
        $cleaned = $buffer | Where-Object { $_.ToString().Trim() -ne "" } | ForEach-Object {
            $line = $_.ToString()
            if ($line.Trim().StartsWith('{')) {
                try {
                    $obj = $line | ConvertFrom-Json
                    if ($obj.payload.base_instructions) { $obj.payload.base_instructions = "(已省略)" }
                    if ($obj.payload.encrypted_content) { $obj.payload.encrypted_content = "(已省略)" }
                    return ($obj | ConvertTo-Json -Depth 6)
                } catch { return $line }
            }
            return $line
        }
        ($cleaned -join "`n") | Set-Clipboard
        Write-Host "📋 已瘦身並同步至本機剪貼簿，請切回本機按速記熱鍵！" -ForegroundColor Green
    }
}

function notefind {
    param([string]$keyword)
    if ([string]::IsNullOrWhiteSpace($keyword)) {
        Write-Host "⚠️ 請輸入要搜尋的關鍵字，例如：notefind 容器狀態看板" -ForegroundColor Yellow
        return
    }

    $vaultDir = obsidian vault info=path
    # 同時掃描 .md 筆記與 .base 資料庫檔案
    $allFiles = Get-ChildItem -Path $vaultDir -Recurse -Include "*.md", "*.base"

    # 第一層：優先比對檔名
    $results = @($allFiles | Where-Object { $_.BaseName -like "*$keyword*" } | ForEach-Object {
        [PSCustomObject]@{ File = $_; Type = "檔名符合"; Snippet = $_.Name }
    })

    # 第二層：若檔名沒找到，自動改用全文內容搜尋（排除已找到的檔案）
    if ($results.Count -eq 0) {
        $contentMatches = $allFiles | Select-String -Pattern ([regex]::Escape($keyword)) -Encoding UTF8
        $results = @($contentMatches | Group-Object Path | ForEach-Object {
            $firstHit = $_.Group[0]
            $fileObj = Get-Item $firstHit.Path
            [PSCustomObject]@{
                File    = $fileObj
                Type    = "內文符合"
                Snippet = $firstHit.Line.Trim()
            }
        })
    }

    if ($results.Count -eq 0) {
        Write-Host "❌ 找不到檔名或內容包含 '$keyword' 的筆記" -ForegroundColor Red
        return
    }

    # 按最後修改時間排序（最新的排最前面）
    $results = @($results | Sort-Object { $_.File.LastWriteTime } -Descending)

    # 若只有 1 筆結果，直接開啟
    if ($results.Count -eq 1) {
        $target = $results[0].File
        Write-Host "📂 [$($results[0].Type)] 直接開啟：$($target.Name)" -ForegroundColor Cyan
        obsidian open file="$($target.BaseName)"
        return
    }

    # 若有多筆結果，列出清單與上下文片段供選擇
    Write-Host "🔍 找到 $($results.Count) 筆相關筆記：" -ForegroundColor Green
    for ($i = 0; $i -lt $results.Count; $i++) {
        $r = $results[$i]
        $preview = if ($r.Snippet.Length -gt 45) { $r.Snippet.Substring(0, 45) + "..." } else { $r.Snippet }
        Write-Host "  [$($i + 1)] $($r.File.Name)  ($($r.Type): $preview)" -ForegroundColor White
    }

    $choice = Read-Host "👉 請輸入編號開啟 (直接按 Enter 預設開啟 [1]，輸入 q 取消)"
    if ($choice -eq 'q') { return }
    $idx = if ([string]::IsNullOrWhiteSpace($choice)) { 0 } else { ([int]$choice) - 1 }

    if ($idx -ge 0 -and $idx -lt $results.Count) {
        $target = $results[$idx].File
        Write-Host "📂 開啟：$($target.Name)" -ForegroundColor Cyan
        obsidian open file="$($target.BaseName)"
    }
}
Set-Alias -Name nf -Value notefind -Force

function source {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (Test-Path $Path) {
        . $Path
        Write-Host "Reloaded: $Path" -ForegroundColor Green
    } else {
        Write-Host "File not found: $Path" -ForegroundColor Red
    }
}

function reload {
    . $PROFILE
    Write-Host "Profile reloaded!" -ForegroundColor Green
}

# 不帶數字：即時追蹤 (-f)；帶數字（如 logNB 100）：只看最後 N 筆就結束
function logNB {
    param([int]$lines)
    Push-Location "C:\docker\saturn"
    try {
        if ($lines -gt 0) {
            docker compose logs --tail=$lines open_notebook
        } else {
            docker compose logs -f --tail=50 open_notebook
        }
    }
    finally { Pop-Location }
}

# logDB 也一樣的用法
function logDB {
    param([int]$lines)
    Push-Location "C:\docker\saturn"
    try {
        if ($lines -gt 0) {
            docker compose logs --tail=$lines surrealdb
        } else {
            docker compose logs -f --tail=50 surrealdb
        }
    }
    finally { Pop-Location }
}

# 同時看兩個的 log
function logAll {
    Push-Location "C:\docker\saturn"
    try { docker compose logs -f --tail=30 open_notebook surrealdb }
    finally { Pop-Location }
}

# === Saturn Docker 常用快捷指令 ===

# 查看 saturn-open_notebook-1 最新 log（預設 30 行，也可自訂行數，例如：dlog 100）
function dlog {
    param([int]$Tail = 30)
    docker logs --tail $Tail saturn-open_notebook-1
}

# 即時追蹤 saturn-open_notebook-1 的 log（按 Ctrl+C 結束）
function dlogf {
    docker logs -f --tail 50 saturn-open_notebook-1
}

# 查看容器即時 CPU / 記憶體使用率（判斷背景 Embedding 跑完了沒）
function dstat {
    docker stats --no-stream saturn-open_notebook-1
}

# 快速重啟容器（只改掛載檔案時用）
function drestart {
    docker restart saturn-open_notebook-1
}

# 重建映像檔並啟動 open_notebook（改了後端程式碼或 package.json 時用）
function drebuild {
    Push-Location "C:\docker\saturn"
    docker compose up -d --build --force-recreate open_notebook
    Pop-Location
}

# 檢查所有容器狀態
function dps {
    docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
}

# 搜尋容器內特定檔案的關鍵字（例如：dgrep NotFoundError）
function dgrep {
    param(
        [Parameter(Mandatory=$true)][string]$Pattern,
        [string]$Path = "/app/commands"
    )
    docker exec saturn-open_notebook-1 grep -rn $Pattern $Path
}

function global:cmds {
    param([string]$Prefix = "")
    Get-Command -CommandType Function |
        Where-Object {
            $_.ScriptBlock.File -eq $PROFILE -and
            (-not $Prefix -or $_.Name -like "$Prefix*")
        } |
        Select-Object Name |
        Sort-Object Name |
        Format-Wide -Column 4
}

function show {
    param([Parameter(Mandatory = $true)][string]$Name)
    (Get-Command $Name -ErrorAction Stop).Definition
}

function logWatch {
    Get-Content "C:\Program Files\WDD\videoTest\WatchFolder\watch_out.log" -Tail 25 -Encoding UTF8
}

function logClip {
    Get-Content "C:\Program Files\WDD\videoTest\WatchFolder\multiclip_out.log" -Encoding UTF8 -Tail 20 -Wait
}

function logVace {
    Get-Content "C:\Program Files\WDD\videoTest\WatchFolder\vace_out.log" -Wait -Tail 15 -Encoding UTF8
}

function logChibi {
    Get-Content "C:\Program Files\WDD\videoTest\WatchFolder\chibi_out.log" -Wait -Tail 15 -Encoding UTF8
}

function logLine {
    Get-Content "C:\Program Files\WDD\videoTest\line_bot.log" -Wait -Tail 15 -Encoding UTF8
}