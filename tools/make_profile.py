"""Draw the images of the profile page, each in a light and a dark version.

Usage:
    pip install fonttools uharfbuzz contourpy numpy
    node tools/collect.mjs ../portfolio ../porism > tools/figures.json
    python tools/make_profile.py path/to/cmu/truetype ../portfolio/assets/icons.svg

The fonts are Computer Modern Unicode (cmunss.ttf and cmunssdc.ttf, from CTAN or the Debian package
fonts-cmu). The portrait is the work of make_portrait.py.
"""

import json
import math
import sys
from pathlib import Path

from objects import OBJECTS
from strips import STRIPS
from typeset import THEMES, Face, Icons, dots, image, n, right

HERE = Path(__file__).parent

LINKS = {
    "website": ("mark", "andreiciubara.me", True),
    "linkedin": ("linkedin", "LinkedIn", True),
    "milan": ("pin", "Milan, Italy", False),
}
SKILLS = {
    "skills-1": {
        "Languages": [("python", "Python"), ("c", "C"), ("typescript", "TypeScript"), ("javascript", "JavaScript"), ("sql", "SQL"), ("php", "PHP"), ("html", "HTML/CSS")],
        "Computer science": [("growth", "Algorithm design and|complexity analysis"), ("tree", "Data structures")],
    },
    "skills-2": {
        "Quantitative methods": [("numpy", "NumPy"), ("pandas", "pandas"), ("frontier", "Portfolio optimization"), ("polytope", "Linear and integer|programming"), ("sheet", "Excel modelling")],
        "AI and software": [("agent", "LLM agents"), ("nextjs", "Next.js"), ("react", "React"), ("flask", "Flask"), ("sqlite", "SQLite"), ("docker", "Docker"), ("git", "Git"), ("vitest", "Vitest")],
    },
}
PROJECTS = {
    "porism": ("porism", [("c", "C"), ("python", "Python"), ("pytorch", "PyTorch")]),
    "portfolio-lab": ("portfolio-lab", [("python", "Python"), ("numpy", "NumPy"), ("convex", "cvxpy")]),
    "vol-lab": ("vol-lab", [("python", "Python"), ("numpy", "NumPy"), ("scipy", "SciPy")]),
    "mach": ("MACH, p4radigm", [("python", "Python"), ("agent", "LLM agents"), ("docker", "Docker")]),
    "network-brain": ("Network Brain", [("typescript", "TypeScript"), ("nextjs", "Next.js"), ("sqlite", "SQLite")]),
    "astraia": ("Astraia", [("python", "Python"), ("flask", "Flask"), ("sqlite", "SQLite")]),
}
# Logos with a colour of their own, as on the website; those that are black or white take the ink
LOGOS = {"bocconi": ("#044689", ' style="--letter:#fff"'), "spods": ("#0066ff",)}
# Two arrangements in one image: which of them shows depends on the width it is given
FOLD = ".narrow{display:none}@media (max-width:%dpx){.wide{display:none}.narrow{display:inline}}"


class Press:
    """Sets the pages of one theme."""

    def __init__(self, theme: dict, sans: Face, demi: Face, icons: Icons):
        self.t, self.sans, self.demi, self.icons = theme, sans, demi, icons

    def name(self) -> str:
        """Three lines; the last one stands where the portrait beside it ends."""
        ink, size, lines = self.t["ink"], 65, ("Andrei", "Vasile", "Ciubara")
        body = "".join(self.demi.text(word, -1.5, 318 - 0.86 * size * (2 - k), size, ink, tracking=-0.022) for k, word in enumerate(lines))
        return image("Andrei Vasile Ciubara", body, box=(461, 326))

    def phrase(self, parts: list, x: float, y: float, size: float) -> tuple[str, float]:
        """Words and logos in one line; a logo is written as a one-item tuple."""
        out, gap = "", 0.27 * size
        for part in parts:
            if isinstance(part, tuple):
                height = 0.86 * size
                out += self.icons.draw(part[0], x, y - 0.76 * size, height, *LOGOS.get(part[0], (self.t["ink"],)))
                x += self.icons.width(part[0], height) + gap
            else:
                out += self.sans.text(part, x, y, size, self.t["ink2"])
                x += self.sans.width(part, size)
        return out, x

    def roles(self) -> str:
        """The degree, and in turn with it the other three."""
        space = self.sans.width("n n", 100) / 100 - 2 * self.sans.width("n", 100) / 100
        degree = lambda y, z: self.phrase(["BSc in Econ & CS @ ", ("bocconi",), "Bocconi"], 0, y, z)[0]
        first = [("bainsa",), "BAINSA, ", ("tef",), "TEF Ignition ’26 and"]
        second = ["incoming Data & AI intern @ ", ("spods",), "Spods"]

        def line(y, z):
            head, x = self.phrase(first, 0, y, z)
            return head + self.phrase(second, x + space * z, y, z)[0]

        sizes = {
            "wide": (degree(38, 22), line(38, 22)),
            "mid": (degree(38, 17.5), line(38, 17.5)),
            "narrow": (degree(24, 16.5), self.phrase(first, 0, 24, 16.5)[0] + self.phrase(second, 0, 49, 16.5)[0]),
        }
        # What fades holds the three sizes, not the other way round: see strips.py
        body = "".join(f'<g class="{name}">' + "".join(f'<g class="{kind}">{words[k]}</g>' for kind, words in sizes.items()) + "</g>" for k, name in enumerate("ab"))
        style = """
            .mid,.narrow{display:none}
            @media (max-width:699px){.wide{display:none}.mid{display:inline}}
            @media (max-width:539px){.mid{display:none}.narrow{display:inline}}
            .a{animation:a 11s ease-in-out infinite}.b{opacity:0;animation:b 11s ease-in-out infinite}
            @keyframes a{0%,43%{opacity:1}46.5%,96.5%{opacity:0}100%{opacity:1}}
            @keyframes b{0%,46.5%{opacity:0}50%,93%{opacity:1}96.5%,100%{opacity:0}}
            @media (prefers-reduced-motion:reduce){
                .a,.b{animation:none;opacity:1}.a{transform:translateY(-14px)}.b{transform:translateY(14px)}
                @media (max-width:539px){.a{transform:translateY(-9px) scale(.92)}.b{transform:translateY(11px) scale(.92)}}
            }"""
        return image("BSc in Econ & CS @ Bocconi. BAINSA, TEF Ignition ’26 and incoming Data & AI intern @ Spods.", body, height=62, style=style)

    def link(self, icon: str, label: str, underlined: bool) -> str:
        size, y, height = 17.5, 22, 17
        x = self.icons.width(icon, height) + 9
        width = x + self.sans.width(label, size)
        body = self.icons.draw(icon, 0, y - 14.6, height, self.t["ink"]) + self.sans.text(label, x, y, size, self.t["ink"])
        if underlined:
            body += f'<path d="M{n(x)} {y + 5}.5H{n(width)}" stroke="{self.t["ink3"]}"/>'
        return image(label, body, box=(math.ceil(width) + 30, 34)).replace("<svg ", f'<svg width="{math.ceil(width) + 30}" height="34" ', 1)

    def title(self, word: str) -> str:
        """A section title, standing on a string that is plucked beside it and rings until it rests."""
        size, y = 50, 62
        x = self.demi.width(word, size, -0.015) + 24
        # A plucked string sends a wave to either side; the one that comes back from the near end follows upside down
        wave = lambda u: -11 * (math.exp(-(((u - 42) / 21) ** 2)) - math.exp(-(((u + 42) / 21) ** 2)))
        path = "M-2600 0H-126L" + " ".join(f"{u} {n(wave(u), 1)}" for u in range(-120, 121, 6)) + "L126 0H2600"
        period, cross, frames = 15, 1.35, []
        for k in range(6):
            start = 60 if k == 0 else 1130 if k % 2 else -130
            frames.append((k * cross, f"translateX({start}px) scaleY({n(0.6 ** k, 3)})"))
        frames.append((6 * cross, "translateX(-130px) scaleY(0)"))
        moves = "".join(f"{n(100 * t / period)}%{{transform:{move}}}" for t, move in frames)
        style = f"""
            .s{{animation:s {period}s linear infinite,ink {period}s linear infinite}}
            @keyframes s{{{moves}100%{{transform:translateX(-130px) scaleY(0)}}}}
            @keyframes ink{{0%{{stroke:{self.t["ink3"]}}}{n(100 * 5 * cross / period)}%,100%{{stroke:{self.t["rule"]}}}}}
            @media (prefers-reduced-motion:reduce){{.s{{animation:none;transform:scaleY(0)}}}}"""
        string = (
            f'<svg x="{n(x)}" y="{y - 24}" width="100%" height="48" viewBox="0 -24 1000 48" preserveAspectRatio="none">'
            f'<path class="s" d="{path}" fill="none" stroke="{self.t["rule"]}" stroke-width="1.2" vector-effect="non-scaling-stroke"/></svg>'
        )
        return image(word, self.demi.text(word, -1.5, y, size, self.t["ink"], tracking=-0.015) + string, height=88, style=style)

    def stack(self, items: list, y: float, size: float) -> tuple[str, float]:
        """What a project is made with, ending at the origin."""
        out, x, icon, gap = "", 0, 0.98 * size, 1.25 * size
        for symbol, label in reversed(items):
            x -= self.sans.width(label, size)
            out += self.sans.text(label, x, y, size, self.t["ink2"])
            x -= self.icons.width(symbol, icon) + 0.42 * size
            out += self.icons.draw(symbol, x, y - 0.8 * size, icon, self.t["ink2"])
            x -= gap
        return out, -x - gap

    def line(self, name: str, items: list) -> str:
        """The entry of a project, as in a table of contents."""
        out = ""
        for kind, size, y, small, below in (("wide", 31, 42, 17, 42), ("narrow", 28, 24, 15.5, 53)):
            width = self.demi.width(name, size)
            arrow = self.icons.draw("out", width + 0.32 * size, y - 0.57 * size, 0.6 * size, self.t["ink3"])
            stack, room = self.stack(items, below, small)
            start = width + 1.35 * size if kind == "wide" else 2
            out += f'<g class="{kind}">{self.demi.text(name, 0, y, size, self.t["ink"])}{arrow}{dots(start, below - 1.5, room + 14, self.t["ink3"])}{right(stack)}</g>'
        return image(f"{name}: {', '.join(label for _, label in items)}", out, height=58, style=FOLD % 559)

    def skills(self, groups: dict) -> str:
        wide = narrow = ""
        for column, (heading, items) in enumerate(groups.items()):
            x, y = 214 * column, 53
            wide += self.demi.text(heading, x, 20, 22, self.t["ink"])
            for symbol, label in items:
                for k, part in enumerate(label.split("|")):
                    if k == 0:
                        wide += self.icons.draw(symbol, x + (17 - self.icons.width(symbol, 17)) / 2, y - 14, 17, self.t["ink2"])
                    wide += self.sans.text(part, x + 28, y, 16.5, self.t["ink2"])
                    y += 21 if part != label.split("|")[-1] else 26.5
        y = 18
        for heading, items in groups.items():
            narrow += self.demi.text(heading, 0, y, 22, self.t["ink"])
            x, y = 0, y + 29
            for symbol, label in items:
                label = label.replace("|", " ") if self.sans.width(label, 15.5) < 240 else label
                parts = label.split("|")
                width = 24 + max(self.sans.width(part, 15.5) for part in parts)
                if x and x + width > 274:
                    x, y = 0, y + 25
                narrow += self.icons.draw(symbol, x + (16 - self.icons.width(symbol, 16)) / 2, y - 13, 16, self.t["ink2"])
                for k, part in enumerate(parts):
                    y += 21 if k else 0
                    narrow += self.sans.text(part, x + 24, y, 15.5, self.t["ink2"])
                x += width + 18
            y += 38
        label = ". ".join(f"{heading}: {', '.join(name.replace('|', ' ') for _, name in items)}" for heading, items in groups.items())
        style = FOLD % 399 + "@media (max-width:273px){.narrow{transform:scale(.86)}}"
        return image(f"{label}.", f'<g class="wide">{wide}</g><g class="narrow">{narrow}</g>', height=246, style=style)


def main() -> None:
    fonts, sheet = map(Path, sys.argv[1:3])
    sans, demi, icons = Face(fonts / "cmunss.ttf", "s"), Face(fonts / "cmunssdc.ttf", "d"), Icons(sheet)
    icons.all["mark"] = (100, 100, '<path d="M74.5 6.41A50 50 0 1 0 74.5 93.59V67.31A30 30 0 1 1 74.5 32.69ZM80 0H100V100H80Z"/>')
    data = json.loads((HERE / "figures.json").read_text())
    for mode, theme in THEMES.items():
        press, out = Press(theme, sans, demi, icons), HERE.parent / "assets" / mode
        out.mkdir(parents=True, exist_ok=True)
        files = {"name": press.name(), "roles": press.roles()}
        files |= {name: press.link(*link) for name, link in LINKS.items()}
        files["end"] = image("∎", f'<path d="M0 0H12V12H0z" fill="{theme["ink"]}"/>', box=(12, 12))
        files |= {f"title-{word.lower()}": press.title(word) for word in ("About", "Skills", "Projects")}
        files |= {name: press.skills(groups) for name, groups in SKILLS.items()}
        files |= {f"line-{key}": press.line(*project) for key, project in PROJECTS.items()}
        files |= {key: draw(press, data) for key, draw in {**OBJECTS, **STRIPS}.items()}
        for name, svg in files.items():
            (out / f"{name}.svg").write_text(svg)
        print(mode, {name: round(len(svg) / 1024, 1) for name, svg in files.items()})


if __name__ == "__main__":
    main()
