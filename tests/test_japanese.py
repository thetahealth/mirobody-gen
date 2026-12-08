"""Japanese lab slips: Japanese wording, fiction and units on the page; the reading it describes unchanged."""
from __future__ import annotations

import hashlib
import importlib.util
import pathlib
import random
from datetime import datetime

import pytest

from mirobody_gen import layout, pairs, person, spec
from mirobody_gen.audit import privacy
from mirobody_gen.document import build_doc, format_date, group_of

SEED = 7
REPO = pathlib.Path(__file__).resolve().parent.parent
#: Simplified forms whose Japanese counterpart differs (検 not 检, 総 not 总): none may reach a Japanese page.
SIMPLIFIED_ONLY = set("检验细计报总单项结论异师红铁钙钾钠镁")
#: Characters Japanese and Chinese type draw differently (mirobody-gen#51): 直's inner strokes, the box at
#: the top of 骨, the first stroke of 化's right half. All three are printed on Japanese slips.
REGIONAL_FORMS = "直骨化"


def _visit():
    for p in person.build_cohort(SEED, 10):
        for enc in person.encounters_for(p, SEED):
            if {"wbc", "rbc", "plt", "hgb", "alt"} <= {r.key for r in enc.readings}:
                return p, enc
    raise AssertionError("no visit with a blood count and liver enzymes")


@pytest.fixture(scope="module")
def slip():
    p, enc = _visit()
    registry = layout.build_registry(SEED)
    family = registry.family(registry.pools[("ja", "hospital")][0])
    groups = list(dict.fromkeys(group_of(r.key) for r in enc.readings))
    return p, build_doc(random.Random("ja"), "d", p, enc, groups, family, {}, banner=False)


def test_the_family_prints_japanese_in_japanese_units(slip):
    _, doc = slip
    assert doc.family.language == doc.family.lang_group == "ja"
    assert doc.family.unit_system == "ja"
    assert doc.family.institution in {i["name"] for i in spec.fiction()["institutions"] if i["language"] == "ja"}


def test_names_come_from_the_japanese_catalogue_and_pool(slip):
    _, doc = slip
    catalogue = spec.indicators()
    for reading in doc.readings:
        row = doc.printed[reading.printed_row]
        if len(row.readings) == 1:                      # blood pressure joins two readings under 血圧
            assert row.item_name.startswith(catalogue[reading.key]["ja"]), row.item_name
    name = dict(doc.subject)["氏名"]
    assert "　" in name and name in spec.fiction()["person_names_ja"]


def test_counts_and_masses_convert_but_the_reading_stays_si(slip):
    _, doc = slip
    catalogue = spec.indicators()
    by_key = {r.key: r for r in doc.readings}
    for key, unit in (("wbc", "/μL"), ("rbc", "万/μL"), ("plt", "万/μL"), ("hgb", "g/dL")):
        reading, ja = by_key[key], catalogue[key]["ja_unit"]
        row = doc.printed[reading.printed_row]
        assert reading.loinc == catalogue[key]["loinc"] and row.item_unit == unit
        assert float(row.item_value) == pytest.approx(reading.canonical_value * ja["factor"],
                                                      abs=0.51 * 10 ** -ja["decimals"])


def test_ranges_are_jccls_and_flags_follow_them(slip):
    p, doc = slip
    catalogue = spec.indicators()
    checked = 0
    for reading in doc.readings:
        row = doc.printed[reading.printed_row]
        own = catalogue[reading.key].get("ja_reference")
        if reading.role == "previous" or not own or len(row.readings) != 1 or not row.item_range:
            continue
        lo, hi = spec.bounds(own, p.sex)
        value = float(row.item_value)
        assert row.is_abnormal == ("1" if hi is not None and value > hi or lo is not None and value < lo else "0")
        checked += 1
    wbc = doc.printed[next(r.printed_row for r in doc.readings if r.key == "wbc")]
    assert "3300" in wbc.item_range and "8600" in wbc.item_range
    assert checked >= 5


def test_japanese_layouts_print_japanese_dates_and_never_glue_a_flag():
    registry = layout.build_registry(SEED)
    families = [registry.family(x) for (lang, _), pool in registry.pools.items() if lang == "ja" for x in pool]
    assert {f.date_format for f in families} <= {d["value"] for d in spec.templates()["date_formats_ja"]}
    assert all(f.flag_at != "glued" for f in families)


@pytest.fixture(scope="module")
def page(slip):
    fitz = pytest.importorskip("fitz")
    from mirobody_gen.render import pdf

    _, doc = slip
    data, _ = pdf.render(doc, doc.dates[0]["iso"])
    return fitz.open(stream=data, filetype="pdf")


def test_the_page_has_no_simplified_chinese(slip, page):
    _, doc = slip
    text = "".join(p.get_text() for p in page)
    assert doc.family.institution in text
    assert not SIMPLIFIED_ONLY & set(text), sorted(SIMPLIFIED_ONLY & set(text))


# ── The printed face (mirobody-gen#51) ───────────────────────────────


def _build_script():
    loader = importlib.util.spec_from_file_location("build_print_fonts", REPO / "scripts" / "build_print_fonts.py")
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module


def _japanese_face():
    """The face record a Japanese page prints in; a KeyError when `fonts/` has none."""
    from mirobody_gen.render import typeface

    face_id = typeface.BY_GROUP["ja"]
    return face_id, typeface.faces()[face_id]


def test_fonts_hold_a_japanese_face_under_a_licence_that_allows_redistribution():
    from mirobody_gen.render import typeface

    face_id, meta = _japanese_face()
    data = (typeface.FONT_DIR / meta["file"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == meta["sha256"]
    assert len(data) < 1_000_000, "the repository refuses files over 1 MB"
    assert meta["license"] == "OFL-1.1"
    assert "SIL OPEN FONT LICENSE" in (typeface.FONT_DIR / meta["license_file"]).read_text(encoding="utf-8").upper()
    # the build script's pin is the upstream file the subset was cut from
    assert meta["upstream_sha256"] == _build_script().FONTS[face_id]["sha256"]
    # a Modified Version may not keep the Reserved Font Name: the subset is renamed
    assert "Noto" not in typeface.for_group("ja").font.name and meta["renamed_to"] in typeface.for_group("ja").font.name


def test_the_japanese_face_covers_every_character_a_japanese_page_can_print():
    import fitz

    from mirobody_gen.render import typeface

    _, meta = _japanese_face()
    font = fitz.Font(fontbuffer=(typeface.FONT_DIR / meta["file"]).read_bytes())
    assert {chr(c) for c in font.valid_codepoints()} == set(meta["coverage"])
    missing = set(_build_script().inventory()) - set(meta["coverage"]) - set(meta["not_in_upstream"])
    assert not missing, f"rebuild with scripts/build_print_fonts.py: {''.join(sorted(missing))}"


def _drawn(face, ch: str, n: int = 48):
    """`ch` drawn in `face` the way the renderer stamps page furniture, cropped to its ink and sampled on an
    n x n grid, so two faces compare by the shape of the glyph and not by where it sits."""
    import fitz
    import numpy as np

    doc = fitz.open()
    page = doc.new_page(width=200, height=200)
    page.insert_font(fontname=face.name, fontbuffer=face.buffer)
    page.insert_text((20, 160), ch, fontname=face.name, fontsize=140)
    pix = page.get_pixmap(dpi=72, colorspace=fitz.csGRAY)
    ink = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width) < 128
    ys, xs = np.nonzero(ink)
    ink = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    rows = ((np.arange(n) + 0.5) * ink.shape[0] / n).astype(int)
    cols = ((np.arange(n) + 0.5) * ink.shape[1] / n).astype(int)
    return ink[rows][:, cols]


@pytest.mark.parametrize("ch", REGIONAL_FORMS)
def test_japanese_and_chinese_pages_draw_regional_forms_differently(ch):
    """With one face for both, the two drawings are the same pixels: this fails when Japanese falls back to
    the built-in Chinese face."""
    pytest.importorskip("fitz")
    from mirobody_gen.render import typeface

    assert typeface.for_group("zh") is typeface.BUILT_IN
    ja, zh = typeface.for_group("ja"), typeface.for_group("zh")
    assert not ja.missing(ch)
    assert (_drawn(ja, ch) != _drawn(zh, ch)).any(), ch


def test_a_japanese_slip_embeds_only_the_japanese_face(slip, page):
    from mirobody_gen.render import typeface

    _, doc = slip
    assert set(REGIONAL_FORMS) & set("".join(p.get_text() for p in page)), "the slip should print 直, 骨 or 化"
    fonts = {f[3].split("+")[-1] for p in page for f in p.get_fonts()}
    assert fonts == {typeface.for_group("ja").font.name}, fonts


def test_every_character_of_the_japanese_face_reads_back_as_itself():
    """Page furniture is `insert_text`: a glyph two characters share comes back as one of them (a space as a
    no-break space), so the text layer would no longer say what the page prints."""
    import fitz

    from mirobody_gen.render import typeface

    face, (_, meta) = typeface.for_group("ja"), _japanese_face()
    lines = ["|" + meta["coverage"][i:i + 40] + "|" for i in range(0, len(meta["coverage"]), 40)]
    page = fitz.open().new_page(width=1200, height=40 + 22 * len(lines))
    page.insert_font(fontname=face.name, fontbuffer=face.buffer)
    for i, line in enumerate(lines):
        page.insert_text((20, 30 + 22 * i), line, fontname=face.name, fontsize=14)
    read = ["".join(c["c"] for span in line["spans"] for c in span["chars"])
            for block in page.get_text("rawdict")["blocks"] for line in block["lines"]]
    assert read == lines


@pytest.mark.parametrize("container", ["hybridpdf", "ocrpdf"])
def test_a_scanned_japanese_slip_keeps_the_face_in_its_text_layer(slip, tmp_path, container):
    fitz = pytest.importorskip("fitz")
    from mirobody_gen.delivery import render_doc
    from mirobody_gen.render import typeface

    _, doc = slip
    delivery = {"tier": "T2", "scene": "flatbed_scan", "severity": "moderate", "ops": [], "annotations": [],
                "container": container}
    path, _, _ = render_doc(doc, tmp_path, container, delivery=delivery)
    pdf = fitz.open(path)
    assert {f[3].split("+")[-1] for p in pdf for f in p.get_fonts()} == {typeface.for_group("ja").font.name}
    assert doc.family.institution in "".join(p.get_text() for p in pdf)


@pytest.mark.parametrize("when,pattern,printed", [
    (datetime(2024, 11, 13), "{era}年M月D日", "令和6年11月13日"),
    (datetime(2019, 5, 1), "{era}年M月D日", "令和元年5月1日"),
    (datetime(2019, 4, 30), "{era_r}.MM.DD", "H31.04.30"),
    (datetime(2024, 11, 13), "{era_r}.MM.DD", "R6.11.13"),
])
def test_japanese_era_dates(when, pattern, printed):
    assert format_date(when, pattern) == printed


def test_a_clean_japanese_layout_keeps_japanese_wording():
    registry = layout.build_registry(SEED)
    f = pairs.clean_family(registry.family(registry.pools[("ja", "hospital")][0]))
    assert set(f.headers.values()) <= {s for spellings in spec.templates()["column_headers_ja"].values() for s in spellings}
    assert set(f.date_labels) <= {d["value"] for d in spec.templates()["date_labels_ja"]} | {"報告日"}
    assert pairs.TOGGLES["flag.text_dialect"](f) == {"flag_high": "高値", "flag_low": "低値"}


def test_only_lab_slips_have_japanese_wording():
    assert spec.doc_lang("ja", slip=True) == "ja"
    assert spec.doc_lang("ja") == "en"
    assert spec.doc_lang("ko", slip=True) == "en"
    assert spec.doc_lang("zh") == "zh"


def test_the_privacy_gate_reads_japanese_names_and_institutions():
    names, institutions, types = privacy.load_fiction()
    pooled = spec.fiction()["person_names_ja"][0]
    text = f"氏名：{pooled}\n依頼医：未登録　太郎\n東西総合病院"  # privacy-gate:ok deliberately built counter-example outside the pool
    flagged = [m.group(1) for m in privacy.NAME_FIELD.finditer(text) if m.group(1) not in names]
    assert flagged == ["未登録　太郎"]
    found = [next(g for g in m.groups() if g) for m in privacy.INSTITUTION.finditer(text)]
    assert [x for x in found if not privacy.institution_ok(x, institutions, types)] == ["東西総合病院"]
    own = next(i["name"] for i in spec.fiction()["institutions"] if i["language"] == "ja")
    assert privacy.institution_ok(own, institutions, types)
