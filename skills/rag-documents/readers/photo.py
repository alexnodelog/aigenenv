"""A photographed page -> the page as a scanner would give it: found, flat, upright, evenly lit, its lines straight."""

import cv2
import numpy as np

WIDE = 1654  # an A4 page at 200 dpi
GRAY = cv2.COLOR_BGR2GRAY


def is_photo(page: np.ndarray) -> bool:
    """A scanner's paper is evenly bright. A photo has shadows and the desk around the sheet."""
    small = cv2.cvtColor(_small(page, 200), GRAY)
    paper = cv2.medianBlur(cv2.dilate(small, np.ones((5, 5), np.uint8)), 15)
    low, high = np.percentile(paper, [20, 97])
    return bool(high - low > 12 or high < 225)


def flat_page(photo: np.ndarray, sheet, engine) -> np.ndarray:
    """photo: BGR. sheet: ONNX session of the model that finds the sheet. engine: RapidOCR."""
    page = upright(_sheet(photo, sheet), engine)
    return _level(_even(_sheet(page, sheet)))


def _small(page: np.ndarray, longest: int) -> np.ndarray:
    s = longest / max(page.shape[:2])
    return cv2.resize(page, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)


def _ink(gray: np.ndarray, around: int = 31) -> np.ndarray:
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, around, 12)


def _sheet(photo: np.ndarray, session) -> np.ndarray:
    """The model gives a grid of points on the sheet; the photo is pulled flat along it at full size, once."""
    high, wide = photo.shape[:2]
    small = cv2.resize(photo, (488, 712), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    grid = session.run(None, {session.get_inputs()[0].name: small.transpose(2, 0, 1)[None]})[0][0]
    # one cell more on each side: nothing at the edge of the sheet is cut off
    grid = np.pad(grid, ((0, 0), (1, 1), (1, 1)), mode="reflect", reflect_type="odd")
    x, y = (grid[0] + 1) / 2 * (wide - 1), (grid[1] + 1) / 2 * (high - 1)
    across = np.hypot(np.diff(x, axis=1), np.diff(y, axis=1)).sum(1).mean()
    down = np.hypot(np.diff(x, axis=0), np.diff(y, axis=0)).sum(0).mean()
    w = WIDE if down >= across else int(WIDE * 1.414)
    return cv2.remap(photo, *(_full(v, (int(w * down / across), w)) for v in (x, y)), cv2.INTER_CUBIC, borderMode=1)


def upright(page: np.ndarray, engine) -> np.ndarray:
    """The page turned so that its text can be read. OCR says it: a line on its side has a tall box, one upside down is hardly
    recognized."""
    best, tall, letters = _legible(page, engine)
    if tall:
        page = np.rot90(page).copy()
    if best > 0.9 or letters < 20:  # a few words by hand are read badly both ways: left as the person took them
        return page
    over = np.rot90(page, 2).copy()
    return over if _legible(over, engine)[0] > best + 0.05 else page


def _legible(page: np.ndarray, engine) -> tuple[float, bool, int]:
    """How surely the lines are recognized, whether most of them stand on end, and how many letters there are."""
    found = engine(_small(page, 1200), use_det=True, use_cls=False, use_rec=True)
    if found.boxes is None:
        return 1.0, False, 0
    size = np.ptp(np.asarray(found.boxes), axis=1)
    count = np.array([len(t) if len(t) > 2 else 0.01 for t in found.txts])
    on_end = count[size[:, 1] > 1.5 * size[:, 0]].sum() > count.sum() / 2
    return float(np.average(found.scores, weights=count)), bool(on_end), sum(map(len, found.txts))


def _even(page: np.ndarray) -> np.ndarray:
    """Shadows away: each colour divided by the brightness of the paper around it."""
    small = cv2.resize(page, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    paper = cv2.medianBlur(cv2.dilate(small, np.ones((9, 9), np.uint8)), 41)
    return cv2.divide(page, cv2.resize(paper, page.shape[1::-1], interpolation=cv2.INTER_LINEAR), scale=245)


def _level(page: np.ndarray, rounds: int = 3) -> np.ndarray:
    """What is still bent: drawn lines and lines of text are followed as curves and made straight."""
    shape = page.shape[:2]
    for _ in range(rounds):
        ink = _ink(cv2.cvtColor(page, GRAY))
        across, down = _drawn(ink, 150), _drawn(ink.T.copy(), 110)
        across += _written(ink, across)
        if len(across) < 2:
            return page
        dy = _full(_field(across, shape, 14, 16), shape)
        dx = _full(_field(down, shape[::-1], 20, 12), shape[::-1]).T if len(down) > 1 else np.zeros(shape, np.float32)
        x, y = np.meshgrid(np.arange(shape[1], dtype=np.float32), np.arange(shape[0], dtype=np.float32))
        page = cv2.remap(page, x - dx, y - dy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return page


def _drawn(ink: np.ndarray, least: int) -> list[tuple]:
    """Long thin curves from left to right, as points every 8 pixels."""
    a = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, 7), np.uint8))
    a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((1, 17), np.uint8))
    _, label, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(a, np.ones((3, 5), np.uint8)))
    out = []
    for i, (x, y, w, h, _) in enumerate(stats):
        if not i or w < least or h > 0.25 * w + 12 or y < 0.02 * len(a) or y + h > 0.98 * len(a):  # the desk's edge
            continue
        on = label[y : y + h, x : x + w : 8] == i
        count = on.sum(0)
        good = (count > 0) & (count < 14)
        if good.sum() * 8 >= 0.7 * w:
            middle = (on * np.arange(h)[:, None]).sum(0) / np.maximum(count, 1)
            out.append((x + 8 * np.nonzero(good)[0], y + middle[good]))
    return out


def _written(ink: np.ndarray, drawn: list[tuple]) -> list[tuple]:
    """Lines of text as curves: the middle of their ink every 64 pixels."""
    ink = ink.copy()
    for xs, ys in drawn:
        for x, y in zip(xs, ys, strict=True):
            ink[max(0, int(y) - 5) : max(0, int(y) + 6), x : x + 9] = 0
    joined = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    joined = cv2.morphologyEx(joined, cv2.MORPH_CLOSE, np.ones((1, 35), np.uint8))
    joined = cv2.morphologyEx(joined, cv2.MORPH_OPEN, np.ones((5, 25), np.uint8))
    _, label, stats, _ = cv2.connectedComponentsWithStats(joined)
    out = []
    for i, (x, y, w, h, _) in enumerate(stats):
        if not i or w < 320 or not 12 <= h <= max(60, 0.12 * w):
            continue
        on = (label[y : y + h, x : x + w] == i) & (ink[y : y + h, x : x + w] > 0)
        steps = w // 64
        part = on[:, : steps * 64].reshape(h, steps, 64).sum(2)
        count = part.sum(0)
        good = count > 0.05 * h * 64
        if good.sum() >= 5:
            middle = (part * np.arange(h)[:, None]).sum(0)[good] / count[good]
            out.append((x + 32 + 64 * np.nonzero(good)[0], y + middle))
    return out


def _field(curves: list[tuple], shape: tuple, nx: int, ny: int) -> np.ndarray:
    """How far up or down each point of a grid moves so that every curve is straight, by least squares."""
    high, wide = shape
    n = nx * ny
    at = np.arange(n).reshape(ny, nx)
    rules = []
    for near, step in ((at[:, :-1], 1), (at[:-1], nx)):  # no bending where nothing is seen
        for q in near.ravel():
            rules.append(np.zeros(n))
            rules[-1][[q, q + step]] = -0.2, 0.2
    for near, step in ((at[:, :-2], 1), (at[:-2], nx)):  # smooth, like paper
        for q in near.ravel():
            rules.append(np.zeros(n))
            rules[-1][[q, q + step, q + 2 * step]] = 1, -2, 1
    smooth = np.array(rules)
    smooth = smooth.T @ smooth + 1e-3 * np.eye(n)
    parts = []
    for x, y in curves:
        px, py = np.clip(x / wide, 0, 1) * (nx - 1), np.clip(y / high, 0, 1) * (ny - 1)
        i, j = np.minimum(px.astype(int), nx - 2), np.minimum(py.astype(int), ny - 2)
        a, b = px - i, py - j
        weight = np.zeros((len(x), n))
        for di, dj, v in ((0, 0, (1 - a) * (1 - b)), (1, 0, a * (1 - b)), (0, 1, (1 - a) * b), (1, 1, a * b)):
            weight[np.arange(len(x)), (j + dj) * nx + i + di] = v
        parts.append((weight - weight.mean(0), y.mean() - y))
    move = np.zeros(n)
    for _ in range(3):
        a, b = np.vstack([p[0] for p in parts]), np.concatenate([p[1] for p in parts])
        move = np.linalg.solve(a.T @ a + smooth, a.T @ b)
        off = [np.sqrt(np.mean((w @ move - t) ** 2)) for w, t in parts]
        good = [p for p, o in zip(parts, off, strict=True) if o <= max(1.5, 3 * np.median(off))]
        if len(good) in (len(parts), 0, 1):
            break
        parts = good  # without a crease, the edge of the desk, the stroke of a letter
    grid = move.reshape(ny, nx)
    return grid - grid.mean(1, keepdims=True)


def _full(grid: np.ndarray, shape: tuple) -> np.ndarray:
    """A grid of values as a picture of this size."""
    (high, wide), (ny, nx) = shape, grid.shape
    x, y = np.meshgrid(np.linspace(0, nx - 1, wide, dtype=np.float32), np.linspace(0, ny - 1, high, dtype=np.float32))
    return cv2.remap(grid.astype(np.float32), x, y, cv2.INTER_LINEAR)
