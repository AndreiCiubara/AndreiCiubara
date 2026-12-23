"""The wide figures under the projects, each drawn from the project's own data.

A strip is as wide as the page and always equally high; it holds one arrangement for desktops, one for
small windows and one for phones. It is complete at rest. Then colour runs through it once more.

Safari starts an animation again, at every frame, if the width of the image decides whether the moving
element is displayed. So whatever moves is always displayed: it holds the arrangements, or, as an
"awake" part of one of them, it is only made invisible.
"""

import numpy as np

from typeset import at, image, mix, n, poly, right, stretched

SCREENS = """
    .mid,.narrow{display:none;visibility:hidden}.awake{display:inline!important}
    @media (max-width:699px){.wide{display:none;visibility:hidden}.mid{display:inline;visibility:visible}}
    @media (max-width:479px){.mid{display:none;visibility:hidden}.narrow{display:inline;visibility:visible}}
    path,line{vector-effect:non-scaling-stroke}"""
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


class Loop:
    """Keyframes on a common clock: every animation of a strip starts over after the same time."""

    def __init__(self, seconds: float):
        self.seconds, self.css = seconds, ""

    def add(self, name: str, moments: list[tuple[float, str]], ease: str = "linear") -> str:
        frames, last = "", None
        for k, (t, state) in enumerate(moments):
            after = moments[k + 1][1] if k + 1 < len(moments) else None
            if not (state == last == after):
                frames += f"{n(100 * t / self.seconds)}%{{{state}}}"
            last = state
        self.css += f"@keyframes {name}{{{frames}}}.{name}{{animation:{name} {n(self.seconds)}s {ease} infinite}}"
        return name


def note(press, text: str, x: float, y: float, size: float = 13.5, colour: str = "ink3", anchor: str = "start") -> str:
    return press.sans.text(text, x, y, size, press.t[colour], anchor)


def olympiad(press, data) -> str:
    """The thirty problems of the benchmark, proved again at the speed of the program."""
    t, problems, loop, start = press.t, data["olympiad"], Loop(13), 4
    rest, wait, busy = t["ink2"], mix(t["paper"], t["ink"], 0.24), t["c"][0]
    shapes, body, now, ends, counts = "", "", start, [], [(0, 30), (start - 0.4, 0)]
    for k, problem in enumerate(problems):
        path = ""
        for kind, x, y, *more in problem["shapes"]:
            path += f"M{n(x, 1)} {n(y, 1)}L{n(more[0], 1)} {n(more[1], 1)}" if kind == "line" else ""
            path += "M{0} {1}a{2} {2} 0 1 0 {3} 0a{2} {2} 0 1 0-{3} 0".format(n(x - more[0], 1), n(y, 1), n(more[0], 1), n(2 * more[0], 1)) if kind == "circle" else ""
        title = problem["name"].replace("_p", "/")
        shapes += f'<symbol id="o{k}" viewBox="-6 -6 112 112"><path d="{path}" stroke="currentColor"/></symbol>'
        shapes += f'<g id="t{k}">{press.sans.text(title, 0, 0, 12, "currentColor", "middle")}</g>'
        begin, now = now, now + problem["seconds"]
        colours = [(0, rest), (start - 0.9, rest), (start - 0.4, wait), (begin, wait), (begin + 0.01, busy), (max(now, begin + 0.02), busy), (now + 0.7, rest), (loop.seconds, rest)]
        loop.add(f"p{k}", [(moment, f"color:{colour}") for moment, colour in colours])
        ends.append((title, begin - start, now - start))
        counts.append((now, k + 1))
    total = now - start

    for k in range(30):
        body += f'<g class="p{k}">'
        for kind, columns, side, top, pitch, below in (("wide", 15, 46, 32, 78, 62), ("mid", 10, 32, 28, 53, 44), ("narrow", 10, 24, 43, 47, 0)):
            room = max(side, 41 if below else 30)
            share, y = (k % columns) / (columns - 1), top + pitch * (k // columns)
            place = f'x="{n(100 * share)}%" transform="translate({n(room * (0.5 - share) - 0.56 * side, 1)})"'
            body += f'<use href="#o{k}" class="{kind}" {place} y="{n(y - 0.06 * side, 1)}" width="{n(1.12 * side, 1)}" height="{n(1.12 * side, 1)}"/>'
            if below:
                body += f'<use href="#t{k}" class="{kind}" x="{n(100 * share)}%" transform="translate({n(room * (0.5 - share), 1)})" y="{y + below}"/>'
        body += "</g>"
    body = f'<g fill="none" color="{rest}">{body}</g>'

    # The clock of the processor: a tick for every proof, and the names of those that took their time
    ticks = "".join(f"M{n(1000 * b / total, 1)} 0v9" for b in sorted({round(b, 2) for _, _, b in ends} | {0}))
    loop.add("run", [(0, "transform:scaleX(1);opacity:1"), (start - 0.9, "transform:scaleX(1);opacity:1"), (start - 0.4, "transform:scaleX(1);opacity:0"), (start - 0.39, "transform:scaleX(0);opacity:0"), (start, "transform:scaleX(0);opacity:1"), (start + total, "transform:scaleX(1);opacity:1"), (loop.seconds, "transform:scaleX(1);opacity:1")])
    line = f'<path d="M0 4.5H1000" stroke="{wait}"/><path class="run" d="M0 4.5H1000" stroke="{busy}" stroke-width="2"/><path d="{ticks}" stroke="{t["ink3"]}"/>'
    body += stretched(0, 194, 100, 9, 1000, line, clip=False)
    for kind, least in (("wide", 0.12), ("mid", 0.16), ("narrow", 0.3)):
        names = "".join(at(50 * (a + b) / total, note(press, title if b - a < 1 else f"{title}: {b - a:.2f} s", 0, 0, 12, anchor="middle"), 215) for title, a, b in ends if b - a > least)
        body += f'<g class="{kind}">{names}</g>'

    # A counter whose digits turn
    order = [number for _, number in counts]
    turned = loop.add("count", [(moment, f"transform:translateY({-20 * k}px)") for k, (moment, _) in enumerate(counts)], "step-end")
    digits = "".join(press.sans.text(str(number), 18, 15 + 20 * k, 13.5, t["ink2"], "end") for k, number in enumerate(order))
    tail = f" of 30 in {total:.1f} s"
    width = press.sans.width(tail, 13.5)
    body += right(f'{note(press, tail, 0, 15, colour="ink2", anchor="end")}<svg x="{n(-width - 18)}" width="19" height="20"><g class="{turned}">{digits}</g></svg>')
    for kind, words in (("wide", "The olympiad benchmark at the real speed of the prover, on one CPU core"), ("mid", "The benchmark at the prover’s real speed, on one CPU core"), ("narrow", "The benchmark at real speed")):
        body += f'<g class="{kind}">{note(press, words, 0, 15)}</g>'
    return image("Thirty olympiad geometry problems, each drawn as a small figure, proved one after another in 2.7 seconds", f"<defs>{shapes}</defs>{body}", height=216, style=SCREENS + loop.css + STILL)


def growth(press, data) -> str:
    """What a dollar became under every strategy, on a log scale."""
    t, g, loop, start, run = press.t, data["growth"], Loop(17), 4, 8
    hue = dict(zip(g["strategies"], [t["c"][0], t["c"][1], t["c"][2], t["c"][3], t["c"][4], t["ink3"]]))
    high, first = 140, int(g["start"][:4])
    y = lambda power: high * (1 - power / 3)
    months = len(g["curves"][0])
    shapes = ""
    order = sorted(range(6), key=lambda k: -g["final"][k])
    for k, curve in enumerate(g["curves"]):
        picked = np.unique(np.append(np.arange(0, months, 3), months - 1))
        shapes += f'<path id="g{k}" d="{poly(np.stack([1000 * picked / (months - 1), y(np.array(curve)[picked])], -1))}"/>'
    lit = "".join(f'<use href="#g{k}" stroke="{hue[g["strategies"][k]]}" stroke-width="{2 if k == order[0] else 1.6}"/>' for k in reversed(order))
    ends = "".join(f'<path d="M1000 {n(y(g["curves"][k][-1]), 1)}h0" stroke="{hue[g["strategies"][k]]}" stroke-width="7" stroke-linecap="round"/>' for k in reversed(order))
    grid = "".join(f'<path d="M0 {n(y(p), 1)}H1000" stroke="{t["rule"]}"/>' for p in (0, 1, 2))
    loop.add("sweep", [(0, "transform:scaleX(1)"), (start, "transform:scaleX(1)"), (start + 0.01, "transform:scaleX(0)"), (start + run, "transform:scaleX(1)"), (loop.seconds, "transform:scaleX(1)")])
    loop.add("lit", [(0, "opacity:1"), (start - 0.7, "opacity:1"), (start - 0.05, "opacity:0"), (start + 0.02, "opacity:1"), (loop.seconds, "opacity:1")])
    loop.add("hand", [(0, "transform:translateX(0px);opacity:0"), (start, "transform:translateX(0px);opacity:0"), (start + 0.1, "transform:translateX(12px);opacity:1"), (start + run, "transform:translateX(1000px);opacity:1"), (start + run + 0.8, "transform:translateX(1000px);opacity:0"), (loop.seconds, "transform:translateX(1000px);opacity:0")])
    grey = "".join(f'<use href="#g{k}"/>' for k in range(6))
    plot = f'{grid}<g fill="none" stroke-linejoin="round"><g stroke="{mix(t["paper"], t["ink"], 0.3)}">{grey}</g><g clip-path="url(#shown)"><g class="lit">{lit}</g></g></g>{ends}<path class="hand" d="M0 0V{high}" stroke="{t["ink3"]}" opacity="0"/>'

    def axis(width: float, top: float, tall: float, years) -> str:
        """Dollars over their lines, years under the plot."""
        out = "".join(note(press, f"${10 ** p}", 0, top + tall * (1 - p / 3) - 5, 12) for p in (1, 2))
        for year in years:
            out += at(width * 12 * (year - first) / (months - 1), note(press, str(year), 0, 0, 12, anchor="middle"), top + tall + 17)
        return out

    def legend(k: int, x: float, y: float, size: float) -> str:
        name, value = g["strategies"][k], f"${g['final'][k]:.0f}"
        return f'<circle cx="{n(x + 4)}" cy="{n(y - 0.32 * size)}" r="4" fill="{hue[name]}"/>{note(press, value, x + 16, y, size, "ink")}{note(press, name, x + 52, y, size, "ink2")}'

    chart = lambda kind, width, top, tall: f'<svg class="{kind} awake" y="{top}" width="{width}%" height="{tall}" viewBox="0 0 1000 {high}" preserveAspectRatio="none" overflow="visible">{plot}</svg>'
    body = f'{chart("wide", 76, 30, 140)}<g class="wide">{note(press, "What $1 became, out of sample and net of trading costs", 0, 15)}{axis(76, 30, 140, range(1960, 2011, 10))}'
    body += right("".join(legend(k, -148, 48 + 22 * place, 14) for place, k in enumerate(order))) + "</g>"
    for kind, words in (("mid", "What $1 became, out of sample and net of trading costs"), ("narrow", "What $1 became, net of trading costs")):
        columns, tall, years = (3, 110, range(1970, 2011, 10)) if kind == "mid" else (2, 88, (1970, 1990, 2010))
        names = "".join(at((100 / 3 if kind == "mid" else 55) * (place // (6 // columns)), legend(k, 0, 0, 13), tall + (62 if kind == "mid" else 64) + 19 * (place % (6 // columns))) for place, k in enumerate(order))
        body += f'{chart(kind, 98.6, 26, tall)}<g class="{kind}">{note(press, words, 0, 15)}{axis(98.6, 26, tall, years)}{names}</g>'
    shapes += '<clipPath id="shown"><rect class="sweep" y="-10" width="1000" height="160"/></clipPath>'
    return image("Growth of one dollar from 1959 to 2017 on a log scale: " + ", ".join(f"{g['strategies'][k]} ${g['final'][k]:.0f}" for k in order), f"<defs>{shapes}</defs>{body}", height=196, style=SCREENS + loop.css + STILL)


def returns(press, data) -> str:
    """Every day of the test, and the loss that the model expected once in a hundred days."""
    t, r, loop, start, run = press.t, data["returns"], Loop(18), 4, 9
    ret, risk, years = np.array(r["ret"]), np.array(r["risk"]), np.array(r["years"])
    days, high = len(ret), 142
    y = lambda value: high * (11.2 - value) / 25
    x = lambda day: 1000 * day / (days - 1)
    weeks = [slice(k, min(k + 5, days)) for k in range(0, days, 5)]
    sticks, here = "", (0.0, 0.0)
    for week in weeks:
        a, b = round(y(max(ret[week].max(), 0)), 1), round(y(min(ret[week].min(), 0)), 1)
        px = round(x(week.start), 1)
        sticks += f"m{n(px - here[0], 1)} {n(a - here[1], 1)}v{n(b - a, 1)}"
        here = (px, b)
    limit = poly([(x(week.start), y(-risk[week].max())) for week in weeks])
    broken = r["breaches"]
    hits = "".join(f"M{n(x(day), 1)} {n(y(ret[day]), 1)}h0" for day in broken)
    blue, red = t["c"][0], t["c"][1]
    loop.add("sweep", [(0, "transform:scaleX(1)"), (start, "transform:scaleX(1)"), (start + 0.01, "transform:scaleX(0)"), (start + run, "transform:scaleX(1)"), (loop.seconds, "transform:scaleX(1)")])
    loop.add("lit", [(0, "opacity:1"), (start - 0.7, "opacity:1"), (start - 0.05, "opacity:0"), (start + 0.02, "opacity:1"), (loop.seconds, "opacity:1")])
    loop.add("hand", [(0, "transform:translateX(0px);opacity:0"), (start, "transform:translateX(0px);opacity:0"), (start + 0.1, "transform:translateX(11px);opacity:1"), (start + run, "transform:translateX(1000px);opacity:1"), (start + run + 0.8, "transform:translateX(1000px);opacity:0"), (loop.seconds, "transform:translateX(1000px);opacity:0")])
    grid = "".join(f'<path d="M0 {n(y(v), 1)}H1000" stroke="{t["rule"]}"/>' for v in (10, 0, -10))
    plot = f'{grid}<g fill="none"><path d="M0 0{sticks}" stroke="{mix(t["paper"], t["ink"], 0.26)}"/><path d="{limit}" stroke="{mix(t["paper"], blue, 0.4)}"/><g clip-path="url(#shown)"><g class="lit"><path d="M0 0{sticks}" stroke="{t["ink3"]}"/><path d="{limit}" stroke="{blue}" stroke-width="1.7" stroke-linejoin="round"/><path d="{hits}" stroke="{red}" stroke-width="6.5" stroke-linecap="round"/></g></g></g><path class="hand" d="M0 0V{high}" stroke="{t["ink3"]}" opacity="0"/>'
    body = f'<svg y="26" width="100%" height="{high}" viewBox="0 0 1000 {high}" preserveAspectRatio="none" overflow="visible">{plot}</svg>'
    body += note(press, "+10%", 0, 26 + y(10) + 15, 12) + note(press, "−10%", 0, 26 + y(-10) + 15, 12)
    first = {year: int(np.argmax(years == year)) for year in range(2004, 2019)}
    for kind, step in (("wide", 1), ("mid", 2), ("narrow", 4)):
        marks = "".join(at(100 * first[year] / (days - 1), note(press, str(year), 0, 0, 12), 187) for year in range(2004, 2018 if step > 1 else 2019, step))
        body += f'<g class="{kind}">{marks}</g>'

    # The count of the days on which the loss was larger than the forecast
    moments = [(0, len(broken)), (start - 0.05, 0)] + [(start + run * day / days, k + 1) for k, day in enumerate(broken)]
    turned = loop.add("count", [(moment, f"transform:translateY({-20 * k}px)") for k, (moment, _) in enumerate(moments)], "step-end")
    digits = "".join(press.sans.text(str(number), 18, 15 + 20 * k, 13.5, t["ink2"], "end") for k, (_, number) in enumerate(moments))
    for kind, tail in (("wide", f" of {days:,} days fell below it"), ("mid", " days fell below it"), ("narrow", " days below it")):
        width = press.sans.width(tail, 13.5)
        dot = f'<circle cx="{n(-width - 28)}" cy="10.5" r="3.5" fill="{red}"/>'
        body += f'<g class="{kind}">{right(note(press, tail, 0, 15, colour="ink2", anchor="end") + dot)}</g>'
        body += f'<svg class="{kind} awake" x="100%" overflow="visible"><svg x="{n(-width - 18)}" width="19" height="20"><g class="{turned}">{digits}</g></svg></svg>'
    for kind, words in (("wide", "The S&P 500 day by day, and the 1% value-at-risk of the evening before"), ("mid", "The S&P 500 and its 1% value-at-risk"), ("narrow", "S&P 500 and 1% VaR")):
        body += f'<g class="{kind}">{note(press, words, 0, 15)}</g>'
    shapes = '<clipPath id="shown"><rect class="sweep" y="-10" width="1000" height="170"/></clipPath>'
    return image(f"Daily returns of the S&P 500 from 2004 to 2018 over the 1% value-at-risk of {r['model']}, with its {len(broken)} breaches", f"<defs>{shapes}</defs>{body}", height=192, style=SCREENS + loop.css + STILL)


AGENTS = {  # name, colour and icon of the five agents, as on the website
    "doctor": ("family doctor", 0, "M6 3H5v6a4.5 4.5 0 0 0 9 0V3h-1M9.5 13.5V16a4.5 4.5 0 0 0 9 0v-2.5M18.5 13.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4"),
    "centre": ("booking centre", 1, "M4 6h16v14H4zM4 10.5h16M8 3.5v4M16 3.5v4M8 14h2M12 14h2M8 17h2"),
    "hospital": ("hospital", 2, "M5 21V4.5h14V21M3 21h18M12 7.5v5M9.5 10h5M10 21v-4.5h4V21"),
    "specialist": ("specialist", 3, "M12 20C5.5 15.3 3 12 3 8.7A4.6 4.6 0 0 1 12 7a4.6 4.6 0 0 1 9 1.7c0 3.3-2.5 6.6-9 11.3M4 11.5h4.5L10 9l2.5 5 1.5-2.5h6"),
    "counselling": ("counselling", 4, "M12 13.5a5 5 0 1 0 0-10 5 5 0 0 0 0 10M12 13.5V21M8.5 17.5h7"),
}
VISIT = [  # one booking, message by message
    ("citizen", "doctor", "“My heart skips a beat now and then.”"),
    ("doctor", "citizen", "“Any pain in the chest?”"),
    ("citizen", "doctor", "“No pain, it just worries me.”"),
    ("doctor", "citizen", "“Your prescription is ready.”"),
    ("citizen", "centre", "“A cardiology visit, in the morning.”"),
    ("centre", "specialist", "Which places are free in the morning?"),
    ("specialist", "centre", "Three. They are held for this citizen."),
    ("centre", "citizen", "“Tuesday at 9:00, Thursday at 9:45 or 10:30.”"),
    ("citizen", "centre", "“Thursday at 9:45, please.”"),
    ("centre", "specialist", "Thursday at 9:45, please confirm."),
    ("specialist", "centre", "Committed. The place is taken only once."),
    ("centre", "citizen", "“Booked: Thursday at 9:45.”"),
]


def agents(press, data) -> str:
    """A simulated booking: a citizen, five agents and the messages between them."""
    t, slot = press.t, 2.4
    loop = slot * len(VISIT)
    late = lambda k: f'style="animation-delay:{n(slot * k - loop - 0.3)}s"'  # the first message is there from the start
    colour = lambda who: t["ink"] if who == "citizen" else t["c"][AGENTS[who][1]]
    called = lambda who: "citizen" if who == "citizen" else AGENTS[who][0]
    plans = {
        "wide": (18, 16, dict(citizen=(5.5, 86), doctor=(29, 58), centre=(53, 104), hospital=(80, 44), specialist=(80, 90), counselling=(80, 136))),
        "narrow": (15, 14, dict(citizen=(9.5, 84), doctor=(34, 48), centre=(57, 100), hospital=(87, 38), specialist=(87, 84), counselling=(87, 130))),
    }
    pairs = [("citizen", "doctor"), ("citizen", "centre"), ("centre", "hospital"), ("centre", "specialist"), ("centre", "counselling")]
    style = f"@keyframes say{{0%{{opacity:0}}{n(7 / len(VISIT))}%,{n(95 / len(VISIT))}%{{opacity:1}}{n(100 / len(VISIT))}%,100%{{opacity:0}}}}"
    style += f".say{{opacity:0;animation:say {n(loop)}s linear infinite}}"
    roads = moving = people = ""
    lit, told = [""] * len(VISIT), [""] * len(VISIT)
    for kind, (radius, size, place) in plans.items():
        def way(a: str, b: str, share):
            """A point on the bow between two of them; the road back is the same."""
            (x0, y0), (x1, y1) = (np.array(place[k], float) for k in (a, b))
            bend = -16 if (a, b) == ("citizen", "doctor") else 22 if (a, b) == ("citizen", "centre") else 0
            u = np.asarray(share, float)
            s = u * u * (3 - 2 * u) if b in ("hospital", "specialist", "counselling") else u
            return np.stack([10 * (x0 + (x1 - x0) * u), y0 + (y1 - y0) * s + 4 * bend * u * (1 - u)], -1)

        roads += f'<g class="{kind}" stroke="{mix(t["paper"], t["ink"], 0.22)}">' + "".join(f'<path id="{kind[0]}{k}" d="{poly(way(a, b, np.linspace(0, 1, 25)))}"/>' for k, (a, b) in enumerate(pairs)) + "</g>"
        for a, b in dict.fromkeys((a, b) for a, b, _ in VISIT):
            spots = way(a, b, np.linspace(0, 1, 13)) if (a, b) in pairs else way(b, a, np.linspace(1, 0, 13))
            frames = "".join(f"{n(100 * 0.5 * k / 12 / len(VISIT))}%{{transform:translate({n(px, 1)}px,{n(py, 1)}px);opacity:{0 if k in (0, 12) else 1}}}" for k, (px, py) in enumerate(spots))
            key = f"{kind[0]}{a[:2]}{b[:2]}"
            style += f"@keyframes {key}{{{frames}100%{{transform:translate({n(spots[-1][0], 1)}px,{n(spots[-1][1], 1)}px);opacity:0}}}}.{key}{{opacity:0;animation:{key} {n(loop)}s linear infinite}}"
        moving += f'<g class="{kind} awake">'
        for k, (a, b, words) in enumerate(VISIT):
            moving += f'<path class="{kind[0]}{a[:2]}{b[:2]}" {late(k)} d="M0 0h0" stroke="{colour(a)}"/>'
            road = next(j for j, pair in enumerate(pairs) if set(pair) == {a, b})
            lit[k] += f'<use href="#{kind[0]}{road}" class="{kind}"/>'
            # Whoever speaks has a ring; the words stand below
            ring = f'<circle r="{radius}" fill="none" stroke-width="2"/>' if a != "citizen" else '<circle r="10" fill="none" stroke-width="1.2"/>'
            head = f"{called(a)} to {called(b)}"
            after = press.sans.text(words, *((27 + press.demi.width(head, size), 0) if kind == "wide" else (0, 20)), size, t["ink"])
            line = f'<circle cx="4" cy="-5" r="4" fill="{colour(a)}"/>{press.demi.text(head, 15, 0, size, t["ink"])}{after}'
            told[k] += f'<g class="{kind}">{at(place[a][0], ring, place[a][1])}<g transform="translate(0 {190 if kind == "wide" else 180})" stroke="none">{line}</g></g>'
        moving += "</g>"

        people += f'<g class="{kind}">'
        for who, (x, y) in place.items():
            if who == "citizen":
                others = [(-0.9, -21), (13, -17), (-17, -9), (19, 1), (-20, 8), (12, 16), (-6, 20), (25, -13), (-29, -2), (3, 32), (22, 17), (-18, 24), (5, -33)]
                crowd = "".join(f'<circle cx="{n(a * radius / 18, 1)}" cy="{n(b * radius / 18, 1)}" r="2.6"/>' for a, b in others)
                drawn = f'<g fill="none" stroke="{t["ink3"]}">{crowd}</g><circle r="5" fill="{t["ink"]}"/>'
            else:
                title, hue, icon = AGENTS[who]
                if kind == "wide":
                    name = note(press, title, radius + 9, 4.5, 13.5, "ink2") if x > 70 else note(press, title, 0, radius + 15, 13.5, "ink2", "middle")
                else:
                    name = note(press, title, 0, radius + 12, 11.5, "ink2", "middle")
                drawn = f'<circle r="{radius}" fill="{mix(t["paper"], t["c"][hue], 0.2)}"/><path transform="scale({n(radius / 18)})translate(-12 -12)" d="{icon}" fill="none" stroke="{t["ink"]}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>{name}'
            people += at(x, drawn, y)
        people += "</g>"

    def turns(parts: list[str]) -> str:
        """One message after another; the offer of a date stays when nothing may move."""
        return "".join(f'<g class="say{" kept" if k == 7 else ""}" {late(k)} stroke="{colour(VISIT[k][0])}">{part}</g>' for k, part in enumerate(parts))

    body = stretched(0, 0, 100, 170, 1000, f'<g fill="none">{roads}<g stroke-width="1.5">{turns(lit)}</g></g><g stroke-width="8" stroke-linecap="round">{moving}</g>')
    body += people + turns(told)
    for kind, words in (("wide", "A simulated booking, from the first symptom to the receipt"), ("narrow", "A simulated booking, message by message")):
        body += f'<g class="{kind}">{note(press, words, 0, 15)}</g>'
    screens = ".narrow{display:none;visibility:hidden}.awake{display:inline!important}@media (max-width:559px){.wide{display:none;visibility:hidden}.narrow{display:inline;visibility:visible}}path,use{vector-effect:non-scaling-stroke}"
    still = "@media (prefers-reduced-motion:reduce){*{animation:none!important}.kept{opacity:1}}"
    return image("A citizen, a family doctor, a booking centre and three clinics exchange the twelve messages of a booking", body, height=204, style=screens + style + still)


def network(press, data) -> str:
    """Everyone on a line, by community; an arc is a tie."""
    t, sizes, loop, start, slot = press.t, data["brain"]["sizes"], Loop(17), 4, 1.45
    group = np.repeat(np.arange(len(sizes)), sizes)
    unit = 1000 / (len(group) + 4 * (len(sizes) - 1))
    x = unit * (np.arange(len(group)) + 0.5 + 4 * group)
    high, floor = 126, 124
    inside, outside, between = [""] * 8, [""] * 8, ""
    for a, b in data["brain"]["ties"]:
        width = x[b] - x[a]
        rise = 1.32 * high * (width / 1000) ** 0.58
        arc = f"M{n(x[a], 1)} {floor}c0-{n(rise, 0)} {n(width, 1)}-{n(rise, 0)} {n(width, 1)} 0"
        if group[a] == group[b]:
            inside[group[a]] += arc
        else:
            between += arc
            for k in (group[a], group[b]):
                outside[k] += arc
    grey = mix(t["paper"], t["ink"], 0.3)
    arcs = f'<path d="{between}" stroke="{grey}" opacity=".4"/>'
    for k in range(8):
        begin, end = start + slot * k, start + slot * (k + 1)
        dim, full = "opacity:.24", "opacity:1"
        loop.add(f"in{k}", [(0, full), (start - 0.5, full), (start, full if k == 0 else dim), (max(start, begin - 0.25), full if k == 0 else dim), (begin, full), (end, full), (end + 0.25, dim if k < 7 else full), (start + 8 * slot + 0.2, dim if k < 7 else full), (start + 8 * slot + 0.9, full), (loop.seconds, full)])
        loop.add(f"out{k}", [(0, "opacity:0"), (begin - 0.1, "opacity:0"), (begin + 0.25, "opacity:1"), (end - 0.1, "opacity:1"), (end + 0.2, "opacity:0"), (loop.seconds, "opacity:0")])
        seats = "".join(f"M{n(v, 1)} {floor}h0" for v in x[group == k])
        arcs += f'<path class="out{k}" d="{outside[k]}" stroke="{t["c"][k]}" stroke-width="1.1" opacity="0"/>'
        arcs += f'<g class="in{k}"><path d="{inside[k]}" stroke="{t["c"][k]}" stroke-width=".9" stroke-opacity=".75"/><path d="{seats}" stroke="{t["c"][k]}" stroke-width="3.2" stroke-linecap="round"/></g>'
    body = stretched(0, 28, 100, 130, 1000, f'<g fill="none">{arcs}</g>', clip=False)
    for kind, tail in (("wide", " people"), ("mid", ""), ("narrow", "")):
        body += f'<g class="{kind}">' + "".join(at((x[group == k][0] + x[group == k][-1]) / 20, note(press, f"{size}{tail}", 0, 0, 12.5 if kind == "wide" else 12, "ink2", "middle"), 174) for k, size in enumerate(sizes)) + "</g>"
    for kind, words in (("wide", "A synthetic network of 259 people and 916 ties, in the eight communities that the engine finds"), ("mid", "A synthetic network of 259 people, 916 ties and eight communities"), ("narrow", "259 synthetic people, 916 ties, 8 groups")):
        body += f'<g class="{kind}">{note(press, words, 0, 15)}</g>'
    return image("Arc diagram of a synthetic network: 259 people in eight communities, joined by 916 ties", body, height=180, style=SCREENS + loop.css + STILL)


STEPS = [  # the steps of the form and their icons, as on the website
    ("Company profile", "M4 21V6l8-3v18M12 9l8 2.5V21M2.5 21h19M7 9.5v0M7 13v0M7 16.5v0M16 14v0M16 17.5v0"),
    ("Strategy", "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M15.5 8.5 13.5 13.5 8.5 15.5l2-5z"),
    ("Environment", "M5 19C4 10 9 4.5 20 4c0 10.5-5 16-13 14.5M4 21c1.5-5 4.5-8.5 9-10.5"),
    ("Social", "M9 11a3.3 3.3 0 1 0 0-6.6A3.3 3.3 0 0 0 9 11M2.5 20c.4-4 3-6 6.5-6s6.1 2 6.5 6M15.5 4.7a3.3 3.3 0 0 1 0 6M17.5 14.3c2.3.7 3.7 2.6 4 5.7"),
    ("Governance", "M12 4v16M8 20.5h8M4 7l8-2 8 2M4 7l-2.5 6.5a3 3 0 0 0 5 0zM20 7l-2.5 6.5a3 3 0 0 0 5 0z"),
]


def report(press, data) -> str:
    """Where the answers of the form go: through the requirement that asks for them into the report."""
    t, steps, codes, loop, start, slot = press.t, data["report"]["steps"], data["report"]["codes"], Loop(18), 3.5, 2.5
    hue = dict(general=t["c"][0], environment=t["c"][2], social=t["c"][1], governance=t["c"][6])
    answers = [(k, a["code"], len(a["answer"])) for k, step in enumerate(steps) for a in step["answers"]]
    gap = 16
    unit = (1000 - gap * (len(steps) - 1)) / len(answers)
    left = [unit * i + gap * k for i, (k, _, _) in enumerate(answers)]
    # The requirements stand in the order of the index, between the two answers that the letter and the title page need
    slots = 1000 / (len(codes) + 1)
    middle = {code: slots * (j + 1) for j, code in enumerate(c["code"] for c in codes)}
    chapter = {c["code"]: c["chapter"] for c in codes}
    ribbon = lambda x0, x1, y0, u0, u1, y1: "M{0} {4}C{0} {6} {2} {7} {2} {5}H{3}C{3} {7} {1} {6} {1} {4}z".format(*(n(v, 1) for v in (x0, x1, u0, u1, y0, y1, y0 + 0.5 * (y1 - y0), y0 + 0.5 * (y1 - y0))))
    curve = lambda x, y0, u, y1: "M{0} {1}C{0} {4} {2} {4} {2} {3}".format(*(n(v, 1) for v in (x, y0, u, y1, (y0 + y1) / 2)))
    top, upper, lower, bottom = 60, 107, 135, 182
    members = {code: [i for i, a in enumerate(answers) if a[1] == code] for code in middle}
    sequence = [0] + [i for code in middle for i in members[code]] + [len(answers) - 1]
    cell = 1000 / len(answers)
    bands, flows = [""] * 5, [""] * 5
    share = 0.8 * slots
    for rank, i in enumerate(sequence):
        k, code, _ = answers[i]
        x0, x1, b0, b1 = left[i] + 2, left[i] + unit - 2, cell * rank + 2, cell * (rank + 1) - 2
        tone = hue[chapter[code]] if code else mix(t["paper"], t["ink"], 0.4)
        if code:
            group = members[code]
            a0 = middle[code] - share / 2 + share * group.index(i) / len(group)
            a1 = a0 + share / len(group)
            bands[k] += f'<path d="{ribbon(x0, x1, top, a0, a1, upper)}{ribbon(a0, a1, lower, b0, b1, bottom)}" fill="{tone}"/>'
            flows[k] += f'<path d="{curve((x0 + x1) / 2, top, (a0 + a1) / 2, upper)}{curve((a0 + a1) / 2, lower, (b0 + b1) / 2, bottom)}" stroke="{tone}"/>'
        else:
            bands[k] += f'<path d="{ribbon(x0, x1, top, b0, b1, bottom)}" fill="{tone}"/>'
            flows[k] += f'<path d="{curve((x0 + x1) / 2, top, (b0 + b1) / 2, bottom)}" stroke="{tone}"/>'
    slits = "".join(f"M{n(left[i] + 3, 1)} {top - 4}h{n((unit - 6) * min(1, 0.35 + answers[i][2] / 180), 1)}" for i in range(len(answers)))
    rows = "".join(f"M{n(cell * r + 3, 1)} {bottom + y}h{n((cell - 6) * w, 1)}" for r in range(len(answers)) for y, w in ((5, 1), (10, 0.92), (15, 0.35 + 0.6 * ((r * 0.618) % 1))))
    drawing = ""
    for k in range(5):
        begin, end = start + slot * k, start + slot * (k + 1)
        loop.add(f"b{k}", [(0, "opacity:.3"), (start - 0.6, "opacity:.3"), (start, "opacity:.14"), (begin, "opacity:.14"), (begin + 0.3, "opacity:.42"), (end - 0.2, "opacity:.42"), (end + 0.2, "opacity:.22"), (start + 5 * slot + 0.4, "opacity:.22"), (start + 5 * slot + 1.2, "opacity:.3"), (loop.seconds, "opacity:.3")])
        loop.add(f"f{k}", [(0, "opacity:0"), (begin, "opacity:0"), (begin + 0.3, "opacity:1"), (end - 0.2, "opacity:1"), (end + 0.2, "opacity:0"), (loop.seconds, "opacity:0")])
        drawing += f'<g class="b{k}" opacity=".3">{bands[k]}</g><g class="f{k}" opacity="0" fill="none" stroke-width="3.2" stroke-linecap="round" stroke-dasharray="0 11">{flows[k]}</g>'
    flow = "@keyframes flow{to{stroke-dashoffset:-22px}}" + "".join(f".f{k} path{{animation:flow .8s linear infinite}}" for k in range(5))
    drawing += f'<path d="{slits}" stroke="{t["ink"]}" stroke-width="2" fill="none"/><path d="{rows}" stroke="{t["ink3"]}" stroke-width="1.4" fill="none"/>'
    body = stretched(0, 0, 100, 204, 1000, drawing)
    for kind in ("wide", "mid", "narrow"):
        body += f'<g class="{kind}">'
        for k, (name, icon) in enumerate(STEPS):
            first = next(i for i, a in enumerate(answers) if a[0] == k)
            x = left[first] / 10
            sign = f'<path transform="translate(0 0)scale(.7)" d="{icon}" fill="none" stroke="{t["ink2"]}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>'
            wide = f"{sign}{note(press, name, 22, 13, 13.5, 'ink2')}"
            if kind == "wide":
                body += at(x, wide, 31) if k < 4 else right(f'<g transform="translate({n(-22 - press.sans.width(name, 13.5))} 0)">{wide}</g>', 31)
            elif kind == "mid":
                body += at(x, note(press, name, 0, 0, 13, "ink2"), 44) if k < 4 else right(note(press, name, 0, 0, 13, "ink2", "end"), 44)
            else:
                body += at(x, sign, 32)
        for j, code in enumerate(middle):
            y = 126 if kind != "narrow" else 118.5 + 12 * (j % 2)
            body += at(middle[code] / 10, note(press, code, 0, 0, {"wide": 13.5, "mid": 11, "narrow": 10}[kind], "ink", "middle"), y)
        body += "</g>"
    for kind, words in (("wide", "23 answers, the 13 disclosure requirements they belong to, and the report in the order of its index"), ("mid", "23 answers, 13 disclosure requirements and the report"), ("narrow", "23 answers, 13 requirements, one report")):
        body += f'<g class="{kind}">{note(press, words, 0, 15)}</g>'
    return image("Twenty-three answers flow through thirteen disclosure requirements into a sustainability report", body, height=204, style=SCREENS + loop.css + flow + STILL)


STRIPS = {"porism": olympiad, "portfolio-lab": growth, "vol-lab": returns, "mach": agents, "network-brain": network, "astraia": report}
