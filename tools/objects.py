"""The three objects that stand for mathematics, computer science and AI, as on andreiciubara.me:
the Hopf fibration, a Hilbert curve in three dimensions and gradient descent on a loss surface."""

import contourpy
import numpy as np

from typeset import image, mix, n, poly

BOX, MIDDLE = (280, 292), (134, 110)


def turn(p, yaw, pitch):
    """Rotates points around the vertical axis, then towards the reader."""
    x, y, z = np.moveaxis(np.asarray(p, float), -1, 0)
    x, z = np.cos(yaw) * x + np.sin(yaw) * z, np.cos(yaw) * z - np.sin(yaw) * x
    y, z = np.cos(pitch) * y + np.sin(pitch) * z, np.cos(pitch) * z - np.sin(pitch) * y
    return np.stack([x, y, z], -1)


def project(p, eye, scale):
    """Central projection: a point on the page and the depth, 1 for the nearest."""
    k = eye / (eye - p[..., 2])
    return np.stack([MIDDLE[0] + scale * k * p[..., 0], MIDDLE[1] + scale * k * p[..., 1]], -1)


def frame(press, label, name, what, body, style="") -> str:
    """The object with its caption, which grows when the image is small."""
    ink, soft = press.t["ink"], press.t["ink3"]
    caption = f'<g class="wide">{press.demi.text(name, 0, 254, 22, ink)}{press.sans.text(what, 0, 276, 16, soft)}</g>'
    caption += f'<g class="narrow">{press.demi.text(name, 0, 254, 32, ink)}{press.sans.text(what, 0, 286, 29, soft)}</g>'
    style = f"""
        .narrow{{display:none}}@media (max-width:170px){{.wide{{display:none}}.narrow{{display:inline}}.o{{stroke-width:2.2}}}}
        .o{{fill:none;stroke:{ink};stroke-width:1;stroke-linecap:round;stroke-linejoin:round}}
        .still{{display:none}}@media (prefers-reduced-motion:reduce){{.still{{display:inline}}.live{{display:none}}}}{style}"""
    return image(label, body + caption, box=BOX, style=style)


def morph(frames, seconds, begin=0, eased=False) -> str:
    """A path that passes through the given shapes, over and over."""
    ease = ""
    if eased:
        ease = f' calcMode="spline" keySplines="{";".join([".45 0 .55 1"] * (len(frames) - 1))}"'
    return f'<animate attributeName="d" dur="{n(seconds)}s" begin="{n(begin)}s" repeatCount="indefinite"{ease} values="{";".join(frames)}"/>'


def mathematics(press, data) -> str:
    """Three of the tori that the circles of the Hopf fibration fill, each circle linked with every other."""
    segments = 10

    def fibre(eta, psi, phi):
        a, b = phi, phi + psi
        x = np.stack([np.cos(eta) * np.cos(a), np.cos(eta) * np.sin(a), np.sin(eta) * np.cos(b)], -1) / (1 - np.sin(eta) * np.sin(b))[..., None] / 2.62
        return project(turn(x[..., [0, 2, 1]], 0.25, 1.05), 3.4, 114)

    def circle(eta, psi):
        phi, step, e = np.linspace(0, 2 * np.pi, segments + 1), 2 * np.pi / segments, 1e-4
        p, d = fibre(eta, psi, phi), (fibre(eta, psi, phi + e) - fibre(eta, psi, phi - e)) / (2 * e) * step / 3
        q = np.round(np.concatenate([p[:1], np.stack([p[:-1] + d[:-1], p[1:] - d[1:], p[1:]], 1).reshape(-1, 2)]), 1)
        out = f"M{n(q[0, 0], 1)} {n(q[0, 1], 1)}c"
        for k in range(segments):
            out += " ".join(f"{n(x, 1)} {n(y, 1)}" for x, y in q[3 * k + 1 : 3 * k + 4] - q[3 * k]) + " "
        return out.strip() + "z"

    live = still = ""
    for shell, count in enumerate((14, 18, 22)):
        eta, seconds = 0.34 + 0.255 * shell, 60 / count
        for k in range(count):
            frames = [circle(eta, 2 * np.pi * (k + s / 3) / count) for s in range(4)]
            live += f'<path d="{frames[0]}">{morph(frames, seconds)}</path>'
            still += f'<path d="{frames[0]}"/>'
    bold = ""
    for shell in range(3):
        eta = 0.34 + 0.255 * shell
        for k in range(2):
            frames = [circle(eta, np.pi * (k + s / 14) + 0.4 * shell) for s in range(15)]
            bold += f'<path d="{frames[0]}">{morph(frames, 30)}</path>'
    ink = press.t["ink"]
    fade = f'<linearGradient id="far" gradientUnits="userSpaceOnUse" x1="0" y1="14" x2="0" y2="200"><stop stop-color="{ink}" stop-opacity=".2"/><stop offset="1" stop-color="{ink}" stop-opacity=".78"/></linearGradient>'
    body = f'{fade}<g class="o live" style="stroke:url(#far)" stroke-width=".8">{live}<g stroke-width="1.9">{bold}</g></g><g class="o still" style="stroke:url(#far)">{still}</g>'
    return frame(press, "Mathematics: the Hopf fibration", "Mathematics", "Hopf fibration", body)


def hilbert(bits):
    """The cells of a cube of side 2 in the order of Hilbert's curve (Skilling's algorithm)."""
    out = []
    for k in range(8**bits):
        x = [0, 0, 0]
        for i in range(3 * bits):
            if k >> (3 * bits - 1 - i) & 1:
                x[i % 3] |= 1 << (bits - 1 - i // 3)
        t = x[2] >> 1
        x = [x[0] ^ t, x[1] ^ x[0], x[2] ^ x[1]]
        q = 2
        while q != 1 << bits:
            for i in (2, 1, 0):
                if x[i] & q:
                    x[0] ^= q - 1
                else:
                    t = (x[0] ^ x[i]) & (q - 1)
                    x[0] ^= t
                    x[i] ^= t
            q <<= 1
        out.append(x)
    return 2 * np.array(out) / ((1 << bits) - 1) - 1


def computer_science(press, data) -> str:
    """The curve passes through all 64 cells of a cube, each next to the one before; a signal runs along it."""
    cells, seconds, shapes, body = 0.62 * hilbert(2), 9, "", ""
    middle = (cells[1:] + cells[:-1]) / 2
    # One piece for every cell, from the middle of one edge to just past the middle of the next, with a round corner
    pieces = [np.array([cells[0], cells[0], cells[0], middle[0], middle[0]])]
    for before, here, after in zip(middle, cells[1:-1], middle[1:]):
        pieces.append(np.array([here + r * (side - here) for r, side in ((1.04, before), (0.66, before), (0, here), (0.66, after), (1.04, after))]))
    pieces.append(np.array([middle[-1], middle[-1], cells[-1], cells[-1], cells[-1]]))

    def view(piece, yaw):
        return turn(piece, 0.52 + yaw, 0.5 + 0.2 * yaw)

    # Near pieces are drawn last. Their shade follows the depth too, but smoothly along the curve
    depths = np.array([view(piece, 0)[:, 2].mean() for piece in pieces])
    apart = np.subtract.outer(np.arange(len(pieces)), np.arange(len(pieces)))
    kernel = np.exp(-((apart / 2.4) ** 2) / 2)
    shades = kernel @ depths / kernel.sum(1)
    shades = (shades - shades.min()) / np.ptp(shades)
    tones = [mix(press.t["paper"], press.t["ink"], 0.26 + 0.74 * shade) for shade in shades]

    def tube(k: int, part: str = "") -> str:
        """A piece, or the half of it before (a) or after (b) its corner, and the signal inside."""
        end = " end" if k in (0, len(pieces) - 1) else ""
        delay = n(-seconds * (1 - k / len(pieces)))
        return f'<use href="#h{k}" class="tube{end}{part}" stroke="{tones[k]}"/><use href="#h{k}" class="run{part}" style="animation-delay:{delay}s"/>'

    drawn = set()
    for k in np.argsort(depths).tolist():
        frames = []
        for yaw in (-0.28, 0, 0.28, 0, -0.28):
            q = project(view(pieces[k], yaw), 4.2, 112) - (0, 4)
            (x, y), *rest = [[n(v, 1) for v in p] for p in q]
            frames.append("M{} {}L{} {}Q{} {} {} {}L{} {}".format(x, y, *(v for p in rest for v in p)))
        shapes += f'<g id="h{k}"><path class="live" pathLength="100" d="{frames[1]}">{morph(frames, 15, eased=True)}</path><path class="still" pathLength="100" d="{frames[1]}"/></g>'
        # A wide stroke in the colour of the page parts it from what lies behind, except from its own neighbours
        body += f'<use href="#h{k}" class="gap"/>'
        body += "".join(tube(j, part) for j, part in ((k - 1, " b"), (k + 1, " a")) if j in drawn) + tube(k)
        drawn.add(k)
    paper = press.t["paper"]
    style = f"""
        .gap{{stroke:{paper};stroke-width:10}}.tube{{stroke-width:5.6}}.end{{stroke-linecap:round}}
        .a{{stroke-dasharray:50 100}}.b{{stroke-dasharray:0 50 50 100}}
        .run{{stroke:{paper};stroke-width:2.2;opacity:0;animation:run {seconds}s linear infinite}}
        @keyframes run{{0%,3%{{opacity:1}}14%,100%{{opacity:0}}}}
        @media (prefers-reduced-motion:reduce){{.run{{animation:none}}}}"""
    return frame(press, "Computer science: a Hilbert curve", "Computer science", "Hilbert curve", f'<defs>{shapes}</defs><g fill="none" stroke-linejoin="round">{body}</g>', style)


# Hills (a > 0) and valleys of the landscape: x, y, a, sharpness
HILLS = [(-0.42, 0.3, 0.62, 7), (0.36, -0.2, -0.7, 7), (0.5, 0.52, 0.5, 11), (-0.38, -0.48, -0.52, 10), (0.02, 0.74, -0.3, 14), (-0.8, -0.08, 0.3, 14), (0.72, -0.62, 0.34, 10), (0.02, 0.04, 0.16, 16)]


def height(x, y):
    return sum((a * np.exp(-k * ((x - u) ** 2 + (y - v) ** 2)) for u, v, a, k in HILLS), 0.22 * (x * x + y * y)) + 0.03 * np.cos(11 * x) * np.cos(10 * y)


def descents(count):
    """Momentum descent from points on the hillsides, ever closer to each other until there are enough."""
    paths, k, e = [], 0, 1e-3
    while len(paths) < count:
        angle, r = k * 2.39996, 0.3 + 0.64 * (k * 0.618 % 1)
        x, y = r * np.cos(angle), r * np.sin(angle)
        k += 1
        if height(x, y) < 0.02 or any(np.hypot(p[0][0] - x, p[0][1] - y) < 0.2 * 0.999**k for p in paths):
            continue
        u = v = 0
        path = [(x, y)]
        for _ in range(420):
            u = 0.86 * u - 0.0016 * (height(x + e, y) - height(x - e, y)) / (2 * e)
            v = 0.86 * v - 0.0016 * (height(x, y + e) - height(x, y - e)) / (2 * e)
            x, y = x + u, y + v
            path.append((x, y))
        path = np.array(path)
        if np.hypot(*np.diff(path, axis=0).T).sum() < 0.32 or np.hypot(*path.T).max() > 0.96:
            continue
        paths.append(path)
    return paths


def ai(press, data) -> str:
    """Level curves of a loss surface; ten runs of gradient descent look for its lowest points."""
    yaw, pitch, eye, scale = 0.55, 1.0, 3.4, 124
    place = lambda x, y, lift=0: turn(np.stack([x, 0.04 - (height(x, y) + lift) * 0.6, y], -1), yaw, pitch)
    side = np.linspace(-1, 1, 161)
    X, Y = np.meshgrid(side, side)
    inside = np.ma.masked_where(np.hypot(X, Y) > 0.985, height(X, Y))
    curves, body = contourpy.contour_generator(X, Y, inside), ""
    for k, level in enumerate(np.arange(-0.66, 0.9, 1 / 26)):
        for line in curves.lines(level):
            if len(line) < 6:
                continue
            line = line[:: max(1, round(len(line) / max(14, len(line) / 3.2)))].tolist() + [line[-1].tolist()]
            q = place(*np.array(line).T)
            depth = np.clip((q[:, 2].mean() + 1.1) / 2.1, 0, 1)
            shade = (0.16 + 0.5 * depth) * (1.45 if k % 4 == 0 else 1)
            body += f'<path opacity="{n(min(shade, 1))}" d="{poly(project(q, eye, scale))}"/>'
    runs = ""
    for k, path in enumerate(descents(10)):
        page = project(place(*path.T, lift=0.02), eye, scale)
        far = np.concatenate([[0], np.hypot(*np.diff(page, axis=0).T).cumsum()])
        even = np.stack([np.interp(np.linspace(0, far[-1], 30), far, page[:, i]) for i in (0, 1)], -1)
        runs += f'<g style="--l:{n(far[-1] + 1, 0)}px;--d:{n(-0.73 * k)}s"><path class="run" d="{poly(even)}"/><path class="ball" d="{poly(even)}"/></g>'
    style = """
        .run{stroke-width:1.9;stroke-dasharray:var(--l) 999px;animation:run 7.3s cubic-bezier(.2,.5,.4,1) var(--d) infinite}
        .ball{stroke-width:6.5;stroke-dasharray:0 999px;animation:ball 7.3s cubic-bezier(.2,.5,.4,1) var(--d) infinite}
        @keyframes run{0%{stroke-dashoffset:var(--l);opacity:1}70%,84%{stroke-dashoffset:0;opacity:1}96%,100%{stroke-dashoffset:0;opacity:0}}
        @keyframes ball{0%{stroke-dashoffset:0;opacity:1}70%,84%{stroke-dashoffset:calc(1px - var(--l));opacity:1}96%,100%{stroke-dashoffset:calc(1px - var(--l));opacity:0}}
        @media (prefers-reduced-motion:reduce){.run,.ball{animation:none}.ball{stroke-dashoffset:calc(1px - var(--l))}}"""
    rim = '<radialGradient id="rim"><stop offset=".72" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
    rim += f'<mask id="soft"><ellipse cx="{MIDDLE[0]}" cy="{MIDDLE[1]}" rx="{scale * 1.07}" ry="{scale * 0.93}" fill="url(#rim)"/></mask>'
    return frame(press, "AI: gradient descent", "AI", "Gradient descent", f'<defs>{rim}</defs><g class="o"><g mask="url(#soft)">{body}</g>{runs}</g>', style)


OBJECTS = {"mathematics": mathematics, "computer-science": computer_science, "ai": ai}
