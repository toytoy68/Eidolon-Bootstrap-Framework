# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : disable-camera-panel.ps1
# Description : Retirer le panneau Pixy du lancement automatique existant.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
[CmdletBinding()]
param(
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA 'Programs\Eidolon'),
    [switch]$AsJson
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
try {
    if (-not $AsJson) {
        Write-Host 'Eidolon Core - panneau camera manuel'
        Write-Host 'Eidolon Core Technologies (ECT)'
        Write-Host 'Ce correctif ferme uniquement le panneau Pixy et retire son lancement automatique.'
    }
    $folder = Get-Item -LiteralPath $InstallDirectory
    if (-not $folder.PSIsContainer -or ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Dossier installation non valide.'
    }
    $root = $folder.FullName
    foreach ($name in @('Eidolon.exe', 'eidolon-consultation.exe')) {
        if (-not (Test-Path -LiteralPath (Join-Path $root $name) -PathType Leaf)) {
            throw 'Installation Eidolon introuvable dans ce dossier.'
        }
    }
    $source = Join-Path $root 'Eidolon-camera.exe'
    $manual = Join-Path $root 'Eidolon-Pixy-manuel.exe'
    foreach ($file in @($source, $manual)) {
        if ((Test-Path -LiteralPath $file) -and ((Get-Item -LiteralPath $file).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Un lien de fichier ne peut pas etre modifie.'
        }
    }
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        if (-not (Test-Path -LiteralPath $manual -PathType Leaf)) {
            throw 'Panneau camera absent : aucun fichier modifie.'
        }
        $state = 'ALREADY_MANUAL'
    } else {
        if (Test-Path -LiteralPath $manual) { throw 'Les deux noms existent : aucun fichier remplace.' }
        $before = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        foreach ($candidate in @(Get-CimInstance Win32_Process -Filter "Name = 'Eidolon-camera.exe'")) {
            $candidatePath = $candidate.ExecutablePath
            if ($candidatePath -and [string]::Equals([IO.Path]::GetFullPath($candidatePath), $source, [StringComparison]::OrdinalIgnoreCase)) {
                $process = Get-Process -Id $candidate.ProcessId -ErrorAction SilentlyContinue
                if ($process) {
                    Stop-Process -InputObject $process -ErrorAction Stop
                    if (-not $process.WaitForExit(3000)) { throw 'Le panneau camera ne se ferme pas.' }
                }
            }
        }
        [IO.File]::Move($source, $manual)
        if ((Test-Path -LiteralPath $source) -or (Get-FileHash -LiteralPath $manual -Algorithm SHA256).Hash -ne $before) {
            throw 'Verification du renommage echouee.'
        }
        $state = 'MANUAL_ONLY'
    }
    if ($AsJson) {
        @{state=$state;connection_modified=$false;camera_capture_started=$false} | ConvertTo-Json -Compress
    } else {
        Write-Host '[OK] Le panneau Pixy ne sera plus ouvert automatiquement par Eidolon.'
        Write-Host 'La camera reste accessible dans les reglages de la fenetre principale.'
    }
    exit 0
} catch {
    if ($AsJson) { @{state='FAILED';error=$_.Exception.Message} | ConvertTo-Json -Compress }
    else { Write-Host ('[ERREUR] ' + $_.Exception.Message) }
    exit 1
}
