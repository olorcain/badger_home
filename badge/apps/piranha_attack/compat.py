"""Runtime shim so Piranha Attack runs on both GitHub Universe badges.

The Universe 2026 firmware provides `badge`, `screen`, `image`, `color`,
`shape`, `font` and the `BUTTON_*` actions as runtime globals and maps
capacitive pads to logical buttons. The Universe 2025 badge has no capacitive
controller: it uses the legacy Badgeware imports and physical A/B/C/UP/DOWN
buttons. The game only talks to the helpers below.
"""

try:
    badge  # noqa: F821 - runtime global on Universe 2026 firmware
    U26 = True
except NameError:
    U26 = False


if U26:
    from badgeware import State

    LEFT_KEYS = (BUTTON_LEFT,)  # noqa: F821
    RIGHT_KEYS = (BUTTON_RIGHT,)  # noqa: F821
    DODGE_KEYS = (BUTTON_DOWN, BUTTON_SELECT)  # noqa: F821
    START_KEYS = (BUTTON_SELECT, BUTTON_DOWN, BUTTON_LEFT, BUTTON_RIGHT)  # noqa: F821
    HELP = ("LEFT/RIGHT: swing", "DOWN/SELECT: dodge")
    START_HELP = "SELECT to start"

    def ticks():
        return badge.ticks  # noqa: F821

    def delta():
        return badge.ticks_delta  # noqa: F821

    def pressed(keys):
        for key in keys:
            if badge.pressed(key):  # noqa: F821
                return True
        return False

    def rgb(r, g, b, a=255):
        return color.rgb(r, g, b, a)  # noqa: F821

    def set_pen(pen):
        screen.pen = pen  # noqa: F821

    def fill_rect(x, y, w, h):
        screen.shape(shape.rectangle(int(x), int(y), int(w), int(h)))  # noqa: F821

    def load_image(path):
        return image.load(path)  # noqa: F821

    def load_sheet(path, columns, rows):
        return image.load(path).spritesheet(columns, rows)  # noqa: F821

    def blit(img, x, y):
        screen.blit(img, vec2(int(x), int(y)))  # noqa: F821

    def blit_sprite(sheet, column, row, x, y, w, h):
        screen.blit(sheet.sprite(column, row), rect(int(x), int(y), w, h))  # noqa: F821

    def set_font(name):
        screen.font = getattr(font, name)  # noqa: F821

    def text(value, x, y):
        screen.text(value, int(x), int(y))  # noqa: F821

    def measure(value):
        return screen.measure_text(value)[0]  # noqa: F821

    run_app = run  # noqa: F821

else:
    # Universe 2025 Badgeware API (no capacitive controller).
    from badgeware import (
        screen, Image, PixelFont, SpriteSheet, io, brushes, shapes, run, State
    )

    LEFT_KEYS = (io.BUTTON_A,)
    RIGHT_KEYS = (io.BUTTON_C,)
    DODGE_KEYS = (io.BUTTON_B, io.BUTTON_DOWN)
    START_KEYS = (io.BUTTON_A, io.BUTTON_B, io.BUTTON_C)
    HELP = ("A/C: swing", "B/DOWN: dodge")
    START_HELP = "B to start"

    _fonts = {}

    def ticks():
        return io.ticks

    def delta():
        return io.ticks_delta

    def pressed(keys):
        for key in keys:
            if key in io.pressed:
                return True
        return False

    def rgb(r, g, b, a=255):
        return brushes.color(r, g, b, a)

    def set_pen(pen):
        screen.brush = pen

    def fill_rect(x, y, w, h):
        screen.draw(shapes.rectangle(int(x), int(y), int(w), int(h)))

    def load_image(path):
        return Image.load(path)

    def load_sheet(path, columns, rows):
        return SpriteSheet(path, columns, rows)

    def blit(img, x, y):
        screen.blit(img, int(x), int(y))

    def blit_sprite(sheet, column, row, x, y, w, h):
        screen.blit(sheet.sprite(column, row), int(x), int(y))

    def set_font(name):
        if name not in _fonts:
            _fonts[name] = PixelFont.load("/system/assets/fonts/%s.ppf" % name)
        screen.font = _fonts[name]

    def text(value, x, y):
        screen.text(value, int(x), int(y))

    def measure(value):
        size = screen.measure_text(value)
        return size[0] if isinstance(size, tuple) else size

    run_app = run
