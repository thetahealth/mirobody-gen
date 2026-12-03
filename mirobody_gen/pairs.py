"""Minimal-contrast pairs: the same visit rendered clean, then with one hazard class at a time.

Same visit, same content, laid out once in a **clean layout**, then once more per **single** hazard
class turned on. The two files differ only in that one hazard, so the difference in extraction results
between them is that hazard's **causal effect**, not a correlation tangled up with a dozen other things
in the layout. This brings CheckList's [ribeiro2020beyond] invariance test (INV) to documents. One
catch: at the printed-truth layer, some hazards legitimately change the correct answer (after
`unit.missing`, the unit should no longer be extractable); what stays invariant is the semantic-truth
layer. So contrast pairs are scored against the semantic layer — this is exactly what the two truth
layers are for.

Aligned views (`view:<scene>`) bring PureDocBench's Clean / Digital Degraded / Real Degraded triplet
here: the same base, only the delivery form changes, truth unchanged.

`views="ordinary"` exports only the clean controls. Their records and
files match the bases in the default full set; this is a presentation choice, not
clinical validation. The full set keeps all named stressors and acquisition views.

`scope="checkup"` selects routine visits and builds a full report book once. Only
incident and capture variants are applied to copies: rebuilding a book under a
different layout could resample its non-table examinations. The default table
scope retains its layout variants; multi-page captures follow the all-pages
delivery policy.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import pathlib
import random

from . import book, hazards, layout, spec, surface
from .corpus import Institutions, home_institutions, record
from .delivery import render_doc
from .document import Doc, build_doc, split_encounter
from .model import Encounter, Person
from .render import degrade

PRESENTATION_POLICY = "paired-table-v2"
CHECKUP_PRESENTATION_POLICY = "paired-checkup-v1"
PAIR_VIEWS = ("all", "ordinary")
#: Prefix of a variant that is the control of another (`surface.controlled`), not a stressor
CONTROL = "control."
PAIR_SCOPES = ("tables", "checkup")


def clean_family(f: layout.Family) -> layout.Family:
    """Clean an institution's layout: turn off every layout-class hazard, keeping its column headers
    in the institution's own language."""
    cols = ("seq", "name", "result", "unit", "reference", "flag")
    headers = {r: (layout.spellings(r, f.language) or [r])[0] for r in cols}
    return dataclasses.replace(
        f, columns=cols, headers=headers, bilingual_header=False,
        reference_dialect="{lo}-{hi}", upper_dialect="<{hi}", lower_dialect=">{lo}",
        flag_high="↑", flag_low="↓", flag_normal="", flag_at="column", unit_at="column",
        unit_case="as_is", power_style="10^9/L", name_style="native", paren_style="ascii",
        sex_partitioned=False, subject_in_table=False, previous_column=False,
        date_labels=f.date_labels[:1] or ({"en": "Reported", "zh": "报告时间", "ja": "報告日"}[f.lang_group],),
        date_format="YYYY-MM-DD HH:mm", furniture=(), watermark=False, decimal_comma=False,
        fmt="pdf", rules="grid", name_join="paren", name_suffix="", name_suffix_share=0.0,
        name_marker="", name_marker_share=0.0, abbr_variants="", name_synonyms="", unit_system="SI")


def _drop(cols: tuple[str, ...], role: str) -> tuple[str, ...]:
    return tuple(c for c in cols if c != role)


#: The worded flags a layout prints instead of arrows, per wording group.
TEXT_FLAGS = {"en": ("High", "Low"), "zh": ("偏高", "偏低"), "ja": ("高値", "低値")}

#: Layout-class hazard -> what to change on the clean layout to turn on just this one.
TOGGLES = {
    "unit.glued_to_value": lambda f: dict(unit_at="value", columns=_drop(f.columns, "unit")),
    "unit.glued_to_reference": lambda f: dict(unit_at="reference_amp", columns=_drop(f.columns, "unit")),
    "unit.missing": lambda f: dict(unit_at="none", columns=_drop(f.columns, "unit")),
    "reference.absent": lambda f: dict(columns=_drop(f.columns, "reference")),
    "table.bilingual_header": lambda f: dict(bilingual_header=f.language != "en"),
    "reference.separator_dialect": lambda f: dict(reference_dialect="{lo}--{hi}"),
    "flag.text_dialect": lambda f: dict(zip(("flag_high", "flag_low"), TEXT_FLAGS[f.lang_group])),
    "flag.arrow_glued": lambda f: dict(flag_at="glued", columns=_drop(f.columns, "flag")),
    "value.flag_combined_in_cell": lambda f: dict(flag_at="spaced", flag_high="H", flag_low="L",
                                                  columns=_drop(f.columns, "flag")),
    "value.parenthetical": lambda f: dict(flag_at="paren", flag_high="H", flag_low="L",
                                          columns=_drop(f.columns, "flag")),
    "unit.superscript": lambda f: dict(power_style="×10^9/L"),
    "unit.case_variant": lambda f: dict(unit_case="lower"),
    "reference.sex_partitioned": lambda f: dict(sex_partitioned=True),
    "meta.subject_field_as_indicator": lambda f: dict(subject_in_table=True),
    "value.multiple_per_row": lambda f: dict(previous_column=True, columns=f.columns[:3] + ("previous",) + f.columns[3:],
                                             headers={**f.headers, "previous": spec.templates()["previous_header"][f.language]}),
    "table.row_label_as_column": lambda f: dict(columns=("category",) + f.columns,
                                                headers={**f.headers, "category": (layout.spellings("category", f.language) or ["category"])[0]}),
    "meta.date_format_dialect": lambda f: dict(date_format="YYYYMMDD"),
    "meta.multiple_dates": lambda f: dict(date_labels=tuple(
        spec.templates()["multiple_dates"][f.lang_group])),
    "ocr.noise_text": lambda f: dict(watermark=True),
    "value.blank_column": lambda f: dict(columns=f.columns + ("note",),
                                         headers={**f.headers, "note": (layout.spellings("note", f.language) or ["note"])[0]}),
    "value.decimal_comma": lambda f: dict(decimal_comma=f.language == "en"),
}


def render_pairs(seed: int, people: list[Person], encounters: dict[str, list[Encounter]],
                 out_dir: pathlib.Path, n_pairs: int, banner: bool = True, *, views: str = "all",
                 scope: str = "tables") -> list[dict]:
    if views not in PAIR_VIEWS:
        raise ValueError(f"Unknown pair views {views!r}; choose from {PAIR_VIEWS}")
    if scope not in PAIR_SCOPES:
        raise ValueError(f"Unknown pair scope {scope!r}; choose from {PAIR_SCOPES}")
    checkup = scope == "checkup"
    policy = CHECKUP_PRESENTATION_POLICY if checkup else PRESENTATION_POLICY
    presentation_scope = "checkup_document" if checkup else "table_extraction"
    registry = layout.build_registry(seed)
    process = Institutions(registry, seed)
    pool = [(p, e) for p in people for e in encounters[p.person_id]
            if (e.exam_type == "routine" if checkup else e.exam_type != "routine") and len(e.readings) >= 5]
    pick = random.Random(f"pairs:{seed}")
    chosen = pick.sample(pool, min(n_pairs, len(pool)))
    root = out_dir / "pairs"
    records: list[dict] = []
    for k, (person, enc) in enumerate(chosen):
        _, home = home_institutions(seed, person, process)
        base_family = clean_family(registry.family(home["checkup_center" if checkup else "hospital"]))
        pair_id = f"checkup{k:03d}" if checkup else f"pair{k:03d}"
        groups = [g for s in split_encounter(random.Random(f"{pair_id}:split"), enc) for g in s]
        # The previous visit's values: only the "previous result" column variant prints them; they're
        # absent from every other variant.
        earlier = [e for e in encounters[person.person_id] if e.exam_date < enc.exam_date]
        previous = {r.key: (r.value, e.exam_date.isoformat()) for e in earlier for r in e.readings}

        def build(family: layout.Family) -> Doc:
            builder = book.build_book if checkup else build_doc
            doc = builder(random.Random(f"{pair_id}:doc"), f"{pair_id}", person, enc, groups,
                          family, previous, banner=banner)
            return doc

        base = build(base_family)
        variants: list[tuple[str, Doc]] = [("base", base)]
        if views == "all":
            if not checkup:
                for name, toggle in {**TOGGLES, **surface.toggles()}.items():
                    fam = dataclasses.replace(base_family, **toggle(base_family))
                    if fam == base_family:
                        continue
                    variants.append((name, build(fam)))
                for name, (control, toggle) in surface.controlled().items():
                    ctrl = dataclasses.replace(base_family, **control(base_family))
                    fam = dataclasses.replace(ctrl, **toggle(ctrl))
                    if fam != ctrl:                            # the variant first: its control follows only if kept
                        variants += [(name, build(fam)), (CONTROL + name, build(ctrl))]
            for name in sorted(hazards.INCIDENTS):
                doc = copy.deepcopy(base)
                hazards.inject(doc, random.Random(f"{pair_id}:{name}"), only=[name])
                if name in doc.hazards:
                    variants.append((name, doc))
        kept: set[str] = set()
        for name, doc in variants:
            doc.doc_id = f"{pair_id}_{name}"
            hazards.detect(doc)
            controls = name.removeprefix(CONTROL) if name.startswith(CONTROL) else None
            if controls and controls not in kept:
                continue                                   # its variant changed nothing here
            if not controls and name != "base" and name not in doc.hazards:
                continue                                   # this content gives that hazard class nothing to act on
            kept.add(name)
            pair = {"pair_id": pair_id, "variant": name}
            if controls:
                pair["controls"] = controls
            elif any(v == CONTROL + name for v, _ in variants):
                pair["control"] = CONTROL + name
            path, pages, delivery = render_doc(doc, root, f"{pair_id}/{name}")
            records.append(record(doc, path, out_dir, pages, [enc],
                                  {"pair": pair,
                                   "presentation": {"policy_version": policy,
                                                    "scope": presentation_scope,
                                                    "purpose": "stress" if name != "base" and not controls
                                                    else "ordinary"}},
                                  delivery=delivery))
        if views == "ordinary":
            continue
        # Aligned views: the same base, only the delivery form changes. Truth is unchanged down to the
        # last character; only the pixels differ — PureDocBench's Clean / Digital Degraded / Real
        # Degraded triplet, brought here.
        for scene in ("flatbed_scan", "app_enhanced", "phone_flat_top", "phone_creased", "photocopy", "screenshot"):
            doc = copy.deepcopy(base)
            doc.doc_id = f"{pair_id}_view_{scene}"
            hazards.detect(doc)
            # A book has multiple pages. Single-image encoders retain only page one;
            # use an image PDF for checkup captures, including screenshot scenes.
            container = "scanpdf" if checkup else ("png" if scene == "screenshot" else "jpg")
            delivery = {"tier": degrade.TIER_OF_SCENE[scene], "scene": scene, "severity": "moderate", "ops": [],
                        "container": container, "annotations": []}
            path, pages, delivery = render_doc(doc, root, f"{pair_id}/view_{scene}", delivery=delivery)
            records.append(record(doc, path, out_dir, pages, [enc],
                                  {"pair": {"pair_id": pair_id, "variant": f"view:{scene}"},
                                   "presentation": {"policy_version": policy,
                                                    "scope": presentation_scope, "purpose": "stress"}},
                                  delivery=delivery))
        # PDF layer views (thetahealth/mirobody#304): the page scanned in the same scene (each view draws its
        # own noise) as an image-only PDF, as a hybrid page whose stamped header and footer are live text,
        # as a searchable scan, and the born-digital page over a letterhead image. Only the first two need
        # OCR; a text-layer check alone cannot tell which.
        layered = [("hybrid_pdf", "hybridpdf"), ("searchable_pdf", "ocrpdf"), ("letterhead_pdf", None)]
        for view, container in ([] if checkup else [("scan_pdf", "scanpdf")]) + layered:
            doc = copy.deepcopy(base)
            doc.doc_id = f"{pair_id}_view_{view}"
            hazards.detect(doc)
            delivery = {"tier": "T0", "scene": None, "severity": None, "ops": [], "container": "pdf",
                        "annotations": [], "background": "letterhead"} if container is None else \
                {"tier": "T2", "scene": "flatbed_scan", "severity": "moderate", "ops": [], "container": container,
                 "annotations": []}
            path, pages, delivery = render_doc(doc, root, f"{pair_id}/view_{view}", delivery=delivery)
            records.append(record(doc, path, out_dir, pages, [enc],
                                  {"pair": {"pair_id": pair_id, "variant": f"view:{view}"},
                                   "presentation": {"policy_version": policy,
                                                    "scope": presentation_scope, "purpose": "stress"}},
                                  delivery=delivery))
    with (out_dir / "pairs.jsonl").open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return records
