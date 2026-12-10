"""Throwaway preview: two ways to pick a Pokémon type. Not part of the app."""

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Type selector preview", layout="wide")
df = pd.read_csv(Path(__file__).parent / "data" / "pokemon_clean.csv", keep_default_na=False)
BLUE, ORANGE, GRAY = "#0072B2", "#E69F00", "#A0A4AA"

ICONS = {
    "Water": "water_drop", "Fire": "local_fire_department", "Grass": "eco", "Electric": "bolt",
    "Ice": "ac_unit", "Fighting": "sports_mma", "Poison": "science", "Ground": "landscape",
    "Flying": "air", "Psychic": "psychology", "Bug": "bug_report", "Rock": "terrain",
    "Ghost": "nightlight", "Dragon": "auto_awesome", "Dark": "dark_mode", "Steel": "hardware",
    "Fairy": "star", "Normal": "circle",
}
counts = df["primary_type"].value_counts()

# ---------- Option A: pills
st.header("Option A · Type pills (replaces the sidebar dropdown)")
st.caption("Click one or more types. Every chart filters to them. Click again to remove.")
picked = st.pills(
    "Primary types",
    options=counts.index.tolist(),
    selection_mode="multi",
    format_func=lambda t: f":material/{ICONS[t]}: {t} {counts[t]}",
)
st.write(f"Selected: **{', '.join(picked) if picked else 'none (showing all 1,025)'}**")

st.divider()

# ---------- Option B: clickable bars linked to a scatter plot
st.header("Option B · Click a bar to filter the other charts")
st.caption("Click a bar (shift-click for more than one). The scatter plot on the right shows only those types.")

pick = alt.selection_point(name="pick", fields=["primary_type"])
avg = df.groupby("primary_type", as_index=False)["base_stat_total"].mean()
bars = (
    alt.Chart(avg, title="Average Base Stat Total by type")
    .mark_bar()
    .encode(
        x=alt.X("base_stat_total:Q", title="Average Base Stat Total"),
        y=alt.Y("primary_type:N", sort="-x", title=None, axis=alt.Axis(labelOverlap=False)),
        color=alt.condition(pick, alt.value(BLUE), alt.value(GRAY)),
        tooltip=["primary_type", alt.Tooltip("base_stat_total:Q", format=".1f")],
    )
    .add_params(pick)
    .properties(height=480)
)

left, right = st.columns(2)
with left:
    event = st.altair_chart(bars, on_select="rerun", key="bars", width="stretch")
chosen = [p["primary_type"] for p in event.selection.get("pick", [])] if event else []
shown = df[df["primary_type"].isin(chosen)] if chosen else df
with right:
    scatter = (
        alt.Chart(shown, title=f"Attack vs. Defense: {', '.join(chosen) if chosen else 'all types'}")
        .mark_circle(size=45, opacity=0.7, color=ORANGE if chosen else BLUE)
        .encode(x=alt.X("attack:Q", scale=alt.Scale(domain=[0, 200])),
                y=alt.Y("defense:Q", scale=alt.Scale(domain=[0, 240])),
                tooltip=["name", "primary_type", "attack", "defense"])
        .properties(height=480)
    )
    st.altair_chart(scatter, width="stretch")
