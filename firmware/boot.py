# boot.py — runs once when the board is powered up.
#
# Turns on the USB HID devices (keyboard, mouse, media keys) so the board
# shows up on the computer as a keyboard/mouse, and keeps the CIRCUITPY
# drive visible so you can edit the `payload` file.
#
# Hold GP15 to GND while plugging in to hide the drive (stealth mode).

import board
import digitalio
import storage
import usb_hid

# Keyboard + mouse + media keys.
usb_hid.enable((
    usb_hid.Device.KEYBOARD,
    usb_hid.Device.MOUSE,
    usb_hid.Device.CONSUMER_CONTROL,
))

# GP15 to GND hides the CIRCUITPY drive from the computer.
hide_pin = digitalio.DigitalInOut(board.GP15)
hide_pin.switch_to_input(pull=digitalio.Pull.UP)
if not hide_pin.value:
    storage.disable_usb_drive()
    print("CIRCUITPY drive hidden")
else:
    print("CIRCUITPY drive visible")
