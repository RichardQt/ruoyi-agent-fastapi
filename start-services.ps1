# 启动 RuoYi-FastAPI 前端、后端与 AgentScope 侧车服务（后台运行）
# 后端: http://127.0.0.1:9099
# 前端: http://127.0.0.1:8080
# 侧车: http://127.0.0.1:9100（仅本机，要求 X-Internal-Token）
# Redis: 本地 Redis（默认 D:\service\redis-8.10.3\conf\redis.conf，可用 REDIS_SERVER_EXE / REDIS_CONF 覆盖）
# 数据库/Redis 连接信息读取 ruoyi-fastapi-backend/.env.dev

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root 'ruoyi-fastapi-backend'
$frontend = Join-Path $root 'ruoyi-fastapi-frontend\vue3\web'
$aiService = Join-Path $root 'ai-service'
$aiPython = Join-Path $aiService '.venv\Scripts\python.exe'
$runDir = Join-Path $root '.run'
$backendLogs = Join-Path $backend 'logs'
$aiLogs = Join-Path $aiService 'logs'
$aiTokenFile = Join-Path $runDir 'ai-service.token'
$envFile = Join-Path $backend '.env.dev'

New-Item -ItemType Directory -Force -Path $runDir | Out-Null
New-Item -ItemType Directory -Force -Path $backendLogs | Out-Null
New-Item -ItemType Directory -Force -Path $aiLogs | Out-Null

function Test-PortListening([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-PortListening([int]$Port, [int]$TimeoutSeconds = 10) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-PortListening $Port) { return $true }
        Start-Sleep -Milliseconds 300
    }
    return (Test-PortListening $Port)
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

function Resolve-RedisServer {
    if ($env:REDIS_SERVER_EXE -and (Test-Path $env:REDIS_SERVER_EXE)) { return $env:REDIS_SERVER_EXE }
    $candidate = 'D:\service\redis-8.10.3\redis-server.exe'
    if (Test-Path $candidate) { return $candidate }
    $cmd = Get-Command redis-server.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw '未找到 redis-server.exe，请设置环境变量 REDIS_SERVER_EXE 指向可执行文件'
}

function Resolve-RedisConf([string]$ServerExe) {
    if ($env:REDIS_CONF -and (Test-Path $env:REDIS_CONF)) { return $env:REDIS_CONF }
    $dir = Split-Path -Parent $ServerExe
    foreach ($candidate in @((Join-Path $dir 'conf\redis.conf'), (Join-Path $dir 'redis.conf'))) {
        if (Test-Path $candidate) { return $candidate }
    }
    throw '未找到 Redis 配置文件，请设置环境变量 REDIS_CONF 指向 conf\redis.conf'
}

function Get-InternalToken {
    if (-not (Test-Path $aiTokenFile)) {
        $bytes = New-Object byte[] 36
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        $rng.GetBytes($bytes)
        $rng.Dispose()
        $token = [Convert]::ToBase64String($bytes)
        Set-Content -Path $aiTokenFile -Value $token -NoNewline
        Write-Host '已生成 ai-service 内部令牌: .run/ai-service.token'
    }
    return (Get-Content $aiTokenFile -Raw).Trim()
}

function Wait-AiServiceReady([int]$TimeoutSeconds = 60) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            Invoke-RestMethod -Uri 'http://127.0.0.1:9100/healthz' -TimeoutSec 2 | Out-Null
            return $true
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

$internalToken = Get-InternalToken
$env:AI_SERVICE_INTERNAL_TOKEN = $internalToken
$env:AI_SERVICE_BASE_URL = 'http://127.0.0.1:9100'
$env:AI_SERVICE_PLATFORM_OWNER_ID = 'ruoyi:platform'
$env:PYTHONIOENCODING = 'utf-8'

# Redis（后端令牌缓存、日志 Stream 依赖，需先于后端启动）
$redisHost = Get-EnvValue $envFile 'REDIS_HOST' '127.0.0.1'
$redisPort = [int](Get-EnvValue $envFile 'REDIS_PORT' '6379')
if (@('127.0.0.1', 'localhost', '::1') -notcontains $redisHost) {
    Write-Host "Redis 配置为远程主机 $redisHost，跳过本地启动"
} elseif (Test-PortListening $redisPort) {
    Write-Host "Redis 已在 $redisPort 端口运行，跳过启动"
} else {
    $redisServer = Resolve-RedisServer
    $redisConf = Resolve-RedisConf $redisServer
    $redisDir = Split-Path -Parent $redisServer
    # 该 Redis 为 MSYS 构建，配置参数必须是相对 redis 目录的 POSIX 风格路径，绝对路径会被错误拼接
    Push-Location $redisDir
    try {
        $redisConfArg = (Resolve-Path -Path $redisConf -Relative).Replace('\', '/')
        while ($redisConfArg.StartsWith('./')) { $redisConfArg = $redisConfArg.Substring(2) }
    } finally {
        Pop-Location
    }
    $redisProc = Start-Process -FilePath $redisServer `
        -ArgumentList ('"{0}"' -f $redisConfArg) `
        -WorkingDirectory $redisDir `
        -RedirectStandardOutput (Join-Path $runDir 'redis.console.log') `
        -RedirectStandardError (Join-Path $runDir 'redis.console.err.log') `
        -WindowStyle Hidden -PassThru
    $redisProc.Id | Set-Content (Join-Path $runDir 'redis.pid')

    if (-not (Wait-PortListening $redisPort)) {
        Write-Host '--- Redis 控制台输出（最后 20 行） ---'
        Get-Content (Join-Path $runDir 'redis.console.err.log') -Tail 20 -ErrorAction SilentlyContinue
        Get-Content (Join-Path $runDir 'redis.console.log') -Tail 20 -ErrorAction SilentlyContinue
        throw "Redis 启动失败（$redisPort 端口未监听），请查看 .run\redis.console.log"
    }

    # 校验密码与 .env.dev 配置一致，避免后端带错密码启动
    $redisPassword = Get-EnvValue $envFile 'REDIS_PASSWORD' ''
    $redisCli = Join-Path $redisDir 'redis-cli.exe'
    if ($redisPassword -and (Test-Path $redisCli)) {
        $env:REDISCLI_AUTH = $redisPassword
        try {
            $ping = (& $redisCli -h $redisHost -p $redisPort --no-auth-warning ping 2>&1) | Out-String
        } finally {
            Remove-Item Env:REDISCLI_AUTH -ErrorAction SilentlyContinue
        }
        if ($ping -notmatch 'PONG') {
            throw "Redis 密码校验失败，请检查 .env.dev 的 REDIS_PASSWORD 与 $redisConf 中的 requirepass 是否一致"
        }
    }
    Write-Host "Redis 已启动 (PID $($redisProc.Id)): ${redisHost}:$redisPort"
}

# AgentScope 侧车（独立 venv，不安装进后端环境）
if (Test-PortListening 9100) {
    Write-Host 'AgentScope 侧车已在 9100 端口运行，跳过启动'
} else {
    if (-not (Test-Path $aiPython)) {
        throw "未找到 ai-service 虚拟环境。请先运行 ai-service\scripts\setup.ps1"
    }
    if (-not (Test-Path (Join-Path $aiService '.env'))) {
        throw "未找到 ai-service\.env。请复制 ai-service\.env.example 并填写数据库口令"
    }
    $proc = Start-Process -FilePath $aiPython `
        -ArgumentList 'main.py' `
        -WorkingDirectory $aiService `
        -RedirectStandardOutput (Join-Path $aiLogs 'console.log') `
        -RedirectStandardError (Join-Path $aiLogs 'console.err.log') `
        -WindowStyle Hidden -PassThru
    $proc.Id | Set-Content (Join-Path $runDir 'ai-service.pid')
    if (-not (Wait-AiServiceReady)) {
        throw 'AgentScope 侧车启动超时，请查看 ai-service\logs\console.err.log'
    }
    Write-Host "AgentScope 侧车已启动 (PID $($proc.Id)): http://127.0.0.1:9100"
}

# RuoYi 后端（通过 BFF 访问侧车，环境变量在 Start-Process 时继承）
if (Test-PortListening 9099) {
    Write-Host '后端已在 9099 端口运行，跳过启动'
} else {
    $proc = Start-Process -FilePath (Join-Path $backend '.venv\Scripts\python.exe') `
        -ArgumentList 'app.py', '--env=dev' `
        -WorkingDirectory $backend `
        -RedirectStandardOutput (Join-Path $backendLogs 'backend.console.log') `
        -RedirectStandardError (Join-Path $backendLogs 'backend.console.err.log') `
        -WindowStyle Hidden -PassThru
    $proc.Id | Set-Content (Join-Path $runDir 'backend.pid')
    Write-Host "后端已启动 (PID $($proc.Id)): http://127.0.0.1:9099"
}

if (Test-PortListening 8080) {
    Write-Host '前端已在 8080 端口运行，跳过启动'
} else {
    $node = (Get-Command node).Source
    $proc = Start-Process -FilePath $node `
        -ArgumentList 'node_modules\vite\bin\vite.js' `
        -WorkingDirectory $frontend `
        -RedirectStandardOutput (Join-Path $frontend 'dev-server.log') `
        -RedirectStandardError (Join-Path $frontend 'dev-server.err.log') `
        -WindowStyle Hidden -PassThru
    $proc.Id | Set-Content (Join-Path $runDir 'frontend.pid')
    Write-Host "前端已启动 (PID $($proc.Id)): http://127.0.0.1:8080"
}

Write-Host ''
Write-Host '访问地址: http://127.0.0.1:8080  (账号 admin / admin123)'
Write-Host '接口文档: http://127.0.0.1:9099/docs'
Write-Host 'AgentScope 健康检查: http://127.0.0.1:9099/ai/agent/health'
Write-Host '停止服务: powershell -File .\stop-services.ps1'
