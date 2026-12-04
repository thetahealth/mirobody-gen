"""Extra rows the corpus prints on purpose are told apart from the extractor's own (mirobody-gen#51)."""

from __future__ import annotations

import random
from datetime import date
from pathlib import Path

from mirobody_gen import corpus, hazards, layout, person
from mirobody_gen.harness import extra_rows
from mirobody_gen.harness import semantic_score as semantic


def _row(name, value, readable=True):
    return {"item_name": name, "item_value": value, "item_unit": "", "item_range": "", "is_abnormal": "1",
            "readable": readable, "unreadable_fields": [], "readings": []}


def _reading(index, kind="quantitative", role="current", value=1.0):
    return {"key": f"k{index}", "loinc": None, "canonical_value": value, "value_text": "", "unit_ucum": "",
            "value_kind": kind, "observed": None, "role": role, "expect_resolvable": False, "printed_row": index}


def checkup():
    """A check-up page: ALT in the table and again in a planted summary paragraph, a qualitative urine row,
    a findings section, a summary conclusion, a judgement grade and a subject field planted in the table."""
    return {
        "file": "files/book.pdf", "kind": "checkup_book", "hazards": [], "dates": [],
        "printed_rows": [_row("丙氨酸氨基转移酶(ALT)", "56"), _row("尿亚硝酸盐", "阳性"), _row("血红蛋白", "88", readable=False)],
        "readings": [_reading(0, value=56.0), _reading(1, kind="qualitative", value=None), _reading(2, value=88.0)],
        "distractors": [{"kind": "subject_field", "text": "年龄 36岁"},
                        {"kind": "summary_duplicate", "items": ["丙氨酸氨基转移酶(ALT) 56 U/L 偏高"]}],
        "blocks": [{"kind": "kv", "title": "内科", "section": "internal", "printed": [],
                    "items": [{"label": "心率", "value": "72次/分"}]},
                   {"kind": "narrative", "title": "腹部超声", "section": "abd_us", "printed": [],
                    "items": [{"label": "印象", "value": "脂肪肝（轻度）"}]}],
        "summary": [{"kind": "conclusion", "index": 1, "text": "丙氨酸氨基转移酶 56 U/L↑、尿亚硝酸盐 阳性",
                     "source": "lab:lab_liver"},
                    {"kind": "grade", "index": 1, "text": "肝功能：C（要复查）", "source": "judgement",
                     "area": "liver", "grade": "C"}],
    }


def pred(pid, name, value=None):
    return {"id": pid, "item_name": name, "loinc": None, "canonical_value": value, "unit_ucum": None,
            "observed": None, "role": None, "source_file": None}


def test_every_printing_explains_one_row_and_the_rest_stays_unexplained():
    preds = [pred("table", "丙氨酸氨基转移酶(ALT)", 56.0),          # the reading itself: matched, not extra
             pred("planted", "丙氨酸氨基转移酶(ALT)", 56.0),        # the summary paragraph the hazard planted
             pred("concluded", "丙氨酸氨基转移酶", 56.0),            # the check-up conclusion
             pred("urine", "尿亚硝酸盐"),                            # a qualitative reading the scorer leaves out
             pred("urine-again", "尿亚硝酸盐"),                      # ... restated in the conclusion
             pred("grade", "肝功能"),                                # the judgement grade
             pred("heart", "心率", 72.0), pred("liver", "脂肪肝"),   # the findings sections
             pred("age", "年龄", 36.0),                              # a planted subject field: the extractor's error
             pred("hb", "血红蛋白", 88.0),                           # read from a row printed unreadable
             pred("ghost", "总胆固醇", 6.2)]                         # printed nowhere
    doc = semantic.score([checkup()], [{"file": "files/book.pdf", "readings": preds}])["per_document"]["files/book.pdf"]
    assert doc["extra_rows_total"] == len(doc["extra_prediction_ids"]) == 10
    assert doc["extra_rows_explained"] == {"unscored_reading": 1, "findings": 2, "summary_duplicate": 1,
                                           "judgement": 1, "summary": 2}
    assert doc["extra_rows_unexplained"] == 3
    assert doc["unexplained_prediction_ids"] == ["age", "hb", "ghost"]
    assert doc["explained_prediction_ids"]["summary_duplicate"] == ["planted"]


def test_a_printing_explains_one_copy_and_a_third_copy_is_the_extractors():
    record = checkup()
    record["summary"] = []
    preds = [pred("table", "丙氨酸氨基转移酶(ALT)", 56.0), pred("planted", "丙氨酸氨基转移酶(ALT)", 56.0),
             pred("third", "丙氨酸氨基转移酶(ALT)", 56.0)]
    report = semantic.score([record], [{"file": "files/book.pdf", "readings": preds}])
    doc = report["per_document"]["files/book.pdf"]
    assert (doc["extra_rows_total"], doc["extra_rows_unexplained"]) == (2, 1)
    assert doc["unexplained_prediction_ids"] == ["third"]
    assert (report["extra_rows_total"], report["extra_rows_unexplained"]) == (2, 1)
    assert report["extra_rows_explained"]["summary_duplicate"] == 1


def _with_previous_column():
    """One printed row holding the current haemoglobin (scored) and the previous one (not scored), as a layout
    with a previous-result column prints it."""
    return {"file": "files/slip.pdf", "kind": "lab_slip", "hazards": [], "dates": [], "distractors": [],
            "blocks": [], "summary": [], "printed_rows": [_row("Hemoglobin", "135")],
            "readings": [_reading(0, value=135.0), _reading(0, role="previous", value=128.0)]}


def test_a_copy_of_the_current_value_is_not_explained_by_the_previous_column():
    def extra(*preds):
        report = semantic.score([_with_previous_column()], [{"file": "files/slip.pdf", "readings": list(preds)}])
        doc = report["per_document"]["files/slip.pdf"]
        return doc["explained_prediction_ids"], doc["unexplained_prediction_ids"]

    current = pred("current", "Hemoglobin", 135.0)
    assert extra(current, pred("copy", "Hemoglobin", 135.0)) == ({}, ["copy"])
    assert extra(current, pred("previous", "Hemoglobin", 128.0)) == ({"unscored_reading": ["previous"]}, [])
    labelled = {**pred("labelled", "Hemoglobin"), "role": "previous"}
    assert extra(current, labelled, pred("unlabelled", "Hemoglobin")) == \
        ({"unscored_reading": ["labelled"]}, ["unlabelled"])
    # one previous value explains one copy of it
    assert extra(current, pred("p1", "Hemoglobin", 128.0), pred("p2", "Hemoglobin", 128.0)) == \
        ({"unscored_reading": ["p1"]}, ["p2"])


def test_a_latin_name_is_mentioned_only_between_word_boundaries():
    assert extra_rows.mentions("ALT(GPT) 56 U/L↑, AST 40 U/L", "ALT")
    assert extra_rows.mentions("Hepatitis B surface antigen Positive", "Hepatitis B surface antigen (HBsAg)")
    assert not extra_rows.mentions("HbA1c 7.2 %↑", "Hb")
    assert not extra_rows.mentions("Total cholesterol 6.2", "C")


def test_a_document_without_extra_rows_reports_zero():
    record = checkup()
    report = semantic.score([record], [{"file": "files/book.pdf", "readings": [pred("t", "丙氨酸氨基转移酶(ALT)", 56.0)]}])
    doc = report["per_document"]["files/book.pdf"]
    assert (doc["extra_rows_total"], doc["extra_rows_unexplained"]) == (0, 0)
    assert set(doc["extra_rows_explained"]) == set(extra_rows.SOURCES)


def _generated_book():
    """A routine check-up from the generator whose institution prints judgement grades, with the summary
    duplicate planted."""
    p = person.build_cohort(7, 1)[0]
    registry = layout.Registry(7)
    for lang in ("zh", "en"):
        for index in registry.pools[(lang, "checkup_center")]:
            for seed in range(6):
                enc = person.encounter_for(p, date(2025, 3, 2), "routine", ["checkup"], random.Random(seed), "standard")
                family = registry.family(index)
                doc, = corpus.documents_for(random.Random(seed), p, enc, 0, family, {}, banner=False)
                if not any(d["kind"] == "summary_duplicate" for d in doc.distractors):
                    hazards._duplicated_summary(doc, random.Random(seed))
                record = corpus.record(doc, Path("/out/book.pdf"), Path("/out"), 1, [enc])
                if any(s["kind"] == "grade" for s in record["summary"]) and \
                        any(d["kind"] == "summary_duplicate" for d in record["distractors"]):
                    return record
    raise AssertionError("no generated check-up prints grades and a summary duplicate")


def test_a_generated_checkup_charges_the_extractor_only_for_what_the_corpus_did_not_print():
    """An extractor that stores every reading once, every restatement the corpus planted or printed by
    construction, and two rows of its own: only those two are unexplained."""
    record = _generated_book()
    rows, preds = record["printed_rows"], []
    for i, reading in enumerate(record["readings"]):
        row = rows[reading["printed_row"]] if reading["printed_row"] is not None else None
        if row and reading["value_kind"] == "quantitative" and reading["role"] == "current" and row["readable"] \
                and row["item_value"] and not {"item_name", "item_value"} & set(row["unreadable_fields"]):
            preds.append(pred(f"reading-{i}", row["item_name"], reading["canonical_value"]))
    planted = next(d for d in record["distractors"] if d["kind"] == "summary_duplicate")["items"]
    # each planted line is "<printed name> <value> <unit> <high/low>": restate it under the printed name
    restated = [max((r["item_name"] for r in rows if text.startswith(r["item_name"] + " ")), key=len)
                for text in planted]
    preds += [pred(f"planted-{i}", name) for i, name in enumerate(restated)]
    grades = [s for s in record["summary"] if s["kind"] == "grade"]
    preds += [pred(f"grade-{i}", s["text"].replace("：", ":").split(":")[0]) for i, s in enumerate(grades)]
    preds += [pred("own-1", "Made-up analyte"), pred("own-2", "另一个不存在的项目")]
    doc = semantic.score([record], [{"file": record["file"], "readings": preds}])["per_document"][record["file"]]
    assert doc["extra_rows_total"] == len(restated) + len(grades) + 2
    assert doc["unexplained_prediction_ids"] == ["own-1", "own-2"]
    assert doc["extra_rows_unexplained"] == 2
