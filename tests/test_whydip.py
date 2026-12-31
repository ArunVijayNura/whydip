import numpy as np
import pandas as pd
import pytest

from whydip.diagnose import METHODS, Answer, label, right, scan, whydip
from whydip.simulate import BROKEN, CELLS, EVERYONE, HIDDEN, KINDS, MIX, NOISE, TRACKING, inside, make_shop


def share_right(kind, n=30, **options):
    shops = [make_shop(i, kind, **options) for i in range(n)]
    return np.mean([right(whydip(df), truth) for df, truth in shops])


@pytest.mark.parametrize("kind", list(KINDS))
def test_finds_each_kind_of_cause(kind):
    assert share_right(kind) >= 0.8


def test_the_same_seed_gives_the_same_shop():
    a, b = make_shop(7), make_shop(7)
    assert a[0].equals(b[0]) and a[1] == b[1]


def test_group_shares_add_up():
    assert CELLS["share"].sum() == pytest.approx(1)


def test_parts_explain_the_whole_change():
    df, _ = make_shop(3, MIX)
    p = whydip(df).parts
    together = (1 + p["tracking"]) * (1 + p["visitors"]) * (1 + p["behaviour"]) - 1
    assert together == pytest.approx(p["total"])


def test_a_mix_change_is_not_blamed_on_the_product():
    df, _ = make_shop(5, MIX)
    assert whydip(df).kind == MIX and METHODS["Blame the group that lost most orders"](df).kind == BROKEN


def test_without_payment_records_it_never_claims_broken_tracking():
    for seed in range(10):
        df, _ = make_shop(seed, TRACKING)
        assert whydip(df.drop(columns="paid")).kind != TRACKING


def test_two_causes_are_both_named():
    both = 0
    for seed in range(20):
        df, truth = make_shop(seed, BROKEN, also_tracking=True)
        a = whydip(df)
        both += a.kind == TRACKING and a.also is not None and right(a.also, truth)
    assert both >= 16


def test_small_breaks_are_the_known_weak_spot():
    assert share_right(BROKEN, size=0.05) < 0.3


def test_scan_finds_a_planted_group():
    index = pd.MultiIndex.from_frame(CELLS[["platform", "country", "source", "version"]])
    expected = CELLS["share"].to_numpy() * 7000
    now = np.where(inside(CELLS, {"country": "Brazil"}), expected * 0.6, expected)
    best = scan(now, expected, 1.0, index)[0]
    assert best[1] == {"country": "Brazil"} and best[2] == pytest.approx(-0.4) and best[3] == pytest.approx(0)


def test_scoring_accepts_part_of_the_group_but_not_a_wrong_one():
    truth = {"kind": BROKEN, "where": {"platform": "Android", "country": "India"}}
    assert right(Answer(BROKEN, {"platform": "Android"}), truth)
    assert right(Answer(HIDDEN, {"country": "India"}), truth)
    assert not right(Answer(BROKEN, {"country": "US"}), truth)
    assert not right(Answer(BROKEN), truth)
    assert not right(Answer(EVERYONE), truth)


def test_works_with_other_columns_and_zero_rows():
    df = make_shop(1, NOISE)[0].rename(columns={"platform": "plan", "source": "city"}).drop(columns="paid")
    df.loc[df.index[:3], ["users", "orders"]] = 0
    assert whydip(df).kind in KINDS


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d.drop(columns="users"), "Missing columns: users"),
        (lambda d: d[["week", "users", "orders"]], "group column"),
        (lambda d: d[d["week"] > 6], "five weeks"),
        (lambda d: d.assign(orders=-1), "zero or more"),
    ],
)
def test_bad_data_gives_a_clear_error(change, message):
    with pytest.raises(ValueError, match=message):
        whydip(change(make_shop(1)[0]))


def test_labels_read_well():
    assert label({"platform": "Android", "country": "India"}) == "Android + India" and label({}) == "all groups"
