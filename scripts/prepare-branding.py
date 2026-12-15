"""Produce proportionate technical variants; never redraw the official logo."""
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
source = Image.open(root / "branding/e-jrfacture-logo.webp").convert("RGBA")
target = root / "custom_addons/ejrf_core/static/img"
target.mkdir(parents=True, exist_ok=True)
for name, width in (("logo-header.webp", 540), ("logo-login.webp", 900), ("logo-mobile.webp", 360)):
    variant = source.copy()
    variant.thumbnail((width, width), Image.Resampling.LANCZOS)
    variant.save(target / name, "WEBP", lossless=True, method=6)
# The full mark is fitted, rather than cropped or stretched, in the browser icon.
icon = Image.new("RGBA", (128, 128))
variant = source.copy()
variant.thumbnail((124, 124), Image.Resampling.LANCZOS)
icon.alpha_composite(variant, ((128 - variant.width) // 2, (128 - variant.height) // 2))
icon.save(target / "favicon.png", optimize=True)
print("Branding variants generated from the official source.")
