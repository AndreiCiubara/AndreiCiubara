"""Render the profile header as SVG, typeset in Computer Modern (LaTeX's default font).

Usage:
    pip install matplotlib
    python make_header.py ../assets

Writes header-light.svg and header-dark.svg. Text is converted to outlines, so the
header looks the same in every browser. The line under the name alternates between
two affiliations with a slow cross-fade.
"""

import re
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

NAME = "Andrei Vasile Ciubara"
TAGLINE = r"Math $\cdot$ CS $\cdot$ AI"
LINES = [
    "BSc in Econ & CS @ Bocconi",
    r"BAINSA $\cdot$ TEF Ignition $\cdot$ incoming Data & AI intern @ Spods",
]

THEMES = {
    "light": {"name": "#1f1f1f", "tagline": "#7a7a7a", "line": "#4d4d4d"},
    "dark": {"name": "#ececec", "tagline": "#9a9a9a", "line": "#c4c4c4"},
}

WIDTH, HEIGHT = 900, 150  # px; matplotlib draws at 72 dpi, so 1 pt = 1 px

STYLE = """<style>
  .a { animation: a 10s ease-in-out infinite; }
  .b { opacity: 0; animation: b 10s ease-in-out infinite; }
  @keyframes a { 0%, 42% { opacity: 1; } 50%, 92% { opacity: 0; } 100% { opacity: 1; } }
  @keyframes b { 0%, 42% { opacity: 0; } 50%, 92% { opacity: 1; } 100% { opacity: 0; } }
  @media (prefers-reduced-motion: reduce) {
    .a, .b { animation: none; }
  }
</style>"""


def render(theme: dict[str, str], path: Path) -> None:
    plt.rcParams.update(
        {
            "font.family": "cmr10",
            "mathtext.fontset": "cm",
            "axes.unicode_minus": False,
            "svg.fonttype": "path",
            "svg.hashsalt": "header",  # stable ids, so regenerating gives the same file
        }
    )
    fig = plt.figure(figsize=(WIDTH / 72, HEIGHT / 72), dpi=72)
    fig.patch.set_alpha(0)

    def text(y_px: float, s: str, size: float, color: str, gid: str):
        t = fig.text(
            0.5,
            1 - y_px / HEIGHT,
            s,
            ha="center",
            va="baseline",
            fontsize=size,
            color=color,
        )
        t.set_gid(gid)

    text(34, TAGLINE, 15, theme["tagline"], "tagline")
    text(92, NAME, 44, theme["name"], "name")
    text(136, LINES[0], 18, theme["line"], "line-a")
    text(136, LINES[1], 18, theme["line"], "line-b")
    fig.savefig(path, format="svg", transparent=True, metadata={"Date": None})
    plt.close(fig)

    svg = path.read_text()
    svg = re.sub(r'<g id="line-a">', '<g id="line-a" class="a">', svg, count=1)
    svg = re.sub(r'<g id="line-b">', '<g id="line-b" class="b">', svg, count=1)
    svg = svg.replace("<defs>", STYLE + "\n <defs>", 1)
    label = quoteattr(f"{NAME}. Math, CS, AI. {LINES[0]}.")
    svg = svg.replace("<svg ", f'<svg role="img" aria-label={label} ', 1)
    svg = svg.replace(
        f'width="{WIDTH}pt" height="{HEIGHT}pt"',
        f'width="{WIDTH}" height="{HEIGHT}"',
        1,
    )
    path.write_text(svg)


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        render(theme, out / f"header-{name}.svg")


if __name__ == "__main__":
    main()
