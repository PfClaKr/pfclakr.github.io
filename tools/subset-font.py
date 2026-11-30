#!/usr/bin/env python3
"""Builds static/fonts/pretendard/PretendardSite.woff2: Pretendard Variable cut
down to the characters this site uses and to the 400-800 weight range.

The official per-weight subsets are ~267 KB each (four weights ~1 MB); this one
file covers every weight the stylesheet uses in ~160 KB. Run it after adding
posts (the deploy workflow runs it before every build):

    pip install fonttools brotli
    python3 tools/subset-font.py
"""
from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tools/fonts/PretendardVariable.woff2"
OUT = ROOT / "static/fonts/pretendard/PretendardSite.woff2"
# Always kept, whether or not a post uses them yet.
BASE = (
    list(range(0x20, 0x7F))        # ASCII
    + list(range(0xA0, 0x180))     # Latin-1 and Latin Extended-A (French, …)
    + list(range(0x2000, 0x2070))  # general punctuation: dashes, quotes, …
    + list(range(0x2190, 0x2200))  # arrows
    + list(range(0x3000, 0x3040))  # CJK punctuation
    + list(range(0x3131, 0x318F))  # Hangul compatibility jamo
)
SOURCES = ["content/**/*.md", "templates/**/*.html", "i18n/*.toml", "config.toml", "static/js/*.js"]


def site_chars() -> set[int]:
    chars = set(BASE)
    for pattern in SOURCES:
        for f in ROOT.glob(pattern):
            chars.update(map(ord, f.read_text(encoding="utf-8")))
    return {c for c in chars if c >= 0x20}


def main() -> None:
    font = TTFont(SRC)
    font = instancer.instantiateVariableFont(font, {"wght": (400, 800)})
    # Reload from bytes: subsetting the instancer's in-memory result trips
    # over lazily loaded glyph variations.
    buf = BytesIO()
    font.flavor = None
    font.save(buf)
    buf.seek(0)
    font = TTFont(buf)
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    sub = subset.Subsetter(opts)
    chars = site_chars()
    sub.populate(unicodes=chars)
    sub.subset(font)
    font.flavor = "woff2"
    font.save(OUT)
    hangul = sum(1 for c in chars if 0xAC00 <= c <= 0xD7A3)
    print(f"{OUT.relative_to(ROOT)}: {len(chars)} characters ({hangul} Hangul syllables), {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
