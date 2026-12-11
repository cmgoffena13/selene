$ErrorActionPreference = 'Stop'

$Repo = 'cmgoffena13/selene'
$BinDir = if ($env:SELENE_BIN_DIR) { $env:SELENE_BIN_DIR } else { Join-Path $env:LOCALAPPDATA 'selene' }
$ExeName = 'selene.exe'
$Dest = Join-Path $BinDir $ExeName
$asset = 'selene-windows-x86_64.zip'
$url = "https://github.com/$Repo/releases/latest/download/$asset"

Write-Host "Installing selene (windows-x86_64)..."

$tmp = Join-Path $env:TEMP ("selene-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$zip = Join-Path $tmp $asset
$newHome = "$BinDir.new"
$oldHome = "$BinDir.old"
try {
  Invoke-WebRequest -Uri $url -OutFile $zip
  $archive = Join-Path $PSHOME 'Modules\Microsoft.PowerShell.Archive\Microsoft.PowerShell.Archive.psd1'
  if (Test-Path -LiteralPath $archive) { Import-Module $archive -Force }
  if (Test-Path -LiteralPath $newHome) { Remove-Item -LiteralPath $newHome -Recurse -Force }
  if (Test-Path -LiteralPath $oldHome) { Remove-Item -LiteralPath $oldHome -Recurse -Force }
  New-Item -ItemType Directory -Force -Path $newHome | Out-Null
  Expand-Archive -Path $zip -DestinationPath $newHome -Force
  $staged = Join-Path $newHome $ExeName
  if (-not (Test-Path -LiteralPath $staged)) {
    throw "selene: zip did not contain $ExeName"
  }
  $parent = Split-Path -Parent $BinDir
  if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
  if (Test-Path -LiteralPath $BinDir) {
    Move-Item -LiteralPath $BinDir -Destination $oldHome -Force
  }
  try {
    Move-Item -LiteralPath $newHome -Destination $BinDir -Force
  } catch {
    if (Test-Path -LiteralPath $oldHome) {
      Move-Item -LiteralPath $oldHome -Destination $BinDir -Force
    }
    throw
  }
  if (Test-Path -LiteralPath $oldHome) {
    Remove-Item -LiteralPath $oldHome -Recurse -Force -ErrorAction SilentlyContinue
  }
} finally {
  Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
  if (Test-Path -LiteralPath $newHome) {
    Remove-Item -LiteralPath $newHome -Recurse -Force -ErrorAction SilentlyContinue
  }
}

$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if (($userPath -split ';') -notcontains $BinDir) {
  [Environment]::SetEnvironmentVariable('Path', "$BinDir;$userPath", 'User')
  Write-Host "Added $BinDir to your PATH (restart your terminal to pick it up)."
}

Write-Host "Installed $Dest"
Write-Host "Done. Run: selene --help"
