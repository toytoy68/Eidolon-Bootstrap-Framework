# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test-disable-camera-panel.ps1
# Description : Renommage reversible et arret du seul processus cible en environnement isole.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$root=Join-Path $env:TEMP ('eidolon-camera-test-'+[Guid]::NewGuid().ToString('N'))
$target=$null;$other=$null
try {
    [void][IO.Directory]::CreateDirectory($root)
    $install=Join-Path $root 'install';$unrelated=Join-Path $root 'unrelated'
    [void][IO.Directory]::CreateDirectory($install);[void][IO.Directory]::CreateDirectory($unrelated)
    'fixture-launcher' | Set-Content (Join-Path $install 'Eidolon.exe')
    'fixture-client' | Set-Content (Join-Path $install 'eidolon-consultation.exe')
    'fixture-preserved-connection' | Set-Content (Join-Path $install 'connection.json')
    $connectionHash=(Get-FileHash (Join-Path $install 'connection.json')).Hash
    $source=Join-Path $root 'Fixture.cs'
    'using System; class Fixture { static void Main() { System.Threading.Thread.Sleep(60000); } }' | Set-Content $source
    $exe=Join-Path $install 'Eidolon-camera.exe'
    $compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    & $compiler /nologo /target:exe "/out:$exe" $source
    if ($LASTEXITCODE -ne 0) { throw 'Fixture compilation failed' }
    Copy-Item $exe (Join-Path $unrelated 'Eidolon-camera.exe')
    $hash=(Get-FileHash $exe).Hash
    $target=Start-Process $exe -PassThru -WindowStyle Hidden
    $other=Start-Process (Join-Path $unrelated 'Eidolon-camera.exe') -PassThru -WindowStyle Hidden
    # Observe the synthetic processes before applying the update.
    Get-CimInstance Win32_Process -Filter "Name = 'Eidolon-camera.exe'" | Select-Object ProcessId,ExecutablePath | Format-Table | Out-Host
    $script=Join-Path $PSScriptRoot 'disable-camera-panel.ps1'
    $result=(& powershell -NoProfile -File $script -InstallDirectory $install -AsJson) | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $result.state -ne 'MANUAL_ONLY') { throw 'First application failed' }
    if (Get-Process -Id $target.Id -ErrorAction SilentlyContinue) { throw 'Target process still running' }
    if (-not (Get-Process -Id $other.Id -ErrorAction SilentlyContinue)) { throw 'Unrelated process stopped' }
    if ((Get-FileHash (Join-Path $install 'Eidolon-Pixy-manuel.exe')).Hash -ne $hash) { throw 'Binary changed' }
    if ((Get-FileHash (Join-Path $install 'connection.json')).Hash -ne $connectionHash) { throw 'Connection changed' }
    $again=(& powershell -NoProfile -File $script -InstallDirectory $install -AsJson) | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $again.state -ne 'ALREADY_MANUAL') { throw 'Replay failed' }
    Copy-Item (Join-Path $install 'Eidolon-Pixy-manuel.exe') $exe
    $conflict=(& powershell -NoProfile -File $script -InstallDirectory $install -AsJson) | ConvertFrom-Json
    if ($LASTEXITCODE -ne 1 -or $conflict.state -ne 'FAILED') { throw 'Conflict was not refused' }
    if ((Get-FileHash $exe).Hash -ne $hash) { throw 'Conflict changed source' }
    $missing=(& powershell -NoProfile -File $script -InstallDirectory (Join-Path $root 'missing') -AsJson) | ConvertFrom-Json
    if ($LASTEXITCODE -ne 1 -or $missing.state -ne 'FAILED') { throw 'Missing installation accepted' }
    Write-Output 'CAMERA_PANEL_PATCH_TESTS_OK'
} finally {
    foreach ($p in @($target,$other)) { if ($p) { if (-not $p.HasExited) { $p.Kill();$p.WaitForExit() };$p.Dispose() } }
    Remove-Item -LiteralPath $root -Recurse -Force
}
exit 0
