# Copia el contexto de Claude (memoria, CLAUDE.md, docs) a esta carpeta.
# Uso:  .\sync_context.ps1            -> solo copia
#       .\sync_context.ps1 -Commit    -> copia y hace commit si hubo cambios
#       .\sync_context.ps1 -Commit -Push
param([switch]$Commit, [switch]$Push)

$ErrorActionPreference = 'Stop'
$Dest     = $PSScriptRoot
$Projects = Join-Path $env:USERPROFILE '.claude\projects'
$Pkgs     = 'D:\steamroller_pipeline\packages\steamroller'

# carpeta origen -> carpeta destino (se espejan: lo borrado en origen se borra aqui)
$Mirrors = [ordered]@{
    "$Projects\C--Users-jbovi-OneDrive-Documents-Steamroller-code\memory"    = 'memory\steamroller_code'
    "$Projects\C--Users-jbovi-Documents-jbovio-claude-SRS-database\memory"   = 'memory\srs_database'
    "$Projects\C--Users-jbovi-Documents-jbovio-claude\memory"                = 'memory\jbovio_claude'
    "$Pkgs\api_database\docs"                                                = 'docs\api_database'
    "$Pkgs\asset_library\9.9.99_dev\docs"                                    = 'docs\asset_library'
    "$Pkgs\client_database\9.9.99_dev\docs"                                  = 'docs\client_database'
}

# archivo origen -> archivo destino
$Files = [ordered]@{
    "$Pkgs\CLAUDE.md"                                          = 'CLAUDE_md\steamroller_packages_CLAUDE.md'
    "$env:USERPROFILE\OneDrive\Documents\Steamroller_code\CLAUDE.md" = 'CLAUDE_md\Steamroller_code_CLAUDE.md'
}

$failed = $false
foreach ($src in $Mirrors.Keys) {
    $dst = Join-Path $Dest $Mirrors[$src]
    if (-not (Test-Path $src)) { Write-Warning "No existe: $src"; continue }
    # /MIR espejo, sin logs de archivo/directorio salvo cambios
    robocopy $src $dst /MIR /XD __pycache__ /XF *.pyc .env* *.env /NJH /NJS /NP /NDL /R:1 /W:1 | Out-Host
    if ($LASTEXITCODE -ge 8) { Write-Warning "robocopy fallo ($LASTEXITCODE): $src"; $failed = $true }
}
$global:LASTEXITCODE = 0

foreach ($src in $Files.Keys) {
    $dst = Join-Path $Dest $Files[$src]
    if (-not (Test-Path $src)) { Write-Warning "No existe: $src"; continue }
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    Copy-Item $src $dst -Force
}

# Aviso de posibles secretos antes de subir nada
$hits = Get-ChildItem $Dest -Recurse -File -Include *.md,*.txt,*.json,*.yml,*.yaml,*.env,*.sql |
    Where-Object { $_.FullName -notmatch '\\\.git\\' } |
    Select-String -Pattern '(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*\S{6,}', 'BEGIN .*PRIVATE KEY' |
    Where-Object { $_.Line -notmatch '<|\$\{|example|placeholder|:\s*`' }
if ($hits) {
    Write-Warning 'Posibles secretos encontrados (revisa antes de hacer commit):'
    $hits | ForEach-Object { Write-Host "  $($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
    if ($Commit) { Write-Warning 'Commit cancelado.'; exit 1 }
}

if ($failed) { Write-Warning 'Hubo errores de copia.'; if ($Commit) { exit 1 } }

if ($Commit) {
    Push-Location $Dest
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
