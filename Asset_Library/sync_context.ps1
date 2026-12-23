# Copia los docs y CLAUDE.md del proyecto Asset Library / asset database a esta carpeta.
# Lo ejecuta ..\sync.ps1 (que tambien copia la memoria, revisa secretos y hace commit).
# Se puede ejecutar solo:  .\sync_context.ps1

$ErrorActionPreference = 'Stop'
$Dest = $PSScriptRoot
$Pkgs = 'D:\steamroller_pipeline\packages\steamroller'

# carpeta origen -> carpeta destino (espejo: lo borrado en origen se borra aqui)
$Mirrors = [ordered]@{
    "$Pkgs\api_database\docs"               = 'docs\api_database'
    "$Pkgs\asset_library\9.9.99_dev\docs"   = 'docs\asset_library'
    "$Pkgs\client_database\9.9.99_dev\docs" = 'docs\client_database'
}

# archivo origen -> archivo destino
$Files = [ordered]@{
    "$Pkgs\CLAUDE.md"                                                = 'CLAUDE_md\steamroller_packages_CLAUDE.md'
    "$env:USERPROFILE\OneDrive\Documents\Steamroller_code\CLAUDE.md" = 'CLAUDE_md\Steamroller_code_CLAUDE.md'
}

$ok = $true
foreach ($src in $Mirrors.Keys) {
    $dst = Join-Path $Dest $Mirrors[$src]
    if (-not (Test-Path $src)) { Write-Warning "No existe: $src"; continue }
    robocopy $src $dst /MIR /XD __pycache__ /XF *.pyc .env* *.env /NJH /NJS /NP /NDL /R:1 /W:1 | Out-Host
    if ($LASTEXITCODE -ge 8) { Write-Warning "robocopy fallo ($LASTEXITCODE): $src"; $ok = $false }
}
$global:LASTEXITCODE = 0

foreach ($src in $Files.Keys) {
    $dst = Join-Path $Dest $Files[$src]
    if (-not (Test-Path $src)) { Write-Warning "No existe: $src"; continue }
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    Copy-Item $src $dst -Force
}

if (-not $ok) { throw 'Asset_Library: hubo errores de copia.' }
