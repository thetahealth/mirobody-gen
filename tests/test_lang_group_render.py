"""`--lang-mix ja:1 --render` runs the real build end to end.

ja has wording for lab slips only (`spec.doc_lang`): a visit whose every file is a lab slip may go to a
Japanese institution, and every other document falls back to English, while the demographic group stays
`ja` for device time zones. Before the fallback existed, ordinary visits passed the demographic group
straight to the institution pools and the build died with KeyError ('ja', 'hospital') before writing any
file.
"""

import collections
import json
import re

from mirobody_gen import build, person


def test_ja_population_builds_and_renders(tmp_path, monkeypatch):
    monkeypatch.setattr(person, "_LANG_MIX", person._LANG_MIX)
    out = tmp_path / "ja"
    build.main(["--seed", "7", "--people", "2", "--lang-mix", "ja:1", "--render", "--out", str(out)])

    records = [json.loads(line) for line in (out / "files.jsonl").open(encoding="utf-8")]
    assert records and all((out / r["file"]).is_file() for r in records)
    # lab slips may print in Japanese; everything else falls back to en, and cross-language visits may be zh
    languages = collections.Counter(r["language"] for r in records)
    assert set(languages) <= {"en", "zh-Hans", "ja"} and languages["ja"] and languages["en"] > languages["zh-Hans"]
    assert {r["kind"] for r in records if r["language"] == "ja"} == {"lab_slip"}

    assert {person.person_lang(7, pid) for pid in ("p001", "p002")} == {"ja"}
    offsets = collections.Counter(re.findall(r'T\d\d:\d\d:\d\d([+-]\d\d:\d\d)"',
                                             (out / "devices.jsonl").read_text(encoding="utf-8")))
    assert offsets and set(offsets) == {"+09:00"}
