param(
    [switch]$NoOpen,
    [switch]$Demo,
    [ValidateRange(1, 65535)][int]$Port = 8765
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$url = "http://127.0.0.1:$Port/"

function Test-CockpitServer {
    # 不跟随重定向。结合健康检查和业务字段识别服务，避免打开占用该端口的其他应用。
    $options = @{ TimeoutSec = 1; MaximumRedirection = 0; UseBasicParsing = $true }
    try {
        $health = Invoke-RestMethod -Uri ($url + 'api/health') @options
        if ($health.status -ne 'ok') { return $false }
        $groups = Invoke-RestMethod -Uri ($url + 'api/analytics/summary') @options
        return ($groups.Count -eq 3 -and $null -ne $groups[0].violationRate -and $null -ne $groups[0].cleanRate)
    } catch {
        return $false
    }
}

function Get-CockpitPython {
    $candidates = @(
        Get-Command python.exe, python3.exe, py.exe -CommandType Application -All -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty Source
        "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
        $node = Get-Command node.exe -CommandType Application -ErrorAction SilentlyContinue
        if ($node) {
            $deps = Split-Path (Split-Path (Split-Path $node.Source))
            Join-Path $deps 'python\python.exe'
        }
        Get-Item -Path "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty FullName
    )
    foreach ($path in ($candidates | Select-Object -Unique)) {
        if ($path -like '*\Microsoft\WindowsApps\*' -or !(Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        $prefix = @()
        if ((Split-Path -Leaf $path) -eq 'py.exe') { $prefix = @('-3') }
        try {
            & $path @prefix -B -c 'import sys,sqlite3; sys.exit(sys.version_info < (3,9))' 2>$null
            if ($LASTEXITCODE -eq 0) { return @{ Path = $path; Prefix = $prefix } }
        } catch { continue }
    }
}

if (!$NoOpen -and !(Test-Path -LiteralPath '.\dist\index.html' -PathType Leaf)) {
    Write-Host '缺少前端页面，请解压完整项目，或参照 README 构建 dist 目录。'
    exit 1
}
if (!$Demo -and (Test-CockpitServer)) {
    Write-Host "驭境智联已在运行  $url"
    if (!$NoOpen) { Start-Process -FilePath $url }
    exit 0
}
$python = Get-CockpitPython
if (!$python) {
    Write-Host '未找到包含 SQLite 的 Python 3.9 或更高版本，请检查 Python 安装和 PATH。'
    exit 1
}
$arguments = $python.Prefix + @('-B', '-X', 'utf8', 'run.py', '--port', $Port)
if ($Demo) { $arguments += '--demo' }
if (!$NoOpen) { $arguments += '--open' }
& $python.Path @arguments
exit $LASTEXITCODE
