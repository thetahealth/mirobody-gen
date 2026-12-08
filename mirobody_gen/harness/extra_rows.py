"""Which of a document's extra rows the corpus itself explains.

A prediction no truth reading takes is an extra row. Many of them restate something the corpus prints more
than once on purpose, and counting those against an extractor aims the fix at the wrong layer
(thetahealth/mirobody-gen#51, where "21–55 extra rows per check-up" mixed the two):

* `value.duplicated_in_summary`, an injected hazard (`hazards._duplicated_summary`), repeats up to four
  abnormal table rows in a summary paragraph and lists them in `distractors[]` (kind `summary_duplicate`);
* a check-up book prints each exam in its findings sections (`blocks[]`, kinds `kv` and `narrative`), again
  in the overall summary's conclusions, advice and critical-result notice, and again as a judgement grade
  (`summary[]`, kinds `conclusion`, `advice`, `critical` and `grade`; `book.py`);
* a printed reading the scorer leaves out of its truth (a qualitative result, a previous result) is a real
  row, not an extra one, though the scorer has nothing to match it to. A previous result shares its printed
  row with the current reading (`document.py`, a layout's previous-result column), so on such a row a
  prediction reads the reading whose value its own is nearest to, or without a value the one its role
  names: a second copy of the current value is the extractor's, not the previous column's.

`classify` attributes each extra row to at most one such printing, and each printing to at most one row (a
summary line to one row per name it prints), so a duplicate printed once explains one stored copy, never
two. What is left, `extra_rows_unexplained`, is the number an issue against an extractor can cite. A planted
look-alike printed once (`subject_field`, `meta_row`, `flag_row` in `distractors[]`) is not a duplicate:
storing a patient's age as a reading stays unexplained.

Names are compared as the scorers compare them (`score.name_similarity`, `score.relaxed`); a name is
mentioned in a line when its relaxed form occurs there, between word boundaries for a Latin name (`Hb` is
not mentioned in `HbA1c`). Elsewhere values never decide an attribution: a restatement may print the value
rounded or with its flag word.
"""

from __future__ import annotations

import math
import re

from .score import _PAREN, name_similarity, relaxed

#: Attribution order: a row is tried against the most specific printing first.
SOURCES = ("unscored_reading", "findings", "summary_duplicate", "judgement", "summary")


def mentions(text: str, name: str) -> bool:
    key = relaxed(name)
    if len(key) < 2:
        return False
    if key.isascii():
        words = " ".join(_PAREN.sub("", name).lower().split())
        return re.search(rf"(?<![0-9a-z]){re.escape(words)}(?![0-9a-z])", " ".join(text.lower().split())) is not None
    return key in relaxed(text)


def _slots(record: dict, scored: set[int]) -> dict[str, list[dict]]:
    """Every printing that can explain an extra row, by source. A slot is {"names": [...]} (the row's name
    must equal one of them) or {"text": ...} (the row's name must be mentioned in it)."""
    rows = record.get("printed_rows", [])
    out: dict[str, list[dict]] = {source: [] for source in SOURCES}
    readings = [r if isinstance(r, dict) else {} for r in record.get("readings", [])]
    for i, reading in enumerate(readings):
        index = reading.get("printed_row")
        if i in scored or type(index) is not int or not 0 <= index < len(rows):
            continue
        row = rows[index]
        # an unreadable row is a must-abstain row: a value read from it is a hallucination, not a real row
        if row.get("readable") and row.get("item_name") and row.get("item_value") \
                and not {"item_name", "item_value"} & set(row.get("unreadable_fields", [])):
            rivals = [r.get("canonical_value") for j, r in enumerate(readings)
                      if j in scored and r.get("printed_row") == index]
            out["unscored_reading"].append({"names": [row["item_name"]], "value": reading.get("canonical_value"),
                                            "role": reading.get("role"), "rivals": rivals})
    for block in record.get("blocks", []):
        if block.get("kind") not in ("kv", "narrative"):
            continue
        for item in block.get("items", []):
            names = [n for n in (item.get("label"), block.get("title")) if isinstance(n, str) and n]
            out["findings"].append({"names": names, "text": str(item.get("value") or "")})
    for distractor in record.get("distractors", []):
        if distractor.get("kind") == "summary_duplicate":
            out["summary_duplicate"] += [{"text": text} for text in distractor.get("items", [])]
    for line in record.get("summary", []):
        source = "judgement" if line.get("kind") == "grade" else "summary"
        out[source].append({"text": line.get("text", ""), "used": set()})
    return out


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _reads_this_reading(slot: dict, pred: dict) -> bool:
    """On a row that also prints a scored reading: whether the prediction reads the slot's reading rather
    than that one, by value (nearest wins, a tie is printed twice) or, without a value, by role."""
    rivals = [r for r in slot["rivals"] if _number(r)]
    value = pred.get("canonical_value")
    if _number(value) and _number(slot["value"]) and rivals:
        return abs(value - slot["value"]) <= min(abs(value - r) for r in rivals)
    return pred.get("role") == slot["role"]


def _takes(slot: dict, pred: dict) -> bool:
    name = pred.get("item_name") or ""
    if any(name_similarity(name, n) >= 0.8 for n in slot.get("names", [])):
        return not slot.get("rivals") or _reads_this_reading(slot, pred)
    if "text" not in slot or not mentions(slot["text"], name):
        return False
    return "used" not in slot or relaxed(name) not in slot["used"]


def classify(record: dict, extra: list[dict], scored: set[int] = frozenset()) -> dict:
    """`extra`: the predictions no truth reading took, each with `item_name` (and `id`, if any).
    `scored`: the indices into `record["readings"]` the scorer matched against, so that the other printed
    readings can explain a row. Returns the counts and, per source, which predictions it explains."""
    slots = _slots(record, set(scored))
    explained = {source: [] for source in SOURCES}
    unexplained = []
    for position, pred in enumerate(extra):
        name = pred.get("item_name") or ""
        label = pred.get("id", position)
        for source in SOURCES:
            slot = next((s for s in slots[source] if not s.get("spent") and _takes(s, pred)), None)
            if slot is not None:
                if "used" in slot:          # a summary line restates several rows, each once
                    slot["used"].add(relaxed(name))
                else:
                    slot["spent"] = True
                explained[source].append(label)
                break
        else:
            unexplained.append(label)
    return {"extra_rows_total": len(extra),
            "extra_rows_explained": {source: len(ids) for source, ids in explained.items()},
            "extra_rows_unexplained": len(unexplained),
            "explained_prediction_ids": {source: ids for source, ids in explained.items() if ids},
            "unexplained_prediction_ids": unexplained}
