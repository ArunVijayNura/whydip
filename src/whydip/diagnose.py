"""Why did the order rate drop? Checks tracking, then who visited, then where the real fall is."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from itertools import combinations, product

import numpy as np
import pandas as pd

from .simulate import BROKEN, EVERYONE, HIDDEN, MIX, NOISE, TRACKING

NEEDED = ["week", "users", "orders"]
SURE = 3.5  # how many times bigger than normal weekly wobble a change must be
SMALLEST = 0.02  # changes under 2% are not worth a person's time
SCAN = 16.0  # proof needed to blame one group, set high because dozens of groups are tried


@dataclass
class Answer:
    kind: str
    where: dict = field(default_factory=dict)
    why: str = ""
    next_step: str = ""
    parts: dict = field(default_factory=dict)  # how much of the change each cause explains
    groups: list = field(default_factory=list)  # the groups that best explain the fall
    also: Answer | None = None  # a second cause in the same week


def label(where: dict) -> str:
    return " + ".join(where.values()) if where else "all groups"


def _moved(change: float) -> str:
    return "did not move" if abs(change) < 0.005 else f"moved {change:+.0%}"


def group_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in (*NEEDED, "paid")]


def check(df: pd.DataFrame) -> pd.DataFrame:
    """Raises a clear error if the data cannot be used."""
    if gone := [c for c in NEEDED if c not in df]:
        raise ValueError(f"Missing columns: {', '.join(gone)}.")
    if not group_columns(df):
        raise ValueError("Add at least one group column, such as platform or country.")
    if df["week"].nunique() < 5:
        raise ValueError("At least five weeks are needed, so normal wobble is known.")
    if (df[["users", "orders"]] < 0).any().any() or df[["users", "orders"]].isna().any().any():
        raise ValueError("Users and orders must be zero or more, with no blanks.")
    return df


def _grid(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """Rows are groups, columns are weeks."""
    return df.pivot_table(index=group_columns(df), columns="week", values=col, aggfunc="sum", fill_value=0, observed=True)


def _wobble(series: np.ndarray) -> float:
    """Normal week-to-week movement of a log ratio, with a small floor. The new week is compared with an average, hence the last term."""
    n = len(series)
    return max(float(np.std(series, ddof=1)), 0.004) * np.sqrt(1 + 1 / n)


@lru_cache(maxsize=8)
def _slices(names: tuple, rows: tuple) -> list[tuple[dict, np.ndarray]]:
    """Every single group and every pair, such as Android, or Android in India."""
    frame = pd.DataFrame(rows, columns=names).astype(str)
    out = []
    for k in (1, 2):
        for dims in combinations(frame.columns, k):
            for values in product(*(frame[d].unique() for d in dims)):
                mask = np.logical_and.reduce([(frame[d] == v).to_numpy() for d, v in zip(dims, values, strict=True)])
                if 0 < mask.sum() < len(mask):
                    out.append((dict(zip(dims, values, strict=True)), mask))
    return out


def scan(now: np.ndarray, expected: np.ndarray, spread: float, index) -> list[tuple[float, dict, float, float]]:
    """Which one group best explains the fall? Compares the change inside each group with the change everywhere else."""
    total = now.sum() / expected.sum()
    out = []
    rows = tuple(x if isinstance(x, tuple) else (x,) for x in index)
    for where, m in _slices(tuple(index.names), rows):
        a, b, ea, eb = now[m].sum(), now[~m].sum(), expected[m].sum(), expected[~m].sum()
        if min(a, b, ea, eb) <= 0:
            continue
        ra, rb = a / ea, b / eb
        proof = 2 * (a * np.log(ra / total) + b * np.log(rb / total)) / spread
        if ra < rb:
            out.append((float(proof), where, float(ra - 1), float(rb - 1)))
    return sorted(out, key=lambda x: -x[0])


def _spread(counts: np.ndarray, expected: np.ndarray) -> float:
    """How much noisier the groups are than pure chance, learned from the normal weeks."""
    ok = expected > 5
    return max(1.0, float(np.mean((counts[ok] - expected[ok]) ** 2 / expected[ok])))


def whydip(df: pd.DataFrame) -> Answer:
    df = check(df)
    users, orders = _grid(df, "users"), _grid(df, "orders")
    paid = _grid(df, "paid") if "paid" in df else orders
    u, o, p = (x.to_numpy(float) for x in (users, orders, paid))
    past = slice(0, -1)
    rate = p[:, past].sum(1) / np.maximum(u[:, past].sum(1), 1)  # normal order rate of each group
    kept = o[:, past].sum() / p[:, past].sum()  # normal share of orders the dashboard sees
    expected = u * rate[:, None]  # orders if every group behaved as usual
    seen = np.log(o.sum(0) / p.sum(0))
    who = np.log(expected.sum(0) / u.sum(0))
    behave = np.log(p.sum(0) / expected.sum(0))
    change = {k: float(v[-1] - v[past].mean()) for k, v in (("tracking", seen), ("visitors", who), ("behaviour", behave))}
    # The normal weeks set the bar. Tracking is very steady, so its bar is low.
    size = {k: change[k] / _wobble(v[past]) for k, v in (("tracking", seen), ("visitors", who), ("behaviour", behave))}
    found = {k: change[k] < -SMALLEST and size[k] < -SURE for k in change}
    parts = {k: float(np.expm1(v)) for k, v in change.items()}
    drop = float(np.expm1(sum(change.values())))

    groups = scan(p[:, -1], expected[:, -1], _spread(p[:, past], expected[:, past]), users.index)
    broken = bool(groups) and groups[0][0] > SCAN and groups[0][2] < -0.08
    top = [{"group": label(w), "inside": i, "outside": e, "proof": s} for s, w, i, e in groups[:5]]
    base = {"parts": parts | {"total": drop}, "groups": top}

    def product() -> Answer | None:
        """A real fall in what people do, in one group or in all of them."""
        if broken:
            _, where, fall, rest = groups[0]
            hidden = drop > -SMALLEST
            why = f"Orders per visitor fell {-fall:.0%} in {label(where)}, and {_moved(rest)} everywhere else."
            if hidden and change["visitors"] > SMALLEST:
                why += f" The total moved only {drop:+.1%}, because better traffic arrived in the same week."
            return Answer(HIDDEN if hidden else BROKEN, where, why, f"Check what changed for {label(where)} last week.", **base)
        if found["behaviour"]:
            why = f"Orders per visitor fell {-parts['behaviour']:.0%} across all groups, with no single group behind it."
            return Answer(EVERYONE, {}, why, "Look for something shared: price, stock, payments, a holiday or a rival's sale.", **base)
        return None

    def visitors() -> Answer | None:
        if not found["visitors"]:
            return None
        why = f"The mix of visitors alone explains {parts['visitors']:+.0%}, even with every group ordering as usual."
        return Answer(MIX, {}, why, "Check new campaigns and traffic sources. This part is not a product problem.", **base)

    def tracking() -> Answer | None:
        if not found["tracking"]:
            return None
        lost = scan(o[:, -1], p[:, -1] * kept, 1.0, users.index)
        where = lost[0][1] if lost and lost[0][0] > SCAN else {}
        why = f"The payment system shows {p[:, -1].sum():,.0f} orders, but the dashboard counted {o[:, -1].sum():,.0f}."
        return Answer(TRACKING, where, why, "Fix the order event first, then read the week again.", **base)

    # Biggest cause first. One broken group comes before a change in visitors, because it needs a fix.
    real = product()
    order = [real, visitors()] if broken or change["behaviour"] < change["visitors"] else [visitors(), real]
    causes = [c for c in [tracking(), *order] if c]
    if not causes:
        return Answer(NOISE, {}, f"The total moved {drop:+.1%}. Weeks like this happen without a cause.", "Do nothing. Look again next week.", **base)
    if len(causes) > 1:
        causes[0].also = causes[1]
    return causes[0]


def biggest_loser(df: pd.DataFrame) -> Answer:
    """The usual way: if the rate is down 3%, open the dashboard and blame the group that lost the most orders."""
    total = df.groupby("week")[["users", "orders"]].sum()
    r = total["orders"] / total["users"]
    if r.iloc[-1] / r.iloc[:-1].mean() - 1 > -0.03:
        return Answer(NOISE)
    lost = {}
    for d in group_columns(df):
        g = df.pivot_table(index=d, columns="week", values="orders", aggfunc="sum", observed=True)
        for value, x in g.iterrows():
            lost[(d, value)] = x.iloc[-1] - x.iloc[:-1].mean()
    d, value = min(lost, key=lost.get)
    return Answer(BROKEN, {d: str(value)})


def worst_rate(df: pd.DataFrame) -> Answer:
    """A more careful usual way: blame the group whose order rate fell the most. If all fell alike, blame everything."""
    total = df.groupby("week")[["users", "orders"]].sum()
    r = total["orders"] / total["users"]
    if r.iloc[-1] / r.iloc[:-1].mean() - 1 > -0.03:
        return Answer(NOISE)
    falls = {}
    for d in group_columns(df):
        g = df.pivot_table(index=d, columns="week", values=["users", "orders"], aggfunc="sum", observed=True)
        rate = g["orders"] / g["users"]
        for value, x in rate.iterrows():
            falls[(d, value)] = x.iloc[-1] / x.iloc[:-1].mean() - 1
    if max(falls.values()) < -0.03 and max(falls.values()) - min(falls.values()) < 0.1:
        return Answer(EVERYONE)
    if min(falls.values()) > -0.05:
        return Answer(MIX)
    d, value = min(falls, key=falls.get)
    return Answer(BROKEN, {d: str(value)})


def without_payments(df: pd.DataFrame) -> Answer:
    return whydip(df.drop(columns="paid", errors="ignore"))


METHODS = {
    "Blame the group that lost most orders": biggest_loser,
    "Blame the group whose rate fell most": worst_rate,
    "WhyDip without payment records": without_payments,
    "WhyDip": whydip,
}


def right(got: Answer, truth: dict) -> bool:
    """Right cause and, when one group is behind it, a right group. Naming Android is enough when the truth is Android in India."""
    same = {got.kind, truth["kind"]} <= {BROKEN, HIDDEN} or got.kind == truth["kind"]
    if not same or truth["kind"] in (NOISE, EVERYONE, MIX):
        return same
    return bool(got.where) and got.where.items() <= truth["where"].items()
