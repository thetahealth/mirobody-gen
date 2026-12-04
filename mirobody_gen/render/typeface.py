"""The typeface a printed page is set in, by the page's wording group.

Chinese and English pages print in PyMuPDF's built-in Droid Sans Fallback (an HTML layout sets Latin in
MuPDF's Charis SIL and falls back to it for the rest). Its Han glyphs follow the mainland Chinese standard,
and all of PyMuPDF's CJK font names resolve to it, so a Japanese slip printed with it drew the characters
the two scripts share in their Chinese shapes (直, 骨, 化); an OCR model reading the slip as Japanese then
misread near-shape characters (thetahealth/mirobody-gen#51). A wording group listed in `BY_GROUP` prints in
its own face from `fonts/print.json` (`scripts/build_print_fonts.py`): Japanese in a subset of Noto Sans JP.

A subset covers only the characters its pages can print, and MuPDF fills a missing glyph from the Chinese
fallback without a word, so a renderer asks `Face.missing` first and refuses the page rather than print it.
"""

from __future__ import annotations

import functools
import json
import pathlib
from dataclasses import dataclass

FONT_DIR = pathlib.Path(__file__).resolve().parent / "fonts"

#: Wording group → face id in `fonts/print.json`. Any other group prints in the built-in face.
BY_GROUP = {"ja": "ja-sans"}


@functools.lru_cache(maxsize=None)
def faces() -> dict[str, dict]:
    """Face id → its entry in print.json (file, upstream identity, licence, coverage)."""
    return json.loads((FONT_DIR / "print.json").read_text(encoding="utf-8"))["fonts"]


@dataclass(frozen=True)
class Face:
    #: the font's resource name on a page, and its family name in a Story's CSS
    name: str
    #: the font file as a Story's archive holds it; None for the built-in face, which MuPDF already has
    file: str | None

    @functools.cached_property
    def font(self):
        import fitz

        return fitz.Font("cjk") if self.file is None else fitz.Font(fontbuffer=(FONT_DIR / self.file).read_bytes())

    @property
    def buffer(self) -> bytes:
        return self.font.buffer

    @property
    def css(self) -> str:
        """The @font-face rule a Story needs to find the face; nothing for the built-in one."""
        return "" if self.file is None else f"@font-face {{ font-family: {self.name}; src: url({self.file}); }}\n"

    @property
    def archive(self) -> list[tuple[str, bytes]]:
        """(name, bytes) entries to add to a Story's archive."""
        return [] if self.file is None else [(self.file, self.buffer)]

    def missing(self, text: str) -> list[str]:
        """The characters of `text` the face cannot draw (whitespace aside), sorted."""
        return sorted({ch for ch in text if not ch.isspace() and not self.font.has_glyph(ord(ch))})


BUILT_IN = Face(name="cjk", file=None)


@functools.lru_cache(maxsize=None)
def for_group(group: str) -> Face:
    """The face a page in wording group `group` (`Family.lang_group`: zh, en, ja) prints in."""
    face_id = BY_GROUP.get(group)
    if face_id is None:
        return BUILT_IN
    return Face(name=face_id.replace("-", ""), file=faces()[face_id]["file"])
