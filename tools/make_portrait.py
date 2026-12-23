"""Draw a portrait out of mathematical symbols.

Usage:
    pip install "rembg[cpu,cli]" mediapipe opencv-python-headless numba matplotlib
    rembg i -m isnet-general-use photo.jpg cutout.png    # the photo without its background
    python make_portrait.py photo.jpg cutout.png ../assets

Writes portrait-light.svg and portrait-dark.svg. There is no photograph in them: every mark is a
symbol or a formula in Computer Modern (LaTeX's default font), and each has one shade of grey.

How it works:
    tone    The photo becomes a target: how much ink each point needs. In the dark version the
            ink is light.
    size    Symbols are tiny at the eyes, small at the nose and mouth, and grow from there.
    place   Large sizes go first. A symbol stays where it touches no other and all of its ink
            falls on a single tone, so the gaps between symbols draw the edges of the face.
            Integral signs follow the strands of the hair.
    shade   The greys are corrected until the blurred drawing matches the blurred target.
"""

import math
import sys
import urllib.request
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import matplotlib
import numba
import numpy as np
from matplotlib.path import Path as Outline
from matplotlib.textpath import TextPath

matplotlib.rcParams["mathtext.fontset"] = "cm"

WIDTH, HEIGHT = 394, 311  # size on the page; every length below is in these pixels
FOOT = 8  # empty strip below the picture: on a phone the text follows right under it
TRIM = 7, 14  # empty margins that are cut off at the left and at the right
Q = 6  # canvas pixels per page pixel while drawing
SHAPE = (HEIGHT * Q, WIDTH * Q)
CROP = (-1.402, -0.674, 2.971)  # left, top and width of the picture, in widths of the face
INK = {"light": "#191919", "dark": "#f5f5f5"}
PAPER = {"light": "#ffffff", "dark": "#0d1117"}  # only shown when the file is opened on its own
TITLE = "Portrait of Andrei Vasile Ciubara drawn with mathematical symbols"

# Formulas for the jacket. The first five come from the projects on the profile: GARCH (vol-lab),
# Markowitz (portfolio-lab), the law of sines and inscribed angles (porism) and betweenness
# (Network Brain). Attention and Black-Scholes stand for AI and finance.
MINE = [
    r"\sigma_t^2=\omega+\alpha r_{t-1}^2+\beta\sigma_{t-1}^2",
    r"w\propto\Sigma^{-1}\mu",
    r"a=2R\,\sin A",
    r"\angle ABC=\angle ADC",
    r"C_B(v)=\sum\sigma_{st}(v)/\sigma_{st}",
    r"\mathrm{softmax}(QK^T/\sqrt{d})V",
    r"C=S\Phi(d_1)-Ke^{-rT}\Phi(d_2)",
]
CLASSICS = [
    r"dS=\mu S\,dt+\sigma S\,dW",
    r"\mathrm{\mathbb{E}}[X_t|\mathcal{F}_s]=X_s",
    r"e^{i\pi}+1=0",
    r"\int_M d\omega=\int_{\partial M}\omega",
    r"\int_M K\,dA=2\pi\chi(M)",
    r"\zeta(s)=\sum_n n^{-s}",
    r"\pi_1(S^1)\cong\mathrm{\mathbb{Z}}",
    r"V-E+F=2",
    r"\partial_t u=\nabla^2u",
    r"i\hbar\,\partial_t\psi=\hat{H}\psi",
    r"\det(A-\lambda I)=0",
    r"\|x+y\|\leq\|x\|+\|y\|",
    r"\aleph_0<2^{\aleph_0}",
    r"\theta\leftarrow\theta-\eta\nabla\mathcal{L}(\theta)",
    r"O(n\log n)",
    r"x^n+y^n\neq z^n",
    r"\oint\,f(z)\,dz=0",
    r"H^2(X;\mathrm{\mathbb{Z}})",
    r"\mathrm{P}=\mathrm{NP}\,?",
]
LARGE = r"""
    \sum \prod \coprod \partial \nabla \infty \aleph \iint \bigoplus \bigotimes \oplus \otimes
    \mathrm{\mathbb{R}} \mathrm{\mathbb{C}} \mathrm{\mathbb{Z}} \mathrm{\mathbb{Q}}
    \mathrm{\mathbb{N}} \mathrm{\mathbb{E}} \mathrm{\mathbb{P}} \mathcal{L} \mathcal{H} \mathcal{F}
    \mathcal{O} \mathfrak{g} \mathfrak{S}_n \wp \hbar \Re \forall \exists \emptyset \cong \bowtie
    \alpha \beta \gamma \delta \zeta \eta \theta \lambda \mu \xi \pi \rho \varphi \psi
    \Gamma \Delta \Theta \Lambda \Sigma \Phi \Psi \Omega
    \sqrt{x} dx e^{i\pi} x^2 \lambda_i \pi_1 S^1 L^2 \nabla^2 H^n g_{ij} \partial_\mu \aleph_0 2\pi
    \sigma^2 \chi^2 \omega^2 \ell^2 \hat{f} \bar{z} a_{ij} A^T W_t f' n! \Delta u \nabla f \log
    T_pM \gamma^\mu \beta_1 \theta_t \varepsilon_n |\psi\rangle \langle\varphi| \hat{H}
    \oint_\gamma \sum_n \Gamma(z)
""".split()
THIN = r"\int \oint \int \oint \zeta \xi".split()  # these fit anywhere, so they come second
FINE = r"""
    \sum \prod \partial \nabla \infty \aleph \oplus \otimes \odot \equiv \cong \neq \leq \geq \in
    \subset \cup \cap \forall \exists \alpha \beta \gamma \delta \varepsilon \zeta \eta \theta
    \kappa \lambda \mu \xi \pi \rho \sigma \tau \varphi \chi \psi \omega \Gamma \Delta \Theta
    \Lambda \Xi \Pi \Sigma \Phi \Psi \Omega \times \pm \perp \propto
""".split()
FILL = r"\int \in \equiv \approx \sim \partial \tau \epsilon \pi \cap \cup \times \pm \int".split()

# MediaPipe's models, and the points of its face mesh that outline each feature.
MODELS = "https://storage.googleapis.com/mediapipe-models/"
FACE_MODEL = "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
REGION_MODEL = "image_segmenter/selfie_multiclass_256x256/float32/latest/"
REGION_MODEL += "selfie_multiclass_256x256.tflite"
EYES = [
    [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246],
    [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466],
]
BROWS = [
    [70, 63, 105, 66, 107, 55, 65, 52, 53, 46],
    [300, 293, 334, 296, 336, 285, 295, 282, 283, 276],
]
LIPS = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375]
LIPS += [291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
NOSE = [48, 64, 98, 97, 2, 326, 327, 294, 278, 344, 1, 115]
FOREHEAD, CHIN, EYE_CORNER = 10, 152, 33


# ---------------------------------------------------------------------------------------- images


def blur(image, sigma):
    """Gaussian blur; sigma in page pixels."""
    return cv2.GaussianBlur(image.astype(np.float32), (0, 0), sigma * Q)


def smooth(image, radius, eps):
    """Guided filter: smooths texture and keeps edges."""
    size = (2 * int(radius * Q) + 1,) * 2
    mean = cv2.blur(image, size)
    variance = cv2.blur(image * image, size) - mean * mean
    gain = variance / (variance + eps)
    return cv2.blur(gain, size) * image + cv2.blur(mean - gain * mean, size)


def distance(mask):
    """Distance of every point from the mask, in page pixels."""
    return cv2.distanceTransform((~mask).astype(np.uint8), cv2.DIST_L2, 5) / Q


def erode(mask, size):
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(size * Q) | 1,) * 2)
    return cv2.erode(mask.astype(np.uint8), kernel) > 0


def flow(image, sigma):
    """Direction in which the image changes least: along the strands of hair."""
    image = cv2.GaussianBlur(image.astype(np.float64), (0, 0), 1.5)
    dx, dy = cv2.Sobel(image, cv2.CV_64F, 1, 0), cv2.Sobel(image, cv2.CV_64F, 0, 1)
    xx, xy, yy = (cv2.GaussianBlur(p, (0, 0), sigma * Q) for p in (dx * dx, dx * dy, dy * dy))
    return 0.5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2


class Photo:
    """The photograph, cropped around the face and divided into regions."""

    def __init__(self, photo: str, cutout: str):
        mesh, regions = self._analyse(photo)
        left, right = mesh[:, 0].min(), mesh[:, 0].max()
        face = right - left
        scale = WIDTH * Q / (CROP[2] * face)
        origin = np.array([(left + right) / 2 + CROP[0] * face, mesh[:, 1].min() + CROP[1] * face])
        self.mesh = (mesh - origin) * scale
        move = np.float32([[scale, 0, -origin[0] * scale], [0, scale, -origin[1] * scale]])

        def crop(image):
            size, mode = SHAPE[::-1], cv2.BORDER_REPLICATE
            image = np.float32(image)
            image = cv2.warpAffine(image, move, size, flags=cv2.INTER_CUBIC, borderMode=mode)
            return np.clip(image, 0, 1)

        colour = crop(cv2.imread(photo) / 255)
        raw = cv2.cvtColor(colour, cv2.COLOR_BGR2LAB)[..., 0] / 100
        self.alpha = crop(cv2.imread(cutout, cv2.IMREAD_UNCHANGED)[..., 3] / 255)
        self.inside = self.alpha > 0.5
        hair, body, skin, cloth = (crop(regions[i]) for i in (1, 2, 3, 4))
        self.skin, self.cloth = blur(np.maximum(skin, body), 0.53), blur(cloth, 0.53)
        hair_weight = blur(hair, 0.8)

        self.eyes = np.minimum(*(self._from(points) for points in EYES))
        self.brows = np.minimum(*(self._from(points) for points in BROWS))
        self.mouth = np.minimum(self._from(LIPS), self._from(NOSE))
        self.row = np.mgrid[: SHAPE[0], : SHAPE[1]][0]

        light = self._without_background(raw)
        near = np.clip(1.5 - np.minimum.reduce([self.eyes, self.brows, self.mouth]) / 5, 0, 1)
        even = cv2.medianBlur((light * 255).astype(np.uint8), 27).astype(np.float32) / 255
        even_weight = (1 - near) * np.clip(self.skin * 1.4 - 0.4, 0, 1)
        self.light = light * (1 - even_weight) + blur(even, 0.8) * even_weight
        self.base = smooth(self.light, 16, 0.02)
        self.coarse = self.light - self.base
        self.fine = self.light - smooth(self.light, 3.7, 0.002)

        self.shirt = np.clip((self.base - 0.35) / 0.25, 0, 1) * self.cloth
        self.jacket = np.clip(self.cloth - self.shirt, 0, 1)
        self.hair = self._hair(raw, hair_weight)
        self.hair_weight = hair_weight
        self.hair_light = self._hair_light()
        pin = (self.jacket > 0.5) & (raw > 0.45) & (distance(~self.inside) > 6)
        self.pin = distance(pin) < 2 if pin.any() else pin  # a lapel pin would be a stray dot

    @staticmethod
    def _analyse(photo):
        """Face mesh and region probabilities (background, hair, body, face, clothes, other)."""
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        cache = Path.home() / ".cache" / "portrait-models"
        cache.mkdir(parents=True, exist_ok=True)

        def options(model):
            path = cache / Path(model).name
            if not path.exists():
                urllib.request.urlretrieve(MODELS + model, path)
            return BaseOptions(model_asset_path=str(path))

        image = mp.Image.create_from_file(photo)
        setup = vision.FaceLandmarkerOptions(base_options=options(FACE_MODEL), num_faces=1)
        with vision.FaceLandmarker.create_from_options(setup) as finder:
            mesh = finder.detect(image).face_landmarks[0]
        setup = vision.ImageSegmenterOptions(
            base_options=options(REGION_MODEL), output_confidence_masks=True
        )
        with vision.ImageSegmenter.create_from_options(setup) as segmenter:
            masks = segmenter.segment(image).confidence_masks
        mesh = np.array([[p.x * image.width, p.y * image.height] for p in mesh])
        return mesh, [m.numpy_view().squeeze().copy() for m in masks]

    def _from(self, points):
        """Distance from the hull of some points of the face mesh."""
        hull = np.zeros(SHAPE, np.uint8)
        cv2.fillConvexPoly(hull, cv2.convexHull(self.mesh[points].astype(np.int32)), 1)
        return distance(hull > 0)

    def _without_background(self, light):
        """Replace the outermost rim, where the wall shines through, by what lies just inside."""
        core = erode(self.alpha > 0.985, 1.9)
        weight = blur(core, 2.4)
        fill = blur(light * core, 2.4) / (weight + 1e-4)
        fill = np.where(weight < 0.02, light[core & (self.row < self.mesh[CHIN, 1])].mean(), fill)
        rim = np.clip(distance(core) / 1.07, 0, 1)
        return (light * (1 - rim) + fill * rim).astype(np.float32)

    def _hair(self, raw, weight):
        above = self.row < self.mesh[EYE_CORNER, 1]
        hair = (weight > 0.5) | (self.inside & (self.skin < 0.3) & (self.cloth < 0.3) & above)
        bright = (raw > 0.5) & (distance(hair) < 3) & (self.alpha > 0.98)
        wisps = (distance(hair) < 7) & (blur(raw, 0.4) < 0.36) & (self.brows > 4)
        wisps &= self.row < min(self.mesh[FOREHEAD, 1] + 40 * Q, self.mesh[EYE_CORNER, 1] - 14 * Q)
        return hair & ~bright | wisps

    def _hair_light(self):
        core = erode(self.hair & (self.alpha > 0.985), 3)
        weight = blur(core, 5)
        fill = blur(self.light * core, 5) / (weight + 1e-4)
        fill = np.where(weight < 0.02, np.median(self.light[core]), fill)
        rim = np.clip(distance(core) / 2.5, 0, 1)
        return np.minimum(self.light * (1 - rim) + fill * rim, fill * 1.6).astype(np.float32)

    def ink(self, theme):
        """How much ink each point needs, from 0 to 1: contrast is set region by region."""
        light, base, coarse, fine = self.light, self.base, self.coarse, self.fine
        strand = self.hair_light
        strand_fine = strand - smooth(strand, 3.7, 0.002)
        steps = [0, 0.30, 0.42, 0.50, 0.56, 0.62, 0.68, 0.75, 0.80]
        if theme == "dark":
            values = [0.04, 0.18, 0.30, 0.44, 0.60, 0.78, 0.94, 1, 1]
            skin = np.interp(base, steps, values) + 1.7 * coarse + 1.1 * fine
            hair = 0.10 + 1.3 * (strand - 0.05) + 1.4 * strand_fine
            jacket = 0.22 + (base - 0.1) + 3.2 * coarse + 2.2 * fine
            shirt = 0.90 + 1.8 * (light - 0.90) + 1.8 * fine
        else:
            values = [0, 0.28, 0.44, 0.56, 0.66, 0.74, 0.82, 0.867, 0.90]
            skin = 1 - (np.interp(base, steps, values) + 1.6 * coarse + fine)
            hair = 1 - (1.5 * (strand - 0.05) + 1.2 * strand_fine)
            jacket = 1 - (0.10 + 1.2 * (base - 0.1) + 3.0 * coarse + 2.5 * fine)
            shirt = 1 - (0.84 + 1.7 * (light - 0.90) + 1.8 * fine)
        total = self.skin + self.cloth + self.hair_weight + 1e-6
        ink = self.skin * skin + self.jacket * jacket + self.shirt * shirt + self.hair_weight * hair
        ink = np.where(self.hair, hair * np.clip((self.alpha - 0.35) / 0.5, 0, 1), ink / total)
        ink = np.clip(ink, 0.03, 1)
        if self.pin.any():
            patched = cv2.inpaint(
                (ink * 255).astype(np.uint8), self.pin.astype(np.uint8), 5, cv2.INPAINT_TELEA
            )
            ink = np.where(self.pin, patched / 255, ink)
        return (ink * self.inside).astype(np.float32)


# --------------------------------------------------------------------------------------- symbols


class Glyph:
    """Outline of a symbol or formula: longer side 1, centred on the origin, y pointing down."""

    def __init__(self, tex=None, segments=None, polygons=None):
        if tex:
            path = TextPath((0, 0), f"${tex}$", size=100)
            polygons = [p for p in path.to_polygons(closed_only=True) if len(p) > 2]
            segments = [(v.reshape(-1, 2), c) for v, c in path.iter_segments(simplify=False)]
        points = np.vstack(polygons)
        low, high = points.min(0), points.max(0)
        flip = [1, -1] if tex else [1, 1]
        size = (high - low).max() if tex else 1

        def fit(points):
            return (points - (low + high) / 2) / size * flip

        self.polygons = [fit(p) for p in polygons]
        self.segments = [(fit(v), code) for v, code in segments]
        self.aspect = (high - low) / (high - low).max()

    def _mapped(self, matrix):
        return Glyph(
            segments=[(v @ matrix, code) for v, code in self.segments],
            polygons=[p @ matrix for p in self.polygons],
        )

    def strand(self, width):
        """The symbol laid along the x axis, `width` times as wide and with length 1."""
        mask = self.mask(60, 0.01)
        r = mask.shape[0] // 2
        y, x = np.mgrid[-r : r + 1, -r : r + 1]
        axis = 0.5 * math.atan2(
            2 * (mask * x * y).sum(), (mask * x * x).sum() - (mask * y * y).sum()
        )
        flat = self.turned(-axis)
        length = np.ptp(np.vstack(flat.polygons)[:, 0])
        return flat._mapped(np.diag([1, width]) / length)

    def turned(self, angle):
        c, s = math.cos(angle), math.sin(angle)
        return self._mapped(np.array([[c, s], [-s, c]]))

    def mask(self, size, bold):
        """Coverage of the canvas pixels around the centre; size and bold in canvas pixels."""
        detail = 4 if size > 24 else 6
        r = math.ceil(np.abs(np.vstack(self.polygons)).max() * size + bold * size + 1)
        side = 2 * r + 1
        image = np.zeros((side * detail,) * 2, np.uint8)
        points = [
            np.round((p * size + r + 0.5) * detail * 16).astype(np.int32) for p in self.polygons
        ]
        cv2.fillPoly(image, points, 255, cv2.LINE_8, 4)
        if bold:
            thickness = max(1, round(2 * bold * size * detail))
            cv2.polylines(image, points, True, 255, thickness, cv2.LINE_8, 4)
        return cv2.resize(image, (side, side), interpolation=cv2.INTER_AREA) / np.float32(255)

    def svg(self):
        """Path data in thousandths of the longer side, with relative coordinates."""
        letters = {Outline.LINETO: "l", Outline.CURVE3: "q", Outline.CURVE4: "c"}
        data, here, start = [], np.zeros(2, int), np.zeros(2, int)
        for vertices, code in self.segments:
            points = np.round(vertices * 1000).astype(int)
            if code == Outline.CLOSEPOLY:
                data.append("z")
                here = start
                continue
            if code == Outline.MOVETO:
                letter, start = "m" if data else "M", points[0]
            else:
                letter = letters[code]
            numbers = [str(n) for n in (points - here).ravel()]
            data.append(
                letter + numbers[0] + "".join(n if n[0] == "-" else " " + n for n in numbers[1:])
            )
            here = points[-1]
        return "".join(data)


@numba.njit
def _place(taken, closed, ink, spots, family, first, start, ys, xs, wide, wy, wx, tol, tries, seed):
    """Try a few glyphs at every spot. Keep the first that is free and lies on a single tone."""
    np.random.seed(seed)
    height, width = taken.shape
    placed = np.zeros((len(spots), 3), np.int64)
    count = 0
    for k in range(len(spots)):
        cy, cx = spots[k]
        low, high = first[family[k]], first[family[k] + 1]
        for _ in range(min(tries, 4 * (high - low))):
            g = np.random.randint(low, high)
            total, squares, free = 0.0, 0.0, True
            for i in range(start[g], start[g + 1]):
                y, x = cy + ys[i], cx + xs[i]
                if not (0 <= y < height and 0 <= x < width) or taken[y, x] or closed[y, x]:
                    free = False
                    break
                total += ink[y, x]
                squares += ink[y, x] ** 2
            n = start[g + 1] - start[g]
            if not free or squares / n - (total / n) ** 2 > tol[cy, cx] ** 2:
                continue
            for i in range(wide[g], wide[g + 1]):
                y, x = cy + wy[i], cx + wx[i]
                if 0 <= y < height and 0 <= x < width:
                    taken[y, x] = True
            placed[count] = cy, cx, g
            count += 1
            break
    return placed[:count]


def _pixels(masks):
    """The covered pixels of many masks as flat arrays, shuffled so that collisions show early."""
    start, ys, xs = [0], [], []
    for mask in masks:
        y, x = np.nonzero(mask > 0.4)
        order = np.random.default_rng(0).permutation(len(y))
        ys.append(y[order] - mask.shape[0] // 2)
        xs.append(x[order] - mask.shape[0] // 2)
        start.append(start[-1] + len(y))
    return np.array(start), np.concatenate(ys), np.concatenate(xs)


class Sheet:
    """Symbols that do not overlap each other. A drawing is a pile of sheets."""

    def __init__(self, ink, inside, rng):
        self.ink, self.inside, self.rng = ink, inside, rng
        self.taken = np.zeros(SHAPE, bool)
        self.items = []  # y, x, size, glyph, bold, weight

    def add(self, size, glyphs, where, tol, bold, gap, tries=24, rounds=2, turn=None, limit=None):
        """Fill `where` with glyphs of one size. `turn` picks the family of glyphs at each point."""
        families = glyphs if turn is not None else [glyphs]
        flat = [g for family in families for g in family]
        first = np.cumsum([0] + [len(family) for family in families])
        pixels = round(size * Q, 1)
        masks = [g.mask(pixels, bold) for g in flat]
        margin = max(0, round(gap * Q))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1,) * 2)
        wide = _pixels([cv2.dilate(np.pad(m, margin + 1), kernel) for m in masks])
        closed = ~(self.inside & where)
        step = max(1, int(pixels * 0.1))
        y, x = (axis.ravel() for axis in np.mgrid[: SHAPE[0] : step, : SHAPE[1] : step])
        spots = np.stack([y, x], 1)[~closed[y, x]]
        tol = np.broadcast_to(np.float32(tol), SHAPE)
        placed = 0
        for _ in range(rounds):
            spots = spots[self.rng.permutation(len(spots))]
            family = np.zeros(len(spots), np.int64) if turn is None else turn[tuple(spots.T)]
            taken = self.taken if limit is None else self.taken.copy()
            seed = int(self.rng.integers(1 << 30))
            found = _place(
                taken,
                closed,
                self.ink,
                spots,
                family,
                first,
                *_pixels(masks),
                *wide,
                tol,
                tries,
                seed,
            )[:limit]
            if limit is not None and len(found):  # one copy only: keep the box around it free
                cy, cx, g = found[0]
                box = []
                for centre, offsets in zip((cy, cx), np.nonzero(masks[g] > 0.4), strict=True):
                    corner = centre - masks[g].shape[0] // 2 - margin
                    end = corner + offsets.max() + 2 * margin + 1
                    box.append(slice(max(0, corner + offsets.min()), end))
                self.taken[tuple(box)] = True
            self.items += [(y, x, pixels, flat[g], bold, 1.0) for y, x, g in found.tolist()]
            placed += len(found)
            if len(found) < 3:
                break
        return placed

    def weigh(self, since, weight):
        """Set how strongly the items from number `since` on are drawn, from a map or a number."""
        weight = np.broadcast_to(weight, SHAPE)
        self.items[since:] = [(*i[:5], float(weight[i[0], i[1]])) for i in self.items[since:]]


def boxes(items):
    """Slices of the canvas and mask of every item."""
    masks, found = {}, []
    for y, x, size, glyph, bold, _ in items:
        key = (id(glyph), size, bold)
        if key not in masks:
            masks[key] = glyph.mask(size, bold)
        mask = masks[key]
        r = mask.shape[0] // 2
        top, left = max(0, y - r), max(0, x - r)
        part = mask[top - y + r : SHAPE[0] - y + r, left - x + r : SHAPE[1] - x + r]
        found.append((np.s_[top : top + part.shape[0], left : left + part.shape[1]], part))
    return found


# --------------------------------------------------------------------------------------- drawing


def compose(photo, ink, theme, seed=6):
    """Pile up the sheets, from the bottom one to the top one."""
    rng = np.random.default_rng(seed)
    dark = theme == "dark"
    ink = blur(ink, 0.22)
    turns = 32
    integral = Glyph(r"\int")
    strands = {
        w: [[integral.strand(w).turned(k * np.pi / turns)] for k in range(turns)]
        for w in (0.6, 0.7, 0.85)
    }
    large, thin = [Glyph(t) for t in LARGE], [Glyph(t) for t in LARGE + THIN]
    fine, fill = [Glyph(t) for t in FINE], [Glyph(t) for t in FILL]

    def direction(image, sigma):
        return np.round(flow(image, sigma) % np.pi / np.pi * turns).astype(int) % turns

    def sheet():
        return Sheet(ink, photo.inside, rng)

    eyes, mouth, hair = photo.eyes, photo.mouth, photo.hair
    features = np.minimum(eyes, mouth)
    brow = (photo.brows < 0.6) & ~hair

    # Below: a dim sheet of fine symbols, so that no gap between the others is empty. White paper
    # needs it only under the darkest features and, like a woven fabric, under the jacket.
    under = sheet()
    cloth = photo.jacket > 0.4
    if dark:
        where, sizes, strength = ~hair & ~cloth & (eyes >= 3), (2.8, 2.1, 1.6), 0.45
    else:
        where = ((photo.brows < 0.8) | (features < 2) & (ink > 0.5) | cloth) & ~hair
        sizes, strength = (2.2, 1.7), np.where(cloth, 0.3, 0.6)
    for size in sizes:
        under.add(size, fine, where, 0.07, 0.05, 0, tries=12)
    under.weigh(0, strength)

    # Hair: two dense sheets of short strands, then two of long ones that follow the hair.
    along, along_smooth = direction(photo.light, 2.9), direction(photo.hair_light, 4.2)
    angle = 2 * flow(photo.hair_light, 4.2)
    bend = sum(np.abs(d) for f in (np.cos(angle), np.sin(angle)) for d in np.gradient(f))
    bend = blur(bend, 1.5) * Q
    hair_a, hair_b, hair_c, hair_d = (sheet() for _ in range(4))
    for size in (5, 3.8, 3):
        hair_a.add(size, strands[0.6], hair, 0.2, 0.03, 0, turn=along)
    hair_a.add(2.2, fine, hair, 0.3, 0.06, 0, tries=10)
    hair_a.add(1.7, fill, hair, 0.5, 0.07, 0, tries=10, rounds=1)
    hair_a.weigh(0, 0.6)
    for size in (7, 5, 3.6):
        hair_b.add(size, strands[0.6], hair, 0.2, 0.03, 0, turn=along)
    hair_b.weigh(0, 0.75)
    for size in (24, 19, 15, 12, 9.5, 7):
        straight = bend <= (0.35 if size > 16 else 0.6 if size > 11 else 9)
        tol = 0.10 if size > 12 else 0.13 if size > 7 else 0.2
        turn = along_smooth if size > 8 else along
        thick = 1 if size > 12 else 1.6
        where = hair & straight
        hair_c.add(size, strands[0.6], where, tol, 0.008 * thick, 0.4, turn=turn)
        if size > 9:
            hair_d.add(size, strands[0.85], where, tol, 0.010 * thick, 1.0, turn=turn)
    hair_d.weigh(0, 1.25)

    # On top: formulas on the jacket, integral signs for the brows, large symbols on the plain
    # parts, then finer and finer ones towards the eyes and in the gaps.
    top = Sheet(ink, photo.inside, np.random.default_rng(12))  # this seed seats every formula
    used, seats = formulas(top, photo, 0.0032 if dark else 0.0045)
    top.rng = rng
    for size in (5, 4, 3.2, 2.6):
        top.add(size, strands[0.7], brow, 0.09, 0.03, 0.15, turn=direction(photo.light, 1))

    widest = np.where(photo.skin > 0.5, 8.5 if dark else 7.4, np.where(cloth, 17, 10))
    widest = widest + 3 * ((photo.skin > 0.5) & (photo.row > photo.mesh[CHIN, 1] + 6 * Q))
    slope = 0.38 if dark else 0.34
    largest = np.minimum.reduce(
        [1.9 + slope * eyes, 2.2 + slope * photo.brows, 2.9 + slope * mouth, widest]
    )
    tol = np.where(photo.jacket > 0.5, 0.10, 0.05)
    for size in (16, 12.5, 10, 8, 6.4, 5.4, 4.6, 4.0):
        where = ~hair & ~brow & (largest >= size)
        bold = 0.012 if size > 10 else 0.018 if size > 7 else 0.03
        gap = 0.8 + 0.25 * (size > 10) - 0.3 * (size < 7) - 0.1 * (size < 5)
        top.add(size, large, where, tol, bold, gap)
        top.add(size, thin, where, tol, bold, gap, tries=8, rounds=1)

    big = np.zeros(SHAPE, np.float32)
    for area, mask in boxes(top.items):
        np.maximum(big[area], mask, out=big[area])
    crowded = np.clip(blur(big, 3.5) / 0.16, 0, 1)  # near large symbols the small ones are dimmer
    since = len(top.items)
    plain = ~hair & (eyes >= 1.2)
    for size, bold, tol in (
        (3.4, 0.045, 0.05),
        (2.8, 0.05, 0.05),
        (2.3, 0.055, 0.055),
        (1.9, 0.06, 0.06),
    ):
        where = plain & (largest >= size)
        if size < 3:
            edge = (eyes <= 4) | (photo.brows <= 2)
            top.add(size, fine, where & edge & (ink > 0.55), tol, bold + 0.03, 0)
        loose = np.where(photo.jacket > 0.5, max(tol, 0.15), tol)
        top.add(size, fine, where, loose, bold, 0.2 * (size > 3))
    at_eyes = (eyes <= 2.2) & ~hair
    for size in (1.9, 1.6, 1.25):
        top.add(size, fine, at_eyes, 0.06, 0.085, 0, tries=30)
    top.add(1.25, fill, at_eyes, 0.10, 0.09, 0, tries=20)
    top.add(1.8, fill, plain, 0.14, 0.07, 0, tries=20)
    top.add(1.45, fine, (features <= 3) & ~hair, 0.10, 0.075, 0, tries=20)
    top.weigh(since, np.where(features < 1, 1, 1 - 0.22 * crowded))
    return [under, hair_a, hair_b, hair_c, hair_d, top], used, seats


def formulas(sheet, photo, bold, sizes=(58, 50, 44, 38, 27, 23, 20), room=1.3):
    """Seat the formulas on the jacket, each as large as fits, then small copies in what is left."""
    glyphs = {tex: Glyph(tex) for tex in MINE + CLASSICS}
    plan = [(tex, sizes, 1) for tex in MINE]
    plan += [(tex, sizes[4:], 1) for tex in CLASSICS]
    plan += [(tex, sizes[5:], 2) for tex in sheet.rng.permutation(CLASSICS)]
    row, column = np.mgrid[: SHAPE[0], : SHAPE[1]]
    seats = defaultdict(list)
    for tex, widths, copies in plan:
        where = photo.jacket > 0.6
        for y, x in seats[tex]:
            where = where & (np.hypot(row - y, column - x) > 110 * Q)
        for width in widths:
            if len(seats[tex]) == copies:
                break
            if width * glyphs[tex].aspect[1] < 11.5:
                style = {"tol": 0.13, "bold": bold * (1 if width > 34 else 1.4), "gap": room}
                if sheet.add(width, [glyphs[tex]], where, **style, tries=1, rounds=1, limit=1):
                    seats[tex].append(sheet.items[-1][:2])
    return {id(glyphs[tex]) for tex in seats if seats[tex]}, seats


def shade(sheets, photo, ink, theme, formula_ids):
    """One opacity per symbol, corrected until the blurred drawing matches the blurred target."""
    items = [item for sheet in sheets for item in sheet.items]
    found = boxes(items)
    tone = blur(ink, 0.22)
    wanted = np.array([(tone[area] * mask).sum() / mask.sum() for area, mask in found])
    wanted *= [item[5] for item in items]
    ys, xs = np.array([item[:2] for item in items]).T
    formula = np.array([id(item[3]) in formula_ids for item in items])
    # Large symbols on the skin and all of those on the jacket may not outshine their surroundings.
    size = np.array([item[2] for item in items]) / Q
    layer = np.repeat(np.arange(len(sheets)), [len(sheet.items) for sheet in sheets])
    skin, jacket = photo.skin[ys, xs] > 0.5, photo.jacket[ys, xs] > 0.4
    most = np.where(skin & (size > 4.2) & ~photo.hair[ys, xs], 1.0, np.inf)
    most[jacket] = np.where(layer[jacket] == 0, 1.0, 1.25)
    most[formula] = np.inf  # these have limits of their own
    level, hair_level, limits = (
        (0.60, 0.62, (0.45, 0.65)) if theme == "dark" else (0.56, 0.80, (0.8, 1))
    )
    target = blur(ink * (level + (hair_level - level) * blur(photo.hair, 0.5)), 1.4)
    gain = np.ones(SHAPE, np.float32)
    for _ in range(22):
        opacity = np.clip(wanted * np.minimum(gain[ys, xs], most), 0, 1)
        opacity[formula] = opacity[formula].clip(*limits)
        canvas = np.zeros(SHAPE, np.float32)
        for (area, mask), value in zip(found, opacity, strict=True):
            canvas[area] += mask * value * (1 - canvas[area])
        gain = np.clip(gain * ((target + 0.008) / (blur(canvas, 1.4) + 0.008)) ** 0.8, 0.12, 6)
    return opacity


def write_svg(sheets, opacity, theme, path, levels=24):
    """Write the symbols grouped by sheet, opacity and size. Return how many there are."""
    names, outlines, body, k, drawn = {}, [], [], 0, 0

    def number(value):
        return f"{value:.4f}".rstrip("0").rstrip(".").removeprefix("0") or "0"

    for sheet in sheets:
        groups = defaultdict(lambda: defaultdict(list))
        for y, x, size, glyph, bold, _ in sheet.items:
            step, k = round(opacity[k] * levels), k + 1
            if not step:  # too faint to see
                continue
            drawn += 1
            if id(glyph) not in names:
                names[id(glyph)] = f"g{np.base_repr(len(names), 36).lower()}"
                outlines.append(f'<path id="{names[id(glyph)]}" d="{glyph.svg()}"/>')
            groups[step][size, bold].append((names[id(glyph)], x, y))
        for step in sorted(groups):
            body.append(f'<g opacity="{number(step / levels)}">')
            for (size, bold), uses in sorted(groups[step].items()):
                scale = number(size / Q / 100)
                body.append(f'<g transform="scale({scale})" stroke-width="{round(2000 * bold)}">')
                for name, x, y in uses:
                    x, y = (round((v + 0.5) / Q * 10 / float(scale)) for v in (x, y))
                    body.append(f'<use href="#{name}" x="{x}" y="{y}"/>')
                body.append("</g>")
            body.append("</g>")
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{TRIM[0] * 10} 0 {(WIDTH - sum(TRIM)) * 10} {(HEIGHT + FOOT) * 10}" role="img" aria-label="{TITLE}">'
        f"<title>{TITLE}</title>"
        f"<style>@media(min-height:500px){{svg{{background:{PAPER[theme]}}}}}</style>"
        f"<defs>{''.join(outlines)}</defs>"
        f'<g fill="{INK[theme]}" stroke="{INK[theme]}" stroke-linejoin="round">'
        f"{''.join(body)}</g></svg>\n"
    )
    return drawn


def draw(photo_path, cutout_path, theme, folder):
    photo = Photo(photo_path, cutout_path)
    ink = photo.ink(theme)
    sheets, formula_ids, seats = compose(photo, ink, theme)
    opacity = shade(sheets, photo, ink, theme, formula_ids)
    path = Path(folder) / f"portrait-{theme}.svg"
    symbols, seated = write_svg(sheets, opacity, theme, path), sum(map(len, seats.values()))
    return f"{path.name}: {symbols:,} symbols, {seated} formulas, {path.stat().st_size // 1024} KB"


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    source, cutout, folder = sys.argv[1:]
    with ProcessPoolExecutor(2) as pool:
        for line in pool.map(draw, [source] * 2, [cutout] * 2, INK, [folder] * 2):
            print(line)
