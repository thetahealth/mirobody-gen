"""The specimen a slip prints fits its panels: whole blood for a blood count, serum for chemistry."""
from __future__ import annotations

import random

import pytest

from mirobody_gen import layout, person, spec
from mirobody_gen.document import build_doc, specimen_kind

SEED = 7


def test_the_first_panel_that_takes_a_specimen_decides():
    assert specimen_kind(["vitals", "cbc", "inflammation"]) == "whole_blood"
    assert specimen_kind(["liver_full", "renal"]) == "serum"
    assert specimen_kind(["coagulation_full"]) == "plasma"
    assert specimen_kind(["renal_early"]) == "urine"
    assert specimen_kind(["vitals", "ecg"]) is None


@pytest.mark.parametrize("lang", ["zh", "en", "ja"])
@pytest.mark.parametrize("groups,kind", [(["cbc"], "whole_blood"), (["liver_full"], "serum")])
def test_a_slip_prints_a_specimen_of_its_kind(lang, groups, kind):
    p, enc = next((p, e) for p in person.build_cohort(SEED, 10) for e in person.encounters_for(p, SEED)
                  if {"wbc", "alt"} <= {r.key for r in e.readings})
    registry = layout.build_registry(SEED)
    t = spec.templates()
    printed = set()
    for i, family_id in enumerate(registry.pools[(lang, "hospital")][:30]):
        f = registry.family(family_id)
        doc = build_doc(random.Random(i), "d", p, enc, groups, f, {}, banner=False)
        printed.add(dict(doc.subject).get(t["subject_labels"][f.lang_group]["specimen"]))
    assert printed - {None} and printed - {None} <= set(t["specimen_words"][kind][lang])
