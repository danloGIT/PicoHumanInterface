"""
code.py — PicoHumanInterface: USB HID payload runner for the RP2040-One.

On power-up the board shows up as a USB keyboard + mouse and runs the
payload file called `payload` (no extension) from the CIRCUITPY drive.
Press the button on GP22 to run the payload again.

Hold GP0 to GND while plugging in  = setup mode (payload is not run).
Hold GP15 to GND while plugging in = CIRCUITPY drive is hidden.

Payload selection switches (connect pin to GND):
    GP4  -> payload      GP5  -> payload2
    GP10 -> payload3     GP11 -> payload4
"""

import time

import board
import digitalio
import supervisor
import usb_hid

from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS as KeyboardLayout
from adafruit_hid.keycode import Keycode
from adafruit_hid.mouse import Mouse

from payload_engine import Interpreter, PayloadError, build_keymap


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

PAYLOAD_NAMES = ("payload", "payload2", "payload3", "payload4")

# How long to wait after power-up before touching the keyboard.
STARTUP_DELAY = 1.5

# Pause between typed characters (seconds). Typing a whole string in one go
# is too fast for some apps and drops characters.
TYPE_DELAY = 0.012

# Pause after a key press (seconds).
PRESS_DELAY = 0.06
RELEASE_DELAY = 0.03

# Pause between mouse clicks (seconds).
CLICK_DELAY = 0.05

# Button debounce (seconds).
DEBOUNCE_DELAY = 0.05


# --------------------------------------------------------------------------
# HID wrapper
# --------------------------------------------------------------------------

class Hid:
    """Thin wrapper around adafruit_hid that the payload engine talks to."""

    def __init__(self):
        self.keyboard = Keyboard(usb_hid.devices)
        self.layout = KeyboardLayout(self.keyboard)
        self.mouse = Mouse(usb_hid.devices)

    def type_text(self, text):
        """Type text one character at a time."""
        for char in text:
            self.layout.write(char)
            time.sleep(TYPE_DELAY)

    def press(self, *keys):
        """Press a key or chord, then release everything."""
        self.keyboard.press(*keys)
        time.sleep(PRESS_DELAY)
        self.keyboard.release_all()
        time.sleep(RELEASE_DELAY)

    def hold(self, *keys):
        """Press keys and keep them down."""
        self.keyboard.press(*keys)
        time.sleep(RELEASE_DELAY)

    def release(self, *keys):
        """Release specific keys."""
        self.keyboard.release(*keys)
        time.sleep(RELEASE_DELAY)

    def release_all(self):
        """Release every key."""
        self.keyboard.release_all()

    def click(self, button="left", count=1):
        """Click a mouse button `count` times."""
        if button == "right":
            code = Mouse.RIGHT_BUTTON
        elif button == "middle":
            code = Mouse.MIDDLE_BUTTON
        else:
            code = Mouse.LEFT_BUTTON

        for _ in range(count):
            self.mouse.click(code)
            time.sleep(CLICK_DELAY)

    def move(self, dx, dy):
        """Move the mouse by (dx, dy)."""
        self.mouse.move(dx, dy)

    def scroll(self, amount):
        """Scroll the mouse wheel (positive = up)."""
        self.mouse.move(wheel=amount)


# --------------------------------------------------------------------------
# Board pins
# --------------------------------------------------------------------------

_pins = None


def get_pins():
    """Create the GPIO objects once and reuse them on every run."""
    global _pins
    if _pins is not None:
        return _pins

    led = None
    try:
        led = digitalio.DigitalInOut(board.LED)
        led.switch_to_output(value=False)
    except Exception:
        led = None

    def make_input(pin):
        inp = digitalio.DigitalInOut(pin)
        inp.switch_to_input(pull=digitalio.Pull.UP)
        return inp

    _pins = {
        "led": led,
        "setup": make_input(board.GP0),
        "selectors": [
            make_input(board.GP4),
            make_input(board.GP5),
            make_input(board.GP10),
            make_input(board.GP11),
        ],
        "button": make_input(board.GP22),
    }
    return _pins


# --------------------------------------------------------------------------
# Payload files
# --------------------------------------------------------------------------

def read_payload(name):
    """Return the text of a payload file, or None if it does not exist."""
    try:
        with open(name, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def select_payload(pins):
    """Pick the payload file from the selector switches."""
    for index, pin in enumerate(pins):
        if not pin.value:  # pin pulled to GND -> this payload is selected
            return PAYLOAD_NAMES[index]
    return PAYLOAD_NAMES[0]


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main(force=False):
    pins = get_pins()
    led = pins["led"]

    # Give the computer a moment to recognise the USB device.
    time.sleep(STARTUP_DELAY)

    # Setup mode: GP0 held to GND -> do not inject anything.
    setup_mode = not pins["setup"].value

    hid = Hid()
    keymap = build_keymap(Keycode)
    interp = Interpreter(hid, keymap, log=print, read_file=read_payload)

    def run_selected():
        """Run the payload chosen by the selector switches."""
        name = select_payload(pins["selectors"])
        text = read_payload(name)
        if text is None:
            print("payload file not found:", name)
            return

        print("running payload:", name)
        if led is not None:
            led.value = True

        # Do not let a file write on CIRCUITPY restart us mid-payload.
        supervisor.runtime.autoreload = False
        try:
            interp.run(text, name)
        except PayloadError as error:
            print("payload error:", error)
        except Exception as error:
            print("payload crashed:", repr(error))
        finally:
            hid.release_all()
            if led is not None:
                led.value = False
        print("payload done")
        supervisor.runtime.autoreload = True

    # Power-on / reset: run the payload once.
    if (force or supervisor.runtime.run_reason == supervisor.RunReason.STARTUP) and not setup_mode:
        run_selected()
    elif setup_mode:
        print("setup mode: payload not run")

    # After that, wait for the button to be pressed to run it again.
    print("ready - press the button (GP22) to run the payload")
    button = pins["button"]
    button_down = False
    while True:
        pressed = not button.value
        if pressed and not button_down:
            button_down = True
            time.sleep(DEBOUNCE_DELAY)  # debounce
            run_selected()
        elif not pressed and button_down:
            button_down = False
        time.sleep(0.01)


if __name__ == "__main__":
    main()
