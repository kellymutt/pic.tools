"""Image processing (no UI)."""
import io
from pathlib import Path
from PIL import Image, ImageFilter, ImageOps

FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp", "AVIF": ".avif",
           "ICO": ".ico", "PDF": ".pdf", "BMP": ".bmp", "TIFF": ".tiff", "GIF": ".gif"}
# value = shorter side of the image
RESOLUTIONS = {"Original": 0, "480p": 480, "720p": 720, "1080p": 1080, "1440p": 1440, "4K": 2160}


def prepare(path, fmt, o):
    with Image.open(path) as src:
        exif = src.getexif()
        img = ImageOps.exif_transpose(src).convert("RGBA")
    exif.pop(274, None)  # rotation already applied
    side = RESOLUTIONS[o["resolution"]]
    if side:
        k = side / min(img.size)
        if k < 1 or (k > 1 and o["upscale"]):
            img = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))),
                             Image.Resampling.LANCZOS)
            if o["sharpen"]:
                img = img.filter(ImageFilter.UnsharpMask(radius=1, percent=60, threshold=2))
    if o["rotate"]:
        img = img.rotate(-o["rotate"], expand=True)
    if o["gray"]:
        alpha = img.getchannel("A")
        img = img.convert("L").convert("RGBA")
        img.putalpha(alpha)
    if fmt in ("JPEG", "PDF", "BMP"):
        back = Image.new("RGB", img.size, o["background"])
        back.paste(img, mask=img.getchannel("A"))
        img = back
    return img, exif


def encode(img, fmt, quality, o, exif):
    args = {}
    if fmt in ("JPEG", "WEBP", "AVIF", "PDF"):
        args["quality"] = quality
    if fmt == "JPEG":
        args.update(optimize=True, progressive=True)
    if fmt == "PNG":
        args["optimize"] = True
    if fmt == "WEBP" and o["lossless"]:
        args["lossless"] = True
    if fmt in ("JPEG", "PNG", "WEBP", "AVIF") and o["metadata"]:
        args["exif"] = exif.tobytes()
    if fmt == "ICO":
        img = ImageOps.pad(img, (256, 256), color=(0, 0, 0, 0))
        args["sizes"] = [(s, s) for s in (16, 32, 48, 64, 128, 256)]
    buf = io.BytesIO()
    img.save(buf, fmt, **args)
    return buf.getvalue()


def fit_size(img, fmt, o, exif):
    """Fit the limit: lower quality first, then resolution."""
    limit = o["max_kb"] * 1024
    data = encode(img, fmt, o["quality"], o, exif)
    if not limit or fmt == "ICO":
        return data
    lossy = fmt in ("JPEG", "AVIF", "PDF") or (fmt == "WEBP" and not o["lossless"])
    while len(data) > limit:
        if lossy:
            low, high, best = 25, o["quality"] - 1, None
            while low <= high:
                mid = (low + high) // 2
                attempt = encode(img, fmt, mid, o, exif)
                if len(attempt) <= limit:
                    best, low = attempt, mid + 1
                else:
                    high = mid - 1
            if best:
                return best
        if min(img.size) <= 16:
            raise ValueError("cannot fit the file size limit")
        img = img.resize((max(1, int(img.width * .85)), max(1, int(img.height * .85))),
                         Image.Resampling.LANCZOS)
        data = encode(img, fmt, o["quality"], o, exif)
    return data


def free_path(folder, stem, ext):
    path, n = Path(folder) / f"{stem}{ext}", 1
    while path.exists():
        path, n = Path(folder) / f"{stem}_{n}{ext}", n + 1
    return path


def convert(source, folder, fmt, o):
    img, exif = prepare(source, fmt, o)
    data = fit_size(img, fmt, o, exif)
    target = free_path(folder, Path(source).stem, FORMATS[fmt])
    target.write_bytes(data)
    return target


def merge_pdf(sources, folder, o):
    pages = [prepare(s, "PDF", o)[0] for s in sources]
    target = free_path(folder, "merged", ".pdf")
    pages[0].save(target, "PDF", save_all=True, append_images=pages[1:], quality=o["quality"])
    return target
