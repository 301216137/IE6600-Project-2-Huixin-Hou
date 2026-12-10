"""IE 6600 Project 2: What Makes a Pokémon Strong?

Shneiderman's mantra (Session 22):
  Overview first     -> KPI cards + four charts, all data shown on load
  Zoom and filter    -> sidebar filters + clicking or brushing any chart
  Details on demand  -> tooltips; clicking a dot marks that Pokémon on every chart; the sidebar button or a Top 10 row opens a details dialog
Brushing and linking (crossfilter): each chart's selection filters the other charts, the KPIs and Top 10.
"""

import os
from pathlib import Path

import altair as alt
import boto3
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="What Makes a Pokémon Strong?", layout="wide")
# Accessibility: captions default to 60% opacity (3.9:1, below WCAG AA 4.5:1); 85% gives 8.5:1
st.markdown("<style>[data-testid='stCaptionContainer']{opacity:0.85;}</style>", unsafe_allow_html=True)

# ---------- Palette: blue + ochre orange (BrBG) + magenta (PiYG), all colorblind safe and >= 3:1 on white; plus grays
BLUE = "#0072B2"        # the full filtered view
ORANGE = "#bf812d"      # the brushed selection (ColorBrewer BrBG ochre: 3.3:1 on white)
LOOKUP = "#c51b7d"      # the one Pokémon you looked up (magenta, ColorBrewer PiYG)
GRAY = "#A0A4AA"        # context: points outside the brush, the faint "all in view" backdrop
REF = "#4D4D4D"         # every reference line/tick: "the average before your selection"
TEXT = "#2F2D2B"        # all text, in charts too: the same near-black as the page (13.7:1 on white)
FONT = "Source Sans, sans-serif"  # one font everywhere: Streamlit's own, reused by every chart

STATS = {
    "Base Stat Total": "base_stat_total",
    "HP": "hp",
    "Attack": "attack",
    "Defense": "defense",
    "Special Attack": "special_attack",
    "Special Defense": "special_defense",
    "Speed": "speed",
}
SIX_STATS = list(STATS.items())[1:]
LOCAL_FILE = Path(__file__).parent / "data" / "pokemon_clean.csv"


# ---------- Shared chart helpers
def chart_title(text, help=None):
    """Same heading style above every chart; definitions go in the ⓘ (help) so the page stays light."""
    st.markdown(f"**{text}**", help=help)


def clean(chart, x_grid=False):
    """High data-ink ratio (Session 23 heuristic 5): no chart border, no gridlines that don't help reading."""
    return chart.configure(font=FONT).configure_view(stroke=None).configure_axisX(grid=x_grid).configure_axis(
        labelFontSize=14, titleFontSize=14, labelColor=TEXT, titleColor=TEXT, titleFontWeight="normal",
        gridColor="#E6E6E6").configure_text(fontSize=13, color=TEXT).configure_legend(
        labelFontSize=14, titleFontSize=14, labelColor=TEXT, titleColor=TEXT)


# ---------- Data: read from S3 once, then reuse the cached copy on every widget change
@st.cache_data(show_spinner="Loading Pokémon data...")
def load_data():
    bucket = os.environ.get("BUCKET_NAME")
    key = os.environ.get("FILE_KEY", "pokemon_clean.csv")
    if bucket:
        # Credentials come from AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_DEFAULT_REGION
        obj = boto3.client("s3").get_object(Bucket=bucket, Key=key)
        df = pd.read_csv(obj["Body"], keep_default_na=False)  # keep "None" as a real type value
        source = "Amazon S3"
    else:
        # Template preview only. On Render, BUCKET_NAME must be set (data/ is not in the repo).
        df = pd.read_csv(LOCAL_FILE, keep_default_na=False)
        source = "local preview file (set BUCKET_NAME to read from S3)"
    return df, source


@st.cache_data
def average_by(df, group_cols, stat):
    out = df.groupby(group_cols, as_index=False).agg(avg=(stat, "mean"), count=("id", "count"))
    return out.sort_values("avg", ascending=False)


df, source = load_data()
# "Built for attack or defense?" uses BOTH kinds of each: physical + special (a Pokémon can be strong in either)
df = df.assign(atk_total=df["attack"] + df["special_attack"], def_total=df["defense"] + df["special_defense"])

# ---------- Sidebar: filters (zoom and filter) and lookup (details on demand)
st.sidebar.header("Filters")
stat_label = st.sidebar.selectbox("Stat to compare", list(STATS),
                                  help="The number every chart, KPI and the Top 10 use. Base Stat Total = sum of all six stats.")
stat = STATS[stat_label]
gen_range = st.sidebar.slider("Generations", 1, 9, (1, 9),
                              help="Generation 1 came out in 1996, Generation 9 in 2022. Narrow the range to zoom in on an era.")
sidebar_types = st.sidebar.multiselect("Primary types (leave empty for all)", sorted(df["primary_type"].unique()),
                                       help="Keep only Pokémon whose primary (first) type is one of these. A Fire/Flying Pokémon counts as Fire.")
include_legends = st.sidebar.toggle("Include Legendary and Mythical", value=True,
                                   help="As flagged by PokeAPI: 71 Legendary + 23 Mythical Pokémon. They are rare and much stronger than average, so turn this off to compare regular Pokémon only.")

st.sidebar.header("Look up a Pokémon")
lookup_name = st.sidebar.selectbox(
    "Type a name", df.sort_values("id")["name"], index=None, placeholder="e.g. Pikachu",
    key="lookup_name", help="Or click a dot on the scatter plot. The Pokémon is then marked in magenta on every chart.",
)

view = df[df["generation"].between(*gen_range)]
if sidebar_types:
    view = view[view["primary_type"].isin(sidebar_types)]
if not include_legends:
    view = view[view["category"] == "Regular"]
if view.empty:
    st.warning("No Pokémon match these filters. Widen the generation range or clear the type filter.")
    st.stop()
lookup = df[df["name"] == lookup_name].iloc[0] if lookup_name else None
lookup_in_view = lookup is not None and lookup["id"] in view["id"].values


# ---------- Details on demand: one Pokémon in a pop-up, so it never pushes the overview down
@st.dialog("Pokémon details", width="large")
def show_details(p):
    pic, info = st.columns([1, 2])
    pic.image(p["image_url"], width=150)
    types = p["primary_type"] + ("" if p["secondary_type"] == "None" else f" / {p['secondary_type']}")
    info.subheader(f"#{p['id']} {p['name']}")
    info.markdown(
        f"**Type:** {types}  \n**Generation:** {p['generation']} ({p['gen_year']})  \n"
        f"**Category:** {p['category']}  \n**Height:** {p['height_m']} m · "
        f"**Weight:** {p['weight_kg']} kg  \n**Base Stat Total:** {p['base_stat_total']}"
    )
    compare = pd.DataFrame({
        "stat": [label for label, _ in SIX_STATS],
        "value": [p[col] for _, col in SIX_STATS],
        "average": [df[col].mean() for _, col in SIX_STATS],
    })
    order = compare["stat"].tolist()
    bars = alt.Chart(compare).mark_bar(color=LOOKUP).encode(
        x=alt.X("value:Q", title="Base stat", scale=alt.Scale(domain=[0, 255])),
        y=alt.Y("stat:N", sort=order, title=None, axis=alt.Axis(labelOverlap=False)),
        tooltip=["stat", "value", alt.Tooltip("average:Q", title="All-Pokémon average", format=".0f")],
    )
    ticks = alt.Chart(compare).mark_tick(color=REF, thickness=2, size=18).encode(
        x="average:Q", y=alt.Y("stat:N", sort=order)
    )
    st.markdown(f"**{p['name']}'s six stats (magenta) vs. the average of all {len(df):,} Pokémon (dark-gray tick)**")
    st.altair_chart(clean((bars + ticks).properties(height=230)), width="stretch")




def open_details(p):
    """Open the dialog at most once per run (Streamlit allows one dialog at a time)."""
    if not st.session_state.get("_dialog_open"):
        st.session_state._dialog_open = True
        show_details(p)


if lookup is not None:
    with st.sidebar.container(border=True):
        pic, txt = st.columns([1, 2], vertical_alignment="center")
        pic.image(lookup["image_url"], width=72)
        rank = int((df["base_stat_total"] > lookup["base_stat_total"]).sum()) + 1
        txt.markdown(f"**#{lookup['id']} {lookup['name']}**  \n{lookup['primary_type']}"
                     + ("" if lookup["secondary_type"] == "None" else f" / {lookup['secondary_type']}")
                     + f" · Gen {lookup['generation']}  \nBase Stat Total **{lookup['base_stat_total']}**"
                     f" (rank {rank} of {len(df):,})")
        if lookup_in_view:
            st.caption("Marked in magenta on the charts.")
        else:
            st.caption("Hidden by your filters, so it is not marked on the charts.")

st.session_state._dialog_open = False
if lookup is not None and st.sidebar.button(f"View {lookup_name}'s details", width="stretch"):
    open_details(lookup)

st.sidebar.divider()
st.sidebar.markdown(
    "**How to explore**  \n"
    "• Click a point on the **trend line** to pick a generation  \n"
    "• Click a bar in the **distribution** or **type** chart  \n"
    "• Drag a box on the **scatter plot**; click one dot to mark that Pokémon in magenta everywhere  \n"
    "Every chart, the KPIs and Top 10 follow all of your picks."
)

# ---------- Read every chart's selection first (crossfilter: each chart filters the others)
if "sel_version" not in st.session_state:
    st.session_state.sel_version = 0
v = st.session_state.sel_version
KEYS = {"trend": f"trend_{v}", "hist": f"hist_{v}_{stat}", "scatter": f"scatter_{v}", "types": f"types_{v}"}


def clear_selection():
    """Reset every chart selection and the looked-up Pokémon (the magenta marks)."""
    st.session_state.sel_version += 1
    st.session_state.lookup_name = None


def chart_selection(key, param):
    return (st.session_state.get(key) or {}).get("selection", {}).get(param) or []


def first(points, field):
    return points[0].get(field) if points and isinstance(points, list) else None


step = 25 if stat == "base_stat_total" else 10
lo, hi = (df[stat].min() // step) * step, (df[stat].max() // step + 1) * step

sel_gen = first(chart_selection(KEYS["trend"], "pick_gen"), "generation")
sel_bin = first(chart_selection(KEYS["hist"], "pick_bin"), "bin_start")
sel_type = first(chart_selection(KEYS["types"], "pick_type"), "primary_type")
box = chart_selection(KEYS["scatter"], "brush") or {}
box = box if isinstance(box, dict) and box.get("atk_total") and box.get("def_total") else None

# A click made before a sidebar change can point at something no longer in view: forget it
if sel_gen not in set(view["generation"]):
    sel_gen = None
if sel_type not in set(view["primary_type"]):
    sel_type = None
if sel_bin is not None and not view[stat].between(sel_bin, sel_bin + step - 1e-9).any():
    sel_bin = None

ALL = pd.Series(True, index=view.index)
masks = {
    "gen": view["generation"] == sel_gen if sel_gen is not None else ALL,
    "bin": view[stat].between(sel_bin, sel_bin + step - 1e-9) if sel_bin is not None else ALL,
    "type": view["primary_type"] == sel_type if sel_type else ALL,
    "box": (view["atk_total"].between(*box["atk_total"]) & view["def_total"].between(*box["def_total"])) if box else ALL,
}


def others(skip):
    """Rows that pass every selection except the chart's own one."""
    m = ALL
    for name, mask in masks.items():
        if name != skip:
            m = m & mask
    return m


in_sel = others(None)
linked = view[in_sel]
active = {name: (masks[name] is not ALL) for name in masks}
has_any = any(active.values())

# ---------- Title, intro and the selection status
st.title("What Makes a Pokémon Strong?")
_gen_avg = view.groupby("generation")[stat].mean()
_parts = []
if len(_gen_avg) > 1:
    _chg = _gen_avg.iloc[-1] / _gen_avg.iloc[0] - 1
    _parts.append(f"newer Pokémon are {'stronger' if _chg > 0 else 'not stronger'} on average "
                  f"(**{_chg:+.0%}** {stat_label} from Gen {_gen_avg.index[0]} to Gen {_gen_avg.index[-1]})")
_att = (view["atk_total"] > view["def_total"]).mean()
_dfn = (view["def_total"] > view["atk_total"]).mean()
_lead, _other = ("attack", "defense") if _att >= _dfn else ("defense", "attack")
_parts.append(f"more Pokémon lean toward {_lead} than {_other} "
              f"(**{max(_att, _dfn):.0%}** vs. **{min(_att, _dfn):.0%}**)")
st.markdown("### " + "Short answer: " + ", and ".join(_parts) + ".",
            help="How to read the numbers: every Pokémon has six base stats (HP, Attack, Defense, Special Attack, "
                 "Special Defense, Speed), each from 1 to 255; higher = stronger. Base Stat Total is the sum of the six, "
                 "from 175 (Wishiwashi) to 720 (Arceus). Attack vs. defense uses Attack + Sp. Atk and "
                 "Defense + Sp. Def; the rest of the Pokémon have equal totals.")
st.markdown(
    "*TODO: replace with your own intro.* All 1,025 Pokémon from Generation 1 (1996) to Generation 9 (2022), "
    "pulled from PokeAPI. Two questions: **have Pokémon become stronger over time**, and **which types are "
    "built for attack versus defense?**"
)

status, clear = st.columns([5, 1], vertical_alignment="center")
if has_any:
    parts = []
    if active["gen"]:
        parts.append(f"Generation {sel_gen}")
    if active["bin"]:
        parts.append(f"{stat_label} {sel_bin:.0f}–{sel_bin + step - 1:.0f}")
    if active["type"]:
        parts.append(f"{sel_type} type")
    if active["box"]:
        parts.append(f"Total attack {box['atk_total'][0]:.0f}–{box['atk_total'][1]:.0f}, "
                     f"total defense {box['def_total'][0]:.0f}–{box['def_total'][1]:.0f}")
    status_text = "✓ **Selected:** " + " · ".join(parts) + "."
else:
    status_text = ""  # nothing selected: no status line (the KPI card already says "no clicks yet")
if lookup is not None:
    status_text += f" Marked in magenta: **{lookup_name}**."
if status_text:
    status.markdown(status_text.strip())
clear.button("Clear selection", on_click=clear_selection, disabled=not (has_any or lookup is not None), width="stretch",
             help="Clears every chart selection and the magenta mark of the looked-up Pokémon.")

# ---------- KPI row: numbers for the current selection, compared with everything in view
n_sel, n_view = len(linked), len(view)
k1, k2, k3, k4 = st.columns(4)
k1.metric("Pokémon selected", f"{n_sel:,}",
          f"{n_sel / n_view:.0%} of {n_view:,} in view" if has_any else "no clicks yet: all in view",
          delta_color="off", delta_arrow="off", border=True,
          help="Pokémon that pass the sidebar filters AND every click or brush on the charts.")
if n_sel:
    # Context for every number (Session 23 heuristic 6): compare with the view when a chart selection is
    # active, otherwise with all 1,025 Pokémon. With no filters at all, the numbers ARE the baseline.
    if has_any:
        base, base_name = view, "all in view"
    else:
        base, base_name = df, f"all {len(df):,}"
    compared = has_any or len(view) != len(df)
    avg_sel, avg_base = linked[stat].mean(), base[stat].mean()
    best = linked.loc[linked[stat].idxmax()]

    def trend_color(diff):
        """Colorblind-safe direction colors (orange/blue, not red/green); the arrow and sign carry it too."""
        if not compared or round(diff, 3) == 0:
            return "off"
        return "orange" if diff > 0 else "blue"
    k2.metric(f"Average {stat_label}", f"{avg_sel:.0f}",
              f"{(avg_sel / avg_base - 1):+.1%} vs. {base_name}" if compared else f"baseline: all {len(df):,} Pokémon",
              delta_color=trend_color(avg_sel - avg_base), delta_arrow="auto" if compared else "off", border=True,
              help=f"Mean {stat_label} of the selected Pokémon. Compared with all in view after a chart selection, "
                   f"otherwise with all {len(df):,} Pokémon.")
    def_sel = (linked["def_total"] > linked["atk_total"]).mean()
    def_base = (base["def_total"] > base["atk_total"]).mean()
    k3.metric("Defense-leaning", f"{def_sel:.0%}",
              f"{(def_sel - def_base) * 100:+.0f} pts vs. {base_name}" if compared
              else f"{int((linked['def_total'] > linked['atk_total']).sum())} of {n_sel:,} Pokémon",
              delta_color=trend_color(round((def_sel - def_base) * 100)), delta_arrow="auto" if compared else "off", border=True,
              help="Share of the selected Pokémon whose total defense (Defense + Sp. Def) is higher than their "
                   "total attack (Attack + Sp. Atk). "
                   "Higher = a more defensive group. pts = percentage points. "
                   "Orange ↑ = higher than the comparison, blue ↓ = lower.")
    k4.metric(f"Highest {stat_label}", best["name"],
              f"{best[stat]:.0f} ({best['primary_type']}) · +{best[stat] - avg_sel:.0f} vs. avg",
              delta_color="off", delta_arrow="off", border=True,
              help=f"The selected Pokémon with the highest {stat_label}, and how far it is above "
                   f"the average of the selected Pokémon ({avg_sel:.0f}).")
else:
    k2.metric(f"Average {stat_label}", "–", border=True)
    k3.metric("Defense-leaning", "–", border=True)
    k4.metric(f"Highest {stat_label}", "–", border=True)

# Shared helpers. Redundant encoding (Session 18): selected marks are orange AND bigger/labelled with ✓,
# so the selection never depends on color alone.
def mark_color(selected, picked_any):
    if picked_any:
        return ORANGE if selected else GRAY
    return ORANGE if has_any else BLUE


# ---------- Group 1 (Gestalt: proximity + common region): how strong are Pokémon, and has it changed?
st.subheader("How strong are Pokémon, and has that changed over time?")
_g = view.groupby("generation")[stat].mean()
if len(_g) > 1:
    _first, _last = _g.index.min(), _g.index.max()
    _change = _g.iloc[-1] / _g.iloc[0] - 1
    _dip = _g.idxmin()
    st.markdown(
        f"**In short:** the average {stat_label} went from **{_g.iloc[0]:.0f}** in Gen {_first} to "
        f"**{_g.iloc[-1]:.0f}** in Gen {_last} (**{_change:+.0%}**)"
        + (f", but not in a straight line: Gen {_dip} is the lowest ({_g.min():.0f})." if _dip not in (_first, _last) else ".")
    )
row1 = st.container(border=True)
row1_left, row1_right = row1.columns(2, gap="large")

with row1_left:
    src = view[others("gen")]
    trend = average_by(src, ["generation", "gen_year"], stat).sort_values("generation")
    trend["picked"] = trend["generation"] == sel_gen
    trend["color"] = [mark_color(p, sel_gen is not None) for p in trend["picked"]]
    trend["label"] = trend.apply(lambda r: f"✓ {r['avg']:.0f}" if r["picked"] else "", axis=1)
    pick_gen = alt.selection_point(name="pick_gen", fields=["generation"], on="click")
    x_year = alt.X("gen_year:Q", title="Release year of the generation",
                   axis=alt.Axis(format="d", values=sorted(view["gen_year"].unique().tolist())))
    y_avg = alt.Y("avg:Q", title=f"Average {stat_label}", scale=alt.Scale(zero=False))
    trend_filtered = any(active[k] for k in ("bin", "type", "box"))
    line = alt.Chart(trend).mark_line(color=ORANGE if trend_filtered else BLUE, strokeWidth=2.5).encode(x=x_year, y=y_avg)
    dots = alt.Chart(trend).mark_circle(opacity=1, cursor="pointer").encode(
        x=x_year, y=y_avg,
        color=alt.Color("color:N", scale=None),
        size=alt.condition(alt.datum.picked, alt.value(260), alt.value(90)),
        tooltip=[alt.Tooltip("generation:O", title="Generation (click to select)"),
                 alt.Tooltip("gen_year:Q", title="Year", format="d"),
                 alt.Tooltip("avg:Q", title=f"Average {stat_label}", format=".1f"),
                 alt.Tooltip("count:Q", title="Pokémon")],
    ).add_params(pick_gen)
    labels = alt.Chart(trend).mark_text(dy=-16, fontWeight="bold", color=TEXT).encode(
        x=x_year, y=y_avg, text="label:N")
    chart = line + dots + labels
    if sel_gen is None and len(trend) > 1:  # narrative callout: name the extremes so the trend reads at a glance
        hi_row, lo_row = trend.loc[trend["avg"].idxmax()], trend.loc[trend["avg"].idxmin()]
        notes = pd.DataFrame({"gen_year": [hi_row["gen_year"], lo_row["gen_year"]],
                              "avg": [hi_row["avg"], lo_row["avg"]],
                              "note": [f"Highest: Gen {hi_row['generation']} ({hi_row['avg']:.0f})",
                                       f"Lowest: Gen {lo_row['generation']} ({lo_row['avg']:.0f})"],
                              "dy": [-14, 16]})
        for _, n in notes.iterrows():
            chart = chart + alt.Chart(notes[notes["note"] == n["note"]]).mark_text(
                dy=int(n["dy"]), fontSize=13, color=TEXT, align="right" if n["gen_year"] > 2015 else "left"
            ).encode(x=x_year, y=y_avg, text="note:N")
    if trend_filtered:  # all Pokémon in view as a gray reference line
        base_trend = average_by(view, ["generation", "gen_year"], stat)
        end = base_trend.sort_values("generation").tail(1)  # name the dashed line right on the chart
        chart = (alt.Chart(base_trend).mark_line(color=REF, strokeDash=[4, 3], strokeWidth=1.5).encode(x=x_year, y=y_avg)
                 + alt.Chart(end).mark_text(align="right", dx=-6, dy=-10, fontSize=13, color=REF).encode(
                     x=x_year, y=y_avg, text=alt.value("dashed = all Pokémon")) + chart)
    chart_title(f"Trend: average {stat_label} by generation", help="Click a point to select that generation.")
    st.altair_chart(clean(chart.properties(height=260)),
                    on_select="rerun", key=KEYS["trend"], width="stretch")
    st.caption(f"Each point = the average {stat_label} of one generation (the y-axis starts above zero)."
               + (" Orange line = your selection; dashed gray line = all Pokémon in view, for comparison."
                  if trend_filtered else ""))

with row1_right:
    def bin_counts(data):
        out = ((data[stat] // step) * step).value_counts().rename_axis("bin_start").reset_index(name="count")
        out["bin_end"] = out["bin_start"] + step
        return out

    src = view[others("bin")]
    hist = bin_counts(src)
    hist["range"] = hist["bin_start"].astype(int).astype(str) + "–" + (hist["bin_end"] - 1).astype(int).astype(str)
    hist["picked"] = hist["bin_start"] == sel_bin
    hist["color"] = [mark_color(p, sel_bin is not None) for p in hist["picked"]]
    hist["label"] = hist.apply(lambda r: f"✓ {r['count']}" if r["picked"] else "", axis=1)
    pick_bin = alt.selection_point(name="pick_bin", fields=["bin_start"], on="click")
    edges = [x for x in range(int(lo), int(hi) + 1, step) if x % (2 * step) == 0]
    x_bin = alt.X("bin_start:Q", title=stat_label, scale=alt.Scale(domain=[lo, hi]), axis=alt.Axis(values=edges))
    y_top = max(int(bin_counts(view)["count"].max()), 1) * 1.35
    y_cnt = alt.Y("count:Q", title="Number of Pokémon", scale=alt.Scale(domain=[0, y_top]))
    bars = alt.Chart(hist).mark_bar(cursor="pointer", stroke="white", strokeWidth=1).encode(
        x=x_bin, x2="bin_end:Q", y=y_cnt, y2=alt.datum(0),
        color=alt.Color("color:N", scale=None),
        tooltip=[alt.Tooltip("range:N", title=f"{stat_label} range (click to select)"),
                 alt.Tooltip("count:Q", title="Pokémon")],
    ).add_params(pick_bin)
    chart = bars + alt.Chart(hist).mark_text(dy=-8, fontWeight="bold", color=TEXT).encode(
        x=alt.X("mid:Q", scale=alt.Scale(domain=[lo, hi])), y=y_cnt, text="label:N"
    ).transform_calculate(mid=f"datum.bin_start + {step / 2}")
    if stat == "base_stat_total" and not has_any:  # narrative callout: the two peaks (whole view only)
        low, high = hist[hist["bin_start"] < 400], hist[hist["bin_start"] >= 400]
        if not low.empty and not high.empty:
            peaks = pd.concat([low.nlargest(1, "count"), high.nlargest(1, "count")])
            peaks["mid"] = peaks["bin_start"] + step / 2
            peaks["note"] = [f"≈{peaks['bin_start'].iloc[0]:.0f}\nmostly first stages",
                             f"≈{peaks['bin_start'].iloc[1]:.0f}\nmostly final forms"]
            chart = chart + alt.Chart(peaks).mark_text(dy=-22, lineBreak="\n", fontSize=13, color=TEXT).encode(
                x=alt.X("mid:Q", scale=alt.Scale(domain=[lo, hi])), y=y_cnt, text="note:N")
    filtered = any(active[k] for k in ("gen", "type", "box"))
    if filtered:  # all Pokémon in view as a faint backdrop
        chart = alt.Chart(bin_counts(view)).mark_bar(color=GRAY, opacity=0.3).encode(
            x=x_bin, x2="bin_end:Q", y=y_cnt, y2=alt.datum(0)) + chart
    if lookup_in_view:
        rule = pd.DataFrame({"x": [float(lookup[stat])], "name": [lookup["name"]]})
        chart = chart + alt.Chart(rule).mark_rule(color=LOOKUP, strokeWidth=3).encode(
            x=alt.X("x:Q", scale=alt.Scale(domain=[lo, hi]))
        ) + alt.Chart(rule).mark_text(align="left", dx=5, color=LOOKUP, fontWeight="bold").encode(
            x=alt.X("x:Q", scale=alt.Scale(domain=[lo, hi])), y=alt.value(10), text="name:N")
    chart_title(f"Distribution: how many Pokémon at each {stat_label}", help="Click a bar to select that range.")
    st.altair_chart(clean(chart.properties(height=260)),
                    on_select="rerun", key=KEYS["hist"], width="stretch")
    st.caption("Each bar = how many Pokémon fall in that range."
               + (" Orange = your selection; faint gray = all Pokémon in view, for comparison." if filtered else "")
               + (f" Magenta line = {lookup_name}." if lookup_in_view else ""))

# ---------- Group 2 (Gestalt: proximity + common region): which types are built for attack or defense?
st.subheader("How do types differ: attack vs. defense, and overall strength?")
_lean = (view["def_total"] - view["atk_total"]).groupby(view["primary_type"]).mean().sort_values()
if len(_lean) >= 2:
    _dt, _dv = _lean.index[-1], _lean.iloc[-1]   # most defensive type
    _ot, _ov = _lean.index[0], _lean.iloc[0]     # most offensive type
    def _side(t, v):
        return (f"on average **{v:.0f} more defense than attack**" if v > 0
                else f"on average **{-v:.0f} more attack than defense**")
    st.markdown(f"**In short:** **{_dt}** is the most defensive type ({_side(_dt, _dv)}). "
                f"**{_ot}** is the most offensive ({_side(_ot, _ov)}).")
row2 = st.container(border=True)
row2_left, row2_right = row2.columns(2, gap="large")
CHART_H = 400

with row2_left:
    pts = view.assign(selected=in_sel)
    pts["color"] = [ORANGE if s else GRAY for s in pts["selected"]] if has_any else BLUE
    brush = alt.selection_interval(name="brush", encodings=["x", "y"])
    pick_dot = alt.selection_point(name="pick_dot", fields=["id"], on="click")
    # Each axis fits its own data (rounded up to 20), so one extreme Pokémon does not squash the rest
    x_max = float(np.ceil(view["atk_total"].max() * 1.05 / 20) * 20)
    y_max = float(np.ceil(view["def_total"].max() * 1.05 / 20) * 20)
    x_sc = alt.Scale(domain=[0, x_max], nice=False)
    y_sc = alt.Scale(domain=[0, y_max], nice=False)
    scatter = alt.Chart(pts).mark_circle(cursor="pointer").encode(
        x=alt.X("atk_total:Q", title="Total attack = Attack + Sp. Atk", scale=x_sc),
        y=alt.Y("def_total:Q", title="Total defense = Defense + Sp. Def", scale=y_sc),
        color=alt.Color("color:N", scale=None),
        size=alt.condition(alt.datum.selected, alt.value(50), alt.value(20)) if has_any else alt.value(30),
        opacity=alt.condition(alt.datum.selected, alt.value(0.85), alt.value(0.3)) if has_any else alt.value(0.3 if lookup_in_view else 0.55),
        order=alt.Order("selected:Q"),
        tooltip=[alt.Tooltip("name:N", title="Pokémon (click for details)"),
                 alt.Tooltip("primary_type:N", title="Type"),
                 alt.Tooltip("generation:O", title="Generation"),
                 alt.Tooltip("atk_total:Q", title="Total attack"),
                 alt.Tooltip("attack:Q", title="  Attack"),
                 alt.Tooltip("special_attack:Q", title="  Sp. Atk"),
                 alt.Tooltip("def_total:Q", title="Total defense"),
                 alt.Tooltip("defense:Q", title="  Defense"),
                 alt.Tooltip("special_defense:Q", title="  Sp. Def")]
                + ([] if stat in ("attack", "defense") else [alt.Tooltip(f"{stat}:Q", title=stat_label)]),
    ).add_params(brush, pick_dot)
    m = min(x_max, y_max)                                   # the equal line, inside the plot
    diag = pd.DataFrame({"atk_total": [0, m], "def_total": [0, m]})
    side = pd.DataFrame({"atk_total": [x_max * 0.03, x_max * 0.97], "def_total": [y_max * 0.80, y_max * 0.04],
                         "note": ["↖ more defense than attack", "more attack than defense ↘"],
                         "align": ["left", "right"]})
    guide = alt.Chart(diag).mark_line(color=REF, strokeDash=[4, 3], strokeWidth=1.2).encode(
        x=alt.X("atk_total:Q", scale=x_sc), y=alt.Y("def_total:Q", scale=y_sc))
    for _, sd in side.iterrows():
        guide = guide + alt.Chart(side[side["note"] == sd["note"]]).mark_text(
            align=sd["align"], fontSize=13, color=TEXT).encode(
            x=alt.X("atk_total:Q", scale=x_sc), y=alt.Y("def_total:Q", scale=y_sc), text="note:N")
    top = view.nlargest(2, "def_total")                    # name a lone outlier so the empty space is explained
    if len(top) == 2 and top["def_total"].iloc[0] > 1.25 * top["def_total"].iloc[1] and not (
            lookup_in_view and lookup["id"] == top["id"].iloc[0]):
        guide = guide + alt.Chart(top.head(1)).mark_text(align="left", dx=8, fontSize=13, color=TEXT).encode(
            x=alt.X("atk_total:Q", scale=x_sc), y=alt.Y("def_total:Q", scale=y_sc),
            text=alt.value(f"{top['name'].iloc[0]} (outlier)"))
    scatter = guide + scatter
    if lookup_in_view:
        me = alt.Chart(view[view["id"] == lookup["id"]]).encode(
            x=alt.X("atk_total:Q", scale=x_sc), y=alt.Y("def_total:Q", scale=y_sc))
        scatter = scatter + me.mark_point(size=500, filled=False, strokeWidth=3, color=LOOKUP) + me.mark_text(
            align="left", dx=14, dy=-10, fontWeight="bold", color=LOOKUP).encode(text="name:N")
    chart_title("Relationship: total attack vs. total defense",
                help="Each axis adds the physical and the special stat, because a Pokémon can attack or defend with either. Drag a box to select a group (every chart follows); double-click to clear. Click one dot to mark that Pokémon in magenta on every chart.")
    def mark_clicked_dot(key=KEYS["scatter"]):
        """Single click on a dot = mark that Pokémon on every chart (the same as typing its name in the sidebar)."""
        points = (st.session_state.get(key) or {}).get("selection", {}).get("pick_dot") or []
        if points:
            st.session_state.lookup_name = df.loc[df["id"] == points[0]["id"], "name"].iloc[0]

    st.altair_chart(clean(scatter.properties(height=CHART_H), x_grid=True),
                    on_select=mark_clicked_dot, key=KEYS["scatter"], width="stretch")
    st.caption("Dots above the dashed line lean defensive; dots below it lean offensive."
               + (f" Magenta ring = {lookup_name}." if lookup_in_view else ""))

with row2_right:
    src = view[others("type")]
    before = average_by(view, ["primary_type"], stat).rename(columns={"avg": "avg_all", "count": "n_all"})
    after = average_by(src, ["primary_type"], stat).rename(columns={"avg": "avg_sel", "count": "n_sel"})
    bars = before.merge(after, on="primary_type", how="left").fillna({"n_sel": 0})
    order = bars["primary_type"].tolist()  # fixed order: by the average before any selection
    filtered = any(active[k] for k in ("gen", "bin", "box"))
    bars["shown"] = bars["avg_sel"] if filtered else bars["avg_all"]
    bars["n"] = (bars["n_sel"] if filtered else bars["n_all"]).astype(int)
    bars["picked"] = bars["primary_type"] == sel_type
    bars["color"] = [mark_color(p, sel_type is not None) for p in bars["picked"]]
    bars["is_me"] = (bars["primary_type"] == lookup["primary_type"]) if lookup is not None else False
    bars.loc[bars["is_me"], "color"] = LOOKUP
    bars["label"] = [("✓ " if p else "") + (f"{s:.0f} · n={n}" if n else "n=0")
                     for p, s, n in zip(bars["picked"], bars["shown"], bars["n"])]
    if lookup is not None:  # name the looked-up Pokémon next to its type (magenta bar and magenta text)
        bars.loc[bars["is_me"], "label"] += f"  ← {lookup['name']}"
    bars["label_x"] = bars[["shown", "avg_all"]].max(axis=1).fillna(0)
    pick_type = alt.selection_point(name="pick_type", fields=["primary_type"], on="click")
    x_scale = alt.Scale(domain=[0, float(view[stat].max()) * 1.15])
    y_type = alt.Y("primary_type:N", sort=order, title=None, axis=alt.Axis(labelOverlap=False))
    base = alt.Chart(bars).encode(y=y_type)
    chart = base.mark_bar(cursor="pointer").encode(
        x=alt.X("shown:Q", title=f"Average {stat_label}", scale=x_scale),
        color=alt.Color("color:N", scale=None),
        tooltip=[alt.Tooltip("primary_type:N", title="Type (click to select)"),
                 alt.Tooltip("shown:Q", title="Average", format=".1f"),
                 alt.Tooltip("avg_all:Q", title="Average of all in view", format=".1f"),
                 alt.Tooltip("n:Q", title="Pokémon")],
    ).add_params(pick_type)
    if filtered:
        chart = chart + base.mark_tick(color=REF, thickness=2, size=14).encode(x=alt.X("avg_all:Q", scale=x_scale))
    chart = chart + base.transform_filter("!datum.is_me").mark_text(align="left", dx=5, fontSize=13, color=TEXT).encode(
        x=alt.X("label_x:Q", scale=x_scale), text="label:N")
    if lookup is not None:
        me_bar = base.transform_filter("datum.is_me")
        chart = chart + me_bar.mark_text(
            align="left", dx=5, fontSize=13, fontWeight="bold", color=LOOKUP).encode(
            x=alt.X("label_x:Q", scale=x_scale), text="label:N")
    chart_title(f"Comparison: average {stat_label} by primary type",
                help="Each Pokémon counts once, under its primary (first) type: a Fire/Flying Pokémon counts as Fire. n = number of Pokémon behind each average. Click a bar to select that type.")
    st.altair_chart(clean(chart.properties(height=alt.Step(22))),
                    on_select="rerun", key=KEYS["types"], width="stretch")
    st.caption(f"Strongest to weakest: {order[0]} ({bars['avg_all'].iloc[0]:.0f}) down to {order[-1]} "
               f"({bars['avg_all'].iloc[-1]:.0f})."
               + (" Dark-gray tick = the type average for all Pokémon in view, for comparison." if filtered else "")
               + (f" Magenta bar = {lookup_name}'s type." if lookup is not None else ""))

# ---------- Group 3: details on demand, the Top 10 of the selection, at the end of the page
st.subheader(f"Top 10 by {stat_label} in {'your selection' if has_any else 'the current view'}")
with st.container(border=True):
    if linked.empty:
        st.info("No Pokémon pass all of your selections. Press Clear selection.")
    top10 = linked.nlargest(10, stat).copy()
    top10.insert(0, "rank", range(1, len(top10) + 1))
    top10["shown_name"] = top10["name"]
    lookup_note = ""
    if lookup is not None:  # the table is linked to the lookup too: mark it, or say where it ranks
        if lookup["id"] in top10["id"].values:
            top10.loc[top10["id"] == lookup["id"], "shown_name"] = "◆ " + lookup["name"]
            lookup_note = f" ◆ = {lookup['name']}, the Pokémon you looked up."
        elif lookup["id"] in linked["id"].values:
            r = int((linked[stat] > lookup[stat]).sum()) + 1
            lookup_note = f" {lookup['name']} (your lookup) is #{r} of {len(linked):,} here, so it is not in this Top 10."
        else:
            lookup_note = f" {lookup['name']} (your lookup) is not in your selection."
    picked = st.dataframe(
        top10[["rank", "image_url", "shown_name", "primary_type", "generation", stat]],
        hide_index=True, width="stretch", row_height=52, height=52 * (len(top10) + 1) + 3,
        on_select="rerun", selection_mode="single-row",
        key="top10_" + "_".join(map(str, top10["id"])),
        column_config={
            "rank": st.column_config.NumberColumn("#", width="small"),
            "image_url": st.column_config.ImageColumn("", width="small"),
            "shown_name": "Pokémon", "primary_type": "Type",
            "generation": st.column_config.NumberColumn("Gen", width="small"),
            stat: st.column_config.ProgressColumn(stat_label, format="%d", min_value=0, max_value=int(df[stat].max())),
        },
    )
    st.caption("Tick the box at the start of a row to open that Pokémon's details." + lookup_note)
    rows = picked.selection.rows
    if rows:
        chosen = top10.iloc[rows[0]]
        if st.session_state.get("row_for") != chosen["id"]:
            st.session_state.row_for = chosen["id"]
            open_details(chosen)
    else:
        st.session_state.row_for = None

# ---------- Closing takeaway (narrative)
by_type = average_by(view, ["primary_type"], stat)
st.header("Takeaway")
st.markdown(
    f"*TODO: write your own conclusion after exploring.* In the current view, **{by_type.iloc[0]['primary_type']}** "
    f"has the highest average {stat_label}, and **{by_type.iloc[-1]['primary_type']}** has the lowest."
)
st.caption(f"Data: PokeAPI (pokeapi.co), Generations 1–9. Sprites: PokéAPI Sprites. Loaded from {source}.")
