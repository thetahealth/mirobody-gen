"""Printed typefaces by language → `mirobody_gen/render/fonts/print-*.ttf` and `print.json`.

    python3 scripts/build_print_fonts.py                         # print the inventory
    python3 scripts/build_print_fonts.py --fonts DIR --write     # rebuild the subsets from upstream files

## Why a Japanese face

Chinese and English pages print in PyMuPDF's built-in Droid Sans Fallback. Its Han glyphs follow the
mainland Chinese standard, and every one of PyMuPDF's CJK font names (`cjk`, `japan`, `china-s`, …)
resolves to that one face, so Japanese lab slips were drawn with Chinese letterforms wherever the two
scripts share a code point (直, 骨, 化 …). An OCR model reading such a page as Japanese misread
near-shape characters on it (thetahealth/mirobody-gen#51). Japanese pages now print in Noto Sans JP.

## What a Japanese page may print

The face is subset to a closed inventory (`inventory()`), as the handwriting faces are, which keeps it
under the repository's 1 MB file limit (all of Noto Sans JP is 9.6 MB):

* printable ASCII and the non-kanji rows of JIS X 0208 (punctuation, full-width forms, kana, Greek,
  Cyrillic, box drawing), so any kana word prints without a rebuild;
* the Japanese wording in the resources: values under a `ja` key, a `ja_*` key (`ja_abbr`, `ja_unit`)
  or a `*_ja` key (`column_headers_ja`, `person_names_ja` …), the third column of `panel_titles`, and
  the names of the Japanese institutions;
* the Japanese wording in code: the value of every `"ja": …` entry of a dict literal in the package
  (`document.UNRESULTED`, `model.MissingResult.explanation` …) and the era names;
* the templates a Japanese layout shares with the others: every character of the reference-range and
  date templates in `layout.json`, and every character outside the Han and Hangul blocks in
  `templates.json`, `indicators.json` and `layout.json` (units, abbreviations, symbols).

A Japanese string added with a kanji outside the subset fails
`tests/test_japanese.py::test_the_japanese_face_covers_every_character_a_japanese_page_can_print` until
the subset is rebuilt with `--fonts`, and the renderer refuses to lay out a Japanese page with a
character the face lacks rather than let MuPDF fill it from the Chinese fallback font.

## Font

Noto Sans JP from the google/fonts repository (SIL OFL 1.1), pinned by commit and sha256 (`FONTS`),
instanced at weight 400. `--fonts DIR` expects the file in DIR laid out as upstream
(`DIR/ofl/notosansjp/NotoSansJP[wght].ttf` and its `OFL.txt`: a sparse checkout works), refuses it if
its sha256 differs, subsets it with fontTools (layout tables, hinting and unused glyphs dropped),
renames it to a neutral family name (the OFL makes a subset a Modified Version, and the upstream
licence reserves the name "Source"), keeps the copyright and licence name records and writes the
licence text next to the subset. Output is deterministic: the head timestamp is not recalculated.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import pathlib
import sys
import unicodedata

REPO = pathlib.Path(__file__).resolve().parent.parent
PACKAGE = REPO / "mirobody_gen"
RESOURCES = PACKAGE / "resources"
FONT_DIR = PACKAGE / "render" / "fonts"

#: id → upstream identity. `commit` is the google/fonts commit that last changed the file, so
#: https://raw.githubusercontent.com/google/fonts/<commit>/<path> is the exact file whose sha256 is given.
FONTS: dict[str, dict] = {
    "ja-sans": {"family": "Noto Sans JP", "script": "ja", "style": "gothic (sans-serif), weight 400",
                "path": "ofl/notosansjp/NotoSansJP[wght].ttf", "license_path": "ofl/notosansjp/OFL.txt",
                "commit": "295d98a7a0c17c68f1341eaeea354e7960ea70d3", "license": "OFL-1.1",
                "sha256": "c2f3b4d463500a2ddcd3849cded1fceeb9fd6d1c32e6cbecd568453ba50fc68f",
                "git_blob": "cdd8f083c1f5928ff3361f8cda4d3fc9462cbe89", "bytes": 9589900,
                "instance": {"wght": 400}},
}


# ── Inventory ────────────────────────────────────────────────────────
def _jis_x0208_rows(rows: range) -> set[str]:
    out = set()
    for row in rows:
        for cell in range(1, 95):
            try:
                out.add(bytes([0xA0 + row, 0xA0 + cell]).decode("euc_jp"))
            except UnicodeDecodeError:          # unassigned cells
                pass
    return out


def _load(name: str):
    return json.loads((RESOURCES / name).read_text(encoding="utf-8"))


def _strings(node) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for v in node.values() for s in _strings(v)]
    if isinstance(node, list):
        return [s for v in node for s in _strings(v)]
    return []


def _japanese(node, inside: bool = False) -> list[str]:
    """The strings under a `ja`, `ja_*` or `*_ja` key, at any depth; values only (the keys of
    `value_localization.ja` are the Chinese words it replaces)."""
    if isinstance(node, dict):
        return [s for k, v in node.items() if not k.startswith("_")
                for s in _japanese(v, inside or k == "ja" or k.startswith("ja_") or k.endswith("_ja"))]
    if isinstance(node, list):
        return [s for v in node for s in _japanese(v, inside)]
    return [node] if inside and isinstance(node, str) else []


def _code_wording() -> set[str]:
    """Japanese wording kept in code: the value of every `"ja": …` entry of a dict literal, and the era
    names `document.format_date` prints."""
    out: set[str] = set()
    for path in sorted(PACKAGE.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Dict):
                continue
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value == "ja":
                    out |= {ch for sub in ast.walk(value)
                            if isinstance(sub, ast.Constant) and isinstance(sub.value, str) for ch in sub.value}
    sys.path.insert(0, str(REPO))
    from mirobody_gen.document import ERAS

    return out | {ch for _, name, _ in ERAS for ch in name} | {"元"}    # 令和元年: an era's first year


def _han_or_hangul(ch: str) -> bool:
    name = unicodedata.name(ch, "")
    return name.startswith(("CJK UNIFIED IDEOGRAPH", "CJK COMPATIBILITY IDEOGRAPH", "HANGUL"))


def inventory() -> str:
    """Every character a Japanese page may print (see the module docstring)."""
    templates, indicators, layout, fiction = (_load(n) for n in
                                              ("templates.json", "indicators.json", "layout.json", "fiction.json"))
    chars = {chr(c) for c in range(0x20, 0x7F)} | _jis_x0208_rows(range(1, 9))
    from_ja = _japanese(templates) + _japanese(indicators) + _japanese(fiction)
    from_ja += [titles[2] for titles in templates["panel_titles"].values() if len(titles) > 2]
    from_ja += [i["name"] for i in fiction["institutions"] if i["language"] == "ja"]
    for s in from_ja:
        chars |= set(s)
    chars |= _code_wording()
    for x in layout["reference_dialects"] + layout["date_formats"]:
        chars |= set(x["value"])
    for s in _strings(templates) + _strings(indicators) + _strings(layout):
        chars |= {ch for ch in s if not _han_or_hangul(ch)}
    # Blank, but a face without them sends MuPDF to the Chinese fallback font for each one: the full-width
    # space between a Japanese family and given name, and the no-break space the HTML layout puts
    # between dates (`render/pdf.py`).
    spaces = {" ", "　", " "}
    return "".join(sorted(ch for ch in chars | spaces if ch in spaces or (ch.isprintable() and not ch.isspace())))


# ── Subsetting ───────────────────────────────────────────────────────
def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _one_glyph_per_character(font) -> list[str]:
    """Give every character its own glyph. Noto draws U+0020 and U+00A0 with one glyph, and U+301C 〜 and
    U+FF5E ～ with another; text PyMuPDF writes with `insert_text` (a page's banner and page number, a
    searchable scan's whole text layer) is read back through the glyph, so a range printed 3.9～6.1 came
    back as 3.9〜6.1 and every banner space as a no-break space. The copy keeps the outline and metrics."""
    import copy

    cmap = font.getBestCmap()
    first: dict[str, int] = {}
    order, added = font.getGlyphOrder(), {}
    for cp in sorted(cmap):
        glyph = cmap[cp]
        if first.setdefault(glyph, cp) == cp:
            continue
        name = f"uni{cp:04X}"
        font["glyf"][name] = copy.deepcopy(font["glyf"][glyph])
        for table in ("hmtx", "vmtx"):
            if table in font:
                font[table][name] = font[table][glyph]
        added[cp] = name
    font.setGlyphOrder(order + [n for n in added.values() if n not in order])
    for table in font["cmap"].tables:
        for cp, name in added.items():
            if cp in table.cmap:
                table.cmap[cp] = name
    return [chr(cp) for cp in added]


def subset_fonts(src: pathlib.Path) -> dict:
    """Subset every upstream face in `src` into FONT_DIR. Returns the print.json payload."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    table: dict[str, dict] = {}
    for font_id, meta in FONTS.items():
        upstream = src / meta["path"]
        data = upstream.read_bytes()
        if len(data) != meta["bytes"] or _sha256(data) != meta["sha256"]:
            raise SystemExit(f"{upstream}: not the pinned upstream file ({len(data)} bytes, sha256 {_sha256(data)})")
        font = TTFont(io.BytesIO(data), recalcTimestamp=False)
        font = instancer.instantiateVariableFont(font, meta["instance"], updateFontNames=False)
        chars = inventory()
        cmap = font.getBestCmap()
        covered = "".join(ch for ch in chars if ord(ch) in cmap)
        options = subset.Options()
        options.layout_features = []
        options.drop_tables += ["GSUB", "GPOS", "GDEF", "BASE", "JSTF", "DSIG", "STAT", "MVAR", "HVAR", "VVAR"]
        options.hinting = False
        options.notdef_outline = True
        options.glyph_names = False
        options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
        options.recalc_timestamp = False
        subsetter = subset.Subsetter(options)
        subsetter.populate(unicodes=[ord(ch) for ch in covered])
        subsetter.subset(font)
        _one_glyph_per_character(font)
        # At Noto's 1000 units per em an advance (a digit is 555/1000 em) is no binary fraction, and MuPDF's
        # table layout then sizes a column a rounding error narrower than the line it holds: 年齢：36歳 printed
        # as 36 / 歳, 患者ID：1234 as 患者ID： / 1234 (14 of 30 probe cells across the five font sizes a
        # layout draws). At 2048, Droid Sans Fallback's grid, none of the 30 wrap.
        from fontTools.ttLib.scaleUpem import scale_upem

        scale_upem(font, 2048)
        name = f"MG Print {font_id.upper().replace('-', ' ')}"
        postscript = f"MGPrint-{font_id.replace('-', '')}"
        for record in list(font["name"].names):
            if record.nameID in (1, 2, 3, 4, 6, 16, 17, 21, 22, 25):
                font["name"].removeNames(nameID=record.nameID)
        font["name"].setName(name, 1, 3, 1, 0x409)
        font["name"].setName("Regular", 2, 3, 1, 0x409)
        font["name"].setName(f"{name}; subset for mirobody-gen", 3, 3, 1, 0x409)
        font["name"].setName(name, 4, 3, 1, 0x409)
        font["name"].setName(postscript, 6, 3, 1, 0x409)
        font["name"].setName(
            f"Modified by mirobody-gen: subset of {meta['family']} (google/fonts {meta['commit'][:12]}, "
            f"{meta['path']}) instanced at {meta['instance']} to the characters a printed page can carry, "
            "renamed.", 10, 3, 1, 0x409)
        buf = io.BytesIO()
        font.save(buf)
        out = buf.getvalue()
        file = f"print-{font_id}.ttf"
        (FONT_DIR / file).write_bytes(out)
        licence_file = f"LICENSE-{font_id}.txt"
        (FONT_DIR / licence_file).write_text((src / meta["license_path"]).read_text(encoding="utf-8"),
                                             encoding="utf-8")
        table[font_id] = {
            # The commit pin stays in this script: a 40-digit hex id can look like a phone number to the
            # pre-commit gate, and a JSON line cannot carry its per-line exemption. Blob id and sha256 pin
            # the same bytes.
            **{k: meta[k] for k in ("family", "script", "style", "license", "path", "license_path", "git_blob")},
            "upstream_sha256": _sha256(data), "upstream_bytes": len(data),
            "file": file, "sha256": _sha256(out), "bytes": len(out), "license_file": licence_file,
            "renamed_to": name, "instance": meta["instance"], "coverage": covered,
            "not_in_upstream": "".join(ch for ch in chars if ord(ch) not in cmap),
        }
        print(f"{font_id:<8} {meta['family']:<13} {len(data):>9} → {len(out):>7} bytes, {len(covered)} chars "
              f"({len(chars) - len(covered)} of the inventory not in the upstream font)")
    return {"_note": "Printed faces by language: subsets of open-licensed upstream fonts. Regenerate with "
                     "scripts/build_print_fonts.py --fonts DIR. Each subset is a Modified Version: renamed, "
                     "copyright and licence records kept, licence text alongside. A language without an entry "
                     "prints in PyMuPDF's built-in Droid Sans Fallback.",
            "source": "https://github.com/google/fonts", "fonts": table}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", help="directory holding the pinned upstream font file and its licence")
    ap.add_argument("--write", action="store_true", help="write render/fonts/print.json")
    args = ap.parse_args()
    inv = inventory()
    han = sum(1 for ch in inv if _han_or_hangul(ch))
    print(f"ja: {len(inv)} characters a Japanese page may print ({han} kanji)")
    if args.fonts:
        fonts = subset_fonts(pathlib.Path(args.fonts))
        if args.write:
            (FONT_DIR / "print.json").write_text(json.dumps(fonts, ensure_ascii=False, indent=1) + "\n",
                                                 encoding="utf-8")
            print(f"wrote {FONT_DIR / 'print.json'}")


if __name__ == "__main__":
    main()
