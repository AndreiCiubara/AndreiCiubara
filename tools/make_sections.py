"""Render the profile's section titles, skills and project cards as SVG.

Usage:
    pip install matplotlib
    python make_sections.py ../assets

Everything is typeset in Computer Modern (LaTeX's default font) and converted to outlines,
like the header made by make_header.py. Each image comes in a light and a dark version.
"""

import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import matplotlib
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MplPath
from matplotlib.textpath import TextPath

matplotlib.rcParams["mathtext.fontset"] = "cm"
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
ROMAN = FontProperties(fname=FONT_DIR / "cmr10.ttf")
ITALIC = FontProperties(fname=FONT_DIR / "cmti10.ttf")

THEMES = {
    "light": {
        "ink": "#1f1f1f", "ink2": "#4d4d4d", "ink3": "#7a7a7a",
        "rule": "#d6d6d6", "border": "#dcdcdc", "fill": "#000000", "fill_op": "0.018",
    },
    "dark": {
        "ink": "#ececec", "ink2": "#c4c4c4", "ink3": "#9a9a9a",
        "rule": "#3a3a3a", "border": "#3d3d3d", "fill": "#ffffff", "fill_op": "0.03",
    },
}  # fmt: skip

WIDE = 900  # full-width images; cards in the grid are half of it
GUTTER = 26  # space between the two cards of a grid row, split across their inner edges

SKILLS = [
    ("Languages", ["Python", "C", "TypeScript", "JavaScript", "SQL", "PHP", "HTML/CSS"]),
    ("Computer science", ["Algorithm design & complexity analysis", "Data structures"]),
    (
        "Quantitative methods",
        ["NumPy", "pandas", "Portfolio optimisation", "Linear & integer programming",
         "Excel modelling"],
    ),
    (
        "AI & software",
        ["LLM agents", "Next.js", "React", "Flask", "SQLite", "Docker", "Git", "Vitest"],
    ),
]

PROJECTS = [
    {
        "slug": "porism",
        "title": "porism",
        "text": "A theorem prover for olympiad geometry that grew out of a BAINSA talk on "
        "AlphaGeometry. It solves all 30 problems of AlphaGeometry's benchmark in three seconds "
        "on one CPU core, with no neural network, and a second program checks every proof.",
        "stack": "C · Python · PyTorch",
    },
    {
        "slug": "portfolio-lab",
        "title": "portfolio-lab",
        "text": "Markowitz, Ledoit–Wolf shrinkage, Black–Litterman and risk parity, "
        "implemented from first principles and evaluated out of sample on 58 years of US "
        "industry returns, net of trading costs and with significance tests.",
        "stack": "Python · NumPy · cvxpy",
    },
    {
        "slug": "vol-lab",
        "title": "vol-lab",
        "text": "GARCH, GJR-GARCH and HAR volatility models written from scratch and checked "
        "against the arch package, then compared out of sample on 15 years of the S&P 500 "
        "with QLIKE, Diebold–Mariano, the model confidence set and VaR backtests.",
        "stack": "Python · NumPy · SciPy",
    },
    {
        "slug": "mach",
        "title": "MACH · p4radigm",
        "text": "Five autonomous AI agents running a simulated health authority, built in "
        "19 hours at the Milano Agentic City Hackathon under live rule changes, outages, "
        "prompt injections and impostor agents. Repository owner, release lead and author "
        "of the hospital agent.",
        "stack": "Python · LLM agents · Docker",
    },
    {
        "slug": "network-brain",
        "title": "Network Brain",
        "text": "Local-first relationship intelligence on a typed-array graph engine: Brandes "
        "betweenness, Louvain communities and Hopcroft–Tarjan bridges, with community "
        "detection 258 times faster than the first version.",
        "stack": "TypeScript · Next.js · SQLite",
    },
    {
        "slug": "astraia",
        "title": "Astraia",
        "text": "Guided CSRD sustainability-reporting assistant: a five-step wizard maps each "
        "answer to the ESRS disclosure requirements and produces the report, its ESRS "
        "content index and a JSON export.",
        "stack": "Python · Flask · SQLAlchemy",
    },
]

# Computer Modern's TTF uses TeX's OT1 layout: these keys carry the typographic glyphs.
OT1 = str.maketrans({"–": "{", "—": "|", "“": "\\", "”": '"', "’": "'", "‘": "`"})


def tex(s: str) -> str:
    """Map typography to OT1 positions and middle dots to TeX's \\cdot."""
    return s.translate(OT1).replace(" · ", r" $\cdot$ ")


class Text:
    """A run of text converted to an SVG path, measured in px."""

    def __init__(self, s: str, size: float, font: FontProperties = ROMAN):
        self.path = TextPath((0, 0), tex(s), size=size, prop=font)
        ext = self.path.get_extents()
        self.width = ext.x1 if len(self.path.vertices) else 0.0

    def svg(self, x: float, baseline: float, color: str) -> str:
        cmds = {MplPath.MOVETO: "M", MplPath.LINETO: "L", MplPath.CURVE3: "Q",
                MplPath.CURVE4: "C"}  # fmt: skip
        d = []
        for verts, code in self.path.iter_segments(simplify=False, curves=True):
            if code == MplPath.CLOSEPOLY:
                d.append("Z")
                continue
            pts = verts.reshape(-1, 2)
            d.append(cmds[code] + " ".join(f"{x + px:.2f} {baseline - py:.2f}" for px, py in pts))
        return f'<path fill="{color}" d="{"".join(d)}"/>'


def wrap(s: str, size: float, width: float, font: FontProperties = ROMAN) -> list[str]:
    lines, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and Text(trial, size, font).width > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return [*lines, line] if line else lines


def svg_doc(width: float, height: float, body: list[str], label: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label={quoteattr(label)}>\n'
        f"<title>{escape(label)}</title>\n" + "\n".join(body) + "\n</svg>\n"
    )


def section_title(title: str, t: dict) -> str:
    """Title on the left, a hairline rule filling the rest of the row."""
    label = Text(title, 22)
    h = 46
    rule_x = label.width + 16
    body = [
        label.svg(0, 30, t["ink"]),
        (
            f'<rect x="{rule_x:.1f}" y="22" width="{WIDE - rule_x:.1f}" height="1" '
            f'fill="{t["rule"]}"/>'
        ),
    ]
    return svg_doc(WIDE, h, body, title)


def skills(t: dict) -> str:
    label_w = 190
    x_max = WIDE
    pill_h, gap, row_gap = 28, 8, 12
    body, y = [], 4
    for area, items in SKILLS:
        body.append(Text(area, 15).svg(0, y + 19, t["ink3"]))
        x = label_w
        for item in items:
            txt = Text(item, 14)
            w = txt.width + 24
            if x + w > x_max:  # wrap to a new line of pills
                x = label_w
                y += pill_h + gap
            body.append(
                f'<rect x="{x + 0.5:.1f}" y="{y + 0.5:.1f}" width="{w - 1:.1f}" '
                f'height="{pill_h - 1}" rx="{(pill_h - 1) / 2:.1f}" fill="none" '
                f'stroke="{t["border"]}"/>'
            )
            body.append(txt.svg(x + 12, y + 19, t["ink2"]))
            x += w + gap
        y += pill_h + row_gap
    label = "Skills. " + "; ".join(f"{a}: {', '.join(i)}" for a, i in SKILLS)
    return svg_doc(WIDE, y - row_gap + 6, body, label)


def card(p: dict, t: dict, side: str, height: float | None = None) -> tuple[str, float]:
    """A project card. side is "wide", or "left"/"right" for the two halves of a grid row,
    which leave half the gutter on their inner edge so the outer edges line up with the text."""
    width = WIDE if side == "wide" else WIDE / 2
    x0 = GUTTER / 2 if side == "right" else 0
    x1 = width - GUTTER / 2 if side == "left" else width
    pad = 22
    title = Text(p["title"], 21)
    lines = wrap(p["text"], 14.5, x1 - x0 - 2 * pad)
    line_h = 21
    needed = pad + 26 + 12 + len(lines) * line_h + 14 + 18 + pad
    h = max(needed, height or 0)

    body = [
        (
            f'<rect x="{x0 + 0.5}" y="0.5" width="{x1 - x0 - 1}" height="{h - 1:.1f}" rx="10" '
            f'fill="{t["fill"]}" fill-opacity="{t["fill_op"]}" stroke="{t["border"]}"/>'
        ),
        title.svg(x0 + pad, pad + 20, t["ink"]),
    ]
    corner = Text("private", 13, ITALIC) if p.get("private") else Text(r"$\nearrow$", 16)
    body.append(corner.svg(x1 - pad - corner.width, pad + 17, t["ink3"]))
    y = pad + 26 + 12
    for line in lines:
        y += line_h
        body.append(Text(line, 14.5).svg(x0 + pad, y - 5, t["ink2"]))
    body.append(Text(p["stack"], 13, ITALIC).svg(x0 + pad, h - pad, t["ink3"]))
    label = f"{p['title']}. {p['text']} Stack: {p['stack'].replace(' · ', ', ')}."
    return svg_doc(width, h, body, label), h


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    for mode, t in THEMES.items():
        for title in ("About", "Skills", "Projects"):
            (out / f"title-{title.lower()}-{mode}.svg").write_text(section_title(title, t))
        (out / f"skills-{mode}.svg").write_text(skills(t))
        # Grid cards fill rows of two, left then right; a row shares its tallest height.
        grid = [p for p in PROJECTS if not p.get("wide")]
        sides = {p["slug"]: "left" if i % 2 == 0 else "right" for i, p in enumerate(grid)}
        heights = {}
        for i in range(0, len(grid), 2):
            row = grid[i : i + 2]
            tallest = max(card(p, t, sides[p["slug"]])[1] for p in row)
            heights.update({p["slug"]: tallest for p in row})
        for p in PROJECTS:
            svg, _ = card(p, t, sides.get(p["slug"], "wide"), heights.get(p["slug"]))
            (out / f"card-{p['slug']}-{mode}.svg").write_text(svg)


if __name__ == "__main__":
    main()
