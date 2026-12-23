<#
.SYNOPSIS
    Builds dist\PicoHumanInterface-installer.zip.

.DESCRIPTION
    Assembles the installer zip from the repository:

        PicoHumanInterface-installer\
          install.bat
          install.ps1
          circuitpython-raspberry_pi_pico-11.0.1.uf2
          firmware\...
          README.md
          LICENSE

.EXAMPLE
    .\tools\build-release.ps1
#>

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$DistDir  = Join-Path $RepoRoot "dist"
$StageDir = Join-Path $DistDir "PicoHumanInterface-installer"
$ZipPath  = Join-Path $DistDir "PicoHumanInterface-installer.zip"

Write-Host "Building PicoHumanInterface release..." -ForegroundColor Cyan

# Clean the staging folder.
if (Test-Path $StageDir) { Remove-Item -Path $StageDir -Recurse -Force }
if (Test-Path $ZipPath)  { Remove-Item -Path $ZipPath -Force }
New-Item -ItemType Directory -Path $StageDir -Force | Out-Null

# Installer files.
Copy-Item (Join-Path $RepoRoot "installer\install.ps1") $StageDir
Copy-Item (Join-Path $RepoRoot "installer\install.bat") $StageDir
Copy-Item (Join-Path $RepoRoot "installer\circuitpython-raspberry_pi_pico-11.0.1.uf2") $StageDir

# Firmware files.
$firmwareStage = Join-Path $StageDir "firmware"
New-Item -ItemType Directory -Path $firmwareStage -Force | Out-Null
Copy-Item (Join-Path $RepoRoot "firmware\boot.py") $firmwareStage
Copy-Item (Join-Path $RepoRoot "firmware\code.py") $firmwareStage
Copy-Item (Join-Path $RepoRoot "firmware\payload_engine.py") $firmwareStage
Copy-Item (Join-Path $RepoRoot "firmware\payload") $firmwareStage

$libStage = Join-Path $firmwareStage "lib\adafruit_hid"
New-Item -ItemType Directory -Path $libStage -Force | Out-Null
Copy-Item (Join-Path $RepoRoot "firmware\lib\adafruit_hid\*.mpy") $libStage

# Docs.
Copy-Item (Join-Path $RepoRoot "README.md") $StageDir
Copy-Item (Join-Path $RepoRoot "LICENSE") $StageDir

# Zip it.
Compress-Archive -Path $StageDir -DestinationPath $ZipPath -CompressionLevel Optimal
Remove-Item -Path $StageDir -Recurse -Force

$size = (Get-Item $ZipPath).Length
Write-Host ("Created {0} ({1:N0} bytes)" -f $ZipPath, $size) -ForegroundColor Green
