# 停止 RuoYi-FastAPI 前后端、AgentScope 侧车与本地 Redis 服务

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$runDir = Join-Path $root '.run'
$envFile = Join-Path $root 'ruoyi-fastapi-backend\.env.dev'

function Test-PortListening([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

# 读取 .env.dev 中 KEY = 'value' 形式的配置项
function Get-EnvValue([string]$Path, [string]$Key, [string]$Default = '') {
    if (-not (Test-Path $Path)) { return $Default }
    $match = Select-String -Path $Path -Pattern ("^\s*" + [regex]::Escape($Key) + "\s*=") | Select-Object -Last 1
    if (-not $match) { return $Default }
    $value = ($match.Line -split '=', 2)[1].Trim()
    if ($value.Length -ge 2 -and (($value[0] -eq "'" -and $value[-1] -eq "'") -or ($value[0] -eq '"' -and $value[-1] -eq '"'))) {
        $value = $value.Substring(1, $value.Length - 2)
    }
    return $value
}

foreach ($name in @('frontend', 'backend', 'ai-service')) {
    $pidFile = Join-Path $runDir "$name.pid"
    if (-not (Test-Path $pidFile)) {
        Write-Host "$name 未找到 PID 文件，跳过"
        continue
    }
    $processId = Get-Content $pidFile | Select-Object -First 1
    try {
        Stop-Process -Id $processId -Force -ErrorAction Stop
        Write-Host "$name 已停止 (PID $processId)"
    } catch {
        Write-Host "$name 进程不存在或已停止 (PID $processId)"
    }
    Remove-Item $pidFile -Force
}

# 兜底清理仍占用端口的残留进程
foreach ($port in @(8080, 9099, 9100)) {
    $connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($conn in $connections) {
        try {
            Stop-Process -Id $conn.OwningProcess -Force -ErrorAction Stop
            Write-Host "已清理端口 $port 的残留进程 (PID $($conn.OwningProcess))"
        } catch {
            Write-Host "无法清理端口 $port 的进程 (PID $($conn.OwningProcess))"
        }
    }
}

# Redis（从 .env.dev 读取连接信息，优先 redis-cli shutdown 优雅关闭）
$redisHost = Get-EnvValue $envFile 'REDIS_HOST' '127.0.0.1'
$redisPort = [int](Get-EnvValue $envFile 'REDIS_PORT' '6379')
$redisUsername = Get-EnvValue $envFile 'REDIS_USERNAME' ''
$redisPassword = Get-EnvValue $envFile 'REDIS_PASSWORD' ''

$connections = @(Get-NetTCPConnection -LocalPort $redisPort -State Listen -ErrorAction SilentlyContinue)
if ($connections.Count -eq 0) {
    Write-Host "Redis 未在 $redisPort 端口运行，跳过"
} elseif (@('127.0.0.1', 'localhost', '::1') -notcontains $redisHost) {
    Write-Host "Redis 配置为远程主机 $redisHost，跳过本地关闭"
} else {
    $redisPid = ($connections | Select-Object -First 1).OwningProcess
    $serverPath = (Get-CimInstance Win32_Process -Filter "ProcessId=$redisPid" -ErrorAction SilentlyContinue).ExecutablePath

    # 优先使用正在运行的 redis 同目录下的 redis-cli，其次环境变量、PATH
    $redisCli = $null
    if ($env:REDIS_CLI_EXE -and (Test-Path $env:REDIS_CLI_EXE)) {
        $redisCli = $env:REDIS_CLI_EXE
    } elseif ($serverPath) {
        $candidate = Join-Path (Split-Path -Parent $serverPath) 'redis-cli.exe'
        if (Test-Path $candidate) { $redisCli = $candidate }
    }
    if (-not $redisCli) {
        $cmd = Get-Command redis-cli.exe -ErrorAction SilentlyContinue
        if ($cmd) { $redisCli = $cmd.Source }
    }

    $shutdownAttempted = $false
    if ($redisCli) {
        $cliArgs = @('-h', $redisHost, '-p', "$redisPort")
        if ($redisUsername) { $cliArgs += @('--user', $redisUsername) }
        $cliArgs += 'shutdown'
        if ($redisPassword) { $env:REDISCLI_AUTH = $redisPassword }
        $shutdownAttempted = $true
        try {
            & $redisCli @cliArgs 2>$null | Out-Null
        } finally {
            Remove-Item Env:REDISCLI_AUTH -ErrorAction SilentlyContinue
        }
    }

    if ($shutdownAttempted) {
        $deadline = (Get-Date).AddSeconds(10)
        while ((Get-Date) -lt $deadline -and (Test-PortListening $redisPort)) {
            Start-Sleep -Milliseconds 300
        }
    }
    if (Test-PortListening $redisPort) {
        try {
            Stop-Process -Id $redisPid -Force -ErrorAction Stop
            Write-Host "Redis 未响应优雅关闭，已强制停止 (PID $redisPid)"
        } catch {
            Write-Host "无法停止 Redis (PID $redisPid)"
        }
    } else {
        Write-Host "Redis 已停止 (PID $redisPid)"
    }
    Remove-Item (Join-Path $runDir 'redis.pid') -Force -ErrorAction SilentlyContinue
}
