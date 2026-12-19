import streamlit as st
import requests
import pandas as pd
import plotly.express as px
from pathlib import Path
from urllib.parse import urlsplit
from frontend.table_processing import dataframe_from_extracted_table

st.set_page_config(page_title="FinSight AI | Financial Intelligence", page_icon="◈", layout="wide", initial_sidebar_state="expanded")
AUTH_ILLUSTRATION = Path(__file__).resolve().parent / "assets" / "fintech_analytics.svg"

# ---------- Design system ----------
st.markdown(r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');
:root{--ink:#17233b;--muted:#718096;--line:#e8edf4;--blue:#315efb;--navy:#101b32;--canvas:#f5f7fb;--green:#15966b}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif;color:var(--ink)}
::selection{background-color:#dbeafe;color:#000000}
.stApp{background:var(--canvas)}
.block-container{padding:2rem 2.4rem 3rem;max-width:1500px}
[data-testid="stSidebar"]{background:var(--navy);border-right:0}
[data-testid="stSidebar"] *{color:#dce5f7}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{color:#9eacc5}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:9px 12px;border-radius:9px;font-weight:600}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#1b2a49}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]{gap:5px}
[data-testid="stSidebar"] hr{border-color:#293854}
[data-testid="stSidebar"] .stButton button{background:#243653;color:#fff;border:1px solid #344764}
[data-testid="stSidebar"] .stButton button:hover{border-color:#8da8ff;color:white}
h1,h2,h3{font-family:'Manrope',sans-serif!important;letter-spacing:-.035em;color:var(--ink)!important}
h1{font-weight:800!important;font-size:2rem!important}h2{font-weight:750!important;font-size:1.5rem!important}h3{font-weight:700!important;font-size:1.08rem!important}
.eyebrow{font-size:.72rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#6680b4;margin-bottom:7px}
.page-title{font-family:'Manrope',sans-serif;font-size:1.9rem;font-weight:800;letter-spacing:-.045em;color:#17233b;margin:0}
.page-subtitle{color:#78869c;font-size:.94rem;margin-top:5px;margin-bottom:24px}
.brand{display:flex;align-items:center;gap:10px;padding:8px 4px 24px}
.brand-mark{width:38px;height:38px;border-radius:12px;background:linear-gradient(135deg,#5b83ff,#315efb);display:flex;align-items:center;justify-content:center;color:white;font-size:21px;font-weight:800;box-shadow:0 7px 20px #315efb44}
.brand-name{font-family:'Manrope';font-weight:800;font-size:1.08rem;color:#fff;letter-spacing:-.04em}
.brand-sub{font-size:.68rem;color:#8798b5;margin-top:1px;letter-spacing:.08em;text-transform:uppercase}
.topline{display:flex;justify-content:space-between;align-items:center;margin-bottom:24px}
.top-pill{display:inline-flex;align-items:center;gap:7px;padding:7px 11px;border:1px solid #dfe7f2;background:#fff;border-radius:30px;color:#62728b;font-size:.78rem;font-weight:600}
.dot{height:7px;width:7px;background:#20b885;border-radius:50%;display:inline-block}
.hero{background:linear-gradient(112deg,#111e38 0%,#203d70 62%,#315efb 120%);border-radius:20px;padding:30px 34px;color:white;margin:4px 0 24px;position:relative;overflow:hidden;box-shadow:0 14px 35px #182c521c}
.hero:after{content:'◈';position:absolute;right:45px;top:-42px;font-size:190px;color:#ffffff0d}
.hero h2{color:white!important;font-size:1.65rem!important;margin:0 0 8px!important}
.hero p{color:#c2d0e9;margin:0;max-width:620px;font-size:.92rem}
.metric-card{background:#fff;border:1px solid var(--line);border-radius:15px;padding:18px 19px;min-height:116px;box-shadow:0 3px 12px #1b315008}
.metric-label{font-size:.78rem;color:#8290a5;font-weight:600;margin-bottom:9px}
.metric-value{font-family:'Manrope';font-size:1.65rem;font-weight:800;color:#17233b;letter-spacing:-.05em}
.metric-note{font-size:.72rem;color:#15966b;margin-top:5px}
.section-card{background:white;border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin:12px 0;box-shadow:0 3px 12px #1b315006}
.section-kicker{font-size:.72rem;text-transform:uppercase;letter-spacing:.12em;color:#8190a7;font-weight:700;margin-bottom:5px}
.section-heading{font-family:'Manrope';font-weight:800;font-size:1.05rem;color:#1a2943;margin-bottom:12px}
.stButton button,.stFormSubmitButton button{border-radius:9px!important;font-weight:700!important;min-height:42px}
.stButton button[kind="primary"],.stFormSubmitButton button[kind="primary"]{background:var(--blue)!important;border:1px solid var(--blue)!important;box-shadow:0 5px 12px #315efb25}
[data-testid="stTextInput"] label,[data-testid="stNumberInput"] label,[data-testid="stTextArea"] label{color:#35445d!important;opacity:1!important}
[data-testid="stTextInput"] input,[data-testid="stNumberInput"] input,[data-testid="stTextArea"] textarea{border-radius:9px!important;border-color:#dce4ef!important;background:#fff!important;color:#17233b!important;-webkit-text-fill-color:#17233b!important;opacity:1!important;caret-color:#315efb}
[data-testid="stTextInput"] input::placeholder,[data-testid="stTextArea"] textarea::placeholder{color:#8994a6!important;-webkit-text-fill-color:#8994a6!important;opacity:1!important}
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"],
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]>div,
.st-key-auth-form [data-testid="stTextInput"] input{background:#fff!important;background-image:none!important;box-shadow:none!important}
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:hover,
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:active,
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:hover>div,
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:focus-within>div,
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:active>div{background:#fff!important;background-image:none!important;box-shadow:none!important}
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]>div{border:1px solid #D1D5DB!important}
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:hover>div{border-color:#D1D5DB!important}
.st-key-auth-form [data-testid="stTextInput"] [data-baseweb="input"]:focus-within>div{border-color:#FF4D55!important}
.st-key-auth-form [data-testid="stTextInput"] input,
.st-key-auth-form [data-testid="stTextInput"] input:hover,
.st-key-auth-form [data-testid="stTextInput"] input:focus,
.st-key-auth-form [data-testid="stTextInput"] input:active{background:#fff!important;background-image:none!important;color:#000!important;-webkit-text-fill-color:#000!important;caret-color:#000!important}
.st-key-auth-form [data-testid="stTextInput"] input::placeholder{color:#999!important;-webkit-text-fill-color:#999!important;opacity:1!important}
.st-key-auth-form [data-testid="stTextInput"] input:-webkit-autofill,
.st-key-auth-form [data-testid="stTextInput"] input:-webkit-autofill:hover,
.st-key-auth-form [data-testid="stTextInput"] input:-webkit-autofill:focus,
.st-key-auth-form [data-testid="stTextInput"] input:-webkit-autofill:active{background:#fff!important;background-color:#fff!important;-webkit-box-shadow:0 0 0 1000px #fff inset!important;box-shadow:0 0 0 1000px #fff inset!important;-webkit-text-fill-color:#000!important}
[data-testid="stTextInput"] button{color:#52627a!important;opacity:1!important;pointer-events:auto!important}
.stSelectbox div[data-baseweb="select"]>div{border-radius:9px!important;border-color:#dce4ef!important;background:#fff!important}
[data-testid="stFileUploader"]{background:#f8faff;border:1.5px dashed #bdccef;border-radius:13px;padding:12px}
[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:13px;padding:14px 16px}
[data-testid="stMetricLabel"]{color:#8290a5}
[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:12px;overflow:hidden}
[data-testid="stTabs"] [role="tablist"]{display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:5px;background:#f7f8fb;border:1px solid var(--line);border-radius:12px}
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"]{display:flex;align-items:center;justify-content:center;width:100%;min-width:0;min-height:44px;padding:10px 14px;background-color:#163A63!important;background-image:none!important;border:1px solid #163A63!important;border-radius:9px;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;opacity:1!important;filter:none!important;font-weight:700!important;transition:color .2s ease,background-color .2s ease,border-color .2s ease,box-shadow .2s ease,transform .2s ease}
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"] [data-testid="stMarkdownContainer"],
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"] p{background-color:transparent!important;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;opacity:1!important;filter:none!important}
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"]:not([aria-selected="true"]):hover,
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"]:not([aria-selected="true"]):focus-visible{background-color:#24527F!important;border-color:#24527F!important;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;transform:translateY(-1px);box-shadow:0 3px 9px #163A6333}
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"][aria-selected="true"]{background-color:#D94355!important;background-image:none!important;border-color:#D94355!important;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;opacity:1!important;filter:none!important;box-shadow:0 2px 7px #D9435533}
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"][aria-selected="true"] [data-testid="stMarkdownContainer"],
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"][aria-selected="true"] p{background-color:transparent!important;color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;opacity:1!important;filter:none!important}
[data-testid="stTabs"] [role="tablist"] [data-testid="stTab"][role="tab"][aria-selected="true"] .react-aria-SelectionIndicator{background-color:#D94355!important;border-color:#D94355!important}
.stAlert{border-radius:11px}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] p{color:var(--ink)!important;opacity:1!important}
.st-key-auth-form [data-testid="stAlertContentSuccess"] [data-testid="stMarkdownContainer"],
.st-key-auth-form [data-testid="stAlertContentSuccess"] [data-testid="stMarkdownContainer"] p{color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important;font-weight:600!important;opacity:1!important}
.st-key-document-assistant-response [data-testid="stMarkdownContainer"],
.st-key-document-assistant-response [data-testid="stMarkdownContainer"] *,
.st-key-document-assistant-response [data-testid="stExpander"] summary,
.st-key-document-assistant-response [data-testid="stExpander"] summary *{color:#000000!important;-webkit-text-fill-color:#000000!important}
.st-key-extraction-review-tables [data-testid="stExpander"] details>summary,
.st-key-extraction-review-tables [data-testid="stExpander"] details>summary [data-testid="stMarkdownContainer"],
.st-key-extraction-review-tables [data-testid="stExpander"] details>summary [data-testid="stMarkdownContainer"] *{color:#000000!important;-webkit-text-fill-color:#000000!important}
.auth-wrap{max-width:1050px;margin:3.5rem auto 0}
.auth-panel{background:linear-gradient(145deg,#101b32,#234579);padding:45px 40px;border-radius:22px;color:white;min-height:480px;display:flex;flex-direction:column;justify-content:space-between}
.auth-panel h1{color:white!important;font-size:2.2rem!important;line-height:1.15}
.auth-panel p{color:#c0cee4;line-height:1.7}
.auth-feature{padding:11px 0;border-top:1px solid #ffffff20;color:#d8e4f7;font-size:.88rem}
.st-key-auth-form{background:#fff;border:1px solid var(--line);padding:34px 34px 28px;border-radius:22px;min-height:480px;box-shadow:0 18px 50px #172b4b12}
.st-key-auth-visual{width:100%;aspect-ratio:1200 / 440;overflow:hidden;border-radius:14px;margin-bottom:1.15rem}
.st-key-auth-visual [data-testid="stImage"]{width:100%;height:100%;margin:0}
.st-key-auth-visual [data-testid="stImage"] img{display:block;width:100%;height:100%;border-radius:inherit;object-fit:cover}
.footer-note{color:#9aa7b9;font-size:.75rem;text-align:center;margin-top:28px}
@media(max-width:800px){.block-container{padding:1.2rem 1rem 2rem}.hero{padding:24px}.auth-panel{min-height:260px;padding:28px}.st-key-auth-form{padding:24px;margin-top:15px}.st-key-auth-visual{margin-bottom:1rem}}
</style>
""", unsafe_allow_html=True)

API = st.sidebar.text_input("Backend API URL", "http://127.0.0.1:8000", help="Your FastAPI backend address")


def api_url(path):
    return f"{API.strip().rstrip('/')}/{path.lstrip('/')}"


def auth_post(path, payload):
    base_url = API.strip().rstrip("/")
    try:
        parsed_url = urlsplit(base_url)
    except ValueError as e:
        raise ValueError("Enter a valid backend API URL, such as http://127.0.0.1:8000.") from e
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("Enter a valid backend API URL, such as http://127.0.0.1:8000.")

    try:
        response = requests.post(f"{base_url}{path}", json=payload, timeout=20)
    except requests.ConnectionError as e:
        raise RuntimeError(
            f"Cannot connect to the backend at {base_url}. Check the Backend API URL and start FastAPI."
        ) from e
    except requests.Timeout as e:
        raise RuntimeError(f"The backend at {base_url} did not respond within 20 seconds.") from e
    except requests.RequestException as e:
        raise RuntimeError(f"Could not send the authentication request to {base_url}: {e}") from e

    try:
        result = response.json()
    except ValueError:
        result = None

    if not response.ok:
        detail = result.get("detail") if isinstance(result, dict) else None
        if isinstance(detail, str) and detail.strip():
            raise RuntimeError(detail)
        raise RuntimeError(f"Backend returned HTTP {response.status_code}. Check the backend logs.")
    if not isinstance(result, dict):
        raise RuntimeError("The backend returned an invalid response. Check that the API URL points to FinSight AI.")
    return result


def get(path):
    try:
        r = requests.get(api_url(path), timeout=40)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Backend connection error: {e}")
        return None


def post(path, **kw):
    try:
        r = requests.post(api_url(path), timeout=180, **kw)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Request failed: {e}")
        return None


def patch(path, **kw):
    try:
        r = requests.patch(api_url(path), timeout=40, **kw)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"Update failed: {e}")
        return None


def page_header(title, subtitle, tag="WORKSPACE"):
    st.markdown(f'<div class="eyebrow">{tag}</div><div class="page-title">{title}</div><div class="page-subtitle">{subtitle}</div>', unsafe_allow_html=True)


def metric_card(label, value, note=""):
    st.markdown(f'<div class="metric-card"><div class="metric-label">{label}</div><div class="metric-value">{value}</div><div class="metric-note">{note}</div></div>', unsafe_allow_html=True)


def section(title, kicker=None):
    st.markdown(f'<div class="section-card"><div class="section-kicker">{kicker or "FINANCIAL WORKSPACE"}</div><div class="section-heading">{title}</div>', unsafe_allow_html=True)


def section_end():
    st.markdown('</div>', unsafe_allow_html=True)

# ---------- Authentication ----------
if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None:
    st.markdown('<div class="auth-wrap">', unsafe_allow_html=True)
    left, right = st.columns([1.02, 1], gap="large")
    with left:
        st.markdown('''<div class="auth-panel"><div><div class="brand-mark">◈</div><div style="height:32px"></div><div class="eyebrow" style="color:#9db7ff">FINANCIAL INTELLIGENCE, REIMAGINED</div><h1>Clarity behind<br>every number.</h1><p>Turn complex financial documents into structured insights, trusted metrics and confident decisions.</p></div><div><div class="auth-feature">✦ &nbsp; Intelligent document extraction</div><div class="auth-feature">◷ &nbsp; Verified financial analysis</div><div class="auth-feature">⌁ &nbsp; Traceable audit history</div></div></div>''', unsafe_allow_html=True)
    with right:
        with st.container(key="auth-form"):
            with st.container(key="auth-visual"):
                st.image(str(AUTH_ILLUSTRATION), use_container_width=True)
            st.markdown('<div class="eyebrow">WELCOME TO FINSIGHT AI</div><h2 style="margin-bottom:4px">Your workspace</h2><p style="color:#8290a5;margin-top:0">Sign in or create an account to continue.</p>', unsafe_allow_html=True)
            tab_login, tab_register = st.tabs(["Sign in", "Create account"])
            with tab_login:
                with st.form("login_form"):
                    email = st.text_input("Email address", placeholder="you@company.com", label_visibility="visible")
                    password = st.text_input("Password", type="password", placeholder="Enter your password", label_visibility="visible")
                    submitted = st.form_submit_button("Sign in to workspace", type="primary", use_container_width=True)
                if submitted:
                    try:
                        st.session_state.user = auth_post(
                            "/api/v1/auth/login", {"email": email, "password": password}
                        )
                    except (RuntimeError, ValueError) as e:
                        st.error(f"Login failed: {e}", icon="⚠️")
                    else:
                        st.rerun()
            with tab_register:
                with st.form("register_form"):
                    name = st.text_input("Full name", placeholder="Your name", label_visibility="visible")
                    new_email = st.text_input("Email address", key="reg_email", placeholder="you@company.com", label_visibility="visible")
                    new_password = st.text_input("Password", type="password", key="reg_pass", placeholder="At least 8 characters", help="Use at least 8 characters.", label_visibility="visible")
                    confirm = st.text_input("Confirm password", type="password", placeholder="Re-enter your password", label_visibility="visible")
                    submitted = st.form_submit_button("Create your account", type="primary", use_container_width=True)
                if submitted:
                    if new_password != confirm:
                        st.error("Passwords do not match.", icon="⚠️")
                    else:
                        try:
                            auth_post(
                                "/api/v1/auth/register",
                                {"name": name, "email": new_email, "password": new_password},
                            )
                        except (RuntimeError, ValueError) as e:
                            st.error(f"Registration failed: {e}", icon="⚠️")
                        else:
                            st.success("Account created. Please sign in.")
            st.markdown('<div class="footer-note">Secure workspace · Financial document intelligence</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

# ---------- Authenticated app shell ----------
user = st.session_state.user
st.sidebar.markdown('''<div class="brand"><div class="brand-mark">◈</div><div><div class="brand-name">FinSight AI</div><div class="brand-sub">Intelligence workspace</div></div></div>''', unsafe_allow_html=True)
st.sidebar.markdown('<div class="eyebrow" style="color:#7185a7">MAIN MENU</div>', unsafe_allow_html=True)
pages = ["Overview", "Upload & Process", "Extraction Review", "Financial Analysis", "Period Comparison", "Document Assistant", "Blockchain Audit"]
icons = {"Overview":"◫", "Upload & Process":"↑", "Extraction Review":"✓", "Financial Analysis":"▥", "Period Comparison":"⇄", "Document Assistant":"⌕", "Blockchain Audit":"⌁"}
page = st.sidebar.radio("Navigate", pages, format_func=lambda x: f"{icons[x]}   {x}", label_visibility="collapsed")
st.sidebar.markdown("---")
st.sidebar.markdown(f'<div style="font-size:.72rem;color:#8394b1;text-transform:uppercase;letter-spacing:.1em">SIGNED IN AS</div><div style="font-weight:700;color:white;margin:5px 0 14px">{user.get("name", "User")}</div>', unsafe_allow_html=True)
if st.sidebar.button("↪  Log out", use_container_width=True):
    st.session_state.user = None
    st.rerun()
st.sidebar.caption("FinSight AI · Financial intelligence")

st.markdown('<div class="topline"><div><div class="eyebrow" style="margin:0">FINANCIAL DOCUMENT INTELLIGENCE</div><div style="font-family:Manrope;font-weight:800;font-size:1.1rem;color:#1b2a44">Insight starts with evidence.</div></div><div class="top-pill"><span class="dot"></span> Workspace active</div></div>', unsafe_allow_html=True)

docs = get("/api/v1/documents") or []
if docs:
    labels = {f"{d['filename']} | {d.get('period') or 'Period n/a'} | {d['id'][:8]}": d["id"] for d in docs}
    pending_doc_id = st.session_state.get("pending_active_doc_id")
    if pending_doc_id and pending_doc_id in labels.values():
        st.session_state["active_doc_select"] = next(
            label for label, doc_id in labels.items() if doc_id == pending_doc_id
        )
        del st.session_state["pending_active_doc_id"]
    selected_label = st.sidebar.selectbox("ACTIVE DOCUMENT", list(labels), key="active_doc_select")
    active_id = labels[selected_label]
else:
    active_id = None

# ---------- Overview ----------
if page == "Overview":
    st.markdown('''<div class="hero"><div class="eyebrow" style="color:#a9c0ff">YOUR FINANCIAL COMMAND CENTRE</div><h2>Make every report more meaningful.</h2><p>Upload financial statements, validate extracted facts and turn trusted data into clear business intelligence.</p></div>''', unsafe_allow_html=True)
    processed = sum(x.get("status") == "processed" for x in docs)
    entities = len(set(x.get("entity") for x in docs if x.get("entity")))
    periods = len(set(x.get("period") for x in docs if x.get("period")))
    cols = st.columns(4)
    with cols[0]: metric_card("TOTAL DOCUMENTS", f"{len(docs):,}", "Reports in your workspace")
    with cols[1]: metric_card("PROCESSED", f"{processed:,}", "Successfully processed")
    with cols[2]: metric_card("ENTITIES", f"{entities:,}", "Unique companies")
    with cols[3]: metric_card("REPORTING PERIODS", f"{periods:,}", "Periods represented")
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    section("Recent documents", "YOUR DOCUMENT LIBRARY")
    if docs:
        display = pd.DataFrame(docs)
        preferred = [c for c in ["filename", "entity", "period", "status", "created_at"] if c in display.columns]
        st.dataframe(display[preferred] if preferred else display, use_container_width=True, hide_index=True)
    else:
        st.info("Your workspace is ready. Upload your first annual report to begin extracting financial insights.")
        if st.button("＋  Upload your first report", type="primary"):
            st.session_state["quick_nav"] = "Upload & Process"
            st.rerun()
    section_end()
    st.caption("Review all automatically extracted financial values before using them in ratios, KPIs or comparisons.")

# ---------- Upload ----------
elif page == "Upload & Process":
    page_header("Upload & process", "Bring your financial documents into one intelligent workspace.", "DOCUMENT INGESTION")
    section("Add a financial document", "SUPPORTED FORMATS · PDF AND DOCX")
    with st.form("upload_form"):
        file = st.file_uploader("Choose a financial report", type=["pdf", "docx"], help="Upload an annual report, balance sheet, income statement or cash flow statement.")
        x, y = st.columns(2)
        entity = x.text_input("Company / Entity", placeholder="e.g. Example Industries Ltd.")
        period = y.text_input("Reporting period", placeholder="e.g. FY 2025-26")
        currency = x.text_input("Currency", value="INR")
        dtype = y.selectbox("Document type", ["Annual report", "Balance sheet", "Income statement", "Cash flow statement", "Research report", "Other"])
        submit = st.form_submit_button("↑  Upload and extract", type="primary", use_container_width=True)
    if submit:
        if not file:
            st.warning("Please choose a PDF or DOCX file first.")
        else:
            with st.spinner("Extracting pages, tables and financial facts..."):
                result = post("/api/v1/documents", files={"file": (file.name, file.getvalue(), file.type)}, data={"entity": entity, "period": period, "currency": currency, "doc_type": dtype})
            if result:
                st.success("Document processed. Review the extracted values before analysis.")
                st.json(result)
                st.session_state["pending_active_doc_id"] = result["id"]
    section_end()

# ---------- Extraction review ----------
elif page == "Extraction Review":
    page_header("Extraction review", "Validate extracted values against the original document before analysis.", "DATA VERIFICATION")
    if active_id:
        facts = get(f"/api/v1/documents/{active_id}/facts") or []
        if facts:
            st.info("Verify the source label, amount, reporting period and page citation. Correct values before marking them reviewed.")
            df = pd.DataFrame(facts)
            cols = ["metric_code", "raw_label", "raw_value", "normalized_value", "currency", "period", "source_locator", "confidence", "review_status"]
            st.dataframe(df[[c for c in cols if c in df.columns]], use_container_width=True, hide_index=True)
            options = {
                f"{f['metric_code']} | {f['raw_value']} | {f.get('period') or 'Period n/a'} | {f['id'][:8]}": f
                for f in facts
            }
            choice = st.selectbox("Select a financial fact to review", list(options))
            fact = options[choice]
            with st.form("fact_review"):
                new_label = st.text_input("Source label", fact["raw_label"])
                new_value = st.number_input("Verified numeric value", value=float(fact["normalized_value"]), format="%.4f")
                ok = st.form_submit_button("Save correction and mark reviewed", type="primary")
            if ok:
                r = patch(f"/api/v1/facts/{fact['id']}", json={"raw_label": new_label, "normalized_value": new_value})
                if r: st.success("Fact updated. Refresh this page to see the latest review status.")
        else:
            st.warning("No matching financial line items were detected. Inspect the source pages and table extraction below.")
        tables = get(f"/api/v1/documents/{active_id}/tables")
        section("Extracted tables", "SOURCE DOCUMENT DATA")
        if tables is not None:
            if not isinstance(tables, list):
                st.error("Could not display extracted tables: the backend returned an invalid response.")
            else:
                with st.container(key="extraction-review-tables"):
                    displayed_tables = 0
                    invalid_tables = False
                    for index, table in enumerate(tables, start=1):
                        if not isinstance(table, dict):
                            st.error(f"Could not display extracted table {index}: the backend returned invalid table data.")
                            invalid_tables = True
                            continue
                        table_frame = dataframe_from_extracted_table(table)
                        if table_frame is None:
                            continue
                        displayed_tables += 1
                        page_no = table.get("page_no", "Unknown")
                        table_no = table.get("table_no", index)
                        with st.expander(f"Page {page_no} · Table {table_no}"):
                            st.dataframe(table_frame, use_container_width=True, hide_index=True)
                    if not displayed_tables and not invalid_tables:
                        st.info("No tables were detected in this document.")
        section_end()
    else:
        st.info("Upload a document first, then select it from Active Document in the sidebar.")

# ---------- Financial analysis ----------
elif page == "Financial Analysis":
    page_header("Financial analysis", "Explore verified financial metrics, ratios and performance indicators.", "ANALYTICS")
    if active_id:
        dashboard = get(f"/api/v1/dashboard/{active_id}")
        if dashboard is not None:
            if dashboard["status"] == "awaiting_review":
                st.warning(dashboard["status_message"])
            elif dashboard["status"] == "no_data":
                st.info(dashboard["status_message"])
            else:
                st.success(dashboard["status_message"])

            metrics = [
                ("Revenue", "revenue"),
                ("Net profit", "net_profit"),
                ("Total assets", "total_assets"),
                ("Total liabilities", "total_liabilities"),
                ("Borrowings", "total_borrowings"),
                ("Operating cash flow", "operating_cash_flow"),
            ]
            status_notes = {
                "verified": "Verified value",
                "awaiting_review": "Awaiting review",
                "not_extracted": "Not found in document",
                "ambiguous": "Resolve multiple approvals",
                "incompatible_periods": "Check periods and units",
            }
            cols = st.columns(3)
            for i, (label, key) in enumerate(metrics):
                with cols[i % 3]:
                    value = dashboard["kpis"].get(key)
                    display_value = f"{value:,.2f}" if value is not None else "—"
                    note = status_notes.get(dashboard["kpi_status"].get(key), "Not available")
                    metric_card(label.upper(), display_value, note)

            section("Financial ratios", "PERFORMANCE INDICATORS")
            rc = st.columns(3)
            ratio_labels = [
                ("Current Ratio", "current_ratio"),
                ("Debt-to-Equity", "debt_to_equity"),
                ("Gross Margin", "gross_margin_percent"),
            ]
            ratio_status_notes = {
                "awaiting_review": "Awaiting review of required values.",
                "incompatible_periods": "Input periods, currencies or scales do not match.",
                "not_available": "Required verified inputs are missing.",
            }
            for i, (label, key) in enumerate(ratio_labels):
                value = dashboard["ratios"].get(key)
                display_value = (
                    f"{value:,.2f}%" if key == "gross_margin_percent" and value is not None
                    else f"{value:,.2f}" if value is not None
                    else "N/A"
                )
                with rc[i % 3]:
                    st.metric(label, display_value)
                    ratio_status = dashboard["ratio_status"].get(key)
                    if ratio_status != "calculated":
                        st.caption(ratio_status_notes.get(ratio_status, "Not available"))
            with st.expander("View formulas and assumptions"):
                st.json(dashboard["ratio_formulas"])
                st.caption(dashboard["notice"])
            section_end()
            reviewed = dashboard["reviewed_facts"]
            if reviewed:
                chart = pd.DataFrame([{"Metric": f["metric_code"].replace("_", " ").title(), "Value": f["normalized_value"]} for f in reviewed])
                section("Verified financial values", "DATA VISUALISATION")
                fig = px.bar(chart, x="Metric", y="Value", color_discrete_sequence=["#315efb"])
                fig.update_layout(paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=10,r=10,t=20,b=10), font=dict(family="DM Sans",color="#63728a"), xaxis_title=None, yaxis_title=None)
                fig.update_xaxes(showgrid=False)
                fig.update_yaxes(gridcolor="#edf1f6", zeroline=False)
                st.plotly_chart(fig, use_container_width=True)
                section_end()
            st.caption("Dashboard values and ratios use reviewed facts only. Verify unit scale and currency consistency.")
    else:
        st.info("Upload a document first, then select it from Active Document in the sidebar.")

# ---------- Period comparison ----------
elif page == "Period Comparison":
    page_header("Period comparison", "Compare reviewed financial facts across multiple reporting periods.", "TREND ANALYSIS")
    if len(docs) >= 2:
        opts = {f"{d['filename']} | {d.get('period') or 'Period n/a'}": d["id"] for d in docs}
        chosen = st.multiselect("Select at least two documents", list(opts), default=list(opts)[:2])
        if st.button("⇄  Compare reviewed facts", type="primary", disabled=len(chosen) < 2):
            r = post("/api/v1/compare", json={"document_ids": [opts[x] for x in chosen]})
            if r:
                rows = []
                for comp in r["comparisons"]:
                    for f in comp["facts"]:
                        rows.append({"Document": comp["filename"], "Period": comp["period"], "Metric": f["metric_code"], "Value": f["normalized_value"], "Currency": f["currency"]})
                if rows:
                    df = pd.DataFrame(rows)
                    section("Comparison results", "REVIEWED FINANCIAL DATA")
                    st.dataframe(df, use_container_width=True, hide_index=True)
                    fig = px.line(df, x="Period", y="Value", color="Metric", markers=True)
                    fig.update_layout(paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=10,r=10,t=20,b=10), font=dict(family="DM Sans",color="#63728a"))
                    st.plotly_chart(fig, use_container_width=True)
                    section_end()
                else:
                    st.warning("No reviewed facts found for the selected documents.")
                st.caption(r["notice"])
    else:
        st.info("Upload at least two reports to unlock period comparison.")

# ---------- Document assistant ----------
elif page == "Document Assistant":
    page_header("Document assistant", "Find evidence and answers directly from your selected financial report.", "EVIDENCE SEARCH")
    if active_id:
        section("Ask your document", "SOURCE-GROUNDED QUESTIONS")
        q = st.text_input("Your question", placeholder="What does the report state about revenue?")
        if st.button("⌕  Find evidence", type="primary") and q:
            r = post("/api/v1/ask", json={"document_id": active_id, "question": q})
            if r:
                with st.container(key="document-assistant-response"):
                    st.markdown("**Answer**")
                    st.write(r["answer"])
                    st.markdown("**Supporting evidence**")
                    for e in r["evidence"]:
                        with st.expander(e["citation"]):
                            st.write(e["text"])
                st.caption("This build retrieves evidence passages; full LLM-based RAG answer generation is not included in this phase.")
        section_end()
    else:
        st.info("Upload a document first, then select it from Active Document in the sidebar.")

# ---------- Audit ----------
elif page == "Blockchain Audit":
    page_header("Blockchain audit", "Review the tamper-evident history of document and data events.", "TRUST & TRACEABILITY")
    r = get("/api/v1/audit")
    if r:
        valid = r["chain_valid"]
        c1, c2 = st.columns([1, 2])
        with c1:
            st.markdown(f'<div class="metric-card"><div class="metric-label">HASH-CHAIN INTEGRITY</div><div class="metric-value" style="color:{"#15966b" if valid else "#d14d59"}">{"VALID" if valid else "INVALID"}</div><div class="metric-note">Audit verification status</div></div>', unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="section-card" style="height:100%"><div class="section-kicker">LEDGER STATUS</div><div class="section-heading">Audit trail verification</div>', unsafe_allow_html=True)
            st.write(r["note"])
            st.markdown('</div>', unsafe_allow_html=True)
        section("Audit ledger entries", "CHRONOLOGICAL RECORD")
        if r["blocks"]:
            st.dataframe(pd.DataFrame(r["blocks"]), use_container_width=True, hide_index=True)
        else:
            st.info("No audit events have been recorded yet.")
        section_end()
