"""WhyDip demo.  streamlit run app/app.py"""

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from whydip.diagnose import NOISE, group_columns, label, whydip  # noqa: E402
from whydip.simulate import KINDS, make_shop  # noqa: E402

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#c2c2c2"
st.set_page_config(page_title="WhyDip", page_icon="📉", layout="wide")
st.title("📉 WhyDip")
st.markdown("**The number dropped. Why?** Noise, broken tracking, different visitors, or a real problem, and in which group.")
st.caption("The shops are made up, so the true cause is known.")
tab_read, tab_score = st.tabs(["Explain a drop", "How good is it?"])


def tidy(fig: go.Figure, title: str, height: int) -> go.Figure:
    fig.update_layout(
        title=title,
        height=height,
        plot_bgcolor="#ffffff",
        font_color="#191919",
        margin={"l": 10, "r": 30, "t": 50, "b": 10},
        legend={"orientation": "h", "y": -0.2},
    )
    fig.update_xaxes(gridcolor="#e7e7e7", zeroline=False)
    fig.update_yaxes(gridcolor="#e7e7e7", zeroline=False)
    return fig


def bars(values: pd.Series, title: str, main: str, fmt: str, height: int = 280) -> None:
    fig = go.Figure(
        go.Bar(
            x=values,
            y=values.index,
            orientation="h",
            width=0.6,
            marker_color=[BLUE if i == main else GREY for i in values.index],
            text=[format(v, fmt) for v in values],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    tidy(fig, title, height)
    low, high = min(values.min(), 0), max(values.max(), 0)
    room = (high - low) * 0.15
    fig.update_xaxes(range=[low - (room if low < 0 else 0), high + room], tickformat=".0%" if "%" in fmt else None)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    st.plotly_chart(fig, width="stretch")


def show(answer) -> None:
    where = f" in {label(answer.where)}" if answer.where else ""
    (st.info if answer.kind == NOISE else st.warning)(f"**{answer.kind}{where}.** {answer.why}\n\n**Next step:** {answer.next_step}")


with tab_read:
    a, b = st.columns(2)
    kind = a.selectbox("What really happened", list(KINDS), index=5)
    seed = b.number_input("Shop number (random seed)", 1, 9999, 8)
    with st.expander("Use your own data"):
        st.markdown(
            "One row per week and group. Needed: `week`, `users`, `orders`, and at least one group column such as `platform` or `country`. "
            "Add `paid`, the orders in your payment system, to check tracking too. The last week is the one explained."
        )
        up = st.file_uploader("Weekly numbers (CSV)", type="csv")
    df, truth = make_shop(int(seed), kind)
    own = False
    if up is not None:
        try:
            mine = pd.read_csv(up)
            whydip(mine)
            df, own = mine, True
        except Exception as err:  # an uploaded file can be wrong in many ways
            st.error(f"This data can't be used: {err} Showing the example instead.")
    answer = whydip(df)
    show(answer)
    if answer.also:
        st.markdown("**There is a second cause:**")
        show(answer.also)
    if not own:
        st.markdown(f"The true answer: **{truth['kind']}{' in ' + label(truth['where']) if truth['where'] else ''}**.")
    left, right_side = st.columns(2)
    week = df.groupby("week")[["users", "orders"]].sum()
    rate = week["orders"] / week["users"]
    with left:
        fig = go.Figure(
            go.Scatter(
                x=rate.index,
                y=rate,
                mode="lines+markers",
                line={"color": GREY, "width": 2},
                marker={"size": [8] * (len(rate) - 1) + [13], "color": [GREY] * (len(rate) - 1) + [ORANGE]},
                hovertemplate="Week %{x}: %{y:.2%}<extra></extra>",
            )
        )
        tidy(fig, "Orders per visitor, as the dashboard shows it", 330)
        fig.update_yaxes(tickformat=".1%", rangemode="tozero")
        fig.update_xaxes(title="Week")
        st.plotly_chart(fig, width="stretch")
    with right_side:
        p = answer.parts
        parts = {
            "Total change": p["total"],
            "Orders not counted": p["tracking"],
            "Different visitors": p["visitors"],
            "People acting differently": p["behaviour"],
        }
        bars(pd.Series(parts), "What the change is made of", "Total change", "+.1%", 330)
    if answer.groups:
        st.subheader("Groups that best explain a fall")
        st.caption("Proof under 16 is too weak to blame one group, because dozens of groups are tried.")
        groups = pd.DataFrame(answer.groups)
        st.dataframe(
            groups.assign(inside=100 * groups["inside"], outside=100 * groups["outside"]).set_axis(
                ["Group", "Change inside", "Change everywhere else", "Proof"], axis=1
            ),
            hide_index=True,
            width="stretch",
            column_config={
                "Change inside": st.column_config.NumberColumn(format="%+.0f%%"),
                "Change everywhere else": st.column_config.NumberColumn(format="%+.0f%%"),
                "Proof": st.column_config.NumberColumn(format="%.0f"),
            },
        )
    st.caption(f"Groups used: {', '.join(group_columns(df))}.")

with tab_score:
    res = pd.read_csv(ROOT / "data/results.csv").set_index("method")
    st.markdown("3,000 made-up shops. **Right** means the right cause and, when one group is behind it, a right group.")
    bars(res["All"], "Right answers", "WhyDip", ".0%")
    percent = {m: st.column_config.NumberColumn(format="%.0f%%") for m in res.index}
    st.dataframe(
        res[list(KINDS)].mul(100).T.rename_axis("What really happened").reset_index(), hide_index=True, width="stretch", column_config=percent
    )
    st.subheader("Where it struggles")
    hard = pd.read_csv(ROOT / "data/harder.csv").set_index("test")
    st.dataframe(hard.mul(100).rename_axis("Harder test, 300 shops each").reset_index(), hide_index=True, width="stretch", column_config=percent)
    st.markdown(
        f"- **Small breaks get past it.** When one group falls 10%, it finds {hard.loc['One group fell 10%', 'WhyDip']:.0%}, "
        "no better than the usual ways.\n"
        "- **It needs payment records to catch broken tracking.** Without them, lost orders look like a product problem.\n"
        "- **The mix of causes is my assumption.** A real team should replay its own past drops first."
    )
