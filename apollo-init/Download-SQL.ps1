# Apollo database initialization SQL downloader
# Downloads two SQL init files from Apollo official GitHub releases
# Usage: .\apollo-init\Download-SQL.ps1

param(
    [string]$Version = "2.4.0"
)

$BaseUrl = "https://raw.githubusercontent.com/apolloconfig/apollo/v$Version/scripts/sql/profiles/mysql-default"
$SqlDir  = "$PSScriptRoot\sql"

Write-Host "Preparing Apollo SQL init directory..." -ForegroundColor Cyan

if (-not (Test-Path $SqlDir)) {
    New-Item -ItemType Directory -Path $SqlDir | Out-Null
    Write-Host "Created directory: $SqlDir" -ForegroundColor Green
}

$Files = @(
    @{ Src = "apolloconfigdb.sql"; Dst = "01-apolloconfigdb.sql"; Desc = "Config/Admin Service DB" },
    @{ Src = "apolloportaldb.sql"; Dst = "02-apolloportaldb.sql"; Desc = "Portal DB" }
)

foreach ($f in $Files) {
    $DstPath = Join-Path $SqlDir $f.Dst
    if (Test-Path $DstPath) {
        Write-Host "[$($f.Desc)] already exists, skipping: $($f.Dst)" -ForegroundColor Yellow
        continue
    }

    $DownloadUrl = "$BaseUrl/$($f.Src)"
    Write-Host "Downloading [$($f.Desc)]..." -ForegroundColor Cyan
    Write-Host "  From: $DownloadUrl"

    try {
        Invoke-WebRequest -Uri $DownloadUrl -OutFile $DstPath -UseBasicParsing
        Write-Host "  OK: $($f.Dst)" -ForegroundColor Green
    }
    catch {
        Write-Host "  FAILED: $_" -ForegroundColor Red
        Write-Host "  Please download manually and place in apollo-init\sql\" -ForegroundColor Yellow
        Write-Host "  URL: $DownloadUrl" -ForegroundColor Yellow
        exit 1
    }
}

Write-Host ""
Write-Host "Apollo SQL files ready." -ForegroundColor Green
