# PicoHumanInterface

Turn a **Waveshare RP2040-One** (or any RP2040 board that runs CircuitPython)
into a USB keyboard + mouse that types a script you write in plain English.

You edit one text file called `payload` on the board's USB drive, save it, and
the board types it into the computer. No compiler, no IDE, no `.txt` extension.

```
# payload — what the board types when it powers up
press Windows + R
wait 700 ms
type "notepad"
press Enter
wait 1.5 s
type "Hello from the RP2040-One!"
press Enter
```

Windows only.

---

## Contents

- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
  - [Option A — automatic installer (recommended)](#option-a--automatic-installer-recommended)
  - [Option B — manual installation](#option-b--manual-installation)
- [Writing a payload](#writing-a-payload)
  - [Commands](#commands)
  - [Key names](#key-names)
  - [Examples](#examples)
- [Hardware pins](#hardware-pins)
- [Files on the board](#files-on-the-board)
- [Troubleshooting](#troubleshooting)
- [Repository layout](#repository-layout)
- [Building the release zip](#building-the-release-zip)
- [Credits and licence](#credits-and-licence)

---

## How it works

1. `boot.py` enables the USB HID devices (keyboard, mouse, media keys) when
   the board powers up.
2. `code.py` waits for the computer to recognise the device, then reads the
   `payload` file from the CIRCUITPY drive and runs it through
   `payload_engine.py`.
3. `payload_engine.py` turns each plain-English line into HID calls
   (`type`, `press`, `click`, …).
4. After the payload finishes, the board waits. Press the button on **GP22**
   to run the payload again — no replugging needed.

The board shows up in Windows as a normal USB keyboard and mouse, so it works
in any application: Notepad, a browser, a terminal, a game, the lock screen.

---

## Requirements

| | |
| --- | --- |
| Board | Waveshare RP2040-One (a Raspberry Pi Pico works too) |
| Cable / port | the RP2040-One plugs straight into a USB-A port |
| PC | Windows 10 or 11, PowerShell 5.1 (built in) |
| Software | nothing to install — the release zip bundles CircuitPython 11.0.1 and the `adafruit_hid` library |

---

## Installation

### Option A — automatic installer (recommended)

1. Download **`PicoHumanInterface-installer.zip`** from the
   [Releases](../../releases) page and extract it anywhere.
2. Plug the RP2040-One into a USB port.
   - If the board is **new / empty**, put it in bootloader mode first:
     unplug it, hold the **BOOTSEL** button, plug it in while holding it,
     then release. A drive called **`RPI-RP2`** appears.
   - If the board already runs CircuitPython, a drive called **`CIRCUITPY`**
     appears — nothing else to do.
3. Open the extracted folder and double-click **`install.bat`**.

The installer will:

- find the board (`CIRCUITPY` or `RPI-RP2`) automatically,
- flash the bundled CircuitPython 11.0.1 if the board is in bootloader mode,
- wipe the CIRCUITPY drive and copy the PicoHumanInterface firmware,
- eject the drive so the board reboots and runs the payload.

When it finishes, the board types the example payload (it opens Notepad and
writes a line of text).

**Installer options** (run from PowerShell in the extracted folder):

```powershell
.\install.ps1                 # auto-detect the board and install
.\install.ps1 -Drive F        # use a specific drive letter
.\install.ps1 -KeepPayload    # do not overwrite an existing payload file
.\install.ps1 -NoWipe         # do not delete other files on the board
```

> If PowerShell refuses to run the script, the `install.bat` launcher already
> passes `-ExecutionPolicy Bypass`, so double-clicking it always works.

### Option B — manual installation

1. **Flash CircuitPython** (skip if the board already shows a `CIRCUITPY`
   drive). Unplug the board, hold **BOOTSEL**, plug it in, release. Copy
   `circuitpython-raspberry_pi_pico-11.0.1.uf2` (from the release zip or from
   [circuitpython.org/board/raspberry_pi_pico](https://circuitpython.org/board/raspberry_pi_pico/))
   onto the `RPI-RP2` drive. The board reboots and a `CIRCUITPY` drive appears.
2. **Copy the firmware** from the `firmware\` folder of this repository onto
   the `CIRCUITPY` drive:

   ```
   CIRCUITPY\
     boot.py
     code.py
     payload_engine.py
     payload
     lib\
       adafruit_hid\
         __init__.mpy
         keyboard.mpy
         keyboard_layout_base.mpy
         keyboard_layout_us.mpy
         keycode.mpy
         mouse.mpy
   ```

   Delete anything else that is on the drive (old Pico-Ducky files, other
   libraries) — the board only needs the files above.
3. **Unplug and replug** the board. It reboots and runs `payload`.

---

## Writing a payload

The payload is the file called **`payload`** (no extension) in the root of the
CIRCUITPY drive. Open it in Notepad, edit, save. Then either press the button
on **GP22** or unplug/replug the board.

Rules:

- one action per line,
- lines starting with `#`, `//` or `--` are comments,
- blank lines are ignored,
- commands and key names are case-insensitive.

### Commands

| Line | What it does |
| --- | --- |
| `type "text"` | Type text. Escapes: `\n` newline, `\t` tab, `\"`, `\\`. |
| `press ctrl + shift + esc` | Press a key or a chord (`+` or spaces between keys). |
| `enter` | A bare key name on its own line also presses it. |
| `hold shift` | Press and keep the key down. |
| `release shift` | Release a key. `release all` releases everything. |
| `wait 500 ms` | Pause. Units: `ms`, `s`, `min`. |
| `default delay 50 ms` | Pause after every command. |
| `click` | Left click. |
| `double click` | Double left click. |
| `right click` | Right click. |
| `click middle 2 times` | Middle click twice. |
| `move mouse right 100` | Move the mouse (`left`, `right`, `up`, `down`). |
| `move 10 -20` | Move the mouse by x, y pixels. |
| `scroll down 3` | Mouse wheel down. `scroll up` scrolls up. |
| `repeat 3 times` … `end repeat` | Repeat the lines in between. |
| `print "text"` | Print to the serial console (does not type anything). |
| `include "other"` | Run another payload file from the drive. |

### Key names

- **Modifiers:** `ctrl`, `shift`, `alt`, `altgr`, `win` (also `windows`,
  `gui`, `cmd`, `super`, `meta`), `rightctrl`, `rightshift`, `rightalt`,
  `rightwin`
- **Editing / navigation:** `enter`, `esc`, `tab`, `space`, `backspace`,
  `delete`, `insert`, `home`, `end`, `pageup`, `pagedown`, `up`, `down`,
  `left`, `right`, `capslock`, `printscreen`, `scrolllock`, `pause`, `menu`,
  `numlock`
- **Function keys:** `f1` … `f24`
- **Letters and digits:** `a` … `z`, `0` … `9`
- **Punctuation:** `-` `=` `,` `.` `/` `\` `;` `'` `` ` `` `]`

### Examples

Open a browser and search:

```
press Windows + R
wait 800 ms
type "https://example.com"
press Enter
wait 3 s
```

Copy everything and paste it somewhere else:

```
press ctrl + a
press ctrl + c
wait 200 ms
press ctrl + v
```

Repeat a block:

```
repeat 5 times
  press down
  wait 100 ms
end repeat
```

Hold a key while typing:

```
hold shift
type "hello"
release shift
```

---

## Hardware pins

Nothing is required — the board works as-is. These pins are optional; connect
them to **GND** (a button or a jumper wire).

| Pin | Function |
| --- | --- |
| **GP22** | Button: run the payload again. |
| **GP0** | Hold to GND while plugging in: setup mode — the payload is not run. |
| **GP15** | Hold to GND while plugging in: the CIRCUITPY drive is hidden (stealth). |
| **GP4** | Select `payload` (default). |
| **GP5** | Select `payload2`. |
| **GP10** | Select `payload3`. |
| **GP11** | Select `payload4`. |

The on-board LED (GP25) lights up while a payload is running.

---

## Files on the board

| File | Purpose |
| --- | --- |
| `boot.py` | Enables USB HID (keyboard, mouse, media keys); GP15 hides the drive. |
| `code.py` | Runs the payload on power-up and on the GP22 button. |
| `payload_engine.py` | The plain-English payload language. |
| `payload` | Your script. Edit this one. |
| `lib\adafruit_hid\` | Adafruit HID library (keyboard, mouse, keycodes, US layout). |

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| No `CIRCUITPY` or `RPI-RP2` drive appears | Try another USB port. To force bootloader mode: unplug, hold **BOOTSEL**, plug in, release. |
| The installer says "No board found" | The board is not plugged in, or it is in neither mode. Follow the on-screen instructions. |
| The board types nothing | Check that the payload file is named exactly `payload` (no extension) and is in the root of the drive. Press GP22 to run it again. |
| Characters are missing or wrong | The firmware types with the **US** keyboard layout. Set Windows to the US layout (Settings → Time & language → Language → English (United States) → Keyboard → US). |
| The payload stops halfway | Open the serial console (COM port of the board, 115200 baud) — the error message names the line that failed. |
| The drive is not visible | GP15 is connected to GND. Disconnect it and replug. |
| The payload runs on every replug | That is the design: it runs once on power-up. Hold GP0 to GND while plugging in to skip it. |

---

## Repository layout

```
PicoHumanInterface/
  firmware/                 files that go onto the CIRCUITPY drive
    boot.py
    code.py
    payload_engine.py
    payload
    lib/adafruit_hid/*.mpy
  installer/
    install.ps1             the installer (PowerShell)
    install.bat             double-click launcher
    circuitpython-raspberry_pi_pico-11.0.1.uf2
  tools/
    build-release.ps1       builds dist/PicoHumanInterface-installer.zip
  dist/                     release zip (built by the script above)
  README.md
  LICENSE
```

---

## Building the release zip

```powershell
.\tools\build-release.ps1
```

This creates `dist\PicoHumanInterface-installer.zip` containing:

```
PicoHumanInterface-installer\
  install.bat
  install.ps1
  circuitpython-raspberry_pi_pico-11.0.1.uf2
  firmware\
    boot.py
    code.py
    payload_engine.py
    payload
    lib\adafruit_hid\*.mpy
  README.md
```

Attach that zip to a GitHub release.

---

## Credits and licence

- CircuitPython firmware: [Adafruit / CircuitPython](https://circuitpython.org)
- `adafruit_hid` library: [Adafruit CircuitPython HID](https://github.com/adafruit/Adafruit_CircuitPython_HID) (MIT)
- PicoHumanInterface: GNU General Public License v3.0 — see [LICENSE](LICENSE)
