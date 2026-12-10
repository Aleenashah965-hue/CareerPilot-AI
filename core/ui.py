"""Shared Streamlit helpers: styling, flash messages, navigation, charts."""
import html

import pandas as pd
import streamlit as st

PAGES = {}   # filled by app.py on every run: {"dashboard": <st.Page>, ...}

STATUS_COLORS = {"Existing": "#22a55a", "Partial": "#e29b2c", "Missing": "#dc4a4a"}
PURPLE = "#5b4bdb"

CSS = """
<style>
.pill { display:inline-block; padding:2px 10px; border-radius:999px; font-size:.8rem; font-weight:600; margin-right:4px; }
.pill-existing { background:#e7f6ec; color:#15803d; } .pill-partial { background:#fdf1dc; color:#b45309; }
.pill-missing { background:#fde8e8; color:#b91c1c; }  .pill-neutral { background:#ece8ff; color:#4636c0; }
.pill-high { background:#fde8e8; color:#b91c1c; } .pill-medium { background:#fdf1dc; color:#b45309; }
.pill-low { background:#e7eefe; color:#1d4ed8; } .pill-easy { background:#e7eefe; color:#1d4ed8; }
.pill-hard { background:#fde8e8; color:#b91c1c; }
.chip { display:inline-block; background:#ece8ff; color:#4636c0; border-radius:999px; padding:4px 12px; font-size:.88rem;
        font-weight:600; margin:0 6px 8px 0; }
.score-ring { --pct:0; width:150px; height:150px; border-radius:50%; display:grid; place-items:center; position:relative;
              background:conic-gradient(#5b4bdb calc(var(--pct) * 1%), #e9e6fb 0); margin:4px auto; }
.score-ring::after { content:""; position:absolute; inset:14px; background:#fff; border-radius:50%; }
.score-ring span { position:relative; z-index:1; font-size:2rem; font-weight:800; color:#23214a; }
.score-ring small { font-size:1rem; font-weight:600; color:#6b6a8a; }
.gap-table { width:100%; border-collapse:collapse; font-size:.92rem; }
.gap-table th { text-align:left; color:#6b6a8a; font-weight:600; border-bottom:1px solid #e6e3fb; padding:8px; }
.gap-table td { border-bottom:1px solid #eeeafc; padding:8px; vertical-align:top; }
.hero { background:linear-gradient(135deg,#ece8ff,#e3edff); border-radius:18px; padding:40px 32px; margin-bottom:20px; }
.hero h1 { margin:0 0 8px 0; }
.brand { font-weight:800; font-size:1.2rem; }
div[data-testid="stMetric"] { background:#fff; border:1px solid #e6e3fb; border-radius:14px; padding:12px 16px; }
</style>
"""


def esc(value):
    """HTML-escape any text that came from a user or a file before it goes into unsafe HTML."""
    return html.escape(str(value), quote=True)


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- session / navigation
def current_user():
    return st.session_state.get("user")


def user_id():
    return st.session_state["user"]["id"]


def require_login():
    if not current_user():
        st.warning("Please log in to open this page.")
        st.stop()


def notify(message, kind="success"):
    """Queue a message that is shown at the top of the next page that is rendered."""
    st.session_state.setdefault("_flash", []).append((kind, message))


def show_flash():
    for kind, message in st.session_state.pop("_flash", []):
        {"success": st.success, "error": st.error, "warning": st.warning}.get(kind, st.info)(message)


def goto(key):
    st.switch_page(PAGES[key])


def page_header(title, subtitle=""):
    show_flash()
    st.title(title)
    if subtitle:
        st.caption(subtitle)


# ---------------------------------------------------------------- small HTML pieces
def pill(text, kind):
    return f'<span class="pill pill-{esc(str(kind).lower())}">{esc(text)}</span>'


def score_ring(score):
    pct = max(0.0, min(100.0, float(score)))
    return f'<div class="score-ring" style="--pct:{pct}"><span>{round(pct)}<small>%</small></span></div>'


def chips(names):
    return "".join(f'<span class="chip">{esc(n)}</span>' for n in names)


# ---------------------------------------------------------------- charts (Altair ships with Streamlit)
def donut(labels, values, colors):
    import altair as alt
    if not any(values):
        st.caption("Nothing to chart yet.")
        return
    df = pd.DataFrame({"Label": labels, "Count": values})
    chart = alt.Chart(df).mark_arc(innerRadius=55).encode(
        theta=alt.Theta("Count:Q"),
        color=alt.Color("Label:N", scale=alt.Scale(domain=labels, range=colors),
                        legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["Label:N", "Count:Q"]).properties(height=240)
    st.altair_chart(chart)


def stacked_bar(breakdown):
    """breakdown: {category: [existing, partial, missing]}"""
    import altair as alt
    if not breakdown:
        st.caption("Nothing to chart yet.")
        return
    rows = [{"Category": cat, "Status": status, "Count": counts[i]}
            for cat, counts in breakdown.items() for i, status in enumerate(("Existing", "Partial", "Missing"))]
    df = pd.DataFrame(rows)
    chart = alt.Chart(df).mark_bar().encode(
        x=alt.X("Category:N", title=None, axis=alt.Axis(labelAngle=-30)),
        y=alt.Y("Count:Q", title=None, axis=alt.Axis(tickMinStep=1)),
        color=alt.Color("Status:N", scale=alt.Scale(domain=list(STATUS_COLORS), range=list(STATUS_COLORS.values())),
                        legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["Category:N", "Status:N", "Count:Q"]).properties(height=260)
    st.altair_chart(chart)


def score_line(labels, scores):
    import altair as alt
    if not scores:
        st.caption("No analyses yet.")
        return
    df = pd.DataFrame({"Analysis": [f"{i + 1}. {label}" for i, label in enumerate(labels)], "Score": scores})
    chart = alt.Chart(df).mark_line(point=True, color=PURPLE).encode(
        x=alt.X("Analysis:N", sort=None, title=None, axis=alt.Axis(labelAngle=-30)),
        y=alt.Y("Score:Q", title="Readiness %", scale=alt.Scale(domain=[0, 100])),
        tooltip=["Analysis:N", "Score:Q"]).properties(height=260)
    st.altair_chart(chart)
