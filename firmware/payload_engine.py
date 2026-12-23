"""
payload_engine.py — the plain-English payload language.

A payload file is just text, one action per line, for example:

    # open Notepad
    press Windows + R
    wait 700 ms
    type "notepad"
    press Enter

The engine knows nothing about USB. It talks to a `hid` object that
provides: type_text(), press(), hold(), release(), release_all(),
click(), move(), scroll().
"""

import time


class PayloadError(Exception):
    """A line in the payload could not be understood."""


# --------------------------------------------------------------------------
# Key names
# --------------------------------------------------------------------------

# Friendly key names -> attribute names on the Keycode class.
ALIASES = {
    # modifiers
    "ctrl": "CONTROL", "control": "CONTROL", "ctl": "CONTROL",
    "rightctrl": "RIGHT_CONTROL", "rctrl": "RIGHT_CONTROL",
    "shift": "SHIFT", "rightshift": "RIGHT_SHIFT",
    "alt": "ALT", "option": "ALT", "rightalt": "RIGHT_ALT", "altgr": "ALTGR",
    "win": "GUI", "windows": "GUI", "gui": "GUI", "super": "GUI",
    "meta": "GUI", "cmd": "GUI", "command": "GUI",
    "rightwin": "RIGHT_GUI", "rightgui": "RIGHT_GUI",
    # editing / navigation
    "enter": "ENTER", "return": "ENTER",
    "esc": "ESCAPE", "escape": "ESCAPE",
    "tab": "TAB",
    "space": "SPACE", "spacebar": "SPACE",
    "backspace": "BACKSPACE", "bksp": "BACKSPACE",
    "delete": "DELETE", "del": "DELETE",
    "insert": "INSERT", "ins": "INSERT",
    "home": "HOME", "end": "END",
    "pageup": "PAGE_UP", "pgup": "PAGE_UP",
    "pagedown": "PAGE_DOWN", "pgdn": "PAGE_DOWN", "pgdown": "PAGE_DOWN",
    "up": "UP_ARROW", "uparrow": "UP_ARROW",
    "down": "DOWN_ARROW", "downarrow": "DOWN_ARROW",
    "left": "LEFT_ARROW", "leftarrow": "LEFT_ARROW",
    "right": "RIGHT_ARROW", "rightarrow": "RIGHT_ARROW",
    "capslock": "CAPS_LOCK", "caps": "CAPS_LOCK",
    "printscreen": "PRINT_SCREEN", "prtsc": "PRINT_SCREEN", "prtscr": "PRINT_SCREEN",
    "scrolllock": "SCROLL_LOCK",
    "pause": "PAUSE", "break": "PAUSE",
    "menu": "APPLICATION", "app": "APPLICATION", "application": "APPLICATION",
    "context": "APPLICATION",
    "numlock": "KEYPAD_NUMLOCK",
    # punctuation
    "minus": "MINUS", "equals": "EQUALS", "equal": "EQUALS",
    "comma": "COMMA", "period": "PERIOD", "dot": "PERIOD",
    "slash": "FORWARD_SLASH", "backslash": "BACKSLASH",
    "semicolon": "SEMICOLON", "quote": "QUOTE",
    "grave": "GRAVE_ACCENT", "backtick": "GRAVE_ACCENT",
    "bracket": "RIGHT_BRACKET", "rightbracket": "RIGHT_BRACKET",
    # digits
    "0": "ZERO", "1": "ONE", "2": "TWO", "3": "THREE", "4": "FOUR",
    "5": "FIVE", "6": "SIX", "7": "SEVEN", "8": "EIGHT", "9": "NINE",
}

# Single punctuation characters -> attribute names on the Keycode class.
PUNCTUATION = {
    "-": "MINUS", "=": "EQUALS", ",": "COMMA", ".": "PERIOD",
    "/": "FORWARD_SLASH", "\\": "BACKSLASH", ";": "SEMICOLON",
    "'": "QUOTE", "`": "GRAVE_ACCENT", "]": "RIGHT_BRACKET",
}


def build_keymap(keycode_class):
    """Turn a Keycode class into a dict of friendly name -> keycode."""
    keymap = {}

    # Every attribute of the Keycode class, e.g. "page_up" -> PAGE_UP.
    for attr in dir(keycode_class):
        if attr.startswith("_"):
            continue
        value = getattr(keycode_class, attr)
        if isinstance(value, int):
            keymap[attr.lower().replace("_", "")] = value

    # Friendly aliases.
    for name, attr in ALIASES.items():
        if hasattr(keycode_class, attr):
            keymap[name] = getattr(keycode_class, attr)

    # Punctuation characters.
    for char, attr in PUNCTUATION.items():
        if hasattr(keycode_class, attr):
            keymap[char] = getattr(keycode_class, attr)

    return keymap


def lookup_key(name, keymap):
    """Find the keycode for a key name, or raise PayloadError."""
    raw = name.strip().lower()
    if raw in keymap:
        return keymap[raw]

    normalised = raw.replace(" ", "").replace("_", "").replace("-", "")
    if normalised in keymap:
        return keymap[normalised]

    raise PayloadError("unknown key: " + name)


# --------------------------------------------------------------------------
# Interpreter
# --------------------------------------------------------------------------

class Interpreter:
    """Runs payload text against a HID object."""

    def __init__(self, hid, keymap, log=print, read_file=None):
        self.hid = hid
        self.keymap = keymap
        self.log = log
        self.read_file = read_file
        self.default_delay = 0.0  # seconds, added after each command

    # ---------------------------------------------------------------- run

    def run(self, text, name="payload"):
        """Run a whole payload."""
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        self._run_lines(lines, 0, len(lines), name)

    def _run_lines(self, lines, start, end, name):
        """Run lines[start:end], handling `repeat ... end repeat` blocks."""
        index = start
        while index < end:
            line = lines[index].strip()
            index += 1

            if self._is_comment(line):
                continue

            low = line.lower()

            if low.startswith("repeat"):
                count, body_start = self._parse_repeat(line, index)
                body_end = self._find_end_repeat(lines, body_start, end, index)
                for _ in range(count):
                    self._run_lines(lines, body_start, body_end, name)
                index = body_end + 1
                continue

            if self._is_end_repeat(low):
                raise PayloadError("line %d: 'end repeat' without a 'repeat'" % index)

            self._command(line, name)

            if self.default_delay and not self._is_wait(low):
                time.sleep(self.default_delay)

    @staticmethod
    def _is_comment(line):
        return (not line) or line.startswith("#") or line.startswith("//") or line.startswith("--")

    @staticmethod
    def _is_end_repeat(low):
        return low == "end" or low == "endrepeat" or low.startswith("end repeat")

    @staticmethod
    def _is_wait(low):
        word = low.split(None, 1)[0]
        return word in ("wait", "sleep", "pause", "delay", "default", "defaultdelay")

    def _parse_repeat(self, line, next_index):
        """Return (count, first body line index) for a `repeat N times` line."""
        rest = line[len("repeat"):].strip().rstrip(":").strip()
        tokens = rest.lower().split()
        if not tokens:
            raise PayloadError("line %d: 'repeat' needs a count, e.g. 'repeat 3 times'" % next_index)
        try:
            count = int(tokens[0])
        except ValueError:
            raise PayloadError("line %d: 'repeat' needs a number, got: %s" % (next_index, tokens[0]))
        return count, next_index

    def _find_end_repeat(self, lines, body_start, end, line_number):
        """Find the index of the `end repeat` that closes this block."""
        depth = 1
        index = body_start
        while index < end:
            low = lines[index].strip().lower()
            if low.startswith("repeat"):
                depth += 1
            elif self._is_end_repeat(low):
                depth -= 1
                if depth == 0:
                    return index
            index += 1
        raise PayloadError("line %d: 'repeat' has no matching 'end repeat'" % line_number)

    # ------------------------------------------------------------ command

    def _command(self, line, name):
        """Run one non-empty, non-comment line."""
        low = line.lower()
        word = low.split(None, 1)[0]
        rest = line[len(word):].strip()

        if word in ("type", "write", "send", "say", "text"):
            self.hid.type_text(self._string(rest))

        elif word in ("press", "hit", "tap", "key", "keys", "strike"):
            if rest.lower().startswith("and hold"):
                self.hid.hold(*self._keys(rest[len("and hold"):]))
            else:
                self.hid.press(*self._keys(rest))

        elif word == "hold":
            self.hid.hold(*self._keys(rest))

        elif word in ("release", "letgo", "unhold"):
            if rest.lower() in ("all", "everything", "keys"):
                self.hid.release_all()
            else:
                self.hid.release(*self._keys(rest))

        elif word in ("wait", "sleep", "pause", "delay"):
            time.sleep(self._duration(rest))

        elif word in ("default", "defaultdelay"):
            value = rest
            if value.lower().startswith("delay"):
                value = value[5:].strip()
            self.default_delay = self._duration(value)

        elif word in ("click", "double", "triple", "right", "middle"):
            self._click_command(word, rest)

        elif word in ("move", "movemouse"):
            self._move(rest)

        elif word in ("scroll", "wheel"):
            self._scroll(rest)

        elif word in ("print", "log", "echo"):
            self.log(self._string(rest))

        elif word in ("include", "import"):
            self._include(rest)

        else:
            # A line that is just a key name, e.g. "enter" or "tab".
            try:
                key = lookup_key(line, self.keymap)
            except PayloadError:
                raise PayloadError("I don't understand this line: " + line)
            self.hid.press(key)

    # ------------------------------------------------------------- pieces

    def _string(self, text):
        """Parse a quoted or unquoted string argument."""
        text = text.strip()
        if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
            body = text[1:-1]
            out = []
            i = 0
            while i < len(body):
                char = body[i]
                if char == "\\" and i + 1 < len(body):
                    nxt = body[i + 1]
                    if nxt == "n":
                        out.append("\n")
                    elif nxt == "t":
                        out.append("\t")
                    elif nxt == "\\":
                        out.append("\\")
                    elif nxt == '"':
                        out.append('"')
                    elif nxt == "'":
                        out.append("'")
                    else:
                        out.append(nxt)
                    i += 2
                else:
                    out.append(char)
                    i += 1
            return "".join(out)
        return text

    def _keys(self, rest):
        """Parse a key or chord like 'ctrl + shift + esc' into keycodes."""
        rest = rest.strip()
        if not rest:
            raise PayloadError("no key given")

        parts = rest.split("+") if "+" in rest else rest.split()
        keys = []
        for part in parts:
            part = part.strip()
            if part:
                keys.append(lookup_key(part, self.keymap))

        if not keys:
            raise PayloadError("no key given")
        return keys

    def _duration(self, rest):
        """Parse '500 ms', '2 s', '1 min' into seconds."""
        parts = rest.strip().lower().split()
        if not parts:
            raise PayloadError("missing time, e.g. 'wait 500 ms'")
        try:
            value = float(parts[0])
        except ValueError:
            raise PayloadError("not a number: " + parts[0])

        unit = parts[1] if len(parts) > 1 else "ms"
        if unit in ("ms", "msec", "millisecond", "milliseconds"):
            return value / 1000.0
        if unit in ("s", "sec", "secs", "second", "seconds"):
            return value
        if unit in ("m", "min", "mins", "minute", "minutes"):
            return value * 60.0
        raise PayloadError("unknown time unit: " + unit)

    def _click_command(self, word, rest):
        """Handle click / double click / right click / click middle 2 times."""
        count = 1
        button = "left"
        if word == "double":
            count = 2
        elif word == "triple":
            count = 3
        elif word == "right":
            button = "right"
        elif word == "middle":
            button = "middle"

        text = rest
        if text.lower().startswith("click"):
            text = text[5:].strip()

        for token in text.lower().split():
            if token in ("left", "right", "middle"):
                button = token
            elif token == "double":
                count = 2
            elif token == "triple":
                count = 3
            elif token.isdigit():
                count = int(token)
            elif token in ("time", "times", "x"):
                pass
            else:
                raise PayloadError("unknown click option: " + token)

        self.hid.click(button, count)

    def _move(self, rest):
        """Handle 'move mouse right 100' and 'move 10 -20'."""
        text = rest.lower().strip()
        if text.startswith("mouse"):
            text = text[5:].strip()
        tokens = text.split()
        if not tokens:
            raise PayloadError("move needs a direction, e.g. 'move mouse right 100'")

        if tokens[0] in ("left", "right", "up", "down"):
            if len(tokens) < 2:
                raise PayloadError("move " + tokens[0] + " needs a distance")
            distance = int(float(tokens[1]))
            dx = dy = 0
            if tokens[0] == "left":
                dx = -distance
            elif tokens[0] == "right":
                dx = distance
            elif tokens[0] == "up":
                dy = -distance
            else:
                dy = distance
            self.hid.move(dx, dy)
            return

        if len(tokens) >= 2:
            self.hid.move(int(float(tokens[0])), int(float(tokens[1])))
            return

        raise PayloadError("move needs a direction, e.g. 'move mouse right 100'")

    def _scroll(self, rest):
        """Handle 'scroll down 3' and 'scroll up'."""
        tokens = rest.lower().split()
        if not tokens:
            raise PayloadError("scroll needs up or down, e.g. 'scroll down 3'")

        amount = 1
        if len(tokens) > 1:
            amount = int(float(tokens[1]))

        if tokens[0] in ("up", "north"):
            self.hid.scroll(amount)
        elif tokens[0] in ("down", "south"):
            self.hid.scroll(-amount)
        else:
            raise PayloadError("scroll needs up or down, e.g. 'scroll down 3'")

    def _include(self, rest):
        """Run another payload file."""
        if self.read_file is None:
            raise PayloadError("'include' is not available here")
        other = self._string(rest)
        other_text = self.read_file(other)
        if other_text is None:
            raise PayloadError("cannot find payload file: " + other)
        self.run(other_text, other)
