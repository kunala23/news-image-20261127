#!/usr/bin/env python3
"""News-image entry for make.fun competition news-image-20261127.

Draws a one-page newspaper front page summing up the world news of
Friday 27 November 2026, using only the Python 3 standard library.

The program renders a 1024x1024 image with a hand-built 5x7 bitmap font
and a minimal PNG encoder (zlib + struct, no third-party code), then
writes it deterministically to $MAKEFUN_OUTPUT_DIR/entry.png
(or /output/entry.png when the variable is unset).

Run it locally with:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""

import os
import struct
import zlib

# ---------------------------------------------------------------------------
# Canvas
# ---------------------------------------------------------------------------

WIDTH = 1024
HEIGHT = 1024

PAPER = (250, 244, 230)
INK = (18, 18, 18)
RED = (178, 34, 34)
BLUE = (24, 64, 140)
GOLD = (176, 128, 28)
TEAL = (14, 110, 110)
GREY = (120, 116, 108)
LIGHT_GREY = (226, 220, 208)
DARK_BLUE = (16, 42, 92)
CREAM = (255, 251, 240)
ORANGE = (214, 96, 20)
GREEN = (28, 120, 60)


class Canvas:
    """A plain RGB raster with rectangle, line, circle and text helpers."""

    def __init__(self, width, height, background):
        self.width = width
        self.height = height
        self.pixels = bytearray(background * (width * height))

    def set_pixel(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            offset = (y * self.width + x) * 3
            self.pixels[offset:offset + 3] = bytes(colour)

    def fill_rect(self, x, y, w, h, colour):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        row = bytes(colour) * (x1 - x0)
        for yy in range(y0, y1):
            start = (yy * self.width + x0) * 3
            self.pixels[start:start + len(row)] = row

    def outline_rect(self, x, y, w, h, colour, thickness=2):
        self.fill_rect(x, y, w, thickness, colour)
        self.fill_rect(x, y + h - thickness, w, thickness, colour)
        self.fill_rect(x, y, thickness, h, colour)
        self.fill_rect(x + w - thickness, y, thickness, h, colour)

    def line(self, x0, y0, x1, y1, colour, thickness=2):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            x = round(x0 + (x1 - x0) * i / steps)
            y = round(y0 + (y1 - y0) * i / steps)
            half = thickness // 2
            self.fill_rect(x - half, y - half, thickness, thickness, colour)

    def circle(self, cx, cy, radius, colour, filled=True):
        for yy in range(cy - radius, cy + radius + 1):
            for xx in range(cx - radius, cx + radius + 1):
                dist = (xx - cx) ** 2 + (yy - cy) ** 2
                if filled:
                    if dist <= radius * radius:
                        self.set_pixel(xx, yy, colour)
                else:
                    if abs(dist - radius * radius) <= radius * 2:
                        self.set_pixel(xx, yy, colour)

    def triangle(self, points, colour):
        (ax, ay), (bx, by), (cx, cy) = points
        min_x = max(0, min(ax, bx, cx))
        max_x = min(self.width - 1, max(ax, bx, cx))
        min_y = max(0, min(ay, by, cy))
        max_y = min(self.height - 1, max(ay, by, cy))
        denom = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if denom == 0:
            return
        for yy in range(min_y, max_y + 1):
            for xx in range(min_x, max_x + 1):
                w0 = ((by - cy) * (xx - cx) + (cx - bx) * (yy - cy)) / denom
                w1 = ((cy - ay) * (xx - cx) + (ax - cx) * (yy - cy)) / denom
                w2 = 1.0 - w0 - w1
                if w0 >= 0 and w1 >= 0 and w2 >= 0:
                    self.set_pixel(xx, yy, colour)


# ---------------------------------------------------------------------------
# 5x7 bitmap font (hand-drawn glyphs, 7 rows of 5 bits each)
# ---------------------------------------------------------------------------

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_char(canvas, x, y, char, scale, colour):
    glyph = FONT.get(char.upper(), FONT[" "])
    for row_index, row in enumerate(glyph):
        for col_index, bit in enumerate(row):
            if bit == "1":
                canvas.fill_rect(
                    x + col_index * scale,
                    y + row_index * scale,
                    scale, scale, colour,
                )


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(canvas, x, y, text, scale, colour):
    cursor = x
    for char in text:
        draw_char(canvas, cursor, y, char, scale, colour)
        cursor += 6 * scale
    return cursor


def draw_text_centred(canvas, centre_x, y, text, scale, colour):
    draw_text(canvas, centre_x - text_width(text, scale) // 2, y, text, scale, colour)


def wrap_text(text, max_chars):
    """Greedy word wrap into lines of at most max_chars characters."""
    words = text.split(" ")
    lines = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if len(trial) <= max_chars:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_paragraph(canvas, x, y, text, scale, colour, max_chars, line_gap=4):
    line_height = 7 * scale + line_gap
    for index, line in enumerate(wrap_text(text, max_chars)):
        draw_text(canvas, x, y + index * line_height, line, scale, colour)
    return y + len(wrap_text(text, max_chars)) * line_height


# ---------------------------------------------------------------------------
# PNG encoder (minimal, deterministic)
# ---------------------------------------------------------------------------

def encode_png(canvas):
    raw = bytearray()
    stride = canvas.width * 3
    for y in range(canvas.height):
        raw.append(0)  # filter type: none
        start = y * stride
        raw += canvas.pixels[start:start + stride]
    compressed = zlib.compress(bytes(raw), level=9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data))
        out += tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    header = struct.pack(">IIBBBBB", canvas.width, canvas.height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------------------
# Small pictograms, drawn with canvas primitives
# ---------------------------------------------------------------------------

def draw_globe(canvas, cx, cy, radius, colour):
    canvas.circle(cx, cy, radius, colour, filled=False)
    canvas.line(cx - radius, cy, cx + radius, cy, colour, 2)
    canvas.circle(cx, cy, radius // 2, colour, filled=False)
    canvas.line(cx, cy - radius, cx, cy + radius, colour, 2)
    canvas.circle(cx - radius // 3, cy - radius // 3, radius // 5, colour)
    canvas.circle(cx + radius // 3, cy + radius // 4, radius // 6, colour)


def draw_burst(canvas, cx, cy, radius, colour):
    for i in range(12):
        angle = i * 30
        import math
        tip_x = cx + int(radius * math.cos(math.radians(angle)))
        tip_y = cy + int(radius * math.sin(math.radians(angle)))
        mid_x = cx + int(radius * 0.45 * math.cos(math.radians(angle + 15)))
        mid_y = cy + int(radius * 0.45 * math.sin(math.radians(angle + 15)))
        canvas.triangle([(cx, cy), (tip_x, tip_y), (mid_x, mid_y)], colour)
    canvas.circle(cx, cy, radius // 3, (255, 210, 80))


def draw_cloud(canvas, x, y, w, colour):
    canvas.circle(x + w // 4, y + 22, 22, colour)
    canvas.circle(x + w // 2, y + 12, 30, colour)
    canvas.circle(x + 3 * w // 4, y + 24, 20, colour)
    canvas.fill_rect(x + w // 5, y + 22, 3 * w // 5, 22, colour)
    canvas.line(x + w // 4, y + 52, x + w // 6, y + 70, (250, 220, 60), 4)
    canvas.line(x + w // 2, y + 52, x + w // 2, y + 72, (250, 220, 60), 4)
    canvas.line(x + 3 * w // 4, y + 52, x + 5 * w // 6, y + 70, (250, 220, 60), 4)


def draw_handshake(canvas, x, y, w, colour):
    canvas.line(x + 10, y + 30, x + w // 2, y + 52, colour, 5)
    canvas.line(x + w - 10, y + 30, x + w // 2, y + 52, colour, 5)
    canvas.line(x + w // 2 - 16, y + 52, x + w // 2 + 16, y + 52, colour, 5)
    canvas.circle(x + 10, y + 26, 10, colour)
    canvas.circle(x + w - 10, y + 26, 10, colour)
    canvas.line(x + w // 2, y + 52, x + w // 2, y + 70, colour, 4)


def draw_stars_circle(canvas, cx, cy, radius, colour):
    for i in range(12):
        import math
        angle = math.radians(i * 30 - 90)
        sx = cx + int(radius * math.cos(angle))
        sy = cy + int(radius * math.sin(angle))
        canvas.circle(sx, sy, 4, colour)
    canvas.circle(cx, cy, 12, colour, filled=False)
    canvas.line(cx - 6, cy, cx + 6, cy, colour, 3)
    canvas.line(cx, cy - 6, cx, cy + 6, colour, 3)


def draw_chip(canvas, x, y, size, colour):
    canvas.outline_rect(x + 8, y + 8, size - 16, size - 16, colour, 4)
    canvas.fill_rect(x + size // 2 - 10, y + size // 2 - 10, 20, 20, colour)
    for i in range(4):
        pos = x + 16 + i * ((size - 32) // 3)
        canvas.line(pos, y, pos, y + 8, colour, 3)
        canvas.line(pos, y + size - 8, pos, y + size, colour, 3)
        canvas.line(x, y + 16 + i * ((size - 32) // 3),
                    x + 8, y + 16 + i * ((size - 32) // 3), colour, 3)
        canvas.line(x + size - 8, y + 16 + i * ((size - 32) // 3),
                    x + size, y + 16 + i * ((size - 32) // 3), colour, 3)


# ---------------------------------------------------------------------------
# Front page layout
# ---------------------------------------------------------------------------

def build_page():
    page = Canvas(WIDTH, HEIGHT, PAPER)
    page.outline_rect(6, 6, WIDTH - 12, HEIGHT - 12, INK, 4)

    # --- Masthead ----------------------------------------------------------
    page.fill_rect(14, 14, WIDTH - 28, 118, DARK_BLUE)
    draw_text_centred(page, WIDTH // 2, 30, "THE WORLD IN ONE PAGE", 6, CREAM)
    draw_text_centred(page, WIDTH // 2, 84, "FRIDAY 27 NOVEMBER 2026", 3, (255, 210, 80))
    page.fill_rect(14, 132, WIDTH - 28, 4, RED)

    # --- Lead story: Kuwait drone strike -----------------------------------
    lead_x, lead_y, lead_w, lead_h = 30, 152, WIDTH - 60, 300
    page.fill_rect(lead_x, lead_y, lead_w, lead_h, CREAM)
    page.outline_rect(lead_x, lead_y, lead_w, lead_h, INK, 3)
    draw_text(page, lead_x + 24, lead_y + 18, "LEAD - MIDDLE EAST", 2, RED)
    draw_text(page, lead_x + 24, lead_y + 52,
              "DRONE STRIKE IN KUWAIT", 4, INK)
    draw_text(page, lead_x + 24, lead_y + 92,
              "KILLS TWO ITALIANS", 4, INK)
    draw_paragraph(page, lead_x + 24, lead_y + 140,
                   "Two Italian defence contractors were killed in a "
                   "drone strike on a facility in Kuwait. Italy blamed "
                   "Iran; Tehran denied any role and called the claim a "
                   "\"precooked recipe for war\".",
                   2, INK, 52)
    draw_burst(page, lead_x + lead_w - 130, lead_y + 150, 78, ORANGE)
    draw_text(page, lead_x + lead_w - 218, lead_y + 252, "KUWAIT", 2, RED)

    # --- Second row: two stories -------------------------------------------
    row_y = 472
    col_w = (WIDTH - 60 - 24) // 2
    left_x, right_x = 30, 30 + col_w + 24
    box_h = 218

    # Trump / Putin
    page.fill_rect(left_x, row_y, col_w, box_h, CREAM)
    page.outline_rect(left_x, row_y, col_w, box_h, INK, 3)
    draw_text(page, left_x + 18, row_y + 14, "DIPLOMACY - UKRAINE", 2, BLUE)
    draw_text(page, left_x + 18, row_y + 40, "TRUMP: PUTIN WANTS", 3, INK)
    draw_text(page, left_x + 18, row_y + 68, "A DEAL TO END WAR", 3, INK)
    draw_paragraph(page, left_x + 18, row_y + 106,
                   "President Trump said Putin \"would like to make a "
                   "deal\" to end the war in Ukraine.",
                   2, INK, 34)
    draw_handshake(page, left_x + col_w - 128, row_y + 146, 110, TEAL)

    # Thanksgiving storm
    page.fill_rect(right_x, row_y, col_w, box_h, CREAM)
    page.outline_rect(right_x, row_y, col_w, box_h, INK, 3)
    draw_text(page, right_x + 18, row_y + 14, "WEATHER - UNITED STATES", 2, BLUE)
    draw_text(page, right_x + 18, row_y + 40, "THANKSGIVING STORM", 3, INK)
    draw_text(page, right_x + 18, row_y + 68, "CUTS POWER TO 724,000", 3, INK)
    draw_paragraph(page, right_x + 18, row_y + 106,
                   "Storm battered the eastern US on Thanksgiving, "
                   "leaving 724,000 homes without power.",
                   2, INK, 34)
    draw_cloud(page, right_x + col_w - 138, row_y + 146, 120, GREY)

    # --- Third row: three stories ------------------------------------------
    row2_y = 710
    box3_w = (WIDTH - 60 - 48) // 3
    box3_h = 218
    x1, x2, x3 = 30, 30 + box3_w + 24, 30 + 2 * (box3_w + 24)

    # Australia sanctions
    page.fill_rect(x1, row2_y, box3_w, box3_h, CREAM)
    page.outline_rect(x1, row2_y, box3_w, box3_h, INK, 3)
    draw_text(page, x1 + 14, row2_y + 12, "AUSTRALIA", 2, RED)
    draw_text(page, x1 + 14, row2_y + 36, "SANCTIONS TWO", 2, INK)
    draw_text(page, x1 + 14, row2_y + 56, "ALLEGED IRANIAN", 2, INK)
    draw_text(page, x1 + 14, row2_y + 76, "AGENTS", 2, INK)
    draw_paragraph(page, x1 + 14, row2_y + 104,
                   "Canberra sanctioned two men it says directed "
                   "antisemitic arson attacks.",
                   2, INK, 24)
    draw_globe(page, x1 + box3_w - 52, row2_y + 182, 24, TEAL)

    # EU budget
    page.fill_rect(x2, row2_y, box3_w, box3_h, CREAM)
    page.outline_rect(x2, row2_y, box3_w, box3_h, INK, 3)
    draw_text(page, x2 + 14, row2_y + 12, "EUROPE", 2, RED)
    draw_text(page, x2 + 14, row2_y + 36, "EU FIGHTS OVER", 2, INK)
    draw_text(page, x2 + 14, row2_y + 56, "1.6 TRILLION", 2, INK)
    draw_text(page, x2 + 14, row2_y + 76, "EURO BUDGET", 2, INK)
    draw_paragraph(page, x2 + 14, row2_y + 104,
                   "EU leaders clashed over the next seven-year budget "
                   "of almost 1.6 trillion euros.",
                   2, INK, 24)
    draw_stars_circle(page, x2 + box3_w - 52, row2_y + 182, 24, GOLD)

    # AI attack frameworks
    page.fill_rect(x3, row2_y, box3_w, box3_h, CREAM)
    page.outline_rect(x3, row2_y, box3_w, box3_h, INK, 3)
    draw_text(page, x3 + 14, row2_y + 12, "TECHNOLOGY", 2, RED)
    draw_text(page, x3 + 14, row2_y + 36, "4,200 AI ATTACK", 2, INK)
    draw_text(page, x3 + 14, row2_y + 56, "FRAMEWORKS", 2, INK)
    draw_text(page, x3 + 14, row2_y + 76, "EXPOSED ONLINE", 2, INK)
    draw_paragraph(page, x3 + 14, row2_y + 104,
                   "Nearly 4,200 AI attack frameworks were found "
                   "exposed online.",
                   2, INK, 23)
    draw_chip(page, x3 + box3_w - 76, row2_y + 156, 56, BLUE)

    # --- Footer ------------------------------------------------------------
    draw_text_centred(page, WIDTH // 2, 948,
                      "ONE DAY - SIX STORIES - FRIDAY 27 NOVEMBER 2026", 2, INK)
    draw_text_centred(page, WIDTH // 2, 976,
                      "SOURCES: UPI, REUTERS, TIMES OF ISRAEL, STRAITS TIMES, NOS",
                      2, GREY)

    return page


def main():
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    page = build_page()
    png_bytes = encode_png(page)
    target = os.path.join(output_dir, "entry.png")
    with open(target, "wb") as handle:
        handle.write(png_bytes)
    print("Wrote %s (%d bytes, %dx%d)" % (target, len(png_bytes), WIDTH, HEIGHT))


if __name__ == "__main__":
    main()
