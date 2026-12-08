"""The times a slip prints: workflow order, and no clock face shared between roles."""
from __future__ import annotations

import dataclasses
import random
from datetime import date, datetime

import pytest

from mirobody_gen import layout
from mirobody_gen.document import DATE_ROLES, print_dates

#: One label per role, in workflow order.
LABELS = ("采样时间", "接收时间", "检验时间", "审核时间", "报告时间", "打印时间")


@pytest.fixture(scope="module")
def family():
    registry = layout.build_registry(7)
    f = registry.family(registry.pools[("zh", "hospital")][0])
    return dataclasses.replace(f, date_labels=LABELS, date_format="YYYY-MM-DD HH:mm:ss")


def test_the_labels_name_every_role_in_order():
    assert tuple(map(layout.date_role, LABELS)) == DATE_ROLES


def test_no_two_roles_on_a_slip_share_seconds_and_order_holds(family):
    """Whole-minute and whole-hour offsets from one base time printed 10:06:30 collected, 15:06:30 reported."""
    for seed in range(500):
        dates = print_dates(random.Random(seed), family, date(2024, 5, 12))
        times = [datetime.fromisoformat(d["iso"]) for d in dates]
        assert len({t.second for t in times}) == len(times), dates
        assert times == sorted(times), dates
        assert [d["printed"] for d in dates] == [f"{t:%Y-%m-%d %H:%M:%S}" for t in times]
