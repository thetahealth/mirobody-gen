<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner-light.svg" alt="mirobody-gen" width="760">
</picture>

<p><b>Regenerable personal health data at scale.</b> Every report, wearable push, journal entry and genotype export is traceable to the rule that produced it, with row-level ground truth.</p>

[![checks](https://github.com/thetahealth/mirobody-gen/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/thetahealth/mirobody-gen/actions/workflows/checks.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3775A9)](pyproject.toml)
[![Data: synthetic only](https://img.shields.io/badge/data-synthetic%20only-2ea44f)](docs/PRIVACY.md)

**English** · [简体中文](README.zh-CN.md)

[Quickstart](#quickstart) · [Architecture](docs/ARCHITECTURE.md) · [Output schema](docs/SCHEMA.md) · [Privacy model](docs/PRIVACY.md) · [Changelog](CHANGELOG.md) · [Cite](CITATION.cff)

<table>
<tr>
<td align="center" width="25%"><b>4 delivery channels</b><br><sub>documents · phone health store · vendor cloud · genomics</sub></td>
<td align="center" width="25%"><b>2 truth layers</b><br><sub>what each printed cell says and what it means</sub></td>
<td align="center" width="25%"><b>62 hazard classes</b><br><sub>named on every file, with minimal pairs that isolate each one</sub></td>
<td align="center" width="25%"><b>Byte-identical</b><br><sub>the whole corpus regenerates from generator + seed</sub></td>
</tr>
</table>

</div>

This is a standalone generator. Its job is to produce **broad, realistic, fully-attributable
personal health data** — the lab slips, check-up books, clinic notes, wearable streams, phone
health-store batches, diary sentences and consumer-genomics exports that make up a real person's
record — fast (60 people in tens of seconds), accurately (values from mechanistic physiology and
public standards, derived quantities by their defining identities) and traceably (every number,
every layout convention, every hazard class declares its source, and the whole corpus regenerates
byte-identically from generator + seed).

What makes the output *checkable* rather than merely plausible:

- **two truth layers behind every printed cell** — what the page says (name, value, unit,
  reference range, flag, MedRepBench's five fields) *and* what it means (indicator key, LOINC
  code, UCUM unit, observation date);
- **named difficulty** — every file declares which hazard classes it carries, from a taxonomy of
  62 classes distilled from a real-corpus study (61 generatable in the text layer;
  `unit.glued_to_value` appears on 22% of real documents); minimal pairs isolate each hazard's
  causal cost;
- **no privacy exposure** — nothing is derived from a real person. Document *shape* statistics
  came from a private de-identified reference set as format tokens and aggregate counts only,
  each tagged with its `_source`, behind an allow-list `.gitignore`, a pre-commit privacy hook
  and an n-gram replay gate.

The corpus is longitudinal at the person level: 60 synthetic people across 8 archetypes, each
with multi-year event timelines, appear coherently across **four delivery channels** — documents,
phone health-store batches, vendor-cloud payloads and genomics — so "*did you merge this person's
lab slip with this person's wearable stream?*" is a checkable question.

[mirobody](https://github.com/thetahealth/mirobody) is the first consumer and proving ground: its
file pipeline, provider decoders, `/api/data` endpoint and genetics handler are exactly the four
channels above, and its decoder test-suite shapes pin our vendor payloads byte-for-byte. The
benchmark-facing article composes this corpus with [ESL-Bench](https://arxiv.org/abs/2604.02834)
to measure what is lost between the artefact a person holds and an already-structured record —
but the generator is useful anywhere realistic, truth-carrying health data is needed.

## The four delivery channels

| Channel | artefact | mirobody entry point |
| --- | --- | --- |
| **Documents** | lab slips, check-up books, clinic notes, ECG / ultrasound / imaging reports, home logs, app exports — as text-layer PDF, XLSX, CSV, and 24 scan / photo / copy / screenshot scenes (tiers T0–T6); optionally handwritten notebook logs, doctor's notes and hand-filled forms (H1–H3) | file upload pipeline |
| **Phone health store** | `devices/` batches of ≤500 records in Apple / Huawei / Xiaomi / Health Connect field names, ready to POST | `POST /api/data` |
| **Vendor cloud** | `vendor_signals/` byte-level HealthKit JSON, Garmin Health API (dailies / sleeps / bodyComps / activities / pulseOx), Oura v2 (activity / sleep / heartrate / spo2 / stress), WHOOP v2 (cycle / workouts / recovery) | `kernel/decoders/{apple,garmin,oura,whoop}.py` — output shape pinned against the acceptance records in [`mirobody/kernel/decoders/samples/`](https://github.com/thetahealth/mirobody/tree/main/mirobody/kernel/decoders/samples) |
| **Genomics** | WeGene, 23andMe, AncestryDNA, MyHeritage and VCF exports; 41 PGx sites + catalog subset + off-catalog sites at ancestry-correct allele frequencies, 1.5% no-call | genetics handler |

A person exists **longitudinally across all four channels**: the haemoglobin on the 2024 check-up
book, the resting heart rate in that week's Garmin dailies and the CYP2C19 diplotype in the
consumer-genomics file belong to one person with one event timeline. That identity is what makes
"*did you merge this person's lab slip with this person's wearable stream?*" a checkable question.
The vendor-cloud payloads are the phone store's own series in each vendor's API shape: HealthKit JSON
for every Apple Health store, and Garmin / Oura / WHOOP only for someone who wears a device and whose
store (Apple Health or Health Connect) is where that device writes, so a day's steps or resting heart
rate is the same number in `devices/` and in that day's Garmin daily.

## How the values are made

Knowledge-driven, not fitted to data:

- reference intervals from China's **WS/T 404 (biochemistry)** and **WS/T 405 (haematology)**
  series, clinical guidelines, and the national laboratory procedures manual;
- within- and between-subject biological variation from the public EFLM / Westgard database;
- 60 people across 8 archetypes (healthy, prediabetes→T2DM, dyslipidaemia on statin,
  iron-deficiency anaemia, thyroid disorder, CKD progression, fatty liver, hypertension), each
  with an event timeline (a statin started, an infection, a month of overtime) whose effects
  carry onset delays, magnitudes and half-lives; derived quantities (BMI, LDL, MCH/MCHC, eGFR,
  differential absolutes) computed by their defining identities — the public CV<sub>G</sub> values
  4.85%/2.8%/5.2% for MCV/MCHC/MCH are mutually consistent only under MCH = MCHC × MCV, so we
  enforce it;
- document *shape* (column sets, reference-range dialects, unit spellings, flag markers, page
  furniture) distilled from a private de-identified reference set that is not distributed; only
  format tokens and aggregate statistics entered the repo, each tagged with its `_source`, under
  an allow-list `.gitignore`, a pre-commit privacy hook, and an n-gram replay gate run on release
  candidates. Threat model: [docs/PRIVACY.md](docs/PRIVACY.md).

## Install

Python 3.11+, in a virtualenv (PyMuPDF and Pillow are only needed for rendering):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[render]"    # PDFs, spreadsheets, image tiers
pip install -e ".[dev]"       # + pytest, ruff
```

Rendering uses the font bundled with PyMuPDF, and for Japanese slips a Noto Sans JP subset bundled in
`mirobody_gen/render/fonts/`, so output is byte-identical across machines for the same seed. Handwritten pages (below) use the handwriting fonts bundled in `mirobody_gen/render/fonts/`
and Pillow's FreeType; they are byte-identical across machines with the same Pillow build, and their
truth is identical everywhere. A badly-named third-party `fitz` package shadows PyMuPDF's import; if `import fitz`
resolves to anything but PyMuPDF, uninstall the impostor (`pip uninstall fitz`) — the real one is
`pymupdf`.

## Quickstart

```bash
# 60 people, ~720 files, 12 minimal pairs (~38 s without image tiers; slower with them)
mirobody-gen build --seed 7 --out out/p3 --render --pairs 12

# Audits are acceptance gates, not optional post-processing
mirobody-gen audit-clinical     out/p3/manifest.jsonl                  # identities, bounds, flags, RCV, diagnoses
mirobody-gen audit-readability  out/p3/files.jsonl out/p3/pairs.jsonl  # every printed truth is on the page
mirobody-gen audit-privacy      --targets mirobody_gen/resources out/p3 # PII predicates, allow-lists, replay
mirobody-gen audit-fidelity     out/p3/files.jsonl                     # shape vs the reference aggregates

# Score an extractor against the two truth layers (predictions in MedRepBench format).
# `rules` reads text only: image tiers and scans get empty predictions, so its score is a floor.
mirobody-gen baselines rules out/p3/files.jsonl --out out/p3/pred_rules.jsonl
mirobody-gen score     out/p3/files.jsonl out/p3/pred_rules.jsonl
mirobody-gen score     out/p3/pairs.jsonl out/p3/pred_rules_pairs.jsonl --pairs
```

Cohort language composition is a build parameter, not a resource change:
`--lang-mix 'zh:0.45,en:0.4,ja:0.15'` reweights who writes in which language channel (device
timezones, brand shares and, for genomics, ancestry-appropriate allele frequencies follow the
group). A `ja` person's follow-up and specialist lab slips come from Japanese institutions and print in
Japanese: indicator names, H/L flags, `/μL`, `万/μL`, `g/dL` and `mg/dL` units, JCCLS reference
intervals and Reiwa dates, with the reading in canonical SI as everywhere else. Their check-up books, clinic notes and diary text fall
back to English, and so does any other group's wording.

Smoke builds: `--people 8`. `python -m mirobody_gen <command>` is equivalent to
`mirobody-gen <command>`.

## Clinical presentation profile

On by default; it answers clinician review of generated reports. An institution is drawn only if its
template prints a unit, a reference range and an abnormal flag for every result and keeps the patient's
name and sex out of the result rows; Simplified pages print no Traditional names; incident hazards stay off
rendered files (`--pairs` keep them). A maternal and child health hospital sees only women of reproductive
age with matching care, and a TCM hospital issues no Western outpatient record. Patient names match the
person's sex and are unique in a cohort; departments print only when the visit names one. Checkups print
ECG parameters with the tracing, not as a lab table, ultrasound as a text report that describes both
kidneys and both thyroid lobes, and no H. pylori antibody beside a breath test; red-cell indices are drawn
coherently. These are presentation rules (`mirobody_gen/clinical*.py`), not validated clinical facts. A
build records `"clinical_profile": true` in `generation.json`.

`--no-clinical` turns the profile off (`--surface off` likewise turns off the expression layer). Builds
of later versions also differ by the catalogue and truth changes in [CHANGELOG.md](CHANGELOG.md); to
reproduce a build made before the profile became the default, build commit `9723605` without
`--clinical`. `--clinical` is still accepted and changes nothing.

## Written forms: names, instructions, device units

```bash
mirobody-gen build --seed 7 --out out/p3 --render                    # --surface realistic (default)
mirobody-gen build --seed 7 --out out/fuzz --render --surface fuzz
```

The simulation decides what a row means; `mirobody_gen/surface.py` decides how an institution writes it.
Each written form in `resources/surface.json` carries a provenance tier: `observed` (an aggregate rate
distilled from the reference set), `reference` (a published standard or vendor specification), `field`
(a downstream consumer's bug report) or `generated` (proposed by a language model and accepted by a
contract). Only Simplified Chinese institutions vary, as the reference set measures nothing else. The
default `realistic` mode draws only observed forms at their measured rates: an
abbreviation run into the name (`白细胞WBC`), printed before it or after a space, an assay word
(`尿酸测定`) or a send-out mark (`尿酸#`, with a footnote). `fuzz` draws every tier at raised rates and
lets an institution's naming drift between template revisions; it is material for finding a consumer's
failures, not for realism numbers. `--surface off` prints names as builds made before this layer did. Every form names a hazard class (`name.*`) with row attribution, while the reading's key
and value stay those of the indicator; `--pairs` adds one minimal-contrast variant per class.

Abbreviations are an axis too: an institution may print its own (`肌酐(Cr)`, `空腹血糖(GLU)`), and
`fuzz` also prints `肌酐(Cre)`, the spelling a resolver once read as a culture code. The catalogue declares
such collisions (`confusable_with`: PCT is plateletcrit in % or procalcitonin in ng/mL).

Unit systems are drawn the same way, per institution and at the shares measured per language: about one
Chinese report in sixteen and five English ones in eight print glucose, lipids, creatinine, urate, bilirubin
and calcium in mg/dL. Such a row converts its printed value, range and flag; its reading stays canonical
SI (value, unit, LOINC), so one person's series can cross reports printed in two units and still be one
series. The catalogue lists the mass-concentration code for each conventional unit.

Medication instructions follow the same tiers (`mirobody_gen/sig.py`): each plan's canonical
`每日2次，每次500mg` is parsed into its intent, which `medications.jsonl` records (`timing`,
`slots_per_day`, `dose_per_slot`), and respelled in one dialect per plan. The reference set holds too
few complete instructions to estimate shares (under `min_support`), so `realistic` keeps the canonical
spelling; `fuzz` draws `每天`, `一日`, `一天`, `1日`, `一次` and spaced counts. `--pairs` also writes `sig_pairs.jsonl`, one
single-axis variant per spelling, including weekly and every-other-day schedules.

Device batches use the same switch: under `fuzz` a person's app sends sleep in milliseconds, seconds or
minutes (as the Fitbit Web API documents them) or hours (a field report), sometimes switching unit part way
through the series,
and `devices.jsonl` keeps each night's canonical minutes beside what was sent.

`fuzz` also draws consumer-app screenshots (`kind: app_screenshot`): for a frequent weigher, one smart-scale
page per tab (体重, 脂肪, 肌肉). The chart's values have no name but the selected tab, and the summary card
(goal, starting weight, latest weighing) repeats on every tab; the truth separates the chart's readings,
coded as device measurements, from that card (`screen_context`).

About 15% of the reference set's scanned PDFs (6 of 39) are hybrids: a scan whose hospital system stamped a
live header and footer off the image, so its text layer passes a "has text" check and holds no result.
Realistic builds deliver scanned PDFs that way at the measured share (`pdf_layers` in
`resources/delivery.json`); the record's `pdf_layers.needs_ocr` says it must be read from pixels.

## Handwriting

```bash
mirobody-gen build --seed 7 --out out/p3 --render --handwriting
```

`--handwriting` adds handwritten files to a rendered build, in Chinese and English, following each
person's and each institution's language: a notebook page of home blood pressure (`128/82` in one cell,
two readings), glucose (fasting and after meals) or morning weight, copied from the person's own device
series or physiology; a doctor's note in a clinic booklet with the vitals inline (`T 36.8°C P 72次/分
BP 130/85mmHg`, `Temp 36.8°C HR 72 RR 16 BP 124/80`); and the institution's printed form with its result
column filled in by hand. Each file records its writing tier — **H1** neat (regular-script Chinese,
print-like English), **H2** running hand, **H3** hard cursive, always a phone photo — and the hazards it
carries: a value struck through with the correction beside it (`hand.correction`), a ditto mark under a
date (`hand.ditto`), the unit written once in the header, vitals inline in prose. Pages go through the same
scan and phone-photo scenes as printed files, and a capture is kept only if every written value still
clears a legibility floor (digit height, ink contrast) measured on the delivered image; a page
that no capture keeps legible is not delivered.

The option is off by default: a build without it is byte-identical to the generator without this
feature, so published corpora keep their hashes; with it, every printed file and record is unchanged and
the handwritten records follow them in `files.jsonl`. The fonts are subsets of open-licensed Google Fonts
handwriting families (Ma Shan Zheng, Zhi Mang Xing, Liu Jian Mao Cao, Long Cang; Caveat, Homemade Apple,
Nanum Pen Script, Indie Flower), pinned by sha256, licences alongside: see
[mirobody_gen/render/fonts/README.md](mirobody_gen/render/fonts/README.md). A font is more regular than a
hand, even with per-glyph jitter: these pages approximate handwriting, they do not stand in for it.

## Continuous streams

```bash
mirobody-gen build --seed 7 --out out/p3 --continuous
```

`--continuous` adds the curves a wearer actually holds:

- **CGM sensor sessions.** A Dexcom G7/G6, FreeStyle Libre 2/3, Sibionics GS1 or iCan i3 reading every
  1–15 minutes for 10–15 days.
- **Intraday heart rate.** From the person's Apple Watch, Huawei or Android watch, Xiaomi band or Oura ring.

Both come from the same person and the same model as everything else. The glucose curve's daily mean is
the eAG of the person's expected HbA1c, so a sensor's GMI tracks the HbA1c on their lab slips, and
metformin moves both. Heart rate sits on the phone store's own resting rate and sleep record. Both streams
read one plan of the day (meals, a run, walking bouts that add up to the store's step count), so an
evening run is a heart-rate peak and a glucose dip at the same minute.

The sensor layer adds:

- interstitial lag;
- calibration drift;
- noise at the device's published accuracy;
- compression lows at night;
- warm-up;
- outages, which may be backfilled;
- for Libre 2, history lost when the sensor was not scanned within 8 hours.

Each device writes its own export shape, measured against public raw exports and vendor documentation:

- Dexcom Clarity CSV (BOM, all fields quoted, ragged rows, `Low`/`High`) and the Web API v3 (`39`/`401`,
  UTC beside local time).
- LibreView CSV (rows grouped by record type, account date format, out-of-range written as the limit).
- The Sibionics hospital CSV (Chinese header, newest first) and app workbook (`.xls` name over OOXML bytes).
- Medtronic CareLink CSV (sections under `-------` separators, newest first).
- What a wearer's own set-up adds: Nightscout entries as the server stores them, xDrip+'s SiDiary export,
  Tidepool's Excel or JSON export, a follower's Dexcom Share or LibreLinkUp snapshot.
- Apple Health `export.xml`, Oura API, Zepp Life CSV, and mirobody's `/api/data` batches.

Where an app hands over no readings at all (iCan, Yuwell, AiDEX, Sibionics' Chinese app), the wearer holds
a report, and so does the corpus. It is a PDF with a text layer in the vendor's own wording: iCan's, Yuwell's,
AiDEX's and Sibionics' reports, the IDC AGP Report v5, or the 2017 guideline's hospital CGM report sheet. Its metrics include TIR/TAR/TBR, GMI, CV, and the Chinese guideline's SD, MAGE, MODD and LAGE. Every
printed value is truth, so an extractor reading a report can be scored like one reading a lab slip.

The truth (`continuous.jsonl`) keeps, for every reading, the glucose or heart rate behind it, the gaps
and their causes, consensus CGM metrics and named `stream.*` hazards. Every device fact and format token
carries its source in `resources/streams.json`. [docs/DEVICE_FORMATS.md](docs/DEVICE_FORMATS.md) lists
the URLs, what each one established and how sure we are, and the formats not modelled yet: Medtronic 780G
pump exports, Nightscout API v3 and the Loop/Trio/AAPS uploaders, Garmin's real heart-rate map, the Fitbit
API's successor.

Off by default; a build without it is byte-identical to before.

`--apple-scenarios` writes, for everyone with a year or more of Apple Health data, the shapes an importer
meets later: the whole multi-year export, a re-import of two overlapping exports, and a trip abroad that
changes the printed UTC offset, each with the figure it should show per local date
(`apple_scenarios.jsonl`). Off by default.

## What a build produces

| Path | Content | Truth |
| --- | --- | --- |
| `manifest.jsonl` | one record per visit: readings in mirobody's extraction field names, diagnoses, events since the previous visit, package, complaints, findings | root of all truth |
| `people.jsonl` | one record per person: archetype, conditions, event timeline with magnitude / onset / half-life | attribution |
| `files/` + `files.jsonl` | one record per file: `printed_rows[]` (MedRepBench five fields), `readings[]` (LOINC, UCUM, observation date), layout summary, `hazards[]` with row attribution, tier / scene / operator parameters, `distractors[]`; handwritten files add `handwriting` (tier, hand, corrections, ditto marks, transcript, legibility) | extraction + standardisation |
| `pairs/` + `pairs.jsonl` | one clean base per visit, one variant per hazard class, aligned scan / photo / copy / screenshot views sharing the base truth | causal effect of one hazard |
| `devices/` + `devices.jsonl` | phone health-store batches | LOINC per record |
| `vendor_signals/` + `vendor_signals.jsonl` | vendor cloud payloads (see above) | expected catalogue metrics per record |
| `journal.jsonl` | one-sentence diaries in the person's words | entries a sentence should split into, with ICPC-3 codes |
| `genomics/` + `genomics.jsonl` | consumer-genomics exports | per-site genotype, call status, catalogue membership |
| `continuous/` + `continuous.jsonl` (`--continuous`) | CGM exports, Apple Health `export.xml`, wearable heart-rate files and batches | every reading with the true value behind it, gaps, CGM metrics, `stream.*` hazards |

Field-by-field definitions: [docs/SCHEMA.md](docs/SCHEMA.md).

## Determinism and audits

The corpus is a function of generator + seed (+ `--lang-mix`, + `--paraphrase`, + `--handwriting`, + `--no-clinical`, + `--surface`): two builds with
the same parameters are byte-identical, so `out/` is disposable and the generator plus the seed
**is** the artefact. Three audits gate a build (clinical, readability, privacy); fidelity reports
against reference aggregates; the test suite runs clinical + readability on a small build, and CI
runs the privacy gate with `--skip-replay` (the replay index needs the reference set and runs on
release machines, per [docs/PRIVACY.md](docs/PRIVACY.md)).

## Language models

No model runs in the data path: values, findings, layouts and images come from resources, code
and a seed. An optional layer (`mirobody-gen build --paraphrase`) asks a model for **rewordings
of narrative templates only**; candidates must keep every slot, number and locked term, stay in
the same language and carry no identifier, and the accepted paraphrases become a *resource* the
privacy gate scans as untrusted text. It is off by default; `mirobody-gen compare` shows what it
changed; the design note and contract live in the Chinese design folder (`docs/zh-CN/`, kept out of
the public tree — ask if you need it).

`mirobody-gen propose --axis synonym|abbr` grows the expression layer the same way: it asks a model,
one catalogue panel at a time, for other native names or abbreviations reports print for each
indicator, from the catalogue's own vocabulary (nothing from the reference set goes into a prompt).
A candidate must pass a deterministic contract (no qualifier, method word, value or added specimen;
not a spelling the indicator already has), must not be another indicator's spelling (those are kept
apart as collisions, material for `confusable_with`), and a second model (`--judge`) must read it as
the same test. Accepted forms land in `resources/surface_generated.json` as the `generated` tier, which
only `--surface fuzz` builds draw; they print as `name.synonym` or `name.abbr_variant` rows (the shipped
file holds 235 synonyms and 274 abbreviations from a first run, 2026-11-24). Without
`--models` it writes the request bundle and sends nothing.

## Status and the mirobody relationship

- This repository ships the generator, its audits and the scoring harness. mirobody 1.5.4's two
  evaluations build their corpora with it and score the product end to end through its own API:
  [`benchmarks/local_models`](https://github.com/thetahealth/mirobody/tree/main/benchmarks/local_models)
  (which answering model, seed 7, 6 people: questions, document extraction and journal sentences)
  and [`benchmarks/local_ocr`](https://github.com/thetahealth/mirobody/tree/main/benchmarks/local_ocr)
  (which document-OCR model, printed pages at seed 7 and a `--handwriting` build at seed 42). The
  corpus is not otherwise loaded by mirobody: there is no import of a build directory, and
  `vendor_signals/` payloads are fed to its decoder test-suite shapes by hand.
- The catalogue covers 180 indicators (158 quantitative, 20 qualitative, 2 categorical), 52 order
  groups, 5 package tiers, 7 departments, 17 auxiliary examinations and 55 named findings; every
  reference interval cites a public standard or guideline.
- What mirobody makes of a build is measured, not assumed. The catalogue records which mirobody its
  `expect_resolvable` was observed against (`_provenance.resolver`, now 1.6.2), and
  `resolve-coverage` reports the names that drift from it. `consumer-check out/fuzz`, run with
  mirobody's interpreter, puts a build's stress material through mirobody itself: every printed name
  through the resolver, per `name.*` class and with the names it reads as another analyte listed;
  every `sig_pairs.jsonl` spelling through its dose-instruction parser; every PDF layer view through
  its OCR decision.
- The benchmark positioning — provisionally **ESL-Doc**, composed with ESL-Bench — is worked out in
  a Chinese working article kept out of the public tree. The generator keeps this repository's
  name whatever the benchmark ends up called.

## Contributing, security, citation

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) — including what to do if you
believe a file in this repository is not synthetic — and [CITATION.cff](CITATION.cff). Apache 2.0.
