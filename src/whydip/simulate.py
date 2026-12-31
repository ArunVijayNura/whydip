"""Made-up shops with a planted cause, so the right answer is always known.   python -m whydip.simulate"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

GROUPS = {
    "platform": {"Android": 0.65, "iPhone": 0.35},
    "country": {"India": 0.45, "US": 0.25, "Brazil": 0.2, "Germany": 0.1},
    "source": {"Search": 0.4, "Social ads": 0.25, "Direct": 0.35},
    "version": {"New version": 0.4, "Older versions": 0.6},
}
RATE = {"iPhone": 1.3, "US": 1.4, "Germany": 1.3, "Brazil": 0.8, "Search": 1.1, "Social ads": 0.45, "Direct": 1.3}  # order rate against the base
DIMS = list(GROUPS)
KINDS = {
    "Nothing, just noise": 0.25,
    "One group is broken": 0.25,
    "Everyone orders less": 0.12,
    "Different people are visiting": 0.16,
    "Order tracking broke": 0.12,
    "A break hidden by good traffic": 0.10,
}
NOISE, BROKEN, EVERYONE, MIX, TRACKING, HIDDEN = KINDS
WEEKS, USERS, BASE = 9, 25_000, 0.04  # eight normal weeks, then the week in question


def cells() -> pd.DataFrame:
    df = pd.DataFrame(list(product(*GROUPS.values())), columns=DIMS)
    df["share"] = [np.prod([GROUPS[d][r[d]] for d in DIMS]) for _, r in df.iterrows()]
    df["rate"] = [BASE * np.prod([RATE.get(r[d], 1) for d in DIMS]) for _, r in df.iterrows()]
    return df


CELLS = cells()


def _slice(rng: np.random.Generator) -> dict:
    """One or two groups, such as Android, or Android on the new version."""
    dims = rng.choice(DIMS, size=rng.choice([1, 2]), replace=False)
    return {d: str(rng.choice(list(GROUPS[d]))) for d in sorted(dims, key=DIMS.index)}


def inside(df: pd.DataFrame, where: dict) -> np.ndarray:
    mask = np.ones(len(df), bool)
    for d, v in where.items():
        mask &= (df[d] == v).to_numpy()
    return mask


def make_shop(
    seed: int, kind: str | None = None, size: float | None = None, noise: float = 1, also_tracking: bool = False
) -> tuple[pd.DataFrame, dict]:
    """Weekly totals for every group. `orders` is what the dashboard counts, `paid` is the payment system."""
    rng = np.random.default_rng(seed)
    kind = kind or str(rng.choice(list(KINDS), p=list(KINDS.values())))
    truth, where = {"kind": kind, "where": {}}, {}
    if kind in (BROKEN, HIDDEN, TRACKING):
        while not where or CELLS["share"][inside(CELLS, where)].sum() < 0.08:  # tiny groups cannot move the total
            where = _slice(rng)
        truth["where"] = where
    size = size or rng.uniform(0.2, 0.5)
    out = []
    for week in range(WEEKS):
        last = week == WEEKS - 1
        share = CELLS["share"].to_numpy() * rng.lognormal(0, 0.06 * noise, len(CELLS))
        rate = CELLS["rate"].to_numpy() * rng.lognormal(0, 0.05 * noise, len(CELLS)) * rng.lognormal(0, 0.015 * noise)
        seen = np.full(len(CELLS), 0.985)  # a few orders are always lost to ad blockers and closed tabs
        if last and kind == EVERYONE:
            rate = rate * (1 - rng.uniform(0.08, 0.25))
        if last and kind in (BROKEN, HIDDEN):
            rate = np.where(inside(CELLS, where), rate * (1 - size), rate)
        if last and kind == TRACKING:
            seen = np.where(inside(CELLS, where), seen * (1 - size), seen)
        if last and also_tracking:  # a second problem in the same week
            seen = seen * 0.8
        if last and kind == MIX:  # a cheap campaign brings people who rarely order
            share = np.where(CELLS["source"] == "Social ads", share * rng.uniform(2, 4), share)
        if last and kind == HIDDEN:  # good traffic arrives in the same week and covers the fall
            share = np.where(CELLS["source"] == "Social ads", share * rng.uniform(0.2, 0.5), share)
        users = rng.poisson(7 * USERS * share * rng.lognormal(0, 0.03))
        paid = rng.binomial(users, np.minimum(rate, 1))
        out.append(CELLS[DIMS].assign(week=week + 1, users=users, orders=rng.binomial(paid, seen), paid=paid))
    return pd.concat(out, ignore_index=True), truth


def _score(job: tuple) -> list[dict]:
    from .diagnose import METHODS, right

    test, seed, kind, options = job
    df, truth = make_shop(seed, kind, **options)
    rows = []
    for name, method in METHODS.items():
        got = method(df)
        hit, exact = right(got, truth), got.where == truth["where"]
        if options.get("also_tracking") and got.also:  # two real causes: the second one may be the broken group
            hit = hit or right(got.also, truth)
        rows.append({"test": test, "method": name, "kind": truth["kind"], "right": hit, "answer": got.kind, "exact": exact})
    return rows


HARDER = {
    "One group fell 20%": (BROKEN, {"size": 0.2}),
    "One group fell 10%": (BROKEN, {"size": 0.1}),
    "One group fell 5%": (BROKEN, {"size": 0.05}),
    "Weeks are twice as noisy": (None, {"noise": 2}),
    "Weeks are three times as noisy": (None, {"noise": 3}),
    "A broken group and broken tracking together": (BROKEN, {"also_tracking": True}),
}


def main(n: int = 3000, first: int = 100_000) -> tuple[pd.DataFrame, pd.DataFrame]:
    jobs = [("main", first + i, None, {}) for i in range(n)]
    jobs += [(name, first + 50_000 + i, kind, options) for name, (kind, options) in HARDER.items() for i in range(n // 10)]
    with ProcessPoolExecutor(4) as pool:
        everything = pd.DataFrame([row for rows in pool.map(_score, jobs, chunksize=25) for row in rows])
    r = everything[everything["test"] == "main"]
    table = r.pivot_table(index="method", columns="kind", values="right", sort=False)[list(KINDS)]
    table.insert(0, "All", r.groupby("method")["right"].mean())
    noise = r[r["kind"] == NOISE]
    table["false_alarm"] = noise.assign(x=noise["answer"] != NOISE).groupby("method")["x"].mean()
    fake = r[r["kind"].isin([MIX, TRACKING])]
    table["blames_product"] = fake.assign(x=fake["answer"].isin([BROKEN, HIDDEN, EVERYONE])).groupby("method")["x"].mean()
    table["exact_group"] = r[r["kind"].isin([BROKEN, HIDDEN, TRACKING])].groupby("method")["exact"].mean()
    harder = everything[everything["test"] != "main"].pivot_table(index="test", columns="method", values="right", sort=False)
    return table, harder


if __name__ == "__main__":
    data = Path(__file__).resolve().parents[2] / "data"
    for result, name in zip(main(), ("results", "harder"), strict=True):
        print(result.round(3).to_string() if name == "harder" else result.round(3).T.to_string())
        result.round(4).to_csv(data / f"{name}.csv")
