# Fonts

This folder holds two sets of faces: the handwriting faces (`fonts.json`, below) and the printed faces a
language's pages are set in when PyMuPDF's built-in face would print the wrong glyphs (`print.json`, in
[Printed faces](#printed-faces)).

## Handwriting faces

The handwritten pages (`mirobody-gen build --render --handwriting`) are written with eight open-licensed
handwriting families from the [Google Fonts repository](https://github.com/google/fonts). This folder holds
**subsets** of them, not the fonts themselves: each keeps only the characters a handwritten page can carry
(digits, ASCII, the punctuation of dates and values, and for the Chinese faces the ~200 Han characters of the
wording in `resources/handwriting.json`). A Chinese face drops from 4–6 MB to about 150 KB, under the
repository's 1 MB file limit, and the build needs no network.

| id | Upstream family | Licence | Used for |
| --- | --- | --- | --- |
| `zh-kai` | Ma Shan Zheng | SIL OFL 1.1 | H1, regular script (kaishu) |
| `zh-xing` | Zhi Mang Xing | SIL OFL 1.1 | H2 and H3, running script |
| `zh-pen` | Long Cang | SIL OFL 1.1 | H2, hard-pen running hand |
| `zh-cao` | Liu Jian Mao Cao | SIL OFL 1.1 | H3, cursive script (caoshu) |
| `en-print` | Indie Flower | SIL OFL 1.1 | H1, rounded print |
| `en-pen` | Nanum Pen Script | SIL OFL 1.1 | H1 and H2, narrow felt-pen print |
| `en-casual` | Caveat (instanced at weight 450) | SIL OFL 1.1 | H2, casual joined hand |
| `en-cursive` | Homemade Apple | Apache 2.0 | H3, looped cursive |

`fonts.json` records, per face, the upstream path, its git blob id and sha256, the subset's file and sha256,
the characters it covers, and the licence file next to it (`LICENSE-<id>.txt`, the upstream licence text
verbatim). The google/fonts commit that last changed each upstream file is pinned in
`scripts/build_handwriting.py::FONTS`.

### Licence obligations, and how they are met

* **OFL 1.1.** A subset is a *Modified Version*. Each one is renamed (family `MG Hand …`, PostScript name
  `MGHand-…`), so no Reserved Font Name is used (Nanum Pen Script declares several), keeps the upstream
  copyright and licence name records, records what was changed in its description record, and ships with
  the OFL text. The fonts are bundled with software, not sold on their own.
* **Apache 2.0** (Homemade Apple). The licence text ships alongside; the modification (subset, rename) is
  recorded in the font's description record and in `fonts.json`.

### Rebuilding

The subsets are generated, never edited by hand. To change the characters a hand may write, or a face:

```bash
# the pinned upstream files, laid out as in google/fonts (a sparse checkout works)
git clone --filter=blob:none --sparse https://github.com/google/fonts gf && cd gf
git sparse-checkout set ofl/mashanzheng ofl/zhimangxing ofl/liujianmaocao ofl/longcang \
    ofl/caveat ofl/nanumpenscript ofl/indieflower apache/homemadeapple && cd ..
pip install fonttools          # needed only here, not to build a corpus
python scripts/build_handwriting.py --fonts gf --write
```

The script refuses any upstream file whose size or sha256 differs from the pin in
`scripts/build_handwriting.py::FONTS`, and its output is byte-identical from run to run.
`tests/test_handwriting.py` checks the subsets against `fonts.json` and that every face covers every
character its tier can be asked to write.

## Printed faces

PyMuPDF's built-in CJK faces all map to Droid Sans Fallback, which draws the mainland Chinese forms: on a
Japanese slip 直, 骨 and 化 came out in their Chinese shapes (thetahealth/mirobody-gen#51). A Japanese page
is now set in a subset of [Noto Sans JP](https://github.com/google/fonts/tree/main/ofl/notosansjp); every
other language keeps the built-in face, and its output does not change.

| id | Upstream family | Licence | Used for |
| --- | --- | --- | --- |
| `ja-sans` | Noto Sans JP (variable, instanced at weight 400) | SIL OFL 1.1 | every printed Japanese page: the HTML layout, page furniture, the stamped strips of a hybrid scan and the invisible layer of a searchable one |

The subset keeps a closed set of characters: ASCII, JIS X 0208 rows 1–8 (kana, punctuation, Greek,
Cyrillic, symbols, box drawing), every character of the resources' Japanese fields, of the Japanese wording
in code and of the layout's reference and date templates, and the non-Han characters of every template.
It is about 190 KB. `print.json` records the same fields as `fonts.json` plus `not_in_upstream`, the
inventory characters Noto Sans JP itself lacks: ≒ from the JIS rows, ⁹ from a resource note, ₂ from the
name variant `SpO₂` and 严 from a Chinese reference range. A Japanese page that printed one would stop at
the renderer's glyph check rather than borrow it from the Chinese face. Two
changes besides subsetting keep the page faithful: every character gets its own glyph (a glyph shared by
U+0020 and U+00A0, or by 〜 and ～, comes back from the text layer as the other character), and the
units per em are scaled from 1000 to 2048 (at 1000 MuPDF's table layout wrapped `36歳` and `ID：1234`
between characters on rounding).

The licence obligations are met as for the OFL handwriting faces: the subset is renamed (`MG Print JA SANS`,
PostScript `MGPrint-jasans`), keeps the copyright and licence name records, records the modification in its
description record, and ships with the OFL text (`LICENSE-ja-sans.txt`).

To rebuild after adding Japanese wording (a character outside the subset fails
`tests/test_japanese.py::test_the_japanese_face_covers_every_character_a_japanese_page_can_print`, and a
Japanese page that prints it stops the render):

```bash
git clone --filter=blob:none --sparse https://github.com/google/fonts gf && cd gf
git sparse-checkout set ofl/notosansjp && cd ..
pip install fonttools
python scripts/build_print_fonts.py --fonts gf --write
```

The script refuses an upstream file that differs from the pin in `scripts/build_print_fonts.py::FONTS`,
and its output is byte-identical from run to run.
