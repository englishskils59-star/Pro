# app.py
# WDI Visit Analytics Engine — v2.0
# Persistent Storage + Override System + 6 Pages

from localization import st, tr, translated, display_value, display_frame, translate_message, language_switcher, document_locale, language
import streamlit as raw_st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
import io

from utils import (
    load_excel, validate_columns, clean_dataframe,
    basic_stats, fmt_number, fmt_pct, STATUS_COLORS, REQUIRED_COLUMNS,
    find_name_merge_candidates,
)
from transitions import operational
from classification_engine import (
    classify_dataframe, build_customer_journey,
    customers_not_visited, get_rules_dataframe,
    final_status_per_customer, set_custom_rules,
)
from dashboard import (
    customer_analytics_summary, sales_rep_kpi, executive_dashboard_data,
)
from export_manager import (
    export_customer_summary, export_sales_rep_kpi,
    export_executive_dashboard, export_classification_results,
    export_followup_customers, export_monthly_report,
)
from rep_report import export_rep_report
from insights import (
    rep_report_data, find_duplicate_visits, find_rep_merge_candidates, find_governorate_merge_candidates,
    extract_promises, next_best_visits, competitor_mentions,
    weekday_productivity, note_quality, data_quality_summary,
    engine_agreement, unclassified_phrases, period_comparison,
    coverage_map, conversion_retention,
)
from storage_manager import (
    load_config, save_config, set_data_dir, get_data_dir,
    has_saved_data, get_saved_metadata, load_session, save_session,
    export_unclassified, import_overrides, clear_overrides, clear_all_data,
    storage_status, VALID_STATUSES, apply_saved_overrides, apply_name_merges, load_classification_references,
    load_custom_rules, save_custom_rules, load_name_merges, save_name_merges,
    load_rep_merges, save_rep_merges, apply_rep_merges,
    load_gov_merges, save_gov_merges, apply_gov_merges, apply_all_merges,
    get_auto_dedup, set_auto_dedup, drop_exact_duplicates,
    remove_duplicate_visits, restore_removed_duplicates, load_removed_duplicates,
)
from branding import FAVICON, MOTION_CSS, sidebar_brand, splash_card

# ═══════════════════════════════════════════════════════════════════
# PAGE CONFIG
# ═══════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="WDI Visit Analytics Engine",
    page_icon=FAVICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

from auth_ui import authenticate, account_sidebar, session_watch
from access_control import can, require, PAGES, wrap_business_functions
authenticate()
wrap_business_functions(globals())
session_watch()

# Preview is now available only within an authenticated session when enabled.

if raw_st.query_params.get("portal") == "preview":
    from portal_design import render_portal_preview
    render_portal_preview()
    raw_st.stop()

# ═══════════════════════════════════════════════════════════════════
# GLOBAL CSS
# ═══════════════════════════════════════════════════════════════════

from pathlib import Path as _Path

_FONT_CSS = ""
try:
    _FONT_CSS = (_Path(__file__).parent / "static" / "fonts" / "ibmplex.css").read_text(encoding="utf-8")
except Exception:
    pass  # fonts missing → falls back to Segoe UI

st.markdown(f"""
<style>
{_FONT_CSS}
{MOTION_CSS}
:root {{
    --bg:#0F1417; --side:#0A0E11; --card:#161D24; --card2:#10171D;
    --border:#1D262F; --border2:#2A3540;
    --text:#E6EDF3; --muted:#8B98A5; --faint:#566573;
    --teal:#2DD4BF; --blue:#4C9AFF; --red:#F08080; --amber:#FFC000;
}}
html,body,[class*="css"],.stApp{{font-family:'IBM Plex Sans Arabic','Segoe UI',sans-serif!important;}}
.stApp,[data-testid="stAppViewContainer"]{{background:var(--bg)!important;color:var(--text)!important;}}
[data-testid="stHeader"]{{background:rgba(15,20,23,.85)!important;}}
.main .block-container{{direction:rtl;padding-top:2.2rem;max-width:1500px;}}
::-webkit-scrollbar{{width:10px;height:10px;}}
::-webkit-scrollbar-thumb{{background:var(--border2);border-radius:6px;}}
::-webkit-scrollbar-track{{background:transparent;}}

/* ── Sidebar ── */
[data-testid="stSidebar"]{{background:var(--side)!important;border-left:none;border-right:1px solid var(--border)!important;direction:rtl;}}
[data-testid="stSidebar"] *{{color:var(--text);}}
[data-testid="stSidebar"] [role="radiogroup"] label{{padding:7px 12px!important;border-radius:7px;margin:1px 0;transition:background .12s;width:100%;}}
[data-testid="stSidebar"] [role="radiogroup"] label:hover{{background:#141C23;}}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){{background:var(--card2);}}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p{{color:var(--teal)!important;font-weight:700;}}
[data-testid="stSidebar"] [role="radiogroup"] label p{{font-size:13px!important;color:var(--text);}}
[data-testid="stSidebar"] hr{{border-color:var(--border)!important;margin:12px 0!important;}}

/* ── Headings / text ── */
h1,h2,h3{{color:var(--text)!important;}}
hr{{border-color:var(--border)!important;margin:16px 0!important;}}
.page-head{{display:flex;align-items:center;gap:14px;margin:2px 0 20px;}}
.page-bar{{width:4px;height:38px;border-radius:2px;flex-shrink:0;}}
.page-head h1{{margin:0!important;font-size:22px!important;font-weight:700!important;}}
.page-en{{font-size:10.5px;letter-spacing:2px;color:var(--faint);margin-top:2px;}}
.sec-title{{font-size:14px;font-weight:700;color:var(--text);margin:24px 0 10px;}}
.sec-en{{font-weight:400;color:var(--faint);font-size:10.5px;letter-spacing:1px;}}

/* ── KPI cards ── */
.kpi-grid{{display:grid;gap:10px;margin:6px 0 14px;}}
.kpi-card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:13px 14px;}}
.kpi-top{{display:flex;align-items:center;gap:6px;}}
.kpi-dot{{width:8px;height:8px;border-radius:2px;display:inline-block;flex-shrink:0;}}
.kpi-label{{font-size:10.5px;color:var(--muted);}}
.kpi-value{{font-size:24px;font-weight:700;color:var(--text);margin-top:6px;line-height:1.1;}}
[data-testid="stMetric"]{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:13px 16px!important;}}
[data-testid="stMetric"] [data-testid="stMetricLabel"] p{{font-size:11px!important;color:var(--muted)!important;}}
[data-testid="stMetric"] [data-testid="stMetricValue"]{{font-size:23px!important;color:var(--text)!important;font-weight:700!important;}}

/* ── Cards / tables ── */
.section-card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:16px 18px;margin-bottom:16px;color:var(--muted);}}
.wdi-tablewrap{{overflow:auto;border:1px solid var(--border);border-radius:8px;margin-bottom:8px;}}
.wdi-table{{width:100%;border-collapse:collapse;font-size:12px;direction:rtl;}}
.wdi-table th{{position:sticky;top:0;background:var(--card2);color:var(--muted);padding:9px 13px;text-align:right;font-weight:600;border-bottom:1px solid var(--border2);white-space:nowrap;z-index:1;}}
.wdi-table td{{padding:8px 13px;color:#C6D0DA;border-bottom:1px solid #1A222B;}}
.wdi-badge{{border-radius:5px;padding:2px 9px;font-size:10.5px;font-weight:600;white-space:nowrap;display:inline-block;border:1px solid transparent;}}
.wdi-chip{{background:var(--card2);border:1px solid var(--border2);border-radius:20px;padding:5px 13px;font-size:11.5px;color:#C6D0DA;display:inline-block;margin:3px 2px;}}
.wdi-chip b{{color:var(--teal);}}

/* ── Buttons ── */
.stButton>button{{background:transparent!important;color:var(--text)!important;border:1px solid var(--border2)!important;border-radius:7px!important;font-weight:600!important;font-family:inherit!important;}}
.stButton>button:hover{{border-color:var(--teal)!important;color:var(--teal)!important;}}
.stDownloadButton>button{{background:transparent!important;color:var(--teal)!important;border:1px solid rgba(45,212,191,.4)!important;border-radius:7px!important;font-weight:600!important;}}
.stDownloadButton>button:hover{{background:rgba(45,212,191,.1)!important;}}

/* ── Widgets ── */
[data-testid="stExpander"]{{border:1px solid var(--border)!important;border-radius:9px!important;background:var(--card);}}
[data-testid="stFileUploader"] section{{border:2px dashed rgba(45,212,191,.4)!important;border-radius:12px!important;background:rgba(45,212,191,.04)!important;}}
[data-baseweb="tab-list"]{{border-bottom:1px solid var(--border)!important;gap:4px;}}
[data-baseweb="tab"]{{color:var(--muted)!important;font-weight:600!important;}}
[data-baseweb="tab"][aria-selected="true"]{{color:var(--teal)!important;}}
[data-baseweb="tab-highlight"]{{background-color:var(--teal)!important;}}
[data-testid="stDataFrame"]{{border:1px solid var(--border);border-radius:8px;}}
input[type="date"],select{{color-scheme:dark;}}
[data-testid="stAlert"]{{border-radius:9px;}}
code{{color:var(--teal)!important;}}
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════
# SESSION STATE
# ═══════════════════════════════════════════════════════════════════

def _init_state():
    defaults = {
        "raw_df": None, "clean_df": None, "classified_df": None,
        "journey_df": None, "rep_kpi_df": None, "exec_data": None,
        "analytics_data": None, "rep_figures": None,
        "file_name": "", "processing_done": False,
        "storage_loaded": False,
        "date_range": None, "_view_cache": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()

# Load user-defined keyword rules (from the shared data folder)
# before any classification happens
set_custom_rules(load_custom_rules())


# ═══════════════════════════════════════════════════════════════════
# SHARED UI HELPERS
# ═══════════════════════════════════════════════════════════════════

import html as _html

# Per-page accent colors (from the approved design)
PAGE_ACCENT = {
    "upload": "#FFC000", "classify": "#FFC000", "analytics": "#4C9AFF",
    "reps": "#70AD47", "exec": "#2DD4BF", "action": "#F08080",
    "comp": "#C00000", "c360": "#4C9AFF", "quality": "#8B98A5", "settings": "#8B98A5",
}

# Status badge palette: (background, border, text) tuned for the dark theme
STATUS_BADGE = {
    "Current Customer":   ("rgba(112,173,71,.13)",  "rgba(112,173,71,.4)",  "#9CD07E"),
    "Potential Customer": ("rgba(76,154,255,.13)",  "rgba(76,154,255,.4)",  "#7FB3E8"),
    "Target Customer":    ("rgba(255,192,0,.12)",   "rgba(255,192,0,.4)",   "#FFC000"),
    "New Customer":       ("rgba(31,78,121,.4)",    "rgba(76,154,255,.35)", "#9CC4F5"),
    "Former Customer":    ("rgba(169,169,169,.12)", "rgba(169,169,169,.35)","#C0C7CE"),
    "Not Interested":     ("rgba(240,90,90,.12)",   "rgba(240,90,90,.4)",   "#F08080"),
    "No Meeting":         ("rgba(132,151,176,.12)", "rgba(132,151,176,.4)", "#A9B7C6"),
    "Unclassified":       ("rgba(217,217,217,.1)",  "rgba(217,217,217,.3)", "#B8C0C8"),
}

STATUS_AR = {
    "Current Customer": "عميل حالي", "Potential Customer": "محتمل",
    "Target Customer": "مستهدف", "New Customer": "جديد",
    "Former Customer": "سابق", "Not Interested": "غير مهتم",
    "No Meeting": "لم تتم المقابلة", "Unclassified": "غير مصنف",
}

# Arabic display names for DataFrame columns in custom tables
COL_AR = {
    "Customer Name": "العميل", "Sales Rep Name": "المندوب", "Governorate": "المحافظة",
    "District": "المنطقة", "Visit Count": "الزيارات", "Latest Status": "الحالة",
    "Display Status": "الحالة", "Days Since Last Visit": "منذ (يوم)",
    "Last Visit Date": "آخر زيارة", "First Visit Date": "أول زيارة",
    "Visit Date": "التاريخ", "Visit Notes": "الملاحظة", "Confidence Score": "الثقة",
    "Latest Confidence": "الثقة", "Transition Date": "تاريخ التحوّل",
    "Days To Convert": "أيام التحويل", "From Status": "من", "To Status": "إلى",
    "Override Source": "المصدر", "Matched Keywords": "الكلمات المطابقة",
}


def badge(status: str) -> str:
    bg, border, color = STATUS_BADGE.get(str(status), STATUS_BADGE["Unclassified"])
    label = STATUS_AR.get(str(status), str(status))
    return (f'<span class="wdi-badge" style="background:{bg};border-color:{border};'
            f'color:{color}">{_html.escape(tr(label))}</span>')


def html_table(df: pd.DataFrame, badge_cols=(), color_cols=None, height: int = 360,
               index_col: bool = False, cond_colors=None):
    """Design-styled scrollable table with status badges and colored columns.
    cond_colors: {col: callable(value) -> css color} for per-value coloring."""
    if df is None or df.empty:
        st.info("لا توجد بيانات")
        return
    color_cols = color_cols or {}
    cond_colors = cond_colors or {}
    show = df.copy()
    for col in show.columns:
        if pd.api.types.is_datetime64_any_dtype(show[col]):
            show[col] = show[col].dt.strftime("%Y-%m-%d")

    ths = ""
    if index_col:
        ths += "<th>#</th>"
    ths += "".join(f"<th>{_html.escape(tr(str(COL_AR.get(c, c))))}</th>" for c in show.columns)

    rows = []
    for n, (_, r) in enumerate(show.iterrows(), start=1):
        tds = f'<td style="color:#566573">{n}</td>' if index_col else ""
        for c in show.columns:
            v = display_value(c, r[c])
            v = "" if (v is None or (isinstance(v, float) and pd.isna(v)) or str(v) == "NaT") else v
            if c in badge_cols:
                tds += f"<td>{badge(v)}</td>"
            elif c in cond_colors:
                try:
                    _cc = cond_colors[c](v)
                except Exception:
                    _cc = "#C6D0DA"
                tds += (f'<td style="color:{_cc};font-weight:700">'
                        f'{_html.escape(str(v))}</td>')
            elif c in color_cols:
                tds += (f'<td style="color:{color_cols[c]};font-weight:700">'
                        f'{_html.escape(str(v))}</td>')
            else:
                tds += f"<td><bdi>{_html.escape(str(v))}</bdi></td>"
        rows.append(f"<tr>{tds}</tr>")

    raw_st.markdown(
        f'<div class="wdi-tablewrap" style="max-height:{height}px">'
        f'<table class="wdi-table"><thead><tr>{ths}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>',
        unsafe_allow_html=True)


def matrix_table(df: pd.DataFrame, index_label: str = "", height: int = 320):
    """Design-styled matrix: zeros rendered as dim dots, values bold."""
    if df is None or df.empty:
        st.info("لا توجد بيانات")
        return
    ths = f"<th>{_html.escape(tr(index_label))}</th>" + "".join(
        f'<th style="text-align:center">{_html.escape(tr(STATUS_AR.get(str(c), str(c))))}</th>'
        for c in df.columns)
    rows = []
    for idx, r in df.iterrows():
        tds = (f'<td style="font-weight:600;color:#E6EDF3;white-space:nowrap">'
               f'{_html.escape(tr(STATUS_AR.get(str(idx), str(idx))))}</td>')
        for c in df.columns:
            v = r[c]
            try:
                n = int(v)
            except (ValueError, TypeError):
                n = 0
            if n:
                tds += f'<td style="text-align:center;color:#E6EDF3;font-weight:700">{n}</td>'
            else:
                tds += '<td style="text-align:center;color:#2A3540">·</td>'
        rows.append(f"<tr>{tds}</tr>")
    raw_st.markdown(
        f'<div class="wdi-tablewrap" style="max-height:{height}px">'
        f'<table class="wdi-table"><thead><tr>{ths}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>',
        unsafe_allow_html=True)


def stat_cards(items: list, cols: int = 4):
    """
    Design KPI cards. Each item: dict with
      label, value — required
      en (small EN caption), accent (dot color), color (value color), delta (text, color)
    """
    cards = ""
    for it in items:
        top = f'<span class="kpi-label">{_html.escape(tr(str(it["label"])))}</span>'
        if it.get("accent"):
            top = f'<span class="kpi-dot" style="background:{it["accent"]}"></span>' + top
        vcolor = it.get("color", "#E6EDF3")
        card = (f'<div class="kpi-card"><div class="kpi-top">{top}</div>'
                f'<div class="kpi-value" style="color:{vcolor}">{_html.escape(str(it["value"]))}</div>')
        if it.get("delta"):
            dt, dc = it["delta"]
            card += f'<div style="font-size:10.5px;font-weight:600;color:{dc};margin-top:1px">{_html.escape(str(dt))}</div>'
        if it.get("en"):
            card += f'<div style="font-size:8.5px;color:#566573;letter-spacing:.8px;margin-top:3px">{_html.escape(str(it["en"]))}</div>'
        card += "</div>"
        cards += card
    raw_st.markdown(
        f'<div class="kpi-grid" style="grid-template-columns:repeat({cols},1fr)">{cards}</div>',
        unsafe_allow_html=True)


def page_banner(title, en_subtitle="", accent="#2DD4BF", right_html=""):
    title, en_subtitle = tr(title), tr(en_subtitle)
    right = (f'<div style="text-align:left;font-size:11.5px;color:#8B98A5;line-height:1.8;'
             f'background:#10171D;border:1px solid #1D262F;border-radius:8px;padding:8px 14px">'
             f'{right_html}</div>') if right_html else ""
    st.markdown(f"""
    <div class="page-head" style="justify-content:space-between">
        <div style="display:flex;align-items:center;gap:14px">
            <div class="page-bar" style="background:{accent}"></div>
            <div><h1>{title}</h1><div class="page-en">{en_subtitle}</div></div>
        </div>
        {right}
    </div>""", unsafe_allow_html=True)


_KPI_ACCENTS = ["#2DD4BF", "#4C9AFF", "#70AD47", "#FFC000", "#F08080", "#A78BFA", "#8B98A5", "#2DD4BF", "#4C9AFF"]


def kpi_row(metrics: dict, cols_per_row: int = 4):
    items = list(metrics.items())
    cards = ""
    for i, (label, value) in enumerate(items):
        val = fmt_number(value) if isinstance(value, (int, np.integer)) else _html.escape(str(value))
        accent = _KPI_ACCENTS[i % len(_KPI_ACCENTS)]
        cards += (f'<div class="kpi-card"><div class="kpi-top">'
                  f'<span class="kpi-dot" style="background:{accent}"></span>'
                  f'<span class="kpi-label">{_html.escape(tr(str(label)))}</span></div>'
                  f'<div class="kpi-value">{val}</div></div>')
    ncols = min(len(items), cols_per_row)
    raw_st.markdown(f'<div class="kpi-grid" style="grid-template-columns:repeat({ncols},1fr)">{cards}</div>',
                unsafe_allow_html=True)


def no_data_warning():
    st.warning("⚠️ لا توجد بيانات. يرجى رفع ملف Excel من صفحة **استيراد بيانات الزيارات** أو تحميل البيانات المحفوظة.", icon="📂")


def section(title, en=""):
    title = tr(title)
    en_html = f' <span class="sec-en">{en}</span>' if en else ""
    st.markdown(f'<div class="sec-title">{title}{en_html}</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════
# PIPELINE
# ═══════════════════════════════════════════════════════════════════

def rebuild_dashboards():
    """Rebuild analytics/exec data from classified_df + journey_df."""
    classified = st.session_state["classified_df"]
    journey    = st.session_state["journey_df"]
    with st.spinner("📊 تحديث التحليلات..."):
        rep_kpi, rep_figs = sales_rep_kpi(classified, journey)
        st.session_state["rep_kpi_df"]  = rep_kpi
        st.session_state["rep_figures"] = rep_figs
        st.session_state["analytics_data"] = customer_analytics_summary(classified, journey)
        st.session_state["exec_data"]      = executive_dashboard_data(classified, journey, rep_kpi)
    st.session_state["_view_cache"] = None  # invalidate the date-filter cache


def get_view() -> dict:
    """
    All dashboards computed on the active date range (sidebar filter).
    Cached per range so switching pages doesn't recompute.
    Full data (no filter) reuses the master session objects.
    """
    rng = st.session_state.get("date_range")  # None or (Timestamp, Timestamp)
    cache = st.session_state.get("_view_cache")
    if cache is not None and cache.get("rng") == rng:
        return cache

    master = st.session_state["classified_df"]
    if rng is None:
        dfv     = master
        journey = st.session_state["journey_df"]
        rep_kpi  = st.session_state["rep_kpi_df"]
        rep_figs = st.session_state["rep_figures"]
        if rep_kpi is None or rep_figs is None:
            rep_kpi, rep_figs = sales_rep_kpi(dfv, journey)
        analytics = st.session_state["analytics_data"] or customer_analytics_summary(dfv, journey)
        exec_data = st.session_state["exec_data"] or executive_dashboard_data(dfv, journey, rep_kpi)
    else:
        with st.spinner("📅 تطبيق فلتر الفترة..."):
            d = pd.to_datetime(master["Visit Date"], errors="coerce")
            dfv = master[(d >= rng[0]) & (d <= rng[1])].copy()
            journey = build_customer_journey(dfv, history=master)
            rep_kpi, rep_figs = sales_rep_kpi(dfv, journey)
            analytics = customer_analytics_summary(dfv, journey)
            exec_data = executive_dashboard_data(dfv, journey, rep_kpi)

    cache = {"rng": rng, "classified": dfv, "journey": journey,
             "rep_kpi": rep_kpi, "rep_figs": rep_figs,
             "analytics": analytics, "exec": exec_data}
    st.session_state["_view_cache"] = cache
    return cache


def view_insights(view: dict) -> dict:
    """Lazily compute promises / visit priorities / competitors for the
    active view; results stick to the view cache until the filter changes."""
    if "promises" not in view:
        with st.spinner("🔎 استخراج الوعود والأولويات والمنافسين..."):
            view["promises"]    = extract_promises(view["classified"], view["journey"])
            view["nbv"]         = next_best_visits(view["journey"], view["classified"], view["promises"])
            view["competitors"] = competitor_mentions(view["classified"], view["journey"])
    return view


def _xlsx_download(df: pd.DataFrame, label: str, file_name: str, key: str):
    """Small helper: offer a DataFrame as a styled-enough Excel download."""
    out = io.BytesIO()
    export_df = display_frame(df) if file_name in {"Visit_Priority_Plan.xlsx", "Promise_Tracker.xlsx", "Losing_To_Competitors.xlsx", "Customer_360.xlsx"} else df.copy()
    for col in export_df.columns:
        if pd.api.types.is_datetime64_any_dtype(export_df[col]):
            export_df[col] = export_df[col].dt.strftime("%Y-%m-%d")
    with pd.ExcelWriter(out, engine="openpyxl") as w:
        export_df.to_excel(w, index=False)
    st.download_button(label, data=out.getvalue(), file_name=file_name, key=key,
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def merge_candidates(df: pd.DataFrame, n_merges: int) -> pd.DataFrame:
    """Similar-name groups, recomputed only when the data or the merge list changes
    (so ticking a checkbox doesn't rescan 12k names)."""
    key = (len(df), int(df["Customer Name"].nunique()), n_merges)
    if st.session_state.get("_cand_key") != key:
        with st.spinner("🔎 البحث عن الأسماء المتشابهة..."):
            st.session_state["_cand_df"] = find_name_merge_candidates(df)
        st.session_state["_cand_key"] = key
    return st.session_state["_cand_df"]


def refresh_after_name_merges():
    require("data.modify")
    require("admin.manage")
    """Re-apply the approved merges and rebuild everything — once for the whole batch."""
    with st.spinner("🔄 تطبيق التوحيد وإعادة بناء التحليلات..."):
        st.session_state["classified_df"] = apply_all_merges(st.session_state["classified_df"])
        st.session_state["journey_df"] = build_customer_journey(st.session_state["classified_df"])
    rebuild_dashboards()
    with st.spinner("💾 حفظ البيانات..."):
        save_session(
            classified_df=st.session_state["classified_df"],
            journey_df=st.session_state["journey_df"],
            rep_kpi_df=st.session_state["rep_kpi_df"],
            file_name=st.session_state.get("file_name", ""),
        )
    st.session_state["_cand_key"] = None      # candidates changed — force a rescan


def reclassify_and_save():
    require("data.modify")
    require("admin.manage")
    """Re-run classification on the loaded data (after rule/merge changes),
    re-apply manual overrides, rebuild everything and persist."""
    master = st.session_state["classified_df"]
    with st.spinner("🧠 إعادة التصنيف..."):
        reclassified = operational(master, load_classification_references())
        st.session_state["classified_df"] = reclassified
    with st.spinner("📖 إعادة بناء رحلة العميل..."):
        st.session_state["journey_df"] = build_customer_journey(reclassified)
    rebuild_dashboards()
    with st.spinner("💾 حفظ..."):
        save_session(
            classified_df=st.session_state["classified_df"],
            journey_df=st.session_state["journey_df"],
            rep_kpi_df=st.session_state["rep_kpi_df"],
            file_name=st.session_state.get("file_name", ""),
        )


def run_full_pipeline(raw_df: pd.DataFrame, uploaded_file=None):
    require("data.import")
    require("data.modify")
    with st.spinner("🔄 تنظيف البيانات..."):
        clean = clean_dataframe(raw_df)
        clean = apply_all_merges(clean)      # المحافظات ← العملاء ← المناديب
        if get_auto_dedup():
            clean, dropped = drop_exact_duplicates(clean)
            if len(dropped):
                st.info(translated(''.join([tr('🧹 تم حذف '), f'{len(dropped):,}', tr(' زيارة مكررة تماماً أثناء الرفع (يمكن إيقاف ذلك من تبويب «التكرارات»)')])))
        st.session_state["clean_df"] = clean
    with st.spinner("🧠 تصنيف الزيارات..."):
        classified = operational(clean, load_classification_references())
        # Re-apply saved manual classifications (matched by visit key,
        # so they survive re-uploads of updated files)
        n_overrides = int(classified["Override Source"].eq("Manual").sum())
        if n_overrides:
            st.info(translated(''.join([tr('✏️ تم تطبيق '), f'{n_overrides:,}', tr(' تصنيف يدوي محفوظ على البيانات الجديدة')])))
        st.session_state["classified_df"] = classified
    with st.spinner("📖 بناء رحلة العميل..."):
        journey = build_customer_journey(classified)
        st.session_state["journey_df"] = journey
    with st.spinner("📊 حساب KPIs..."):
        rep_kpi, rep_figs = sales_rep_kpi(classified, journey)
        st.session_state["rep_kpi_df"]  = rep_kpi
        st.session_state["rep_figures"] = rep_figs
    with st.spinner("📈 تحليلات العملاء..."):
        st.session_state["analytics_data"] = customer_analytics_summary(classified, journey)
    with st.spinner("🏢 لوحة التحكم..."):
        st.session_state["exec_data"] = executive_dashboard_data(classified, journey, rep_kpi)

    st.session_state["processing_done"] = True

    # ── Auto-save ──
    with st.spinner("💾 حفظ البيانات..."):
        ok, msg = save_session(
            classified_df=classified,
            journey_df=journey,
            rep_kpi_df=rep_kpi,
            file_name=st.session_state.get("file_name", ""),
            uploaded_file=uploaded_file,
        )
        if ok:
            st.success(msg)
        else:
            st.warning(msg)


# ═══════════════════════════════════════════════════════════════════
# AUTO-LOAD SAVED DATA ON FIRST RUN
# ═══════════════════════════════════════════════════════════════════

if not any(can('page.view',p) for p in PAGES) and not can('admin.manage'):
    language_switcher();document_locale();account_sidebar()
    st.warning(tr('لا توجد صفحات مصرح بها لحسابك. تواصل مع المسؤول.'))
    st.stop()

from refinement import generation
_revision = generation()
if st.session_state.get("_transition_version") != 7:
    st.session_state.update(processing_done=False, storage_loaded=False, _view_cache=None, _transition_version=7)
if st.session_state.get("_ref_revision", _revision) != _revision:
    st.session_state.update(processing_done=False, storage_loaded=False, _view_cache=None)
st.session_state["_ref_revision"] = _revision
if not st.session_state["processing_done"] and not st.session_state["storage_loaded"]:
    st.session_state["storage_loaded"] = True
    if has_saved_data():
        ok, data = load_session()
        if ok and data:
            st.session_state["classified_df"] = data["classified_df"]
            st.session_state["journey_df"]    = data["journey_df"]
            st.session_state["rep_kpi_df"]    = data["rep_kpi_df"]
            st.session_state["file_name"]     = data["metadata"].get("file_name", "")
            rebuild_dashboards()
            st.session_state["processing_done"] = True


# ═══════════════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════════════

with st.sidebar:
    sidebar_brand()
    language_switcher()
    document_locale()
    st.markdown("---")

    _allowed_pages = [label for pid,(label,_) in PAGES.items() if can('page.view',pid)]
    import auth_store as _auth_store
    if _auth_store.enabled() and can('admin.manage'):
        _allowed_pages.append('إدارة المستخدمين والصلاحيات')
    if not _allowed_pages:
        st.warning(tr('لا توجد صفحات مصرح بها لحسابك. تواصل مع المسؤول.'))
        account_sidebar()
        st.stop()
    if st.session_state.get('auth_navigation') not in _allowed_pages:
        st.session_state.pop('auth_navigation',None)
    page = st.radio("Navigation", options=_allowed_pages, label_visibility="collapsed", key="auth_navigation")
    _page_id = next((pid for pid,(label,_) in PAGES.items() if label==page),'admin')
    st.session_state['_auth_page'] = _page_id
    require('admin.manage' if _page_id=='admin' else 'page.view', None if _page_id=='admin' else _page_id)

    st.markdown("---")

    if st.session_state["processing_done"]:
        classified_ = st.session_state.get("classified_df")
        journey_    = st.session_state.get("journey_df")
        meta = get_saved_metadata()

        # ── Global date filter (applies to all analytics pages) ──
        st.markdown('<div style="font-size:10px;color:#2DD4BF;font-weight:600;letter-spacing:1px;margin-bottom:4px">فلتر الفترة · DATE FILTER</div>', unsafe_allow_html=True)
        _dates = pd.to_datetime(classified_["Visit Date"], errors="coerce").dropna()
        if not _dates.empty:
            _dmin, _dmax = _dates.min().date(), _dates.max().date()
            if "flt_from" not in st.session_state:
                st.session_state["flt_from"] = _dmin
            if "flt_to" not in st.session_state:
                st.session_state["flt_to"] = _dmax
            st.date_input("من", key="flt_from")
            st.date_input("إلى", key="flt_to")
            fc1, fc2 = st.columns(2)
            with fc1:
                if st.button("✅ تطبيق", use_container_width=True, key="flt_apply"):
                    _f = pd.Timestamp(st.session_state["flt_from"])
                    _t = pd.Timestamp(st.session_state["flt_to"]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
                    _d = pd.to_datetime(classified_["Visit Date"], errors="coerce")
                    if ((_d >= _f) & (_d <= _t)).any():
                        st.session_state["date_range"] = (_f, _t)
                        st.rerun()
                    else:
                        st.error("لا توجد زيارات في هذه الفترة")
            with fc2:
                if st.button("🔄 الكل", use_container_width=True, key="flt_reset"):
                    st.session_state["date_range"] = None
                    st.rerun()
            if st.session_state.get("date_range"):
                _r = st.session_state["date_range"]
                st.markdown(
                    translated(''.join([tr("<div style='background:rgba(45,212,191,.12);padding:5px 8px;border-radius:6px;font-size:10.5px;color:#2DD4BF'>الفلتر نشط: "), f'{str(_r[0])[:10]}', ' ← ', f'{str(_r[1])[:10]}', '</div>'])),
                    unsafe_allow_html=True)
        st.markdown("---")

        _ov = translated(''.join(['<div style="margin-top:8px;background:rgba(112,173,71,.15);border:1px solid rgba(112,173,71,.3);padding:5px 9px;border-radius:6px;font-size:11px;color:#9CD07E">✏ ', f"{meta.get('override_count', 0)}", tr(' تصنيف يدوي محفوظ</div>')])) if meta.get("override_count", 0) > 0 else ""
        st.markdown(translated(''.join([tr('\n        <div style="background:#10171D;border:1px solid #1D262F;border-radius:9px;padding:12px 13px;font-size:11.5px;line-height:2;color:#8B98A5">\n            <div style="font-size:10px;color:#2DD4BF;font-weight:600;letter-spacing:1px;margin-bottom:5px">البيانات المحملة · DATA</div>\n            <div style="font-weight:600;color:#E6EDF3;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'), f"{st.session_state.get('file_name', '—')}", '</div>\n            <div>', f"{(fmt_number(len(classified_)) if classified_ is not None else '0')}", tr(' زيارة · '), f"{(fmt_number(classified_['Customer Name'].nunique()) if classified_ is not None else '0')}", tr(' عميل</div>\n            <div>'), f"{(fmt_number(classified_['Sales Rep Name'].nunique()) if classified_ is not None else '0')}", tr(' مندوب مبيعات</div>\n            <div style="color:#566573;font-size:10.5px">آخر حفظ: '), f"{(meta.get('last_saved', '—')[:16] if meta.get('last_saved') else '—')}", '</div>\n            ', f'{_ov}', '\n        </div>'])), unsafe_allow_html=True)
    else:
        st.info("📂 لا توجد بيانات")

    st.markdown("---")
    st.markdown(
        "<div style='font-size:9.5px;color:#3D4B58;text-align:center'>WDI Analytics v2.0 · Fully Offline</div>",
        unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════
# PAGE 1 — IMPORT VISIT DATA
# ═══════════════════════════════════════════════════════════════════

account_sidebar()

if page == 'إدارة المستخدمين والصلاحيات':
    from admin_users import render_admin
    render_admin()
    st.stop()

if page == "استيراد بيانات الزيارات":
    page_banner("استيراد بيانات الزيارات", "IMPORT VISIT DATA — رفع ملف Excel وتشغيل محرك التصنيف", PAGE_ACCENT["upload"])

    # ── Show saved data status ──
    if has_saved_data():
        meta = get_saved_metadata()
        st.info(translated(''.join([tr('\n        💾 **توجد بيانات محفوظة** من جلسة سابقة:\n        الملف: `'), f"{meta.get('file_name', '—')}", '` |\n        ', f"{fmt_number(meta.get('total_records', 0))}", tr(' زيارة |\n        آخر حفظ: '), f"{meta.get('last_saved', '—')[:16]}", '\n        '])))

    uploaded = st.file_uploader(
        "ارفع ملف Excel هنا",
        type=["xlsx","xls"],
        help="الصف الأول يجب أن يحتوي على أسماء الأعمدة",
    )

    if uploaded is not None:
        with st.spinner("جارٍ تحميل الملف..."):
            raw_df, err = load_excel(uploaded)

        if err:
            st.error(f"❌ {err}")
        else:
            st.session_state["raw_df"]   = raw_df
            st.session_state["file_name"] = uploaded.name
            st.session_state["processing_done"] = False

            is_valid, missing, present = validate_columns(raw_df)
            c1, c2 = st.columns([2, 1])

            with c1:
                if is_valid:
                    st.success("✅ كل الأعمدة المطلوبة موجودة")
                else:
                    st.error(translated(''.join([tr('❌ أعمدة ناقصة: '), f"{', '.join(missing)}"])))

            with c2:
                stats = basic_stats(raw_df)
                st.markdown(translated(''.join([tr('\n                <div class="section-card">\n                <b>📋 ملخص الملف</b><br><br>\n                📄 <b>'), f'{uploaded.name}', '</b><br>\n                🗒️ ', f"{fmt_number(stats['total_records'])}", tr(' زيارة<br>\n                👥 '), f"{fmt_number(stats['unique_customers'])}", tr(' عميل<br>\n                🧑\u200d💼 '), f"{fmt_number(stats['unique_reps'])}", tr(' مندوب<br>\n                📅 من '), f"{(str(stats['date_range_start'])[:10] if stats['date_range_start'] else '—')}", tr('<br>\n                📅 إلى '), f"{(str(stats['date_range_end'])[:10] if stats['date_range_end'] else '—')}", '\n                </div>'])), unsafe_allow_html=True)

            section("معاينة البيانات")
            st.dataframe(raw_df.head(50), use_container_width=True, height=350)

            section("التحقق من الأعمدة")
            checks = ""
            for c in REQUIRED_COLUMNS:
                ok_c = c in present
                mark, mcolor = ("✓", "#9CD07E") if ok_c else ("✕", "#F08080")
                checks += (f'<div style="display:flex;align-items:center;gap:8px;background:#10171D;'
                           f'border:1px solid #1D262F;border-radius:7px;padding:7px 11px;font-size:11.5px">'
                           f'<span style="color:{mcolor};font-weight:700">{mark}</span>'
                           f'<span style="color:#C6D0DA">{_html.escape(c)}</span></div>')
            st.markdown(f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;direction:rtl">{checks}</div>',
                        unsafe_allow_html=True)

            st.markdown("<br>", unsafe_allow_html=True)
            if is_valid:
                if can("data.import") and can("data.modify") and st.button("🚀 تشغيل التصنيف وحفظ البيانات", use_container_width=True):
                    uploaded.seek(0)
                    run_full_pipeline(raw_df, uploaded_file=uploaded)
                    st.success("✅ تم التصنيف والحفظ! يمكنك الآن التنقل بين الصفحات.")
                    st.balloons()
    else:
        splash_card()

        with st.expander("📋 الأعمدة المطلوبة"):
            chips = "".join(f'<span class="wdi-chip">{_html.escape(c)}</span>' for c in REQUIRED_COLUMNS)
            st.markdown(f'<div style="direction:rtl">{chips}</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════
# PAGE 2 — CUSTOMER CLASSIFICATION
# ═══════════════════════════════════════════════════════════════════

elif page == "تصنيف العملاء":
    page_banner("تصنيف العملاء", "CLASSIFICATION — محرك تصنيف بالكلمات المفتاحية لكل زيارة", PAGE_ACCENT["classify"])

    if not st.session_state["processing_done"]:
        no_data_warning()
        st.stop()

    view = get_view()
    classified_df = view["classified"]   # respects the sidebar date filter
    journey_df    = view["journey"]
    master_df     = st.session_state["classified_df"]  # full data — used by the override workflow

    kpi_row({
        "إجمالي الزيارات":   len(classified_df),
        "عملاء فريدون":      classified_df["Customer Name"].nunique(),
        "تم تصنيفهم":        int((classified_df["Suggested Status"] != "unclassified").sum()),
        "غير مصنف":          int((classified_df["Suggested Status"] == "unclassified").sum()),
    })

    st.markdown("<br>", unsafe_allow_html=True)

    tab1, tab2, tab3, tab4, tab5, tab6, refinement_tab = st.tabs([
        "📋 نتائج التصنيف",
        "🗺️ رحلة العميل",
        "✏️ تصنيف يدوي",
        "⚙️ قواعد الكلمات",
        "📥 تصدير",
        "🔗 توحيد الأسماء",
        "تحسين التصنيف" if language() == "ar" else "Classification Refinement",
    ])
    with refinement_tab:
        from refinement import render
        render(master_df, language())

    # ── Tab 1: Results ──
    with tab1:
        section("نتائج التصنيف")

        view_mode = st.radio(
            "طريقة العرض",
            ["👤 موقف نهائي لكل عميل", "📋 كل الزيارات"],
            horizontal=True, key="cls_view_mode",
        )

        fc0, fc1, fc2, fc3 = st.columns(4)
        with fc0:
            cls_search = st.text_input("بحث باسم العميل…", key="cls_search")
        with fc1:
            reps_list = ["الكل"] + sorted(classified_df["Sales Rep Name"].dropna().unique().tolist())
            sel_rep = st.selectbox("المندوب", reps_list, key="cls_rep")
        with fc2:
            statuses_list = ["الكل"] + sorted(classified_df["Display Status"].dropna().unique().tolist())
            sel_status = st.selectbox("الحالة", statuses_list, key="cls_status",
                                      format_func=lambda s: STATUS_AR.get(s, s))
        with fc3:
            min_conf = st.slider("حد الثقة الأدنى", 0, 100, 0, 5, key="cls_conf")

        filtered = classified_df.copy()
        if cls_search.strip():
            filtered = filtered[filtered["Customer Name"].astype(str).str.contains(cls_search.strip(), na=False)]
        if sel_rep    != "الكل": filtered = filtered[filtered["Sales Rep Name"] == sel_rep]
        if sel_status != "الكل": filtered = filtered[filtered["Display Status"]  == sel_status]
        filtered = filtered[filtered["Confidence Score"] >= min_conf]

        visit_counts = classified_df.groupby("Customer Name").size().reset_index(name="Visit Count")
        filtered = filtered.merge(visit_counts, on="Customer Name", how="left")

        # ── Design charts: confidence histogram + filtered status donut ──
        chc1, chc2 = st.columns(2)
        with chc1:
            st.markdown("**توزيع مستوى الثقة** <span class='sec-en'>CONFIDENCE</span>", unsafe_allow_html=True)
            _conf = pd.to_numeric(filtered["Confidence Score"], errors="coerce").fillna(0)
            _buckets = pd.cut(_conf, bins=[-0.1, 20, 40, 60, 80, 100.1],
                              labels=["0-20", "20-40", "40-60", "60-80", "80-100"]).value_counts().sort_index()
            fig_conf = go.Figure(go.Bar(
                x=_buckets.index.astype(str), y=_buckets.values,
                marker=dict(color="#4C9AFF", cornerradius=4),
                text=_buckets.values, textposition="outside"))
            fig_conf.update_layout(template="wdi_dark", paper_bgcolor="rgba(0,0,0,0)",
                                   height=260, margin=dict(l=10, r=10, t=20, b=10),
                                   xaxis_title="", yaxis_title="")
            st.plotly_chart(fig_conf, use_container_width=True)
        with chc2:
            st.markdown("**توزيع الحالات في النتائج المفلترة**", unsafe_allow_html=True)
            _sc = filtered["Display Status"].value_counts()
            fig_fst = go.Figure(go.Pie(
                labels=[STATUS_AR.get(s, s) for s in _sc.index], values=_sc.values,
                hole=0.55, textinfo="percent",
                marker=dict(colors=[STATUS_COLORS.get(s, "#888") for s in _sc.index],
                            line=dict(color="#161D24", width=2))))
            fig_fst.update_layout(template="wdi_dark", paper_bgcolor="rgba(0,0,0,0)",
                                  height=260, margin=dict(l=10, r=10, t=20, b=10),
                                  legend=dict(orientation="v", x=1.02, y=0.5))
            st.plotly_chart(fig_fst, use_container_width=True)

        if view_mode == "👤 موقف نهائي لكل عميل":
            # Last REAL status per customer (No Meeting / Unclassified visits
            # don't overwrite the customer's previous classification)
            final_df = final_status_per_customer(filtered, history=master_df)
            date_range = classified_df.groupby("Customer Name")["Visit Date"].agg(
                First_Visit="min", Last_Visit="max"
            ).reset_index()
            final_df = final_df.merge(date_range, on="Customer Name", how="left")

            for dc in ["First_Visit","Last_Visit","Visit Date"]:
                if dc in final_df.columns:
                    final_df[dc] = pd.to_datetime(final_df[dc], errors="coerce").dt.strftime("%Y-%m-%d")

            show_cols = ["Customer Name","Sales Rep Name","Governorate","Display Status",
                         "Visit Count","First_Visit","Last_Visit","Confidence Score",
                         "Override Source","Matched Keywords"]
            show_cols = [c for c in show_cols if c in final_df.columns]

            # Status summary metrics
            sm = final_df["Display Status"].value_counts()
            sm_cols = st.columns(min(len(sm), 6))
            for col, (s, c) in zip(sm_cols, sm.items()):
                with col: st.metric(s, c)

            st.info(translated(''.join(['👤 **', f'{len(final_df):,}', tr('** عميل فريد')])))
            st.dataframe(final_df[show_cols].reset_index(drop=True),
                         use_container_width=True, height=500)

            out = io.BytesIO()
            with pd.ExcelWriter(out, engine="openpyxl") as w:
                final_df[show_cols].to_excel(w, index=False, sheet_name=tr("الموقف النهائي"))
            st.download_button("⬇️ تحميل الموقف النهائي Excel",
                               data=out.getvalue(),
                               file_name="Final_Customer_Status.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            # Design-styled visit log (first 300 rows for speed)
            st.info(translated(''.join(['📋 **', f'{fmt_number(len(filtered))}', tr('** نتيجة — يعرض أول 300')])))
            _log = filtered.sort_values("Visit Date", ascending=False).head(300).copy()
            _log["Visit Date"] = pd.to_datetime(_log["Visit Date"], errors="coerce").dt.strftime("%Y-%m-%d")
            _log["Visit Notes"] = _log["Visit Notes"].astype(str).str.slice(0, 90)
            _log["Confidence Score"] = pd.to_numeric(_log["Confidence Score"], errors="coerce").fillna(0).round(0).astype(int)
            # سبب التصنيف — الكلمات التي التقطها المحرك (قابلية التفسير الكاملة)
            _log["سبب التصنيف"] = (_log["Classification Reason"].fillna("—").astype(str)
                                    .replace({"": "—", "nan": "—"})
                                    if "Classification Reason" in _log.columns else "—")
            _log_cols = [c for c in ["Visit Date", "Customer Name", "Sales Rep Name",
                                     "Display Status", "Confidence Score", "سبب التصنيف",
                                     "Visit Notes"]
                         if c in _log.columns]
            html_table(_log[_log_cols].reset_index(drop=True),
                       badge_cols=("Display Status",),
                       color_cols={"سبب التصنيف": "#2DD4BF"},
                       cond_colors={"Confidence Score": lambda v: "#70AD47" if float(v) >= 70 else ("#FFC000" if float(v) >= 40 else "#F08080")},
                       height=480)
            _xlsx_download(filtered, "⬇ تصدير النتائج المفلترة Excel", "Classification_Filtered.xlsx", key="dl_clf")

    # ── Tab 2: Journey ──
    with tab2:
        section("رحلة العميل")
        search = st.text_input("🔍 ابحث عن عميل", key="journey_search")
        jdf = journey_df.copy()
        if search.strip():
            jdf = jdf[jdf["Customer Name"].str.contains(search.strip(), case=False, na=False)]

        show_j = ["Customer Name","Latest Status","Latest Confidence","Visit Count",
                  "First Visit Date","Last Visit Date","Days Since Last Visit",
                  "Governorate","Sales Rep Name"]
        show_j = [c for c in show_j if c in jdf.columns]
        st.dataframe(jdf[show_j].reset_index(drop=True), use_container_width=True, height=420)

        if not jdf.empty:
            st.markdown("---")
            sel_cust = st.selectbox("اختر عميلاً لعرض رحلته", jdf["Customer Name"].tolist(), key="jd_sel")
            if sel_cust:
                row = jdf[jdf["Customer Name"] == sel_cust].iloc[0]
                c1,c2,c3,c4 = st.columns(4)
                c1.metric("زيارات", row["Visit Count"])
                c2.metric("الحالة",  row["Latest Status"])
                c3.metric("آخر زيارة", str(row.get("Days Since Last Visit","—")) + tr(" يوم"))
                c4.metric("ثقة", f"{row.get('Latest Confidence',0):.1f}%")
                st.code(row.get("Status History","—"), language=None)

                cust_v = classified_df[classified_df["Customer Name"] == sel_cust].copy()
                if "Visit Date" in cust_v.columns:
                    cust_v["Visit Date"] = pd.to_datetime(cust_v["Visit Date"], errors="coerce").dt.strftime("%Y-%m-%d")
                vcols = ["Visit Date","Sales Rep Name","Display Status","Confidence Score","Visit Notes","Matched Keywords","Override Source"]
                vcols = [c for c in vcols if c in cust_v.columns]
                st.dataframe(cust_v[vcols].reset_index(drop=True), use_container_width=True)

    # ── Tab 3: Manual Override ──
    with tab3:
        section("✏️ التصنيف اليدوي للزيارات غير المصنفة")

        unclass_count = int((master_df["Display Status"] == "Unclassified").sum())
        manual_count  = int((master_df.get("Override Source","") == "Manual").sum()) if "Override Source" in master_df.columns else 0

        m1, m2, m3 = st.columns(3)
        m1.metric("غير مصنف",        unclass_count)
        m2.metric("تصنيف يدوي تم",   manual_count)
        m3.metric("القيم المسموحة",   len(VALID_STATUSES))

        st.markdown("---")

        # ── Step 1: Export ──
        st.markdown("#### 1️⃣ تصدير الزيارات الغير مصنفة")
        if unclass_count == 0:
            st.success("✅ لا توجد زيارات غير مصنفة!")
        else:
            st.info(translated(''.join([tr('يوجد **'), f'{unclass_count:,}', tr('** زيارة غير مصنفة — حمّل الملف وأضف التصنيف في عمود **Manual Status**')])))
            xlsx_unc = export_unclassified(master_df)
            st.download_button(
                translated(''.join([tr('⬇️ تحميل الزيارات الغير مصنفة ('), f'{unclass_count:,}', tr(' زيارة)')])),
                data=xlsx_unc,
                file_name="Unclassified_Visits.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        st.markdown("---")

        # ── Step 2: Import ──
        st.markdown("#### 2️⃣ رفع الملف بعد التصنيف اليدوي")
        st.markdown(translated(''.join([tr('\n        **القيم المسموح بها في عمود Manual Status:**\n        '), f"{' | '.join(['`' + s + '`' for s in VALID_STATUSES])}", '\n        '])))

        override_file = st.file_uploader(
            "ارفع الملف المعدّل هنا",
            type=["xlsx"],
            key="override_uploader",
        )

        if override_file is not None:
            st.warning("⚠️ سيتم تحديث التصنيف وإعادة حساب كل التقارير — هل أنت متأكد؟")
            col_confirm, col_cancel = st.columns(2)

            with col_confirm:
                if st.button("✅ تأكيد وتطبيق التصنيف", use_container_width=True):
                    updated_df, count_changed, errors = import_overrides(
                        override_file, master_df
                    )

                    if errors:
                        for err in errors:
                            st.warning(err)

                    if count_changed > 0:
                        # Update session state
                        st.session_state["classified_df"] = updated_df

                        with st.spinner("🔄 إعادة بناء رحلة العميل..."):
                            new_journey = build_customer_journey(updated_df)
                            st.session_state["journey_df"] = new_journey

                        # Rebuild all dashboards
                        rebuild_dashboards()

                        # Save to disk
                        with st.spinner("💾 حفظ التحديثات..."):
                            save_session(
                                classified_df=updated_df,
                                journey_df=st.session_state["journey_df"],
                                rep_kpi_df=st.session_state["rep_kpi_df"],
                                file_name=st.session_state.get("file_name",""),
                            )

                        st.success(translated(''.join([tr('✅ تم تحديث **'), f'{count_changed:,}', tr('** زيارة وحفظ البيانات — كل الصفحات تحدّثت!')])))
                        st.balloons()
                        st.rerun()
                    else:
                        st.error("❌ لم يتم تطبيق أي تغيير — تحقق من الملف")

            with col_cancel:
                if st.button("❌ إلغاء", use_container_width=True):
                    st.rerun()

        # ── Overrides history ──
        st.markdown("---")
        st.markdown("#### 📋 سجل التصنيفات اليدوية")
        if "Override Source" in master_df.columns:
            manual_df = master_df[master_df["Override Source"] == "Manual"]
            if not manual_df.empty:
                show_o = ["Visit Date","Customer Name","Sales Rep Name","Display Status","Governorate","Visit Notes"]
                show_o = [c for c in show_o if c in manual_df.columns]
                if "Visit Date" in manual_df.columns:
                    manual_df = manual_df.copy()
                    manual_df["Visit Date"] = pd.to_datetime(manual_df["Visit Date"], errors="coerce").dt.strftime("%Y-%m-%d")
                st.dataframe(manual_df[show_o].reset_index(drop=True),
                             use_container_width=True, height=300)

                if st.button("🗑️ حذف كل التصنيفات اليدوية", type="secondary"):
                    ok, msg = clear_overrides()
                    if ok:
                        st.success(msg + " — يرجى إعادة تحميل البيانات")
                    else:
                        st.error(msg)
            else:
                st.info("لا توجد تصنيفات يدوية حتى الآن")
        else:
            st.info("لا توجد تصنيفات يدوية حتى الآن")

    # ── Tab 4: Keyword Rules ──
    with tab4:
        section("قواعد الكلمات المفتاحية")

        # ── Custom rules editor ──
        _STATUS_AR = {
            "current": "عميل حالي", "potential": "عميل محتمل", "target": "عميل مستهدف",
            "new": "عميل جديد", "former": "عميل سابق",
            "not_interested": "غير مهتم", "no_meeting": "لم تتم المقابلة",
        }
        custom_rules = load_custom_rules()

        with st.expander(translated(''.join([tr('➕ إضافة / إدارة القواعد المخصصة ('), f'{len(custom_rules)}', tr(' قاعدة مخصصة)')])), expanded=False):
            with st.form("add_rule_form", clear_on_submit=True):
                rc1, rc2, rc3 = st.columns([2, 1, 1])
                new_kw     = rc1.text_input("الكلمة / العبارة المفتاحية")
                new_status = rc2.selectbox("تُصنَّف كـ", list(_STATUS_AR.keys()),
                                           format_func=lambda k: _STATUS_AR[k])
                new_score  = rc3.number_input("الدرجة", min_value=10, max_value=100, value=60, step=10)
                if st.form_submit_button("➕ إضافة القاعدة", use_container_width=True):
                    if new_kw.strip():
                        custom_rules.append({"keyword": new_kw.strip(),
                                             "status": new_status, "score": int(new_score)})
                        ok, msg = save_custom_rules(custom_rules)
                        if ok:
                            set_custom_rules(custom_rules)
                            st.success(translated(''.join([f'{translate_message(msg)}', tr(' — اضغط (إعادة التصنيف) بالأسفل لتطبيقها على البيانات')])))
                        else:
                            st.error(msg)
                    else:
                        st.warning("اكتب الكلمة المفتاحية أولاً")

            if custom_rules:
                del_kws = st.multiselect(
                    "🗑️ اختر قواعد مخصصة للحذف",
                    [f"{r['keyword']} → {_STATUS_AR.get(r['status'], r['status'])} ({r['score']})"
                     for r in custom_rules],
                    key="del_rules",
                )
                if del_kws and st.button("🗑️ حذف المحدد", key="del_rules_btn"):
                    labels = [f"{r['keyword']} → {_STATUS_AR.get(r['status'], r['status'])} ({r['score']})"
                              for r in custom_rules]
                    remaining = [r for r, lbl in zip(custom_rules, labels) if lbl not in del_kws]
                    ok, msg = save_custom_rules(remaining)
                    if ok:
                        set_custom_rules(remaining)
                        st.success(translated(''.join([f'{translate_message(msg)}', tr(' — اضغط (إعادة التصنيف) لتطبيق التغيير')])))
                        st.rerun()
                    else:
                        st.error(msg)

            if st.button("🔁 إعادة التصنيف بالقواعد الحالية وحفظ النتائج", use_container_width=True, key="reclassify_btn"):
                reclassify_and_save()
                st.success("✅ تمت إعادة التصنيف والحفظ — كل الصفحات تحدّثت")
                st.rerun()

        t3c1, t3c2 = st.columns([1,1])

        with t3c1:
            rules_df = get_rules_dataframe()
            status_filter = ["الكل"] + sorted(rules_df["Status"].unique().tolist())
            sel_rs = st.selectbox("فلتر الحالة", status_filter, key="rules_filter")
            if sel_rs != "الكل":
                rules_df = rules_df[rules_df["Status"] == sel_rs]
            st.dataframe(rules_df.reset_index(drop=True), use_container_width=True,
                         height=400, hide_index=True)

        with t3c2:
            st.markdown("#### 📤 تصدير حسب الحالة")
            avail_statuses = ["الكل"] + sorted(classified_df["Display Status"].dropna().unique().tolist())
            sel_exp_status = st.selectbox("الحالة", avail_statuses, key="exp_status")
            sel_exp_rep    = st.selectbox("المندوب", ["الكل"]+sorted(classified_df["Sales Rep Name"].dropna().unique().tolist()), key="exp_rep")
            sel_exp_gov    = st.selectbox("المحافظة", ["الكل"]+sorted(classified_df["Governorate"].dropna().unique().tolist()), key="exp_gov")

            exp_df = classified_df.copy()
            if sel_exp_status != "الكل": exp_df = exp_df[exp_df["Display Status"] == sel_exp_status]
            if sel_exp_rep    != "الكل": exp_df = exp_df[exp_df["Sales Rep Name"] == sel_exp_rep]
            if sel_exp_gov    != "الكل": exp_df = exp_df[exp_df["Governorate"] == sel_exp_gov]

            m1,m2,m3 = st.columns(3)
            m1.metric("زيارات",  f"{len(exp_df):,}")
            m2.metric("عملاء",   f"{exp_df['Customer Name'].nunique():,}")
            m3.metric("مندوبين", f"{exp_df['Sales Rep Name'].nunique():,}")

            if not exp_df.empty:
                exp_cols = ["Visit Date","Customer Name","Sales Rep Name","Display Status",
                            "Governorate","District","Visit Notes","Matched Keywords","Classification Reason"]
                exp_cols = [c for c in exp_cols if c in exp_df.columns]
                exp_out  = exp_df[exp_cols].copy()
                if "Visit Date" in exp_out.columns:
                    exp_out["Visit Date"] = pd.to_datetime(exp_out["Visit Date"], errors="coerce").dt.strftime("%Y-%m-%d")

                out2 = io.BytesIO()
                with pd.ExcelWriter(out2, engine="openpyxl") as w:
                    exp_out.to_excel(w, index=False)
                st.download_button(
                    translated(''.join([tr('⬇️ تحميل ('), f'{sel_exp_status}', ') — ', f'{len(exp_out):,}', tr(' زيارة')])),
                    data=out2.getvalue(),
                    file_name=f"Visits_{sel_exp_status.replace(' ','_')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )

    # ── Tab 5: Export ──
    with tab5:
        section("تصدير نتائج التصنيف")
        xlsx_cls = export_classification_results(classified_df)
        st.download_button("⬇️ تحميل Classification Results.xlsx",
                           data=xlsx_cls, file_name="Classification_Results.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           use_container_width=True)

    # ── Tab 6: Name Unification Review ──
    with tab6:
        section("🔗 مراجعة وتوحيد أسماء العملاء المتشابهة")
        st.markdown("""
        الأسماء تُقارن **داخل نفس المحافظة فقط** — الاسم المتشابه في محافظة مختلفة يُعتبر عميلاً آخر.
        لا يتم أي دمج تلقائي: كل مجموعة تحتاج **موافقتك** هنا، ويمكن التراجع عن أي دمج لاحقاً.
        """)

        merges = load_name_merges()
        cand = merge_candidates(master_df, len(merges))

        dup_customers = int(cand["Variants"].apply(len).sum() - len(cand)) if not cand.empty else 0
        stat_cards([
            {"label": "مجموعات مقترحة", "value": fmt_number(len(cand)), "accent": "#2DD4BF"},
            {"label": "آمنة (فروق إملائية)", "value": fmt_number(int((~cand["Risky"]).sum()) if not cand.empty else 0),
             "color": "#9CD07E", "accent": "#70AD47"},
            {"label": "تحتاج نظرك", "value": fmt_number(int(cand["Risky"].sum()) if not cand.empty else 0),
             "color": "#FFC000", "accent": "#FFC000"},
            {"label": "عملاء مكررون سيُحذفون", "value": fmt_number(dup_customers), "accent": "#4C9AFF"},
            {"label": "أسماء موحّدة سابقاً", "value": fmt_number(len(merges)), "accent": "#8B98A5"},
        ], cols=5)

        if cand.empty:
            st.success("✅ لا توجد أسماء متشابهة تحتاج مراجعة داخل نفس المحافظة")
        else:
            st.markdown(
                "راجع الجدول ثم اضغط زراً واحداً لتنفيذ كل ما هو محدَّد. "
                "**المجموعات المعلَّمة ⚠️ غير محددة افتراضياً** — اسمها كلمة واحدة وقد تكون لأشخاص مختلفين.")

            table = pd.DataFrame({
                "دمج":            ~cand["Risky"],
                "الاسم الموحّد":   cand["Canonical"],
                "الأسماء التي ستُدمج فيه": [
                    " | ".join(f"{v} ({r['Counts'][v]})" for v in r["Variants"] if v != r["Canonical"])
                    for _, r in cand.iterrows()],
                "المحافظة":       cand["Governorate"].replace("", "—"),
                "الزيارات":       cand["Visits"],
                "الحالة":         np.where(cand["Risky"], "⚠️ راجعها", "✅ آمنة"),
            })
            edited = st.data_editor(
                table, hide_index=True, height=420, use_container_width=True, key="merge_editor",
                column_config={"دمج": st.column_config.CheckboxColumn("دمج", width="small")},
                disabled=["الاسم الموحّد", "الأسماء التي ستُدمج فيه", "المحافظة", "الزيارات", "الحالة"],
            )

            picked = edited.index[edited["دمج"]].tolist()
            n_names = int(cand.loc[picked, "Variants"].apply(len).sum() - len(picked)) if picked else 0

            b1, b2 = st.columns([2, 1])
            with b1:
                go = st.button(translated(''.join([tr('✅ اعتماد الدمج المحدد — '), f'{len(picked)}', tr(' مجموعة ('), f'{n_names}', tr(' اسم)')])),
                               use_container_width=True, key="merge_bulk",
                               disabled=not picked, type="primary")
            with b2:
                st.caption("عملية واحدة لكل المجموعات — لا انتظار بين كل دمج والتالي")

            if go:
                new_rows = pd.DataFrame([
                    {"Governorate": r["Governorate"], "Variant": v, "Canonical": r["Canonical"]}
                    for _, r in cand.loc[picked].iterrows()
                    for v in r["Variants"] if v != r["Canonical"]
                ])
                combined = (pd.concat([merges, new_rows], ignore_index=True)
                            .drop_duplicates(subset=["Governorate", "Variant"], keep="last"))
                ok_s, msg = save_name_merges(combined)
                if ok_s:
                    refresh_after_name_merges()
                    st.success(translated(''.join([tr('✅ تم دمج '), f'{len(new_rows)}', tr(' اسم في '), f'{len(picked)}', tr(' عميل وحفظ البيانات')])))
                    st.rerun()
                else:
                    st.error(msg)

            # ── fine control: pick a different canonical for one group ──
            with st.expander("✏️ تعديل مجموعة واحدة (اختيار اسم موحّد مختلف)"):
                labels = [f"{('⚠️ ' if r['Risky'] else '')}{r['Canonical']} — "
                          f"{r['Governorate'] or 'بدون محافظة'} ({len(r['Variants'])} اسم)"
                          for _, r in cand.iterrows()]
                sel = st.selectbox("اختر مجموعة", labels, key="merge_grp")
                row = cand.iloc[labels.index(sel)]
                html_table(pd.DataFrame({
                    "الاسم": row["Variants"],
                    "عدد الزيارات": [row["Counts"][v] for v in row["Variants"]],
                }), color_cols={"عدد الزيارات": "#2DD4BF"}, height=200)
                canonical = st.radio("الاسم الموحّد (الذي ستُنسب إليه كل الزيارات)",
                                     row["Variants"], key="merge_canon")
                if st.button("✅ اعتماد هذه المجموعة", use_container_width=True, key="merge_apply"):
                    new_rows = pd.DataFrame([
                        {"Governorate": row["Governorate"], "Variant": v, "Canonical": canonical}
                        for v in row["Variants"] if v != canonical])
                    combined = (pd.concat([merges, new_rows], ignore_index=True)
                                .drop_duplicates(subset=["Governorate", "Variant"], keep="last"))
                    ok_s, msg = save_name_merges(combined)
                    if ok_s:
                        refresh_after_name_merges()
                        st.success(translated(''.join([tr('✅ تم دمج '), f'{len(new_rows)}', tr(' اسم في «'), f'{canonical}', '»'])))
                        st.rerun()
                    else:
                        st.error(msg)

        # ══════════ توحيد المحافظات ══════════
        st.markdown("---")
        section("توحيد أسماء المحافظات", "GOVERNORATES")
        st.markdown("المحافظة الواحدة قد تُسجَّل بأكثر من إملاء أو بخطأ طباعة، فتظهر كمحافظتين في "
                    "التحليلات والخريطة وتقرير المندوب. **دمج العملاء المحفوظ لا يتأثر** — "
                    "لأن المقارنة تتم على المحافظة بعد توحيدها.")
        gov_merges = load_gov_merges()
        gov_cand = find_governorate_merge_candidates(master_df)
        _govs_now = master_df["Governorate"].fillna("").astype(str).str.strip()
        _gov_counts = _govs_now[_govs_now != ""].value_counts()
        stat_cards([
            {"label": "قيم المحافظات حالياً", "value": fmt_number(len(_gov_counts)), "accent": "#2DD4BF"},
            {"label": "اقتراحات للمراجعة", "value": fmt_number(len(gov_cand)),
             "color": "#FFC000", "accent": "#FFC000"},
            {"label": "إملاءات موحّدة سابقاً", "value": fmt_number(len(gov_merges)), "accent": "#8B98A5"},
        ], cols=3)

        if not gov_cand.empty:
            gtable = pd.DataFrame({
                "دمج": True,
                "الاسم الموحّد": gov_cand["الاسم الموحّد"],
                "الإملاءات التي ستُدمج": gov_cand["الإملاءات الأخرى"],
                "النوع": gov_cand["النوع"],
                "الثقة": gov_cand["الثقة"],
                "الزيارات المتأثرة": gov_cand["الزيارات المتأثرة"],
            })
            gedit = st.data_editor(
                gtable, hide_index=True, use_container_width=True, key="gov_editor",
                height=min(320, 40 + 36 * len(gtable)),
                column_config={"دمج": st.column_config.CheckboxColumn("دمج", width="small")},
                disabled=["الاسم الموحّد", "الإملاءات التي ستُدمج", "النوع", "الثقة", "الزيارات المتأثرة"],
            )
            gpick = gedit.index[gedit["دمج"]].tolist()
            if st.button(translated(''.join([tr('✅ اعتماد توحيد '), f'{len(gpick)}', tr(' اقتراح')])), use_container_width=True,
                         key="gov_bulk", disabled=not gpick):
                rows = [{"Variant": v, "Canonical": gov_cand.loc[i, "الاسم الموحّد"]}
                        for i in gpick for v in gov_cand.loc[i, "_variants"]]
                combined = (pd.concat([gov_merges, pd.DataFrame(rows)], ignore_index=True)
                            .drop_duplicates(subset=["Variant"], keep="last"))
                ok_s, msg = save_gov_merges(combined)
                if ok_s:
                    refresh_after_name_merges()
                    st.success(translated(''.join([tr('✅ تم توحيد '), f'{len(rows)}', tr(' إملاء')]))); st.rerun()
                else:
                    st.error(msg)
        else:
            st.success("✅ لا توجد إملاءات مشكوك فيها للمحافظات")

        with st.expander("✏️ توحيد يدوي حر (مثل ضم مدينة إلى محافظتها)"):
            st.caption("مثال: «وادى النطرون» مدينة تتبع البحيرة، و«العاشر من رمضان» تتبع الشرقية.")
            gm1, gm2 = st.columns([2, 1])
            _gov_list = _gov_counts.index.tolist()
            with gm1:
                gvars = st.multiselect("القيم المراد دمجها", _gov_list, key="gov_variants",
                                       format_func=lambda g: translated(''.join([f'{g}', ' (', f'{_gov_counts.get(g, 0)}', tr(' زيارة)')])))
            with gm2:
                gcanon = st.selectbox("المحافظة الموحّدة", _gov_list, key="gov_canon")
            _gvars = [v for v in gvars if v != gcanon]
            if _gvars and st.button(translated(''.join([tr('✅ دمج '), f'{len(_gvars)}', tr(' قيمة في «'), f'{gcanon}', '»'])),
                                    use_container_width=True, key="gov_manual"):
                rows = pd.DataFrame([{"Variant": v, "Canonical": gcanon} for v in _gvars])
                combined = (pd.concat([gov_merges, rows], ignore_index=True)
                            .drop_duplicates(subset=["Variant"], keep="last"))
                ok_s, msg = save_gov_merges(combined)
                if ok_s:
                    refresh_after_name_merges()
                    st.success(translated(''.join([tr('✅ تم الدمج في «'), f'{gcanon}', '»']))); st.rerun()
                else:
                    st.error(msg)

        if not gov_merges.empty:
            st.markdown("**عمليات توحيد المحافظات المعتمدة**")
            html_table(gov_merges.rename(columns={"Variant": "الإملاء المدموج",
                                                  "Canonical": "المحافظة الموحّدة"}), height=180)
            gu = st.multiselect("↩️ اختر إملاءات للتراجع عن توحيدها",
                                gov_merges["Variant"].tolist(), key="gov_undo_pick")
            if gu and st.button("↩️ تراجع عن المحدد", key="gov_undo"):
                ok_s, msg = save_gov_merges(gov_merges[~gov_merges["Variant"].isin(gu)])
                if ok_s:
                    refresh_after_name_merges()
                    st.success("✅ تم التراجع واستعادة الإملاء الأصلي"); st.rerun()

        # ══════════ توحيد أسماء المناديب ══════════
        st.markdown("---")
        section("توحيد أسماء المناديب", "SALES REP NAMES")
        st.markdown("المندوب الواحد قد يُسجَّل باسمين (بالعربية وبالإنجليزية) فيظهر كمندوبين "
                    "وتنقسم بياناته. الترشيح يعتمد على **عملاء ومحافظات مشتركة مع أيام عمل "
                    "شبه معدومة** — لأن الشخص لا يُسجَّل باسمين في نفس اليوم.")

        rep_merges = load_rep_merges()
        rep_cand = find_rep_merge_candidates(master_df)
        _reps_now = sorted([r for r in master_df["Sales Rep Name"].dropna().unique() if str(r).strip()])
        stat_cards([
            {"label": "عدد المناديب حالياً", "value": fmt_number(len(_reps_now)), "accent": "#2DD4BF"},
            {"label": "أزواج مرشحة للمراجعة", "value": fmt_number(len(rep_cand)), "accent": "#FFC000"},
            {"label": "أسماء موحّدة سابقاً", "value": fmt_number(len(rep_merges)), "accent": "#8B98A5"},
        ], cols=3)

        if not rep_cand.empty:
            st.markdown("**أقوى المرشحين** (مرتبة بمؤشر الترجيح):")
            html_table(rep_cand.head(8)[["الاسم الأول", "الاسم الثاني", "عملاء مشتركون",
                                         "تطابق المحافظات %", "أيام عمل مشتركة", "الفترتان",
                                         "مؤشر الترجيح"]],
                       color_cols={"مؤشر الترجيح": "#2DD4BF"},
                       cond_colors={"أيام عمل مشتركة":
                                    lambda v: "#70AD47" if float(v) <= 2 else "#F08080"},
                       height=260)
            st.caption("أيام عمل مشتركة قليلة = مرجّح أنه نفس الشخص · كثيرة = زميلان في نفس المنطقة")

        st.markdown("**اختر الأسماء التي تخص مندوباً واحداً** (لا يتم أي دمج تلقائي):")
        mg1, mg2 = st.columns([2, 1])
        with mg1:
            variants = st.multiselect("الأسماء المراد دمجها", _reps_now, key="rep_variants")
        with mg2:
            canonical = st.selectbox("الاسم الموحّد", variants or ["—"], key="rep_canon")
        if len(variants) >= 2 and canonical in variants:
            _n_visits = int(master_df["Sales Rep Name"].isin(variants).sum())
            if st.button(translated(''.join([tr('✅ اعتماد دمج '), f'{len(variants)}', tr(' أسماء ('), f'{_n_visits:,}', tr(' زيارة)')])),
                         use_container_width=True, key="rep_merge_apply"):
                new_rows = pd.DataFrame([{"Variant": v, "Canonical": canonical}
                                         for v in variants if v != canonical])
                combined = (pd.concat([rep_merges, new_rows], ignore_index=True)
                            .drop_duplicates(subset=["Variant"], keep="last"))
                ok_s, msg = save_rep_merges(combined)
                if ok_s:
                    refresh_after_name_merges()
                    st.success(translated(''.join([tr('✅ تم دمج '), f'{len(new_rows)}', tr(' اسم في «'), f'{canonical}', '»'])))
                    st.rerun()
                else:
                    st.error(msg)

        if not rep_merges.empty:
            st.markdown("**عمليات الدمج المعتمدة للمناديب**")
            html_table(rep_merges.rename(columns={"Variant": "الاسم المدموج",
                                                  "Canonical": "الاسم الموحّد"}), height=180)
            if st.button("↩️ تراجع عن كل دمج للمناديب", key="rep_undo"):
                ok_s, msg = save_rep_merges(pd.DataFrame(columns=["Variant", "Canonical"]))
                if ok_s:
                    refresh_after_name_merges()
                    st.success("✅ تم التراجع واستعادة أسماء المناديب الأصلية")
                    st.rerun()

        # ── Approved merges + undo ──
        if not merges.empty:
            st.markdown("---")
            st.markdown("#### 📋 عمليات الدمج المعتمدة (العملاء)")
            st.dataframe(merges.reset_index(drop=True), use_container_width=True, hide_index=True, height=260)
            undo_canons = st.multiselect("↩️ اختر أسماء موحّدة للتراجع عن دمجها",
                                         sorted(merges["Canonical"].unique().tolist()), key="undo_merges")
            if undo_canons and st.button("↩️ تراجع عن الدمج المحدد", key="undo_btn"):
                remaining = merges[~merges["Canonical"].isin(undo_canons)]
                ok_s, msg = save_name_merges(remaining)
                if ok_s:
                    refresh_after_name_merges()
                    st.success("✅ تم التراجع واستعادة الأسماء الأصلية")
                    st.rerun()
                else:
                    st.error(msg)


# ═══════════════════════════════════════════════════════════════════
# PAGE 3 — CUSTOMER ANALYTICS
# ═══════════════════════════════════════════════════════════════════

elif page == "تحليلات العملاء":
    page_banner("تحليلات العملاء", "CUSTOMER ANALYTICS — تحليل شرائح العملاء وأنماط الزيارات", PAGE_ACCENT["analytics"])

    if not st.session_state["processing_done"]:
        no_data_warning(); st.stop()

    view = get_view()
    analytics  = view["analytics"]
    journey_df = view["journey"]
    kpis = analytics["kpi"]

    _A_SPEC = [
        ("إجمالي الزيارات", "TOTAL VISITS",   "Total Visits",        "#2DD4BF"),
        ("عملاء فريدون",    "UNIQUE",         "Unique Customers",    "#4C9AFF"),
        ("عملاء متكررون",   "REPEATED",       "Repeated Customers",  "#4C9AFF"),
        ("جدد",             "NEW",            "New Customers",       "#8FB4D9"),
        ("حاليون",          "CURRENT",        "Current Customers",   "#70AD47"),
        ("محتملون",         "POTENTIAL",      "Potential Customers", "#2E75B6"),
        ("مستهدفون",        "TARGET",         "Target Customers",    "#FFC000"),
        ("سابقون",          "FORMER",         "Former Customers",    "#A9A9A9"),
        ("غير مهتمين",      "NOT INTERESTED", "Not Interested",      "#F08080"),
    ]
    stat_cards([{"label": ar, "en": en, "value": fmt_number(kpis.get(key, 0)), "accent": acc}
                for ar, en, key, acc in _A_SPEC], cols=5)

    ch1, ch2 = st.columns(2)
    with ch1:
        if analytics.get("fig_status_pie"): st.plotly_chart(analytics["fig_status_pie"], use_container_width=True)
    with ch2:
        if analytics.get("fig_gov"):        st.plotly_chart(analytics["fig_gov"],        use_container_width=True)

    section("أكثر 20 عميلاً زيارةً", "TOP 20")
    top20 = analytics.get("top_20", pd.DataFrame())
    if not top20.empty:
        t20l, t20r = st.columns(2)
        with t20r:
            html_table(top20.reset_index(drop=True), badge_cols=("Latest Status",),
                       color_cols={"Visit Count": "#2DD4BF"}, height=470, index_col=True)
        with t20l:
            fig_top = go.Figure(go.Bar(
                y=top20["Customer Name"].astype(str).str.slice(0, 22),
                x=top20["Visit Count"],
                orientation="h", marker=dict(color="#2DD4BF", cornerradius=4),
                text=top20["Visit Count"], textposition="outside",
            ))
            fig_top.update_layout(template="wdi_dark",
                                  paper_bgcolor="rgba(0,0,0,0)", yaxis=dict(autorange="reversed"),
                                  margin=dict(l=10,r=45,t=10,b=10), height=480,
                                  xaxis_title="", yaxis_title="")
            st.plotly_chart(fig_top, use_container_width=True)

    section("العملاء الذين لم تتم زيارتهم", "NOT VISITED")
    nv_tabs = st.tabs(["30 يوم","60 يوم","90 يوم","180 يوم"])
    for tab_obj, days, key in zip(nv_tabs,[30,60,90,180],
                                   ["not_visited_30","not_visited_60","not_visited_90","not_visited_180"]):
        with tab_obj:
            df_nv = analytics.get(key, pd.DataFrame())
            if df_nv.empty:
                st.info(translated(''.join([tr('لا يوجد عملاء لم يُزاروا منذ '), f'{days}', tr(' يوماً')])))
            else:
                st.markdown(
                    translated(''.join(['<div style="background:rgba(255,192,0,.08);border:1px solid rgba(255,192,0,.25);border-radius:7px;padding:8px 13px;font-size:12px;color:#FFC000;margin-bottom:10px">⚠ ', f'{len(df_nv):,}', tr(' عميل لم يُزار منذ '), f'{days}', tr('+ يوم</div>')])), unsafe_allow_html=True)
                html_table(df_nv.head(200).reset_index(drop=True), badge_cols=("Latest Status",),
                           color_cols={"Days Since Last Visit": "#FFC000"}, height=320, index_col=True)
                xlsx_nv = export_followup_customers(journey_df, days_threshold=days)
                st.download_button(translated(''.join([tr('⬇ تصدير قائمة '), f'{days}', tr(' يوم Excel')])),
                                   data=xlsx_nv, file_name=f"Followup_{days}_Days.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    section("توزيع المحافظات والمناطق")
    bd1, bd2 = st.columns(2)
    with bd1:
        gov_df = analytics.get("gov_dist_df", pd.DataFrame())
        if not gov_df.empty:
            st.markdown("**عملاء حسب المحافظة**")
            html_table(gov_df.rename(columns={"Unique Customers": "عملاء فريدون"}),
                       color_cols={"عملاء فريدون": "#4C9AFF"}, height=340)
    with bd2:
        dist_df = analytics.get("district_dist_df", pd.DataFrame())
        if not dist_df.empty:
            st.markdown("**عملاء حسب المنطقة (أعلى 20)**")
            html_table(dist_df.head(20).rename(columns={"Unique Customers": "عملاء فريدون"}),
                       color_cols={"عملاء فريدون": "#4C9AFF"}, height=340)

    section("🗺️ خريطة التغطية")
    cmap = coverage_map(view["classified"], journey_df)
    if cmap["fig"] is not None:
        st.plotly_chart(cmap["fig"], use_container_width=True)
        if cmap["unmatched"]:
            st.caption("⚠️ محافظات لم يتم التعرف على موقعها: " + "، ".join(cmap["unmatched"]))
        with st.expander("📋 جدول التغطية بالمحافظات"):
            html_table(cmap["table"], color_cols={"العملاء": "#4C9AFF", "الحاليون": "#9CD07E"}, height=280)
    else:
        st.info("لا توجد بيانات محافظات كافية لرسم الخريطة")

    section("تصدير")
    journey_clean = journey_df.drop(columns=["_journey"], errors="ignore")
    st.download_button("⬇️ Customer Summary.xlsx",
                       data=export_customer_summary(journey_clean),
                       file_name="Customer_Summary.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ═══════════════════════════════════════════════════════════════════
# PAGE 4 — SALES REP PERFORMANCE
# ═══════════════════════════════════════════════════════════════════

elif page == "أداء المندوبين":
    page_banner("أداء المندوبين", "REP PERFORMANCE — الإنتاجية والتحويلات لكل مندوب مبيعات", PAGE_ACCENT["reps"])

    if not st.session_state["processing_done"]:
        no_data_warning(); st.stop()

    view = get_view()
    rep_kpi_df  = view["rep_kpi"]
    rep_figures = view["rep_figs"]
    classified  = view["classified"]

    if rep_kpi_df is None or rep_kpi_df.empty:
        st.warning("لا توجد بيانات مندوبين"); st.stop()

    # ── Full ranking table (design order: table first) ──
    section("ترتيب المندوبين — كل المقاييس", "FULL RANKING")
    _rank_cols = ["Rank", "Sales Rep Name", "Total Visits", "Unique Customers",
                  "Current Customers", "True Conversions", "Visits Per Day",
                  "Conversion Rate (%)"]
    _rank_df = rep_kpi_df[[c for c in _rank_cols if c in rep_kpi_df.columns]].reset_index(drop=True)
    _rank_df = _rank_df.rename(columns={
        "Rank": "#", "Total Visits": "إجمالي الزيارات", "Unique Customers": "عملاء فريدون",
        "Current Customers": "حاليون", "True Conversions": "تحويلات حقيقية",
        "Visits Per Day": "زيارات/يوم", "Conversion Rate (%)": "معدل التحويل %",
    })
    html_table(_rank_df,
               color_cols={"إجمالي الزيارات": "#2DD4BF", "تحويلات حقيقية": "#4C9AFF",
                           "حاليون": "#9CD07E"},
               cond_colors={"معدل التحويل %": lambda v: "#70AD47" if float(v) >= 50 else ("#FFC000" if float(v) >= 25 else "#F08080")},
               height=440)

    # ── Two charts side by side ──
    rc1, rc2 = st.columns(2)
    for col, (title_f, fig) in zip([rc1, rc2], rep_figures[:2]):
        with col:
            section(title_f)
            st.plotly_chart(fig, use_container_width=True)

    # ── Per-rep detailed Excel report ──
    section("تقرير المندوب التفصيلي", "REP REPORT")
    st.markdown("اختر المندوب والفترة لتوليد ملف Excel من **9 شيتات** ببيانات الزيارات، "
                "التحويلات، الوعود، المنافسين والعملاء المهملين — مع رسوم بيانية.")
    _master = st.session_state["classified_df"].copy()
    _master["Visit Date"] = pd.to_datetime(_master["Visit Date"], errors="coerce")
    _MONTHS = {1:"يناير",2:"فبراير",3:"مارس",4:"أبريل",5:"مايو",6:"يونيو",
               7:"يوليو",8:"أغسطس",9:"سبتمبر",10:"أكتوبر",11:"نوفمبر",12:"ديسمبر"}
    _years = sorted(_master["Visit Date"].dt.year.dropna().unique().astype(int).tolist())
    _reps  = sorted([r for r in _master["Sales Rep Name"].dropna().unique() if str(r).strip()])

    if not _years or not _reps:
        st.info("لا توجد بيانات كافية لتوليد التقرير")
    else:
        rr1, rr2, rr3, rr4 = st.columns([1.4, 1.2, 1, 1.1])
        with rr1:
            rp_rep = st.selectbox("المندوب", _reps, key="rp_rep")
        with rr2:
            rp_year = st.selectbox("السنة", _years, index=len(_years) - 1, key="rp_year")
        with rr3:
            _months = sorted(_master[_master["Visit Date"].dt.year == rp_year]["Visit Date"]
                             .dt.month.dropna().unique().astype(int).tolist())
            rp_month = st.selectbox("الشهر", ["كل الشهور"] + _months,
                                    format_func=lambda m: m if m == "كل الشهور" else _MONTHS[m],
                                    key="rp_month")
        with rr4:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            gen = st.button("⚙️ تجهيز التقرير", use_container_width=True, key="rp_gen")

        if gen:
            with st.spinner("📑 تجهيز تقرير المندوب..."):
                _m = None if rp_month == "كل الشهور" else int(rp_month)
                _data = rep_report_data(_master, st.session_state["journey_df"],
                                        rp_rep, int(rp_year), _m)
                st.session_state["_rep_report"] = {
                    "bytes": export_rep_report(_data),
                    "source": _data, "language": language(),
                    "name": f"Rep_Report_{rp_rep}_{rp_year}"
                            f"{'' if _m is None else '-' + str(_m).zfill(2)}.xlsx",
                    "head": _data["header"], "kpis": _data["kpis"], "ratios": _data["ratios"],
                }

        _rr = st.session_state.get("_rep_report")
        if _rr:
            if _rr.get("source") is not None and _rr.get("language") != language():
                _rr["bytes"] = export_rep_report(_rr["source"])
                _rr["language"] = language()
            h = _rr["head"]
            st.success(translated(''.join(['✅ **', f"{h['rep']}", '** — ', f"{h['period']}", tr(' · المحافظات: '), f"{h['governorates']}"])))
            _k = _rr["kpis"].set_index("المؤشر")["الفترة الحالية"]
            stat_cards([
                {"label": "الزيارات",        "value": fmt_number(_k.get("إجمالي الزيارات", 0)), "accent": "#2DD4BF"},
                {"label": "عملاء تمت زيارتهم","value": fmt_number(_k.get("عملاء تمت زيارتهم", 0)), "accent": "#4C9AFF"},
                {"label": "أيام عمل فعلية",  "value": fmt_number(_k.get("أيام عمل فعلية", 0)), "accent": "#FFC000"},
                {"label": "تحويلات لحالي",   "value": fmt_number(_k.get("تحويلات إلى عميل حالي", 0)),
                 "color": "#9CD07E", "accent": "#70AD47"},
                {"label": "زيارات غير منتجة",
                 "value": str(_rr["ratios"].set_index("المؤشر")["القيمة"].get("نسبة الزيارات غير المنتجة", "—")),
                 "color": "#F08080", "accent": "#F08080"},
            ], cols=5)
            st.download_button("⬇ تحميل تقرير المندوب (Excel)", data=_rr["bytes"],
                               file_name=_rr["name"], use_container_width=True, key="rp_dl",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    # ── Weekday productivity matrix (design style: dots for zeros) ──
    section("إنتاجية أيام الأسبوع", "WEEKDAY PRODUCTIVITY")
    wp = weekday_productivity(classified)
    if not wp["pivot"].empty:
        _wd = wp["pivot"].copy()
        _active = (_wd > 0).sum(axis=1).replace(0, 1)
        _wd["متوسط/يوم عمل"] = (_wd.sum(axis=1) / _active).round(1)
        _wd = _wd.sort_values("متوسط/يوم عمل", ascending=False)
        _wd_show = _wd.reset_index().rename(columns={"Sales Rep Name": "المندوب"})
        _wd_show["المندوب"] = _wd_show["المندوب"].replace("", "(بدون اسم)")
        html_table(_wd_show,
                   cond_colors={c: (lambda v: "#E6EDF3" if str(v) not in ("0", "0.0") else "#2A3540")
                                for c in _wd_show.columns if c not in ("المندوب",)},
                   height=380)
    if not wp["stats"].empty:
        with st.expander("📋 تفاصيل أيام العمل والفجوات"):
            html_table(wp["stats"], color_cols={"متوسط زيارات/يوم عمل": "#2DD4BF"}, height=340)

    # ── Note quality (design places it on this page) ──
    section("جودة الملاحظات لكل مندوب", "NOTE QUALITY")
    nq = note_quality(classified)
    if not nq.empty:
        html_table(nq,
                   cond_colors={"ملاحظات فارغة %": lambda v: "#F08080" if float(v) >= 30 else ("#FFC000" if float(v) >= 10 else "#70AD47")},
                   height=320)
        st.caption("الملاحظات المنسوخة = ملاحظات متطابقة حرفياً لنفس المندوب (مؤشر تسجيل شكلي)")

    # Monthly trend with filters (إضافي — ليس ضمن التصميم)
    section("الزيارات الشهرية لكل مندوب", "MONTHLY TREND")
    if "Visit Date" in classified.columns:
        df_m = classified.copy()
        df_m["Visit Date"] = pd.to_datetime(df_m["Visit Date"], errors="coerce")

        fl1,fl2,fl3,fl4 = st.columns(4)
        years_avail  = sorted(df_m["Visit Date"].dt.year.dropna().unique().astype(int).tolist())
        months_map   = {1:"يناير",2:"فبراير",3:"مارس",4:"أبريل",5:"مايو",6:"يونيو",
                        7:"يوليو",8:"أغسطس",9:"سبتمبر",10:"أكتوبر",11:"نوفمبر",12:"ديسمبر"}
        months_avail = sorted(df_m["Visit Date"].dt.month.dropna().unique().astype(int).tolist())
        days_avail   = sorted(df_m["Visit Date"].dt.day.dropna().unique().astype(int).tolist())
        reps_avail   = sorted(df_m["Sales Rep Name"].dropna().unique().tolist())

        with fl1:
            sel_y = st.selectbox("السنة", ["الكل"] + years_avail, key="rt_year")
        with fl2:
            sel_m = st.selectbox("الشهر", ["الكل"] + months_avail,
                                 format_func=lambda x: x if x == "الكل" else f"{months_map[x]} ({x})",
                                 key="rt_month")
        with fl3:
            sel_d = st.selectbox("اليوم", ["الكل"] + days_avail, key="rt_day")
        with fl4:
            sel_r = st.selectbox("المندوب", ["الكل"] + reps_avail, key="rt_rep")

        mask = pd.Series(True, index=df_m.index)
        if sel_y != "الكل": mask &= df_m["Visit Date"].dt.year  == sel_y
        if sel_m != "الكل": mask &= df_m["Visit Date"].dt.month == sel_m
        if sel_d != "الكل": mask &= df_m["Visit Date"].dt.day   == sel_d
        if sel_r != "الكل": mask &= df_m["Sales Rep Name"]      == sel_r
        df_mf = df_m[mask].copy()

        if df_mf.empty:
            st.warning("لا توجد بيانات بهذه الفلاتر")
        else:
            st.info(translated(''.join([tr('📊 زيارات: **'), f'{len(df_mf):,}', tr('** | عملاء: **'), f"{df_mf['Customer Name'].nunique():,}", '**'])))
            df_mf["Month_Period"] = df_mf["Visit Date"].dt.to_period("M").astype(str)
            monthly_rep = df_mf.groupby(["Month_Period","Sales Rep Name"]).size().reset_index(name="Visits")

            fig_ml = px.line(monthly_rep, x="Month_Period", y="Visits", color="Sales Rep Name",
                             markers=True, template="wdi_dark",
                             title="الزيارات الشهرية لكل مندوب", text="Visits")
            fig_ml.update_traces(textposition="top center")
            fig_ml.update_layout(paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h",y=-0.3),
                                 xaxis_tickangle=-45, margin=dict(l=20,r=20,t=50,b=100))
            st.plotly_chart(fig_ml, use_container_width=True)

            with st.expander("📋 الجدول التفصيلي"):
                pivot = monthly_rep.pivot_table(index="Month_Period", columns="Sales Rep Name",
                                                values="Visits", fill_value=0).reset_index()
                pivot["الإجمالي"] = pivot.iloc[:,1:].sum(axis=1)
                st.dataframe(pivot, use_container_width=True, hide_index=True)

    section("تصدير")
    st.download_button("⬇️ Sales Rep KPI.xlsx",
                       data=export_sales_rep_kpi(rep_kpi_df),
                       file_name="Sales_Rep_KPI.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ═══════════════════════════════════════════════════════════════════
# PAGE 5 — EXECUTIVE DASHBOARD
# ═══════════════════════════════════════════════════════════════════

elif page == "لوحة التحكم التنفيذية":

    if not st.session_state["processing_done"]:
        page_banner("لوحة التحكم التنفيذية", "EXECUTIVE DASHBOARD", PAGE_ACCENT["exec"])
        no_data_warning(); st.stop()

    view = get_view()
    exec_data  = view["exec"]
    journey_df = view["journey"]
    rep_kpi_df = view["rep_kpi"]
    kpis = exec_data.get("kpis", {})

    rng = st.session_state.get("date_range")
    period_label = f"{str(rng[0])[:10]} ← {str(rng[1])[:10]}" if rng else "كل البيانات"
    page_banner("لوحة التحكم التنفيذية", "EXECUTIVE DASHBOARD", PAGE_ACCENT["exec"],
                right_html=(translated(''.join([tr("<div>الفترة: <span style='color:#E6EDF3'>"), tr(period_label), '</span></div><div>', f"{fmt_number(len(view['classified']))}", tr(' زيارة · '), f"{fmt_number(journey_df['Customer Name'].nunique() if not journey_df.empty else 0)}", tr(' عميل</div>')]))))

    # ── KPI cards (design: 8 Arabic cards with accents) ──
    _KPI_SPEC = [
        ("إجمالي الزيارات", "TOTAL VISITS",   "Total Visits",        "#2DD4BF"),
        ("عملاء فريدون",    "UNIQUE",         "Unique Customers",    "#4C9AFF"),
        ("حاليون",          "CURRENT",        "Current Customers",   "#70AD47"),
        ("مستهدفون",        "TARGET",         "Target Customers",    "#FFC000"),
        ("محتملون",         "POTENTIAL",      "Potential Customers", "#2E75B6"),
        ("جدد",             "NEW",            "New Customers",       "#8FB4D9"),
        ("سابقون",          "FORMER",         "Former Customers",    "#A9A9A9"),
        ("غير مهتمين",      "NOT INTERESTED", "Not Interested",      "#F08080"),
    ]
    stat_cards([{"label": ar, "en": en, "value": fmt_number(kpis.get(key, 0)), "accent": acc}
                for ar, en, key, acc in _KPI_SPEC], cols=4)

    # ── Month-over-month comparison ──
    funnel_pre = exec_data.get("funnel", {})
    cmp = period_comparison(view["classified"], funnel_pre.get("transitions", pd.DataFrame()))
    if cmp["metrics"]:
        section(translated(''.join([tr('مقارنة شهرية — '), f"{cmp['cur_label']}", tr(' مقابل '), f"{cmp['prev_label']}"])), "MONTH OVER MONTH")
        _cmp_items = []
        for label, cur, prev in cmp["metrics"]:
            d = int(cur - prev)
            dt = ("▲ +" if d > 0 else "▼ " if d < 0 else "— ") + fmt_number(abs(d))
            dc = "#70AD47" if d > 0 else "#F08080" if d < 0 else "#566573"
            _cmp_items.append({"label": label, "value": fmt_number(cur), "delta": (dt, dc)})
        stat_cards(_cmp_items, cols=7)

    section("تريند الزيارات الشهري", "MONTHLY VISIT TREND")
    if exec_data.get("fig_trend"): st.plotly_chart(exec_data["fig_trend"], use_container_width=True)

    cl, cr = st.columns(2)
    with cl:
        section("توزيع حالات العملاء")
        if exec_data.get("fig_status_pie"): st.plotly_chart(exec_data["fig_status_pie"], use_container_width=True)
    with cr:
        section("ترتيب المندوبين")
        if exec_data.get("fig_rep_ranking"): st.plotly_chart(exec_data["fig_rep_ranking"], use_container_width=True)

    cg, cd = st.columns(2)
    with cg:
        section("توزيع المحافظات")
        if exec_data.get("fig_gov"): st.plotly_chart(exec_data["fig_gov"], use_container_width=True)
    with cd:
        section("توزيع المناطق")
        if exec_data.get("fig_district"): st.plotly_chart(exec_data["fig_district"], use_container_width=True)

    section("أكثر 20 عميلاً زيارةً", "TOP 20 CUSTOMERS")
    top_c = exec_data.get("top_customers_df", pd.DataFrame())
    if not top_c.empty:
        html_table(top_c.reset_index(drop=True), badge_cols=("Latest Status",),
                   color_cols={"Visit Count": "#2DD4BF"}, height=350, index_col=True)

    # ── Funnel: customer transitions ──
    funnel = exec_data.get("funnel", {})
    section("تحوّلات العملاء", "CUSTOMER FUNNEL")
    conv_df  = funnel.get("conversions", pd.DataFrame())
    churn_df = funnel.get("churn", pd.DataFrame())
    trans_df = funnel.get("transitions", pd.DataFrame())

    ret = conversion_retention(conv_df, journey_df)
    avg_days = conv_df["Days To Convert"].mean() if ("Days To Convert" in conv_df.columns and not conv_df.empty) else None

    stat_cards([
        {"label": "إجمالي التحوّلات",      "value": fmt_number(len(trans_df))},
        {"label": "تحوّلوا إلى عميل حالي", "value": fmt_number(len(conv_df)),  "color": "#70AD47"},
        {"label": "متوسط أيام التحويل",    "value": translated(''.join([f'{avg_days:.0f}', tr(' يوم')])) if pd.notnull(avg_days) else "—"},
        {"label": "معدل بقاء المحوّلين",   "value": f"{ret['retention_pct']}%" if ret["retention_pct"] is not None else "—", "color": "#2DD4BF"},
        {"label": "عملاء متسربون",         "value": fmt_number(len(churn_df)), "color": "#F08080"},
    ], cols=5)

    if not ret["lost_after_conversion"].empty:
        with st.expander(translated(''.join([tr('⚠️ عملاء تحوّلوا لحاليين ثم فُقدوا ('), f"{len(ret['lost_after_conversion'])}", ')']))):
            st.dataframe(ret["lost_after_conversion"], use_container_width=True)

    if not trans_df.empty:
        fc1, fc2 = st.columns(2)
        with fc1:
            st.markdown("**مصفوفة التحوّل (من ← إلى)**")
            _mx = funnel.get("matrix", pd.DataFrame())
            if not _mx.empty:
                matrix_table(_mx, index_label="من ↓ / إلى ←", height=300)
        with fc2:
            st.markdown("**تحويلات لعميل حالي على يد كل مندوب**")
            if funnel.get("fig_rep_conversions") is not None:
                st.plotly_chart(funnel["fig_rep_conversions"], use_container_width=True)

        if not conv_df.empty:
            with st.expander(translated(''.join([tr('👀 تفاصيل العملاء المتحوّلين إلى (حالي) — '), f'{len(conv_df):,}', tr(' عميل')]))):
                show_conv = conv_df.copy()
                for dc in ["Transition Date", "First Visit Date"]:
                    if dc in show_conv.columns:
                        show_conv[dc] = pd.to_datetime(show_conv[dc], errors="coerce").dt.strftime("%Y-%m-%d")
                st.dataframe(show_conv, use_container_width=True, height=320)

    # ── Churn: rescue list ──
    section("📉 عملاء متسربون (كانوا حاليين وتوقفوا)")
    if churn_df.empty:
        st.success("✅ لا يوجد عملاء متسربون")
    else:
        st.error(translated(''.join(['🚨 ', f'{len(churn_df)}', tr(' عميل كان يتعامل معنا وآخر حالته الآن (سابق / غير مهتم) — قائمة إنقاذ')])))
        show_churn = churn_df.copy()
        if "Last Visit Date" in show_churn.columns:
            show_churn["Last Visit Date"] = pd.to_datetime(show_churn["Last Visit Date"], errors="coerce").dt.strftime("%Y-%m-%d")
        html_table(show_churn.reset_index(drop=True), badge_cols=("Latest Status",),
                   color_cols={"Days Since Last Visit": "#F08080"}, height=320)
        out_churn = io.BytesIO()
        with pd.ExcelWriter(out_churn, engine="openpyxl") as w:
            show_churn.to_excel(w, index=False, sheet_name="Churned Customers")
        st.download_button("⬇️ تصدير قائمة المتسربين Excel",
                           data=out_churn.getvalue(),
                           file_name="Churned_Customers.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    section("تصدير")
    e1,e2 = st.columns(2)
    with e1:
        summary_dict = {"kpis":kpis,"monthly":exec_data.get("monthly_df",pd.DataFrame()),
                        "status_dist":exec_data.get("status_dist_df",pd.DataFrame()),
                        "gov_dist":exec_data.get("gov_dist_df",pd.DataFrame()),
                        "top_customers":exec_data.get("top_customers_df",pd.DataFrame())}
        st.download_button("⬇️ Executive Dashboard.xlsx",
                           data=export_executive_dashboard(summary_dict),
                           file_name="Executive_Dashboard.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           use_container_width=True)
    with e2:
        journey_clean = journey_df.drop(columns=["_journey"],errors="ignore")
        if not journey_clean.empty:
            st.download_button("⬇️ Customer Summary.xlsx",
                               data=export_customer_summary(journey_clean),
                               file_name="Customer_Summary.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               use_container_width=True)

    # ── Comprehensive monthly report ──
    with st.expander("📑 التقرير الشهري الشامل (كل الأقسام في ملف واحد)"):
        st.markdown("ملف Excel واحد جاهز للاجتماع: مقارنة شهرية، التحويلات، المتسربون، الوعود المستحقة، أولويات الزيارة، المنافسون، وترتيب المندوبين.")
        if st.button("⚙️ تجهيز التقرير", key="gen_monthly_report"):
            with st.spinner("📑 تجهيز التقرير الشامل..."):
                vi = view_insights(view)
                promises_df = vi["promises"]
                due = promises_df[promises_df["حالة الوعد"] == "🔥 مستحق الآن"] if not promises_df.empty else pd.DataFrame()
                report_sheets = {
                    "التحويلات لعميل حالي": funnel_pre.get("conversions", pd.DataFrame()),
                    "العملاء المتسربون":    funnel_pre.get("churn", pd.DataFrame()),
                    "الوعود المستحقة":      due,
                    "أولويات الزيارة":      vi["nbv"].head(150),
                    "المنافسون":            vi["competitors"]["by_competitor"],
                    "ترتيب المندوبين":      rep_kpi_df,
                }
                st.session_state["_monthly_report_source"] = (cmp, report_sheets)
                st.session_state["_monthly_report"] = export_monthly_report(cmp, report_sheets)
                st.session_state["_monthly_report_language"] = language()
        if st.session_state.get("_monthly_report"):
            if st.session_state.get("_monthly_report_source") and st.session_state.get("_monthly_report_language") != language():
                st.session_state["_monthly_report"] = export_monthly_report(*st.session_state["_monthly_report_source"])
                st.session_state["_monthly_report_language"] = language()
            st.download_button("⬇️ تحميل التقرير الشهري الشامل.xlsx",
                               data=st.session_state["_monthly_report"],
                               file_name="WDI_Monthly_Report.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               use_container_width=True)


# ═══════════════════════════════════════════════════════════════════
# PAGE — ACTION CENTER (خطة المتابعة)
# ═══════════════════════════════════════════════════════════════════

elif page == "خطة المتابعة":
    page_banner("خطة المتابعة", "ACTION CENTER — أولويات الزيارة والوعود المستحقة", PAGE_ACCENT["action"])

    if not st.session_state["processing_done"]:
        no_data_warning(); st.stop()

    view = view_insights(get_view())
    nbv_df      = view["nbv"]
    promises_df = view["promises"]

    due_now   = promises_df[promises_df["حالة الوعد"] == "🔥 مستحق الآن"] if not promises_df.empty else pd.DataFrame()
    followed  = promises_df[promises_df["حالة الوعد"] == "🔁 تمت متابعته"] if not promises_df.empty else pd.DataFrame()
    hot       = nbv_df[nbv_df["أولوية الزيارة"] >= 50] if not nbv_df.empty else pd.DataFrame()

    stat_cards([
        {"label": "أولويات عاجلة",     "value": fmt_number(len(hot)),         "color": "#F08080"},
        {"label": "وعود مسجّلة",       "value": fmt_number(len(promises_df))},
        {"label": "وعود مستحقة الآن",  "value": fmt_number(len(due_now)),     "color": "#FFC000"},
        {"label": "وعود تمت متابعتها", "value": fmt_number(len(followed)),    "color": "#70AD47"},
    ], cols=4)

    # ── Filters ──
    pf1, pf2 = st.columns(2)
    with pf1:
        reps_all = ["الكل"] + sorted([r for r in nbv_df["Sales Rep Name"].dropna().unique() if r]) if not nbv_df.empty else ["الكل"]
        sel_rep_p = st.selectbox("المندوب", reps_all, key="ac_rep")
    with pf2:
        govs_all = ["الكل"] + sorted([g for g in nbv_df["Governorate"].dropna().unique() if g]) if not nbv_df.empty else ["الكل"]
        sel_gov_p = st.selectbox("المحافظة", govs_all, key="ac_gov")

    def _pfilter(df):
        if df.empty: return df
        out = df
        if sel_rep_p != "الكل" and "Sales Rep Name" in out.columns:
            out = out[out["Sales Rep Name"] == sel_rep_p]
        if sel_gov_p != "الكل" and "Governorate" in out.columns:
            out = out[out["Governorate"] == sel_gov_p]
        return out

    # ── Section 1: Next Best Visit ──
    section("أولويات الزيارة القادمة", "NEXT BEST VISITS")
    st.markdown("ترتيب ذكي: وعود مستحقة، محتملون قريبون من القرار، متسربون للإنقاذ، وعملاء حاليون في خطر.")
    nbv_f = _pfilter(nbv_df)
    top_n = st.slider("عدد العملاء المعروضين", 10, 200, 40, 10, key="ac_topn")
    show_nbv = nbv_f.head(top_n)
    _nbv_cols = [c for c in ["Customer Name", "أولوية الزيارة", "Latest Status",
                             "سبب الأولوية", "Sales Rep Name", "Governorate"]
                 if c in show_nbv.columns]
    html_table(show_nbv[_nbv_cols].reset_index(drop=True),
               badge_cols=("Latest Status",),
               color_cols={"أولوية الزيارة": "#F08080"}, height=460, index_col=True)
    if not show_nbv.empty:
        _xlsx_download(show_nbv, "⬇ تصدير خطة الزيارات Excel", "Visit_Priority_Plan.xlsx", key="dl_nbv")

    # ── Section 2: Promise tracker ──
    section("الوعود المسجّلة في الملاحظات", "PROMISES TRACKER")
    st.markdown("وعود مستخرجة تلقائياً من ملاحظات الزيارات (تجربة، بدء بعد الدورة، ميعاد متفق عليه...).")
    if promises_df.empty:
        st.info("لا توجد وعود مستخرجة من الملاحظات")
    else:
        pstates = ["الكل"] + promises_df["حالة الوعد"].unique().tolist()
        sel_pstate = st.selectbox("حالة الوعد", pstates, key="ac_pstate")
        prom_f = _pfilter(promises_df)
        if sel_pstate != "الكل":
            prom_f = prom_f[prom_f["حالة الوعد"] == sel_pstate]
        show_p = prom_f.copy()
        show_p["تاريخ الوعد"] = pd.to_datetime(show_p["تاريخ الوعد"], errors="coerce").dt.strftime("%Y-%m-%d")
        _p_cols = [c for c in ["Customer Name", "نوع الوعد", "تاريخ الوعد",
                               "حالة الوعد", "الحالة الحالية", "Sales Rep Name"]
                   if c in show_p.columns]

        def _pstate_color(v):
            s = str(v)
            return ("#F08080" if "مستحق" in s else
                    "#70AD47" if "تحول" in s else
                    "#4C9AFF" if "متابع" in s else "#FFC000")

        st.info(translated(''.join(['🤝 ', f'{len(show_p):,}', tr(' وعد')])))
        html_table(show_p[_p_cols].reset_index(drop=True),
                   cond_colors={"حالة الوعد": _pstate_color}, height=420)
        if not show_p.empty:
            _xlsx_download(prom_f, "⬇ تصدير الوعود Excel", "Promise_Tracker.xlsx", key="dl_prom")


# ═══════════════════════════════════════════════════════════════════
# PAGE — COMPETITORS (المنافسون)
# ═══════════════════════════════════════════════════════════════════

elif page == "المنافسون":
    page_banner("المنافسون", "COMPETITORS — رصد ذِكر الموردين المنافسين في ملاحظات الزيارة", PAGE_ACCENT["comp"])

    if not st.session_state["processing_done"]:
        no_data_warning(); st.stop()

    view = view_insights(get_view())
    comp = view["competitors"]
    mentions = comp["mentions"]

    if mentions.empty:
        st.info("لا توجد إشارات لمنافسين في الملاحظات")
        st.stop()

    losing = comp["losing_to"]

    # ── Top row: losing-to table (left) | top competitors chart (right) ──
    cc1, cc2 = st.columns([1, 1])
    with cc1:
        section("عملاء نخسرهم لمنافس", "LOSING TO")
        if losing.empty:
            st.success("لا يوجد")
        else:
            show_l = losing[["المنافس", "Customer Name", "الحالة الحالية", "Governorate"]].head(60).copy()
            show_l.columns = ["المنافس", "العميل", "الحالة", "المحافظة"]
            html_table(show_l, color_cols={"المنافس": "#F08080"}, height=390)
    with cc2:
        section("أكثر المنافسين ذِكراً", "TOP COMPETITORS")
        if comp["fig_competitors"] is not None:
            st.plotly_chart(comp["fig_competitors"], use_container_width=True)

    # ── Full-width matrix ──
    section("مصفوفة المنافسين حسب المحافظة", "TOP 10")
    if not comp["by_gov_matrix"].empty:
        matrix_table(comp["by_gov_matrix"], index_label="المحافظة", height=520)

    if not losing.empty:
        show_export = losing.copy()
        if "Visit Date" in show_export.columns:
            show_export["Visit Date"] = pd.to_datetime(show_export["Visit Date"], errors="coerce").dt.strftime("%Y-%m-%d")
        _xlsx_download(show_export, "⬇ تصدير قائمة العملاء المهددين Excel", "Losing_To_Competitors.xlsx", key="dl_lose")


# ═══════════════════════════════════════════════════════════════════
# PAGE — CUSTOMER 360 (عميل 360)
# ═══════════════════════════════════════════════════════════════════

elif page == "عميل 360":
    page_banner("عميل 360", "CUSTOMER 360 — سجل الزيارات الكامل لعميل واحد", PAGE_ACCENT["c360"])

    if not st.session_state["processing_done"]:
        no_data_warning(); st.stop()

    view = view_insights(get_view())
    classified_df = view["classified"]
    journey_df    = view["journey"]

    search360 = st.text_input("🔍 ابحث باسم العميل", key="c360_search")
    names = journey_df["Customer Name"].tolist() if not journey_df.empty else []
    if search360.strip():
        norm_q = search360.strip()
        names = [n for n in names if norm_q in str(n)]
    if not names:
        st.warning("لا توجد نتائج — جرّب جزءاً من الاسم")
        st.stop()

    sel360 = st.selectbox("اختر العميل", names, key="c360_sel")
    jrow = journey_df[journey_df["Customer Name"] == sel360].iloc[0]
    cust_v = classified_df[classified_df["Customer Name"] == sel360].sort_values("Visit Date")

    # ── Header cards (design) ──
    _fv = str(pd.to_datetime(jrow.get("First Visit Date"), errors="coerce"))[:10]
    _lv = str(pd.to_datetime(jrow.get("Last Visit Date"), errors="coerce"))[:10]
    stat_cards([
        {"label": "الحالة الأخيرة", "value": tr(STATUS_AR.get(jrow["Latest Status"], jrow["Latest Status"])),
         "color": STATUS_COLORS.get(jrow["Latest Status"], "#E6EDF3")},
        {"label": "عدد الزيارات", "value": fmt_number(int(jrow["Visit Count"])), "color": "#2DD4BF"},
        {"label": "أول زيارة", "value": _fv if _fv != "NaT" else "—"},
        {"label": "آخر زيارة", "value": _lv if _lv != "NaT" else "—"},
        {"label": "المحافظة", "value": jrow.get("Governorate") or "—"},
    ], cols=5)

    # ── Alerts for this customer ──
    promises_df = view["promises"]
    my_prom = promises_df[promises_df["Customer Name"] == sel360] if not promises_df.empty else pd.DataFrame()
    if not my_prom.empty:
        p = my_prom.iloc[0]
        st.warning(translated(''.join([tr('🤝 وعد نشط: **'), tr(p['نوع الوعد']), tr('** منذ '), f"{int(p['أيام منذ الوعد'])}", tr(' يوم — الحالة: '), tr(p['حالة الوعد'])])))
    my_comp = view["competitors"]["mentions"]
    my_comp = my_comp[my_comp["Customer Name"] == sel360] if not my_comp.empty else pd.DataFrame()
    if not my_comp.empty:
        st.error(translated(tr("🥊 مرتبط بمنافس: ") + "، ".join(sorted(my_comp["المنافس"].unique()))))

    # ── Visit timeline (design-styled) ──
    section("الخط الزمني للزيارات", "VISIT TIMELINE")
    tl = cust_v.sort_values("Visit Date", ascending=False).copy()
    items = ""
    for _, r in tl.iterrows():
        status = str(r.get("Display Status", "Unclassified"))
        dot = STATUS_COLORS.get(status, "#8B98A5")
        date_s = str(pd.to_datetime(r.get("Visit Date"), errors="coerce"))[:10]
        conf = r.get("Confidence Score", 0)
        rep = _html.escape(str(r.get("Sales Rep Name", "") or "—"))
        note = _html.escape(str(r.get("Visit Notes", "") or ""))
        items += translated(''.join(['\n        <div style="display:flex;gap:14px;padding:12px 4px;border-bottom:1px solid #1A222B">\n            <div style="min-width:86px;font-size:11px;color:#566573;padding-top:2px">', f'{date_s}', '</div>\n            <div style="width:9px;height:9px;border-radius:50%;background:', f'{dot}', ';margin-top:6px;flex-shrink:0"></div>\n            <div style="flex:1">\n                <div style="display:flex;align-items:center;gap:8px;margin-bottom:3px">\n                    ', f'{badge(status)}', tr('\n                    <span style="font-size:10.5px;color:#566573">ثقة '), f'{conf:.0f}', '% · ', f'{rep}', '</span>\n                </div>\n                <div style="font-size:12.5px;color:#C6D0DA;line-height:1.7">', f'{note}', '</div>\n            </div>\n        </div>']))
    st.markdown(
        translated(''.join(['<div class="section-card" style="max-height:500px;overflow-y:auto;direction:rtl">', f'{items}', '</div>'])),
        unsafe_allow_html=True)

    # ── All visits (export) ──
    vcols = ["Visit Date", "Sales Rep Name", "Display Status", "Confidence Score",
             "Visit Notes", "Matched Keywords", "Override Source"]
    vcols = [c for c in vcols if c in cust_v.columns]
    show_v = cust_v[vcols].copy()
    show_v["Visit Date"] = pd.to_datetime(show_v["Visit Date"], errors="coerce").dt.strftime("%Y-%m-%d")
    _xlsx_download(show_v, "⬇️ تصدير ملف العميل Excel", f"Customer_360.xlsx", key="dl_c360")


# ═══════════════════════════════════════════════════════════════════
# PAGE — DATA & ENGINE QUALITY (جودة البيانات والمحرك)
# ═══════════════════════════════════════════════════════════════════

elif page == "جودة البيانات والمحرك":
    page_banner("جودة البيانات والمحرك", "DATA & ENGINE QUALITY — فحص اكتمال البيانات وتغطية المحرك", PAGE_ACCENT["quality"])

    if not st.session_state["processing_done"]:
        no_data_warning(); st.stop()

    master_df = st.session_state["classified_df"]

    q_tab1, q_tab2 = st.tabs(["🩺 صحة البيانات والمحرك", "🧹 التكرارات"])

    with q_tab2:
        section("حصر الزيارات المكررة", "DUPLICATE VISITS")
        dup = find_duplicate_visits(master_df)
        ds = dup["stats"]
        stat_cards([
            {"label": "إجمالي الزيارات", "value": fmt_number(ds["total"]), "accent": "#2DD4BF"},
            {"label": "مجموعات تطابق تام", "value": fmt_number(ds["exact_groups"]), "accent": "#F08080"},
            {"label": "صفوف زائدة للحذف", "value": fmt_number(ds["exact_extra"]),
             "color": "#F08080", "accent": "#F08080"},
            {"label": "نسبة من الإجمالي",
             "value": f"{ds['exact_extra'] / max(1, ds['total']) * 100:.2f}%", "accent": "#FFC000"},
            {"label": "تحتاج مراجعة يدوية",
             "value": fmt_number(ds["field_diff_groups"] + ds["note_diff_groups"]),
             "color": "#FFC000", "accent": "#FFC000"},
        ], cols=5)

        # ── 1) تطابق تام ──
        section("🔴 تكرار تام — تطابق في كل أعمدة الملف", "EXACT DUPLICATES")
        if ds["exact_extra"] == 0:
            st.success("✅ لا توجد زيارات مكررة تماماً")
        else:
            st.markdown("النسختان متطابقتان في **كل** بيانات الزيارة. سيُحتفظ بنسخة واحدة "
                        "من كل مجموعة — ولا يتأثر أي تصنيف يدوي لأن مفتاحه يطابق النسختين.")
            html_table(dup["exact_groups"], badge_cols=("الحالة",),
                       color_cols={"سيُحذف": "#F08080"}, height=340, index_col=True)
            dc1, dc2 = st.columns([1, 1])
            with dc1:
                _xlsx_download(dup["exact_rows"].drop(columns=["_grp", "_keep", "_row"], errors="ignore"),
                               "⬇ تصدير الصفوف قبل الحذف", "Duplicate_Visits.xlsx", key="dl_dupes")
            with dc2:
                if st.button(translated(''.join([tr('🗑 حذف التكرارات ('), f"{ds['exact_extra']}", tr(' صفاً)')])),
                             use_container_width=True, key="dup_del", type="primary"):
                    st.session_state["_dup_confirm"] = True
            if st.session_state.get("_dup_confirm"):
                st.warning(translated(''.join([tr('⚠️ سيتم حذف **'), f"{ds['exact_extra']}", tr('** صفاً وإعادة بناء كل التحليلات. يمكن التراجع بعدها من زر الاسترجاع.')])))
                cc1, cc2 = st.columns(2)
                with cc1:
                    if st.button("✅ تأكيد الحذف", use_container_width=True, key="dup_ok"):
                        kept, n, msg = remove_duplicate_visits(st.session_state["classified_df"])
                        if n:
                            st.session_state["classified_df"] = kept
                            refresh_after_name_merges()
                            st.session_state["_dup_confirm"] = False
                            st.success(msg); st.rerun()
                        else:
                            st.error(msg)
                with cc2:
                    if st.button("❌ إلغاء", use_container_width=True, key="dup_cancel"):
                        st.session_state["_dup_confirm"] = False
                        st.rerun()

        # ── استرجاع ──
        _removed = load_removed_duplicates()
        if not _removed.empty:
            st.markdown("---")
            st.info(translated(''.join([tr('↩️ يوجد **'), f'{len(_removed):,}', tr('** صف محذوف محفوظ — يمكن استرجاعه')])))
            rc1, rc2 = st.columns([1, 1])
            with rc1:
                _xlsx_download(_removed, "⬇ تحميل الصفوف المحذوفة", "Removed_Duplicates.xlsx", key="dl_removed")
            with rc2:
                if st.button("↩️ استرجاع الصفوف المحذوفة", use_container_width=True, key="dup_restore"):
                    back, n, msg = restore_removed_duplicates(st.session_state["classified_df"])
                    if n:
                        st.session_state["classified_df"] = back
                        refresh_after_name_merges()
                        st.success(msg); st.rerun()
                    else:
                        st.error(msg)

        # ── إعداد الحذف التلقائي ──
        st.markdown("---")
        _auto = st.checkbox("حذف التكرارات المطابقة تلقائياً عند رفع أي ملف جديد",
                            value=get_auto_dedup(), key="dup_auto",
                            help="بدون هذا الخيار سترجع التكرارات مع كل رفعة جديدة")
        if can("admin.manage") and can("data.modify") and _auto != get_auto_dedup():
            set_auto_dedup(_auto)
            st.success("✅ تم حفظ الإعداد")

        # ── 2) اختلاف حقل ──
        section("🟡 تطابق مع اختلاف حقل — مراجعة يدوية", "FIELD MISMATCH")
        st.markdown("نفس التاريخ والعميل والمندوب والملاحظة، لكن حقلاً آخر مختلف "
                    "(محافظة أو فئة) — **لا تُحذف آلياً** لأن الحذف يعني اختيار قيمة على حساب الأخرى.")
        html_table(dup["field_diff"], height=220, index_col=True)

        # ── 3) ملاحظات مختلفة ──
        section("⚪ نفس العميل واليوم والمندوب بملاحظات مختلفة", "SAME DAY, DIFFERENT NOTES")
        st.markdown("غالباً زيارات منفصلة حقيقية أو إدخال مزدوج بتفاصيل مختلفة — **للعرض والمراجعة فقط**.")
        html_table(dup["note_diff"], height=280, index_col=True)
        if not dup["note_diff"].empty:
            _xlsx_download(dup["note_diff"], "⬇ تصدير القائمة", "SameDay_Different_Notes.xlsx", key="dl_notediff")

    with q_tab1:

        # ── Data health (design: percent-based colored KPIs) ──
        dq = data_quality_summary(master_df)
        _pct = lambda n: f"{n / max(1, dq['total']) * 100:.1f}%"
        stat_cards([
            {"label": "إجمالي السجلات", "value": fmt_number(dq["total"])},
            {"label": "بلا مندوب",      "value": _pct(dq["no_rep"]),
             "color": "#FFC000" if dq["no_rep"] else "#70AD47"},
            {"label": "بلا محافظة",     "value": _pct(dq["no_gov"]),
             "color": "#FFC000" if dq["no_gov"] else "#70AD47"},
            {"label": "بلا ملاحظة",     "value": _pct(dq["no_note"]),
             "color": "#F08080" if dq["no_note"] else "#70AD47"},
            {"label": "تكرارات مطابقة", "value": fmt_number(dq["exact_dups"]),
             "color": "#F08080" if dq["exact_dups"] else "#70AD47"},
        ], cols=5)
        if dq["no_rep"] > dq["total"] * 0.1:
            st.warning(translated(''.join(['⚠️ **', f"{dq['no_rep']:,}", tr('** زيارة ('), f"{dq['no_rep'] / max(1, dq['total']) * 100:.0f}", tr('%) بدون اسم مندوب — راجع ملف المصدر، هذه الزيارات لا تُحسب لأي مندوب في التقارير.')])))

        # ── Engine accuracy vs manual ──
        section("🎯 دقة المحرك مقابل التصنيف اليدوي")
        st.markdown("يُعاد تصنيف الزيارات المصنفة يدوياً بالمحرك الحالي وتُقارن النتيجة بقرار الموظف.")
        if st.button("▶️ تشغيل القياس", key="run_agreement"):
            with st.spinner("قياس التطابق..."):
                st.session_state["_agreement"] = engine_agreement(master_df)
        agr = st.session_state.get("_agreement")
        if agr and "engine_blind" not in agr:
            agr = None  # stale result from an older app version
        if agr and agr["n"]:
            a1, a2, a3 = st.columns(3)
            a1.metric("زيارات مصنفة يدوياً", fmt_number(agr["n"]))
            a2.metric("المحرك بلا رأي فيها", fmt_number(agr["engine_blind"]),
                      help="زيارات لا تطابق أي قاعدة كلمات — لهذا صُنفت يدوياً. كلما أضفت قواعد جديدة انخفض هذا الرقم")
            a3.metric("التطابق حيث للمحرك رأي",
                      f"{agr['agreement']}%" if agr["agreement"] is not None else "—",
                      help=translated(''.join([tr('مقارنة على '), f"{agr['n_opinion']}", tr(' زيارة يستطيع المحرك تصنيفها')])))
            if not agr["confusion"].empty:
                st.markdown("**مصفوفة المقارنة (صفوف: قرار الموظف — أعمدة: قرار المحرك)**")
                st.dataframe(agr["confusion"], use_container_width=True)
            if not agr["samples"].empty:
                with st.expander(translated(''.join([tr('أمثلة على الاختلاف ('), f"{len(agr['samples'])}", ')']))):
                    st.dataframe(agr["samples"], use_container_width=True, height=320)

        # ── Rule suggestions from unclassified ──
        section("💡 عبارات مرشحة لقواعد جديدة")
        st.markdown("أكثر العبارات تكراراً في الزيارات **غير المصنفة أو ضعيفة الثقة** — أضفها كقواعد من تبويب (قواعد الكلمات).")
        phrases = unclassified_phrases(master_df)
        if phrases.empty:
            st.success("✅ لا توجد عبارات متكررة غير مغطاة — المحرك يغطي البيانات الحالية جيداً")
        else:
            chips = "".join(
                f'<span class="wdi-chip">{_html.escape(str(r["العبارة"]))} <b>×{r["التكرار"]}</b></span>'
                for _, r in phrases.iterrows())
            st.markdown(translated(''.join(['<div class="section-card" style="direction:rtl">', f'{chips}', '</div>'])),
                        unsafe_allow_html=True)

        # ── Completeness detail grid (design) ──
        section("إحصائيات الاكتمال", "COMPLETENESS")
        from classification_engine import ACTIVE_RULES as _RULES
        _details = [
            ("بلا تاريخ", fmt_number(dq["no_date"])),
            ("بلا مندوب (عدد)", fmt_number(dq["no_rep"])),
            ("بلا محافظة (عدد)", fmt_number(dq["no_gov"])),
            ("بلا ملاحظة (عدد)", fmt_number(dq["no_note"])),
            ("تكرارات مطابقة (عدد)", fmt_number(dq["exact_dups"])),
            ("إجمالي قواعد المحرك", fmt_number(len(_RULES))),
        ]
        _dcards = "".join(
            f'<div style="background:#10171D;border:1px solid #1D262F;border-radius:8px;'
            f'padding:11px 14px;display:flex;justify-content:space-between;align-items:center">'
            f'<span style="font-size:12px;color:#8B98A5">{tr(lbl)}</span>'
            f'<span style="font-size:15px;font-weight:700;color:#E6EDF3">{val}</span></div>'
            for lbl, val in _details)
        st.markdown(f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;direction:rtl">{_dcards}</div>',
                    unsafe_allow_html=True)


    # ═══════════════════════════════════════════════════════════════════
    # PAGE 6 — SETTINGS
    # ═══════════════════════════════════════════════════════════════════

elif page == "الإعدادات":
    page_banner("الإعدادات", "SETTINGS — إعداد مسار البيانات المشتركة وإدارة التخزين", PAGE_ACCENT["settings"])

    status = storage_status()

    # ── Storage Path ──
    section("📁 مسار البيانات المشتركة")
    st.markdown("""
    ضع مسار الـ Shared Folder هنا — كل المستخدمين على الشبكة سيرون نفس البيانات.
    """)

    current_path = status["data_dir"]
    new_path = st.text_input(
        "مسار الفولدر المشترك",
        value=current_path,
        placeholder=r"مثال: \\SERVER\WDI_Analytics\data أو Z:\WDI_Data",
        help="يجب أن يكون الفولدر قابلاً للكتابة من كل الأجهزة",
    )

    col_save, col_test = st.columns(2)
    with col_save:
        if st.button("💾 حفظ المسار", use_container_width=True):
            ok, msg = set_data_dir(new_path)
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
    with col_test:
        if st.button("🔍 اختبار الوصول", use_container_width=True):
            from pathlib import Path
            try:
                p = Path(new_path)
                if p.exists() and p.is_dir():
                    test = p / ".test_access"
                    test.write_text("ok"); test.unlink()
                    st.success(translated(''.join([tr('✅ الفولدر موجود وقابل للكتابة')])))
                else:
                    st.error("❌ الفولدر غير موجود")
            except Exception as e:
                st.error(translated(''.join([tr('❌ لا يمكن الوصول: '), f'{e}'])))

    # ── Storage Status ──
    section("📊 حالة التخزين")
    s1,s2,s3,s4 = st.columns(4)
    s1.metric("الفولدر موجود",  "✅" if status["dir_exists"]   else "❌")
    s2.metric("قابل للكتابة",  "✅" if status["dir_writable"] else "❌")
    s3.metric("توجد بيانات",   "✅" if status["has_data"]     else "❌")
    s4.metric("حجم البيانات",  f"{status['total_size_kb']} KB")

    meta = status["metadata"]
    if meta:
        st.markdown(translated(''.join([tr('\n        <div class="section-card">\n        <b>📋 آخر بيانات محفوظة</b><br><br>\n        📄 <b>الملف:</b> '), f"{meta.get('file_name', '—')}", tr('<br>\n        🗒️ <b>الزيارات:</b> '), f"{fmt_number(meta.get('total_records', 0))}", tr('<br>\n        👤 <b>العملاء:</b> '), f"{fmt_number(meta.get('unique_customers', 0))}", tr('<br>\n        🧑\u200d💼 <b>المندوبون:</b> '), f"{fmt_number(meta.get('unique_reps', 0))}", tr('<br>\n        ✏️ <b>تصنيفات يدوية:</b> '), f"{meta.get('override_count', 0)}", tr('<br>\n        💾 <b>آخر حفظ:</b> '), f"{meta.get('last_saved', '—')}", '\n        </div>'])), unsafe_allow_html=True)

    # ── Manual Save ──
    section("💾 حفظ يدوي")
    if st.session_state["processing_done"]:
        if st.button("💾 حفظ البيانات الحالية الآن", use_container_width=True):
            ok, msg = save_session(
                classified_df=st.session_state["classified_df"],
                journey_df=st.session_state["journey_df"],
                rep_kpi_df=st.session_state["rep_kpi_df"],
                file_name=st.session_state.get("file_name",""),
            )
            if ok: st.success(msg)
            else:  st.error(msg)
    else:
        st.info("لا توجد بيانات محملة للحفظ")

    # ── Load Saved ──
    section("📂 تحميل البيانات المحفوظة")
    if has_saved_data():
        st.success("✅ توجد بيانات محفوظة جاهزة للتحميل")
        if st.button("📂 تحميل البيانات المحفوظة", use_container_width=True):
            ok, data = load_session()
            if ok and data:
                st.session_state["classified_df"] = data["classified_df"]
                st.session_state["journey_df"]    = data["journey_df"]
                st.session_state["rep_kpi_df"]    = data["rep_kpi_df"]
                st.session_state["file_name"]     = data["metadata"].get("file_name","")
                rebuild_dashboards()
                st.session_state["processing_done"] = True
                st.success("✅ تم تحميل البيانات بنجاح!")
                st.rerun()
            else:
                st.error(translated(''.join([tr('❌ فشل التحميل: '), f"{data.get('error', 'خطأ غير معروف')}"])))
    else:
        st.info("لا توجد بيانات محفوظة بعد")

    # ── Danger Zone ──
    section("⚠️ منطقة الخطر")
    with st.expander("🗑️ حذف البيانات"):
        st.warning("هذه العمليات لا يمكن التراجع عنها!")
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            if st.button("🗑️ حذف التصنيفات اليدوية فقط", use_container_width=True, type="secondary"):
                ok, msg = clear_overrides()
                st.success(msg) if ok else st.error(msg)
        with col_d2:
            if st.button("🗑️ حذف كل البيانات المحفوظة", use_container_width=True, type="secondary"):
                ok, msg = clear_all_data()
                if ok:
                    st.session_state["processing_done"] = False
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    # ── How to Share ──
    section("📖 كيفية المشاركة على الشبكة", "NETWORK SHARING")
    _steps = [
        ("1 · على الجهاز الرئيسي", "python -m streamlit run app.py --server.address 0.0.0.0"),
        ("2 · اعرف IP الجهاز الرئيسي", "ipconfig → IPv4 Address → 192.168.1.5"),
        ("3 · على أي جهاز في نفس الشبكة", "http://192.168.1.5:8501"),
        ("4 · مسار الـ Shared Folder", r"\\SERVER\WDI_Analytics\data · Z:\WDI_Data"),
    ]
    _cards = "".join(
        f'''<div style="background:#10171D;border:1px solid #1D262F;border-radius:8px;padding:12px 14px">
            <div style="font-weight:700;color:#E6EDF3;margin-bottom:6px;font-size:12px">{t}</div>
            <code dir="ltr" style="display:block;background:#0A0E11;border-radius:6px;padding:8px 10px;font-size:11px;color:#2DD4BF;text-align:left;overflow-x:auto">{_html.escape(c)}</code>
        </div>''' for t, c in _steps)
    st.markdown(
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;direction:rtl">{_cards}</div>',
        unsafe_allow_html=True)
