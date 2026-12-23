# Sincroniza todo el contexto de Claude en este repo personal.
#  1. memory\<proyecto>  <- espejo de %USERPROFILE%\.claude\projects\<proyecto>\memory (todos, se descubren solos)
#  2. Ejecuta el sync_context.ps1 de cada subcarpeta que lo tenga (docs, CLAUDE.md, ...)
#  3. Busca posibles secretos y, con -Commit, guarda (y con -Push, sube).
# Uso:  .\sync.ps1   |   .\sync.ps1 -Commit   |   .\sync.ps1 -Commit -Push
param([switch]$Commit, [switch]$Push)

$ErrorActionPreference = 'Stop'
$Root     = $PSScriptRoot
$Projects = Join-Path $env:USERPROFILE '.claude\projects'
$MemDest  = Join-Path $Root 'memory'

# Proyectos a NO copiar (nombre de carpeta en .claude\projects)
$Exclude = @()

$failed = $false

# 1. Memoria de todas las sesiones/proyectos
$found = @()
Get-ChildItem $Projects -Directory | Where-Object { $Exclude -notcontains $_.Name } | ForEach-Object {
    $src = Join-Path $_.FullName 'memory'
    if (Test-Path $src) {
        $found += $_.Name
        robocopy $src (Join-Path $MemDest $_.Name) /MIR /XF .env* *.env *.jsonl /NJH /NJS /NP /NDL /R:1 /W:1 | Out-Host
        if ($LASTEXITCODE -ge 8) { Write-Warning "robocopy fallo ($LASTEXITCODE): $src"; $script:failed = $true }
    }
}
$global:LASTEXITCODE = 0
# Quitar carpetas de proyectos que ya no tienen memoria (o se excluyeron)
if (Test-Path $MemDest) {
    Get-ChildItem $MemDest -Directory | Where-Object { $found -notcontains $_.Name } |
        ForEach-Object { Write-Host "Quitando memory\$($_.Name)"; Remove-Item $_.FullName -Recurse -Force }
}

# 2. Syncs propios de cada subcarpeta (sin commit; el commit lo hace este script)
Get-ChildItem $Root -Directory | ForEach-Object {
    $sub = Join-Path $_.FullName 'sync_context.ps1'
    if (Test-Path $sub) {
        Write-Host "== $($_.Name)"
        try { & $sub } catch { Write-Warning $_; $failed = $true }
    }
}

# 3. Posibles secretos
$hits = Get-ChildItem $Root -Recurse -File -Include *.md,*.txt,*.json,*.yml,*.yaml,*.env,*.sql,*.py,*.ps1 |
    Where-Object { $_.FullName -notmatch '\\\.git\\' -and $_.Name -ne 'sync.ps1' -and $_.Name -ne 'sync_context.ps1' } |
    Select-String -Pattern '(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*\S{6,}', 'BEGIN .*PRIVATE KEY' |
    Where-Object { $_.Line -notmatch '<|\$\{|example|placeholder|:\s*`' }
if ($hits) {
    Write-Warning 'Posibles secretos encontrados (revisa antes de hacer commit):'
    $hits | ForEach-Object { Write-Host "  $($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
    if ($Commit) { Write-Warning 'Commit cancelado.'; exit 1 }
}
if ($failed) { Write-Warning 'Hubo errores de copia.'; if ($Commit) { exit 1 } }

if ($Commit) {
    Push-Location $Root
    try {
        git add -A
        git diff --cached --quiet
        if ($LASTEXITCODE -eq 0) { Write-Host 'Sin cambios.' }
        else {
            git commit -m "Sync context $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
            if ($Push) { git push }
        }
    } finally { Pop-Location }
}
Write-Host 'Listo.'
