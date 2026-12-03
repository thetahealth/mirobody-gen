"""Japanese lab slips: Japanese wording, fiction and units on the page; the reading it describes unchanged."""
from __future__ import annotations

import random
from datetime import datetime

import pytest

from mirobody_gen import layout, pairs, person, spec
from mirobody_gen.audit import privacy
from mirobody_gen.document import build_doc, format_date, group_of

SEED = 7
#: Simplified forms whose Japanese counterpart differs (検 not 检, 総 not 总): none may reach a Japanese page.
SIMPLIFIED_ONLY = set("检验细计报总单项结论异师红铁钙钾钠镁")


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


def test_the_page_has_no_simplified_chinese(slip):
    fitz = pytest.importorskip("fitz")
    from mirobody_gen.render import pdf

    _, doc = slip
    data, _ = pdf.render(doc, doc.dates[0]["iso"])
    text = "".join(page.get_text() for page in fitz.open(stream=data, filetype="pdf"))
    assert doc.family.institution in text
    assert not SIMPLIFIED_ONLY & set(text), sorted(SIMPLIFIED_ONLY & set(text))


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
