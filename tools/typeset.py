"""Type, icons and the frame of an image: what the profile takes over from andreiciubara.me.

GitHub shows an SVG without its fonts and scripts, so every word is set here, with HarfBuzz, and
written as an outline. Most images have no viewBox: they are as wide as the page and their type
keeps its size, while strings, dots and charts stretch. Media queries inside the image look at the
width of the image itself, which is how one file can hold a layout for desktops and one for phones.
"""

import re
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

THEMES = {
    "light": dict(
        ink="#1f1f1f", ink2="#4d4d4d", ink3="#6f6f6f", rule="#dcdcdc", soft="#ededed", paper="#ffffff",
        c=["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    ),
    "dark": dict(
        ink="#ececec", ink2="#c4c4c4", ink3="#9a9a9a", rule="#383c42", soft="#20252c", paper="#0d1117",
        c=["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
    ),
}


def n(value: float, digits: int = 2) -> str:
    """A number as short as SVG allows."""
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".") if digits else str(round(value))
    text = re.sub(r"^(-?)0\.", r"\1.", text)
    return "0" if text in ("", "-", "-0") else text


class Pen(BasePen):
    """Writes a glyph as a path of small relative steps."""

    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.path, self.here, self.last = "", (0, 0), ""

    def _add(self, command: str, *points):
        x, y = self.here
        steps = [step for u, v in points for step in (round(u) - x, y - round(v))]
        self.path += "" if command == self.last else command
        self.path += "".join(str(v) if v < 0 or (i == 0 and command != self.last) else f" {v}" for i, v in enumerate(steps))
        self.here, self.last = (round(points[-1][0]), round(points[-1][1])), command

    def _moveTo(self, p):
        self._add("m", p)
        self.start = self.here

    def _lineTo(self, p):
        self._add("l", p)

    def _qCurveToOne(self, control, p):
        self._add("q", control, p)

    def _curveToOne(self, a, b, p):
        self._add("c", a, b, p)

    def _closePath(self):
        self.path, self.here, self.last = self.path + "z", self.start, "z"


def poly(points, digits=1) -> str:
    """A polyline in small relative steps."""
    q = np.round(np.asarray(points) * 10**digits).astype(int)
    steps, scale = np.diff(q, axis=0), 10.0**-digits
    out = f"M{n(q[0, 0] * scale, digits)} {n(q[0, 1] * scale, digits)}l"
    return out + " ".join(f"{n(x * scale, digits)} {n(y * scale, digits)}" for x, y in steps)


def mix(a: str, b: str, share: float) -> str:
    """A colour between two others."""
    pair = [[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#" + "".join(f"{round(u + (v - u) * share):02x}" for u, v in zip(*pair))


LETTERS: dict[str, str] = {}  # every glyph in use, so that an image holds each of its letters once


class Face:
    """A typeface, from string to outline."""

    def __init__(self, file: Path, key: str):
        self.font, self.key = hb.Font(hb.Face(hb.Blob.from_file_path(str(file)))), key
        table = TTFont(file)
        self.glyphs, self.names, self.em = table.getGlyphSet(), table.getGlyphOrder(), table["head"].unitsPerEm

    def _shape(self, text: str, tracking: float) -> tuple[list[tuple[int, float]], float]:
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.font, buffer, {"kern": True, "liga": not tracking})
        x, placed = 0, []
        for info, place in zip(buffer.glyph_infos, buffer.glyph_positions):
            placed.append((info.codepoint, x + place.x_offset))
            x += place.x_advance + tracking * self.em
        return placed, x - tracking * self.em

    def width(self, text: str, size: float, tracking: float = 0) -> float:
        return self._shape(text, tracking)[1] * size / self.em

    def _letter(self, glyph: int) -> str | None:
        name = f"{self.key}{glyph}"
        if name not in LETTERS:
            pen = Pen(self.glyphs)
            self.glyphs[self.names[glyph]].draw(pen)
            LETTERS[name] = pen.path
        return name if LETTERS[name] else None

    def text(self, text: str, x: float, y: float, size: float, fill: str, anchor: str = "start", tracking: float = 0, extra: str = "") -> str:
        """The outline of a line of text whose baseline starts, ends or is centred at (x, y)."""
        placed, width = self._shape(text, tracking)
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * width * size / self.em
        letters = "".join(f'<use href="#{name}" x="{n(dx, 0)}"/>' for glyph, dx in placed if (name := self._letter(glyph)))
        return f'<g fill="{fill}" transform="translate({n(x)} {n(y)})scale({n(size / self.em, 5)})"{extra}>{letters}</g>'


class Icons:
    """The symbols of the website's icon sheet."""

    def __init__(self, sheet: Path):
        found = re.findall(r'<symbol id="([^"]+)" viewBox="0 0 ([\d.]+) ([\d.]+)">(.*?)</symbol>', sheet.read_text(), re.S)
        self.all = {name: (float(w), float(h), body) for name, w, h, body in found}

    def width(self, name: str, height: float) -> float:
        w, h, _ = self.all[name]
        return height * w / h

    def draw(self, name: str, x: float, y: float, height: float, colour: str, extra: str = "") -> str:
        """The icon with its top left corner at (x, y)."""
        body = self.all[name][2].replace("currentColor", colour)
        return f'<g fill="{colour}" transform="translate({n(x)} {n(y)})scale({n(height / self.all[name][1], 5)})"{extra}>{body}</g>'


def right(body: str, y: float = 0) -> str:
    """Moves the origin to the right edge of the image, whatever its width."""
    return f'<svg x="100%" y="{n(y)}" overflow="visible">{body}</svg>'


def at(percent: float, body: str, y: float = 0) -> str:
    """Moves the origin to a percentage of the image's width."""
    return f'<svg x="{n(percent, 3)}%" y="{n(y)}" overflow="visible">{body}</svg>'


def dots(x: float, y: float, end: float, colour: str, pitch: float = 12) -> str:
    """The leaders of a table of contents, from x to a distance from the right edge."""
    return (
        f'<svg x="{n(-end)}" width="100%" height="100%"><line x1="100%" x2="{n(x + end)}" y1="{n(y)}" y2="{n(y)}" '
        f'stroke="{colour}" stroke-width="2.3" stroke-linecap="round" stroke-dasharray="0 {n(pitch)}" stroke-dashoffset="{n(pitch - 3)}"/></svg>'
    )


def stretched(x: float, y: float, width: float, height: float, units: float, body: str, clip: bool = True) -> str:
    """A box from x% on, width% wide, whose content is `units` wide and stretches with the page."""
    shown = "" if clip else ' overflow="visible"'
    return f'<svg x="{n(x, 3)}%" y="{n(y)}" width="{n(width, 3)}%" height="{n(height)}" viewBox="0 0 {n(units)} {n(height)}" preserveAspectRatio="none"{shown}>{body}</svg>'


def image(label: str, body: str, height: float | None = None, box: tuple[float, float] | None = None, style: str = "") -> str:
    """An SVG file: as wide as the page and `height` high, or a drawing that scales as a whole."""
    size = f'viewBox="0 0 {n(box[0])} {n(box[1])}"' if box else f'width="100%" height="{n(height)}"'
    used = [name for name in dict.fromkeys(re.findall(r'<use href="#(\w+)"', body)) if name in LETTERS]
    letters = "".join(f'<path id="{name}" d="{LETTERS[name]}"/>' for name in used)
    head = (f"<style>{' '.join(style.split())}</style>" if style else "") + (f"<defs>{letters}</defs>" if letters else "")
    label = escape(label, {'"': "&quot;"})
    return f'<svg xmlns="http://www.w3.org/2000/svg" {size} role="img" aria-label="{label}">{head}{body}</svg>\n'
