<#
.SYNOPSIS
    PicoHumanInterface installer for Windows.

.DESCRIPTION
    Flashes CircuitPython (if needed) and copies the PicoHumanInterface
    firmware onto an RP2040-One / Raspberry Pi Pico.

    What it does:
      1. Looks for the board as a drive:
           - CIRCUITPY  -> CircuitPython is already installed
           - RPI-RP2    -> board is in bootloader mode (BOOTSEL held)
      2. If the board is in bootloader mode, copies the bundled
         CircuitPython .uf2 and waits for CIRCUITPY to appear.
      3. Wipes the CIRCUITPY drive and copies the firmware files:
           boot.py, code.py, payload_engine.py, payload, lib\adafruit_hid\
      4. Ejects the drive so the board reboots and runs the payload.

.PARAMETER Drive
    Drive letter of the board, e.g. "F". Auto-detected when omitted.

.PARAMETER KeepPayload
    Do not overwrite an existing `payload` file on the board.

.PARAMETER NoWipe
    Do not delete other files on the CIRCUITPY drive.

.EXAMPLE
    .\install.ps1
    .\install.ps1 -Drive F
    .\install.ps1 -KeepPayload
#>

[CmdletBinding()]
param(
    [string]$Drive = "",
    [switch]$KeepPayload,
    [switch]$NoWipe
)

$ErrorActionPreference = "Stop"

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------

$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path

# The firmware folder sits next to the script in the release zip, and one
# level up when running straight from the repository's installer\ folder.
$FirmwareDir = Join-Path $ScriptDir "firmware"
if (-not (Test-Path $FirmwareDir)) {
    $FirmwareDir = Join-Path (Split-Path -Parent $ScriptDir) "firmware"
}

$Uf2File = Join-Path $ScriptDir "circuitpython-raspberry_pi_pico-11.0.1.uf2"
if (-not (Test-Path $Uf2File)) {
    $Uf2File = Join-Path (Split-Path -Parent $ScriptDir) "installer\circuitpython-raspberry_pi_pico-11.0.1.uf2"
}

# Files that make up the firmware on the board.
$FirmwareFiles = @("boot.py", "code.py", "payload_engine.py", "payload")
$FirmwareLib   = Join-Path $FirmwareDir "lib\adafruit_hid"

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

function Write-Step([string]$Text) {
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Write-Ok([string]$Text) {
    Write-Host "    [OK] $Text" -ForegroundColor Green
}

function Write-Info([string]$Text) {
    Write-Host "    $Text"
}

function Write-Warn([string]$Text) {
    Write-Host "    [!] $Text" -ForegroundColor Yellow
}

function Fail([string]$Text) {
    Write-Host ""
    Write-Host "ERROR: $Text" -ForegroundColor Red
    Write-Host ""
    exit 1
}

function Get-VolumeLabel([string]$Letter) {
    try {
        $vol = Get-Volume -DriveLetter $Letter -ErrorAction Stop
        return $vol.FileSystemLabel
    } catch {
        return $null
    }
}

function Find-BoardDrive([string]$Label) {
    # Return the drive letter of the first volume with this label, or $null.
    $vol = Get-Volume -ErrorAction SilentlyContinue |
        Where-Object { $_.FileSystemLabel -eq $Label -and $_.DriveLetter } |
        Select-Object -First 1
    if ($vol) { return [string]$vol.DriveLetter }
    return $null
}

function Wait-ForDrive([string]$Label, [int]$TimeoutSeconds) {
    # Wait until a volume with this label appears; return its letter or $null.
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $letter = Find-BoardDrive $Label
        if ($letter) { return $letter }
        Start-Sleep -Milliseconds 500
    }
    return $null
}

function Copy-Firmware([string]$TargetRoot) {
    # Copy the firmware files onto the board.
    foreach ($name in $FirmwareFiles) {
        $source = Join-Path $FirmwareDir $name
        if (-not (Test-Path $source)) {
            Fail "Firmware file missing from the installer: $source"
        }
        $destination = Join-Path $TargetRoot $name
        if ($name -eq "payload" -and $KeepPayload -and (Test-Path $destination)) {
            Write-Info "keeping existing payload"
            continue
        }
        Copy-Item -Path $source -Destination $destination -Force
        Write-Ok "copied $name"
    }

    $libTarget = Join-Path $TargetRoot "lib\adafruit_hid"
    if (-not (Test-Path $libTarget)) {
        New-Item -ItemType Directory -Path $libTarget -Force | Out-Null
    }
    Get-ChildItem -Path $FirmwareLib -Filter "*.mpy" | ForEach-Object {
        Copy-Item -Path $_.FullName -Destination (Join-Path $libTarget $_.Name) -Force
    }
    Write-Ok "copied lib\adafruit_hid ($((Get-ChildItem $FirmwareLib -Filter *.mpy).Count) files)"
}

function Clear-BoardDrive([string]$TargetRoot) {
    # Delete everything on the board drive except the firmware we install.
    # `lib` is removed too: the installer copies its own lib\adafruit_hid.
    $keep = @("boot.py", "code.py", "payload_engine.py", "payload")
    Get-ChildItem -Path $TargetRoot -Force | ForEach-Object {
        if ($keep -contains $_.Name) { return }
        try {
            Remove-Item -Path $_.FullName -Recurse -Force -ErrorAction Stop
        } catch {
            Write-Warn "could not remove $($_.Name): $($_.Exception.Message)"
        }
    }
    Write-Ok "old files removed"
}

# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

Write-Host ""
Write-Host "  PicoHumanInterface installer" -ForegroundColor White
Write-Host "  USB HID payload runner for the RP2040-One / Raspberry Pi Pico" -ForegroundColor DarkGray
Write-Host ""

if (-not (Test-Path $FirmwareDir)) {
    Fail "The firmware folder is missing next to this script: $FirmwareDir"
}

# --- 1. Find the board -----------------------------------------------------

Write-Step "Looking for the board"

$circuitpyLetter = $null
$bootloaderLetter = $null

if ($Drive) {
    $Drive = $Drive.TrimEnd(":").ToUpper()
    $label = Get-VolumeLabel $Drive
    if ($label -eq "CIRCUITPY") {
        $circuitpyLetter = $Drive
    } elseif ($label -eq "RPI-RP2") {
        $bootloaderLetter = $Drive
    } else {
        Fail "Drive ${Drive}: is not a CIRCUITPY or RPI-RP2 board (label: '$label')."
    }
} else {
    $circuitpyLetter = Find-BoardDrive "CIRCUITPY"
    if (-not $circuitpyLetter) {
        $bootloaderLetter = Find-BoardDrive "RPI-RP2"
    }
}

if ($circuitpyLetter) {
    Write-Ok "found CIRCUITPY on drive ${circuitpyLetter}:"
} elseif ($bootloaderLetter) {
    Write-Ok "found RPI-RP2 bootloader on drive ${bootloaderLetter}:"
} else {
    Write-Host ""
    Write-Host "No board found." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "  Plug the RP2040-One into a USB port." -ForegroundColor White
    Write-Host "  If it is not running CircuitPython yet, put it in bootloader mode:" -ForegroundColor White
    Write-Host "    1. Unplug the board." -ForegroundColor White
    Write-Host "    2. Hold the BOOTSEL button." -ForegroundColor White
    Write-Host "    3. Plug it in while holding BOOTSEL, then release it." -ForegroundColor White
    Write-Host "    4. Run this installer again." -ForegroundColor White
    Write-Host ""
    exit 1
}

# --- 2. Flash CircuitPython if the board is in bootloader mode -------------

if (-not $circuitpyLetter) {
    Write-Step "Flashing CircuitPython"

    if (-not (Test-Path $Uf2File)) {
        Fail "CircuitPython firmware file is missing: $Uf2File"
    }

    $target = "${bootloaderLetter}:\"
    Copy-Item -Path $Uf2File -Destination $target -Force
    Write-Ok "copied $(Split-Path -Leaf $Uf2File)"

    Write-Info "waiting for the board to reboot into CircuitPython..."
    $circuitpyLetter = Wait-ForDrive "CIRCUITPY" 30
    if (-not $circuitpyLetter) {
        Fail "The board did not come back as CIRCUITPY. Unplug it, plug it in again and re-run the installer."
    }
    Write-Ok "CIRCUITPY is on drive ${circuitpyLetter}:"
}

$root = "${circuitpyLetter}:\"

# --- 3. Wipe and copy the firmware -----------------------------------------

Write-Step "Installing PicoHumanInterface on ${circuitpyLetter}:"

if (-not $NoWipe) {
    Clear-BoardDrive $root
}

Copy-Firmware $root

# --- 4. Eject so the board reboots -----------------------------------------

Write-Step "Finishing up"

try {
    $shell = New-Object -ComObject Shell.Application
    $shell.Namespace(17).ParseName("${circuitpyLetter}:").InvokeVerb("Eject")
    Write-Ok "drive ejected - the board will reboot and run the payload"
} catch {
    Write-Warn "could not eject the drive automatically - unplug and replug the board"
}

Write-Host ""
Write-Host "Done. The board now runs the payload in ${circuitpyLetter}:\payload" -ForegroundColor Green
Write-Host "Edit that file in Notepad, save it, then press the GP22 button to run it again." -ForegroundColor Green
Write-Host ""
