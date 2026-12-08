"""Typed access to the resources under mirobody_gen/resources.

This layer exists so the spec's structure isn't re-parsed everywhere it's used: reference intervals
come in five shapes (range / range_sex / upper / lower / qualitative), and if every caller
interpreted them itself, one of those interpretations would eventually get it wrong — surfacing only
as "the generated value doesn't make sense", which is hard to trace back.
"""

from __future__ import annotations

import copy
import functools
import json
import pathlib

PACKAGE = pathlib.Path(__file__).resolve().parent
RESOURCES = PACKAGE / "resources"


@functools.lru_cache(maxsize=None)
def _load(name: str) -> dict:
    path = RESOURCES / name
    if not path.is_file():
        raise FileNotFoundError(f"missing resource file {path}: the package is incomplete, or its "
                                 "build script under scripts/ needs to be run first")
    return json.loads(path.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=None)
def indicators() -> dict[str, dict]:
    """Indicator key -> catalogue entry."""
    return {item["key"]: item for item in _load("indicators.json")["indicators"]}


@functools.lru_cache(maxsize=None)
def panels() -> dict[str, list[str]]:
    """Panel name -> list of indicator keys, in catalogue order (the order items print on a report isn't random)."""
    out: dict[str, list[str]] = {}
    for item in _load("indicators.json")["indicators"]:
        out.setdefault(item["panel"], []).append(item["key"])
    return out


@functools.lru_cache(maxsize=None)
def typical_centers() -> dict[str, float]:
    """Population centre values for one-sided reference intervals. See `scripts/build_indicators.TYPICAL_CENTER`."""
    return _load("indicators.json").get("typical_center", {})


@functools.lru_cache(maxsize=None)
def measurement() -> dict:
    """The measurement-noise model shared by the generator and the clinical audit."""
    return _load("measurement.json")


@functools.lru_cache(maxsize=None)
def cohort() -> dict:
    """Cohort design. See `scripts/build_cohort.py`."""
    return _load("cohort.json")


def layout() -> dict:
    return _load("layout.json")


def hazards() -> dict:
    return _load("hazards.json")


def templates() -> dict:
    """Fixed text printed on the page. See the notes in `resources/templates.json`."""
    return _load("templates.json")


#: Wording groups with printed wording for every document kind, and those with wording for lab slips only.
DOC_LANGS = ("zh", "en")
SLIP_LANGS = ("ja",)


def doc_lang(lang: str, slip: bool = False) -> str:
    """The document-wording layer's language key.

    zh and en have wording for every document. ja has it for lab slips only: a lab slip (`slip=True`)
    prints in Japanese, while a check-up book, a clinic note, a diary sentence or a complaint falls back
    to en. Any other group introduced via `--lang-mix` changes **population composition** only (how many
    people go through which channel, device time zones, allele frequencies): a language's medical
    wording is a resource-layer project (a key under `resources/*.json`), not something a flag can add."""
    return lang if lang in DOC_LANGS or slip and lang in SLIP_LANGS else "en"


def wording_group(language: str) -> str:
    """The wording group of an institution or layout language: zh for either Chinese script."""
    return "zh" if language.startswith("zh") else language


def fiction() -> dict:
    """Fictional pool: person names, place names, institution names. See `scripts/build_fiction.py`."""
    return _load("fiction.json")


def narratives() -> dict:
    """Check-up report sections, findings, auxiliary exams and summary text; clinic-note fixed text, etc.
    See `scripts/build_profile.py`."""
    return _load("narratives.json")


def complaints() -> dict:
    """Symptom vocabulary for chief complaints and diary entries (matched against mirobody's ICPC-3
    symptom axis). See `scripts/build_profile.py`."""
    return _load("complaints.json")


def delivery() -> dict:
    """Difficulty-tier/scenario/severity weights for the delivered document shapes. See `scripts/build_profile.py`."""
    return _load("delivery.json")


def llm_prompts() -> dict:
    """Versioned prompts of the optional language-model layer."""
    return _load("llm_prompts.json")


@functools.lru_cache(maxsize=None)
def surface() -> dict:
    """How institutions write indicator names, with provenance tiers. See `mirobody_gen/surface.py`.

    The `generated` choices of `surface_generated.json` (`mirobody-gen propose`), when present, follow
    each indicator's list, which starts with the catalogue's own spelling."""
    out = copy.deepcopy(_load("surface.json"))
    if GENERATED.is_file():
        catalogue = indicators()
        for axis, by_key in json.loads(GENERATED.read_text(encoding="utf-8"))["axes"].items():
            field = GENERATED_AXES[axis]
            for key, choices in by_key.items():
                first = {"word": catalogue[key][field], "tier": "reference", "share": 0,
                         "sources": ["the catalogue (scripts/build_indicators.py)"]}
                out[axis]["indicators"].setdefault(key, [first]).extend(choices)
    return out


#: The `generated` tier's forms, and the axes they extend with the catalogue field each list starts from
GENERATED = RESOURCES / "surface_generated.json"
GENERATED_AXES = {"abbr_variants": "abbr", "name_synonyms": "zh"}


def app_screens() -> dict:
    """The smart-scale app page `app_screens.py` draws: tabs, titles, summary-card labels."""
    return _load("app_screens.json")


def handwriting() -> dict:
    """What a hand may write, the writing tiers, inks and paper. See `scripts/build_handwriting.py`."""
    return _load("handwriting.json")


_PARAPHRASES_ENABLED = False


def set_paraphrases(enabled: bool) -> None:
    """Switch the optional paraphrase resource on (``mirobody-gen build --paraphrase``); off by default."""
    global _PARAPHRASES_ENABLED
    _PARAPHRASES_ENABLED = enabled


@functools.lru_cache(maxsize=None)
def paraphrases() -> dict[str, list[str]]:
    """Template path → accepted paraphrases; empty when the optional resource is absent."""
    path = RESOURCES / "paraphrases.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("paraphrases", {})


def phrasings(path: str, original: str) -> list[str]:
    """The wordings available for one template: the original first, then its accepted paraphrases.

    With the resource absent or switched off this is ``[original]``, so callers that pick from it with
    their own seeded stream produce exactly the pre-paraphrase output."""
    if not _PARAPHRASES_ENABLED:
        return [original]
    return [original] + [p for p in paraphrases().get(path, []) if p != original]


def vocab() -> dict:
    """Machine identifiers the generator emits (vendor fields, scene and operator names, enumerations)."""
    return _load("vocab.json")


def streams() -> dict:
    """Continuous-stream devices and their export shapes, each with its source. See `scripts/build_streams.py`."""
    return _load("streams.json")


def genomics() -> dict:
    """Pharmacogenomic sites and vendor export formats. See `scripts/build_profile.py`."""
    return _load("genomics.json")


def reference_bounds(key: str, sex: str) -> tuple[float | None, float | None]:
    """(lower bound, upper bound). The side that doesn't exist is None.

    This is **the sole basis for deciding abnormal**: the generator flags against it, and the audit
    checks those flags against it too. Both sides reading from here is fine — it's a fact of the
    spec, not either side's own algorithm.
    """
    return bounds(indicators()[key]["reference"], sex)


def bounds(ref: list | None, sex: str) -> tuple[float | None, float | None]:
    """(lower bound, upper bound) of a reference shaped like a catalogue `reference`."""
    if not ref:
        return None, None
    kind = ref[0]
    if kind == "range":
        return float(ref[1]), float(ref[2])
    if kind == "range_sex":
        lo, hi = ref[1] if sex == "male" else ref[2]
        return float(lo), float(hi)
    if kind == "upper":
        return None, float(ref[1])
    if kind == "lower":
        return float(ref[1]), None
    return None, None


def reference_text(key: str, sex: str) -> str:
    """The **default** wording of a reference range as printed on a report. Dialect variants
    (`--`/`~`/`<=`/with units) are rewritten later by the layout layer."""
    ref = indicators()[key]["reference"]
    if not ref:
        return ""
    kind = ref[0]
    decimals = indicators()[key]["decimals"]

    def fmt(x: float) -> str:
        return f"{x:.{decimals}f}" if decimals else f"{x:g}"

    if kind == "qualitative":
        return str(ref[1])
    lo, hi = reference_bounds(key, sex)
    if kind == "upper":
        return f"<{fmt(hi)}"
    if kind == "lower":
        return f">{fmt(lo)}"
    return f"{fmt(lo)}-{fmt(hi)}"


def status_for(key: str, value: float | None, sex: str) -> str:
    """normal / high / low. Qualitative items and items with no reference range are always normal.

    Note the bounds are a **closed interval**: equal to the upper bound doesn't count as high. Real
    reports aren't fully consistent on this convention, but the generator must pick exactly one, or
    the audit's "flag matches the reference range" check has nothing to judge against.
    """
    if value is None:
        return "normal"
    lo, hi = reference_bounds(key, sex)
    if hi is not None and value > hi:
        return "high"
    if lo is not None and value < lo:
        return "low"
    return "normal"


def format_value(key: str, value: float) -> str:
    """Format to this indicator's printed significant digits. The audit's tolerance is derived from this same figure."""
    decimals = indicators()[key]["decimals"]
    return f"{value:.{decimals}f}" if decimals else f"{value:.0f}"
