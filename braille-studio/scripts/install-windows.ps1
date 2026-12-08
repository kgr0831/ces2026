# Braille Studio를 이 사용자 계정에 설치한다 (관리자 권한 필요 없음).
# 바탕화면과 시작 메뉴에 바로가기를 만들고 앱을 연다. -Uninstall 이면 지운다.
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$dest = Join-Path $env:LOCALAPPDATA 'Programs\BrailleStudio'
$links = @(
  (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Braille Studio.lnk'),
  (Join-Path ([Environment]::GetFolderPath('Programs')) 'Braille Studio.lnk'))
Get-Process BrailleStudio -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
foreach ($l in $links) { if (Test-Path $l) { Remove-Item $l -Force } }
if ($Uninstall) { Write-Host 'Braille Studio를 지웠습니다.'; exit 0 }

$src = Join-Path $PSScriptRoot 'BrailleStudio-win32-x64'
if (-not (Test-Path (Join-Path $src 'BrailleStudio.exe'))) {
  throw 'BrailleStudio-win32-x64 폴더를 찾지 못했습니다. ZIP 압축을 모두 푼 뒤 다시 실행하세요.' }
Copy-Item $src $dest -Recurse
$exe = Join-Path $dest 'BrailleStudio.exe'
$shell = New-Object -ComObject WScript.Shell
foreach ($l in $links) {
  $s = $shell.CreateShortcut($l); $s.TargetPath = $exe; $s.WorkingDirectory = $dest; $s.Save() }
Write-Host "설치했습니다: $dest"
if (-not $env:STUDIO_NO_LAUNCH) { Start-Process $exe }
