"""measure -- a reader of pictures: what their pixels come to, as flat lines (scopes.py), a number and a word each.

    measure.py FOLDER       the lines for the pictures in FOLDER, as measure.scopes would hold them

Version 1 reads, per picture: size, brightness, contrast, saturation, the shares of red, green and blue, edges,
entropy and a difference hash; across a folder's pictures, how far apart their hashes are. Numbers only: nothing
here says what a picture shows. The words' thresholds are this reader's, and a new version may move them.
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import scopes  # noqa: E402

VERSION = 1
PICTURES = {".png", ".jpg", ".jpeg", ".webp"}
HUES = {"red": lambda h: h < 11 or h > 244, "green": lambda h: 64 <= h <= 117, "blue": lambda h: 128 <= h <= 191}
BANDS = {
    "brightness": ((0.30, "dark"), (0.70, "mid"), (1.01, "light")),
    "contrast": ((0.12, "low"), (0.25, "mid"), (1.01, "high")),
    "saturation": ((0.20, "low"), (0.45, "mid"), (1.01, "high")),
    "red": ((0.02, "low"), (0.20, "some"), (1.01, "high")),
    "green": ((0.02, "low"), (0.20, "some"), (1.01, "high")),
    "blue": ((0.02, "low"), (0.20, "some"), (1.01, "high")),
    "edges": ((0.04, "plain"), (0.10, "mid"), (1.01, "busy")),
}
ALIKE = 10        # bits apart under which two pictures' hashes are near-duplicates
SPREAD = ((12, "low"), (24, "mid"), (65, "high"))


def band(name, v, table=None):
    return next(word for top, word in (table or BANDS[name]) if v < top)


def dhash(im):
    from PIL import Image
    g = im.convert("L").resize((9, 8), Image.LANCZOS)
    px = list(getattr(g, "get_flattened_data", g.getdata)())
    bits = [px[r * 9 + c] < px[r * 9 + c + 1] for r in range(8) for c in range(8)]
    return "%016x" % int("".join("1" if b else "0" for b in bits), 2)


def picture(path):
    """One picture's numbers: {name: value}, values rounded to two places; dhash a hex string."""
    from PIL import Image, ImageChops, ImageFilter, ImageStat
    with Image.open(path) as src:
        im = src.convert("RGB")
    w, h = im.size
    small = im.copy()
    small.thumbnail((512, 512))
    luma = small.convert("L")
    hue, sat, val = small.convert("HSV").split()
    n = small.width * small.height
    colored = ImageChops.multiply(sat.point(lambda x: 255 if x > 64 else 0), val.point(lambda x: 255 if x > 51 else 0))
    out = {"wide": w, "high": h,
           "brightness": ImageStat.Stat(luma).mean[0] / 255,
           "contrast": ImageStat.Stat(luma).stddev[0] / 255,
           "saturation": ImageStat.Stat(sat).mean[0] / 255,
           "edges": ImageStat.Stat(luma.filter(ImageFilter.FIND_EDGES)).mean[0] / 255,
           "entropy": luma.entropy()}
    for name, inside in HUES.items():
        m = ImageChops.multiply(hue.point(lambda x, f=inside: 255 if f(x) else 0), colored)
        out[name] = m.histogram()[255] / n
    out = {k: round(v, 2) if isinstance(v, float) else v for k, v in out.items()}
    out["dhash"] = dhash(im)
    return out


def apart(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def lines(paths):
    """measure.scopes for these pictures: its version, a shot's numbers and words by file stem, the folder's spread."""
    out = [scopes.line("reader", "measure", VERSION)]
    hashes = {}
    for p in sorted(paths):
        m = picture(p)
        key = pathlib.Path(p).stem
        hashes[key] = m["dhash"]
        for k, v in m.items():
            out.append(scopes.line("shot", key, k, v))
            if k in BANDS:
                out.append(scopes.line("shot", key, k, band(k, v)))
    if len(hashes) > 1:
        pairs = [apart(a, b) for a, b in itertools.combinations(hashes.values(), 2)]
        mean = round(sum(pairs) / len(pairs), 1)
        out += [scopes.line("shots", len(hashes)), scopes.line("shots", "spread", mean),
                scopes.line("shots", "spread", band("spread", mean, SPREAD)),
                scopes.line("shots", "alike", sum(1 for d in pairs if d < ALIKE))]
    return out


def pictures_in(folder):
    return [p for p in sorted(pathlib.Path(folder).iterdir()) if p.suffix.lower() in PICTURES]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print("\n".join(lines(pictures_in(sys.argv[1]))))
