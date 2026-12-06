"""
Sector Rotation Dynamics.

A benchmark-centred view of sector Performance, Velocity, and Acceleration.
Left pane: settings. Middle pane: the landscape. Right pane: the selection.
"""
import streamlit as st
import pandas as pd
import sys
import os
from pathlib import Path
from dotenv import load_dotenv
import warnings
import logging

# Suppress all Streamlit warnings about Session State API
# This prevents warning messages from appearing in the UI
warnings.filterwarnings("ignore", message=".*Session State API.*", category=UserWarning)
warnings.filterwarnings("ignore", message=".*was created with a default value but also had its value set via the Session State API.*", category=UserWarning)
warnings.filterwarnings("ignore", message=".*created with a default value but also had its value set via the Session State API.*", category=UserWarning)
warnings.filterwarnings("ignore", message=".*default value but also had its value set.*", category=UserWarning)
warnings.filterwarnings("ignore", message=".*The widget with key.*was created with a default value but also had its value set via the Session State API.*", category=UserWarning)

# Suppress Streamlit session state logging
logging.getLogger("streamlit.runtime.state.session_state").setLevel(logging.ERROR)
logging.getLogger("streamlit.runtime.state").setLevel(logging.ERROR)
# Suppress all UserWarnings (Streamlit uses these for widget warnings)
warnings.filterwarnings("ignore", category=UserWarning)

# Project .env wins over stale shell/User env (e.g. old PF_S3_BUCKET=docs.cas.repo).
load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from loaders.AngelOneLoader import AngelOneLoader
from sectors import BENCHMARKS, DEFAULT_BENCHMARK, SECTORS, SUB_SECTORS
from token_fetcher import get_token_from_symbol
from scrip_master_search import search_indices, search_stocks, search_etfs, get_item_by_symbol, get_stocks, get_etfs, get_indices

# Custom CSS to remove top margin and make UI compact
st.markdown("""
    <style>
        .main .block-container {
            padding-top: 0.5rem;
            padding-bottom: 1rem;
        }
        h3 {
            font-size: 1.2rem;
            margin-bottom: 0.3rem;
            margin-top: 0;
        }
    </style>
    """, unsafe_allow_html=True)

# Default price provider ("angel" or "kite"). The selector can override
# this at runtime; the chosen value is kept in st.session_state["data_provider"].
DATA_PROVIDER_DEFAULT = os.getenv("DATA_PROVIDER", "angel").strip().lower()
if DATA_PROVIDER_DEFAULT not in ("angel", "kite"):
    DATA_PROVIDER_DEFAULT = "angel"

# Load API credentials from environment variables
API_CONFIG = {
    "API_KEY": os.getenv("API_KEY", ""),
    "CLIENT_ID": os.getenv("CLIENT_ID", ""),
    "PASSWORD": os.getenv("PASSWORD", ""),
    "TOTP_TOKEN": os.getenv("TOTP_TOKEN", ""),
    "EXCHANGE": os.getenv("EXCHANGE", "NSE")
}

# Zerodha Kite Connect credentials, used when the data provider is Kite.
KITE_CONFIG = {
    "KITE_API_KEY": os.getenv("KITE_API_KEY", ""),
    "KITE_ACCESS_TOKEN": os.getenv("KITE_ACCESS_TOKEN", ""),
    "EXCHANGE": os.getenv("EXCHANGE", "NSE")
}

# Require credentials for the selected price provider.
DATA_PROVIDER = st.session_state.get("data_provider", DATA_PROVIDER_DEFAULT)
if DATA_PROVIDER == "kite":
    if not all([KITE_CONFIG["KITE_API_KEY"], KITE_CONFIG["KITE_ACCESS_TOKEN"]]):
        st.error("⚠️ Missing Kite credentials! Set KITE_API_KEY and KITE_ACCESS_TOKEN in your .env file. "
                 "Run `python kite_login.py` to generate a fresh access token. See .env.example for reference.")
        st.stop()
elif not all([API_CONFIG["API_KEY"], API_CONFIG["CLIENT_ID"], API_CONFIG["PASSWORD"], API_CONFIG["TOTP_TOKEN"]]):
    st.error("⚠️ Missing API credentials! Please create a .env file with your AngelOne API credentials. See .env.example for reference.")
    st.stop()

# Page configuration
st.set_page_config(
    page_title="Sector Rotation Dynamics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Major indices to initialize on first load. These are the Angel scrip symbols
# (instrument type AMXIDX). Nifty 50 and Nifty 500 stay out: they are benchmarks.
MAJOR_INDICES = [
    "Nifty Bank",
    "Nifty Pvt Bank",
    "Nifty PSU Bank",
    "Nifty Fin Service",
    "Nifty IT",
    "Nifty Pharma",
    "Nifty FMCG",
    "Nifty Consumption",
    "Nifty Auto",
    "Nifty Metal",
    "Nifty Energy",
    "Nifty Realty",
    "Nifty Infra",
    "Nifty Media",
    "Nifty Serv Sector",
    "Nifty Commodities",
    "Nifty PSE",
    "Nifty CPSE",
]

# Default stocks to show when Stock tab is selected
DEFAULT_STOCKS = [
    "RELIANCE-EQ",
    "TCS-EQ",
    "HDFCBANK-EQ",
    "INFY-EQ",
    "ICICIBANK-EQ",
    "HINDUNILVR-EQ"
]

# Default ETFs when the ETF tab is opened with nothing selected.
# One liquid fund for each major sector that has an NSE ETF.
DEFAULT_ETFS = [
    "BANKBEES-EQ",
    "PSUBNKBEES-EQ",
    "PVTBANIETF-EQ",
    "FINIETF-EQ",
    "ITBEES-EQ",
    "PHARMABEES-EQ",
    "HEALTHIETF-EQ",
    "AUTOBEES-EQ",
    "FMCGIETF-EQ",
    "CONSUMBEES-EQ",
    "METALIETF-EQ",
    "OILIETF-EQ",
    "INFRABEES-EQ",
    "COMMOIETF-EQ",
    "MANUFGBEES-EQ",
    "GOLDBEES-EQ",
    "JUNIORBEES-EQ",
]

# Initialize session state
if 'loader' not in st.session_state:
    st.session_state.loader = None
if 'token_cache' not in st.session_state:
    st.session_state.token_cache = {}
if 'selected_indices' not in st.session_state:
    st.session_state.selected_indices = []
if 'selected_stocks' not in st.session_state:
    st.session_state.selected_stocks = []
if 'selected_etfs' not in st.session_state:
    st.session_state.selected_etfs = []
if 'active_tab' not in st.session_state:
    st.session_state.active_tab = "Index"
if 'is_initialized' not in st.session_state:
    st.session_state.is_initialized = False
if 'chart_cache_key' not in st.session_state:
    st.session_state.chart_cache_key = None
if 'cached_chart' not in st.session_state:
    st.session_state.cached_chart = None
if 'cached_items_data' not in st.session_state:
    st.session_state.cached_items_data = None
if 'cached_calculator' not in st.session_state:
    st.session_state.cached_calculator = None
if 'animation_date_index' not in st.session_state:
    st.session_state.animation_date_index = None
if 'is_animating' not in st.session_state:
    st.session_state.is_animating = False
if 'available_dates' not in st.session_state:
    st.session_state.available_dates = []
# Per-tab animation state
if 'use_animation_index' not in st.session_state:
    st.session_state.use_animation_index = False
if 'use_animation_stock' not in st.session_state:
    st.session_state.use_animation_stock = False
if 'use_animation_etf' not in st.session_state:
    st.session_state.use_animation_etf = False


def _drop_widget_entry(widget_key: str, symbol: str) -> None:
    """Drop one label from a multiselect before that widget is created again."""
    chosen = st.session_state.get(widget_key)
    if not isinstance(chosen, list):
        return
    marker = f"({symbol})"
    st.session_state[widget_key] = [entry for entry in chosen if not str(entry).endswith(marker)]


def _forget_selected(collection_key: str, symbol: str, *widget_keys: str) -> None:
    """Remove a name from the selection and from the controls that would put it back."""
    items = st.session_state.get(collection_key, [])
    st.session_state[collection_key] = [item for item in items if item.get("symbol") != symbol]
    st.session_state[f"{collection_key}_customized"] = True
    for widget_key in widget_keys:
        _drop_widget_entry(widget_key, symbol)
    st.session_state.pop("sector_rotation_scene_cache", None)
    st.session_state.chart_cache_key = None


def initialize_default_items():
    """Initialize default items based on active tab"""
    active_tab = st.session_state.get('active_tab', 'Index')
    
    # Set default timeframe to weekly on first load
    if 'timeframe' not in st.session_state:
        st.session_state.timeframe = 'weekly'
    
    # Initialize indices if Index tab is active and no indices selected.
    # Once the user has edited the list, an empty selection stays empty.
    if (
        active_tab == "Index"
        and not st.session_state.selected_indices
        and not st.session_state.get("selected_indices_customized")
    ):
        try:
            all_indices = get_indices()
            major_indices_dict = {}
            
            for idx in all_indices:
                # Skip NIFTY 50 and NIFTY (exact matches)
                if idx['symbol'].upper() in ['NIFTY 50', 'NIFTY', 'NIFTY50', 'NIFTY 500', 'NIFTY500'] or idx['name'].upper() in ['NIFTY 50', 'NIFTY', 'NIFTY50', 'NIFTY 500', 'NIFTY500']:
                    continue
                
                # Match by symbol first
                if idx['symbol'] in MAJOR_INDICES:
                    major_indices_dict[idx['symbol']] = idx
                else:
                    # Try to match by name (use word boundaries to avoid partial matches)
                    idx_name_upper = idx['name'].upper()
                    idx_symbol_upper = idx['symbol'].upper()
                    
                    for major in MAJOR_INDICES:
                        major_upper = major.upper()
                        # Exact symbol match
                        if idx_symbol_upper == major_upper:
                            if major not in major_indices_dict:
                                major_indices_dict[major] = idx
                                break
                        # Check if name matches exactly or as a complete word (not substring)
                        elif (idx_name_upper == major_upper or 
                              idx_name_upper.replace(' ', '') == major_upper.replace(' ', '') or
                              # Match as complete word (not substring) - e.g., "NIFTY IT" matches "NIFTY IT" but not "NIFTY 50"
                              (major_upper in idx_name_upper and 
                               (idx_name_upper.startswith(major_upper + ' ') or 
                                idx_name_upper.endswith(' ' + major_upper) or
                                ' ' + major_upper + ' ' in idx_name_upper))):
                            if major not in major_indices_dict:
                                major_indices_dict[major] = idx
                                break
            
            # Add to selected indices
            for major_symbol in MAJOR_INDICES:
                if major_symbol in major_indices_dict:
                    idx_item = major_indices_dict[major_symbol]
                    if not any(x['symbol'] == idx_item['symbol'] for x in st.session_state.selected_indices):
                        st.session_state.selected_indices.append(idx_item)
        except Exception:
            pass
    
    # Initialize stocks if Stock tab is active and no stocks selected
    elif (
        active_tab == "Stock"
        and not st.session_state.selected_stocks
        and not st.session_state.get("selected_stocks_customized")
    ):
        try:
            all_stocks = get_stocks()
            for default_symbol in DEFAULT_STOCKS:
                # Find stock by symbol
                stock_item = next((s for s in all_stocks if s['symbol'] == default_symbol), None)
                if stock_item and not any(x['symbol'] == stock_item['symbol'] for x in st.session_state.selected_stocks):
                    st.session_state.selected_stocks.append(stock_item)
        except Exception:
            pass
    
    # Initialize ETFs if ETF tab is active and no ETFs selected
    elif (
        active_tab == "ETF"
        and not st.session_state.selected_etfs
        and not st.session_state.get("selected_etfs_customized")
    ):
        try:
            all_etfs = get_etfs()
            for default_symbol in DEFAULT_ETFS:
                # Find ETF by symbol
                etf_item = next((e for e in all_etfs if e['symbol'] == default_symbol), None)
                if etf_item and not any(x['symbol'] == etf_item['symbol'] for x in st.session_state.selected_etfs):
                    st.session_state.selected_etfs.append(etf_item)
        except Exception:
            pass


def initialize_api_loader():
    """Open the price loader for the selected provider, and retry a timeout."""
    if st.session_state.loader is not None:
        try:
            st.session_state.loader.close()
        except Exception:
            pass

    provider = st.session_state.get("data_provider", DATA_PROVIDER_DEFAULT)
    max_retries = 3
    retry_delay = 2

    for attempt in range(max_retries):
        try:
            if provider == "kite":
                from loaders.KiteLoader import KiteLoader

                loader = KiteLoader(
                    config=KITE_CONFIG,
                    tf=st.session_state.get("timeframe", "daily"),
                    period=st.session_state.get("period", 200),
                )
            else:
                loader = AngelOneLoader(
                    config=API_CONFIG,
                    tf=st.session_state.get("timeframe", "daily"),
                    period=st.session_state.get("period", 200),
                )
            return loader
        except Exception as exc:
            error_str = str(exc).lower()
            is_timeout = (
                "timeout" in error_str
                or "connection" in error_str
                or "max retries" in error_str
                or "connecttimeouterror" in error_str
            )
            if is_timeout and attempt < max_retries - 1:
                import time
                time.sleep(retry_delay * (attempt + 1))
                continue
            logger = logging.getLogger(__name__)
            if attempt == max_retries - 1:
                logger.warning(f"Failed to initialize the price loader after {max_retries} attempts: {exc}")
            elif not is_timeout:
                logger.error(f"Failed to initialize the price loader: {exc}")
            return None
    return None


def get_token(symbol):
    """Get the broker token for a symbol, using the cache when it is already known."""
    if symbol in st.session_state.token_cache:
        return st.session_state.token_cache[symbol]
    token = get_token_from_symbol(symbol)
    if token:
        st.session_state.token_cache[symbol] = token
    return token


def _naive_daily_index(series: pd.Series) -> pd.Series:
    """Align closes on calendar dates so a timezone cannot drop a selected name."""
    out = series.copy()
    idx = pd.to_datetime(out.index)
    tz = getattr(idx, "tz", None)
    if tz is not None:
        idx = idx.tz_convert("Asia/Kolkata").tz_localize(None)
    out.index = idx.normalize()
    out = out[~out.index.duplicated(keep="last")]
    return out.sort_index()


def get_stock_data(loader, symbol, token):
    """Fetch one close history. A missing history stays missing."""
    try:
        frame = loader.get(symbol, token)
        if frame is None or frame.empty:
            return None
        return frame
    except Exception as exc:
        logging.getLogger(__name__).error(f"Error fetching data for {symbol} (token: {token}): {exc}")
        return None


def _ensure_market_loader():
    """Reuse the price loader, and open a new one when the timeframe changed."""
    current = st.session_state.get("timeframe", "weekly")
    loader = st.session_state.loader
    if loader is None or getattr(loader, "tf", None) != current:
        if loader is not None:
            try:
                loader.close()
            except Exception:
                pass
        st.session_state.loader = initialize_api_loader()
    return st.session_state.loader


def _selected_items():
    active = st.session_state.get("active_tab", "Index")
    if active == "Index":
        rows = st.session_state.get("selected_indices", [])
    elif active == "Stock":
        rows = st.session_state.get("selected_stocks", [])
    else:
        rows = st.session_state.get("selected_etfs", [])
    items = []
    for row in rows:
        symbol = row.get("symbol")
        if not symbol:
            continue
        items.append((symbol, row.get("name") or symbol, row.get("token")))
    return items[:20]


def _price_book():
    """Closes for the current selection, using the same loader as the chart."""
    loader = _ensure_market_loader()
    if loader is None:
        st.warning("The data connection is not available, so the landscape cannot be built.")
        return None
    benchmark_name = st.session_state.get("benchmark_name", DEFAULT_BENCHMARK)
    benchmark_symbol = BENCHMARKS.get(benchmark_name, BENCHMARKS[DEFAULT_BENCHMARK])
    benchmark_token = get_token(benchmark_symbol)
    if not benchmark_token:
        st.warning(f"Benchmark {benchmark_symbol} has no token, so the landscape cannot be built.")
        return None
    benchmark_frame = get_stock_data(loader, benchmark_symbol, benchmark_token)
    if benchmark_frame is None or benchmark_frame.empty:
        st.warning(f"Benchmark {benchmark_symbol} price history was not returned.")
        return None
    benchmark = _naive_daily_index(benchmark_frame["Close"])
    prices = {}
    names = {}
    omitted = []
    for symbol, name, token in _selected_items():
        if not token or str(token).strip() == "" or str(token).lower() == "none":
            token = get_token(symbol)
        if not token:
            omitted.append(name)
            continue
        frame = get_stock_data(loader, symbol, token)
        if frame is None or frame.empty:
            omitted.append(name)
            continue
        prices[symbol] = _naive_daily_index(frame["Close"])
        names[symbol] = name
    return prices, benchmark, names, benchmark_name, omitted


def _render_sector_rotation_dynamics(chart_slot):
    """Draw the landscape from the settings in the left pane."""
    active = st.session_state.get("active_tab", "Index")
    selected_rows = (
        st.session_state.get("selected_indices", [])
        if active == "Index"
        else st.session_state.get("selected_stocks", [])
        if active == "Stock"
        else st.session_state.get("selected_etfs", [])
    )
    if len(selected_rows) > 20:
        st.info("The landscape shows the first 20 selected names.")
    book = _price_book()
    if book is None:
        return
    prices, benchmark, names, benchmark_name, omitted = book
    if omitted:
        st.warning("Not drawn: " + ", ".join(omitted))
    if not prices:
        chart_slot.info("Select at least one index, stock, or ETF.")
        return
    from sector_rotation_dynamics.dashboard import render_sector_rotation_view

    render_sector_rotation_view(
        prices,
        benchmark,
        names,
        benchmark_name,
        timeframe=st.session_state.get("timeframe", "weekly"),
        ema_roc_span=int(st.session_state.get("ema_roc_span", 14)),
        roc_shift=int(st.session_state.get("roc_shift", 10)),
        chart_slot=chart_slot,
        tail_count=int(st.session_state.get("tail_count", 8)),
    )


def render_dashboard():
    # Fill the default names before the selection control is created, so an empty
    # control does not wipe those names and then have them added back.
    initialize_default_items()

    if st.session_state.pop("pending_refresh", False):
        st.session_state.chart_cache_key = None
        st.session_state.cached_chart = None
        st.session_state.cached_items_data = None
        st.session_state.cached_calculator = None
        _at = st.session_state.get("active_tab", "Index")
        _pk = f"precomputed_charts_{str(_at).lower()}"
        if _pk in st.session_state:
            del st.session_state[_pk]
        st.session_state.animation_date_index = None
        st.session_state.is_animating = False

    # On very first load, ensure no stale cache is used and chart renders for defaults
    # Don't set is_initialized here - set it AFTER chart is generated to ensure first load detection works
    if not st.session_state.get("is_initialized", False):
        st.session_state.chart_cache_key = None
        st.session_state.cached_chart = None
        st.session_state.cached_items_data = None
        st.session_state.cached_calculator = None

    # The landscape opens the price loader when it first needs history.
    
    # Three-column layout
    col_left, col_middle, col_right = st.columns([1.7, 5.6, 1.7])
    
    # LEFT PANE - Chart Settings
    with col_left:
        # Large heading for left pane
        st.markdown("<h1 style='font-size: 1.8em; margin-top: 0; margin-bottom: 0.8em; font-weight: bold;'>Sector Rotation Dynamics</h1>", unsafe_allow_html=True)
        
        st.markdown("<h4 style='font-size: 1.05em; margin-bottom: 0.3em;'>⚙️ Chart Settings</h4>", unsafe_allow_html=True)

        # Data Provider Selection (AngelOne / Zerodha Kite)
        provider_labels = {"angel": "AngelOne", "kite": "Zerodha Kite"}
        provider_options = ["angel", "kite"]
        provider_default_index = provider_options.index(
            st.session_state.get("data_provider", DATA_PROVIDER_DEFAULT)
        )
        selected_provider = st.selectbox(
            "Data Provider",
            provider_options,
            index=provider_default_index,
            format_func=lambda p: provider_labels.get(p, p),
            key="data_provider_select"
        )
        previous_provider = st.session_state.get("data_provider")
        st.session_state.data_provider = selected_provider
        # When the provider changes, drop the loader so it is re-created and
        # clear any cached chart computed against the old provider's data.
        if previous_provider is not None and previous_provider != selected_provider:
            st.session_state.loader = None
            st.session_state.chart_cache_key = None
            st.session_state.cached_chart = None
            st.session_state.cached_items_data = None
            st.session_state.cached_calculator = None
        if selected_provider == "kite" and not all(
            [KITE_CONFIG["KITE_API_KEY"], KITE_CONFIG["KITE_ACCESS_TOKEN"]]
        ):
            st.error(
                "Missing Kite credentials. Set KITE_API_KEY and KITE_ACCESS_TOKEN in .env. "
                "Run `python kite_login.py` to generate a fresh access token."
            )
        elif selected_provider == "kite":
            try:
                import kiteconnect  # noqa: F401
            except ImportError:
                st.error(
                    "The kiteconnect package is not installed. "
                    "Install it with: pip install kiteconnect"
                )

        # Benchmark Selection. NIFTY 500 is the default; a later choice is kept.
        if (
            not st.session_state.get("benchmark_defaulted_nifty500")
            or st.session_state.get("benchmark_name") not in BENCHMARKS
        ):
            st.session_state["benchmark_name"] = DEFAULT_BENCHMARK
            st.session_state["benchmark_defaulted_nifty500"] = True
        benchmark_options = list(BENCHMARKS.keys())
        benchmark_name = st.selectbox(
            "Benchmark",
            benchmark_options,
            key="benchmark_name"
        )
        
        # Chart Settings
        timeframe_display = st.selectbox(
            "Timeframe",
            ["Daily", "Weekly", "Monthly"],
            index=1,  # Default to Weekly
            key="timeframe_display"
        )
        # Convert display value to lowercase for internal use and store in session_state
        timeframe = timeframe_display.lower() if timeframe_display else "weekly"
        previous_timeframe = st.session_state.get('previous_timeframe')
        st.session_state.timeframe = timeframe
        
        # Store timeframe change status before updating previous_timeframe
        timeframe_changed_flag = previous_timeframe is not None and previous_timeframe != timeframe
        st.session_state.timeframe_changed = timeframe_changed_flag
        
        # Clear loader when timeframe changes
        if timeframe_changed_flag:
            st.session_state.loader = None
            st.session_state.previous_timeframe = timeframe
        
        # Trail length is a display choice. The index spans follow the timeframe.
        tail_count = st.slider(
            "Tail Count",
            min_value=2,
            max_value=10,
            value=st.session_state.get("tail_count", 8),
            step=1,
            key="tail_count",
            help="How many completed readings the trail draws, ending at the current date.",
        )

        st.markdown("<h4 style='font-size: 1.05em; margin-bottom: 0.3em;'>Data Settings</h4>", unsafe_allow_html=True)

        timeframe_changed = st.session_state.get("timeframe_changed", False)
        default_ema_roc_span = 14
        if timeframe == "daily":
            default_roc_shift = 20
        elif timeframe == "monthly":
            default_roc_shift = 3
        else:
            default_roc_shift = 10
        if timeframe_changed or "ema_roc_span" not in st.session_state:
            st.session_state.ema_roc_span = default_ema_roc_span
        if timeframe_changed or "roc_shift" not in st.session_state:
            st.session_state.roc_shift = default_roc_shift
        st.session_state.timeframe_changed = False

        ema_roc_span = st.slider(
            "EMA Window Period (m)",
            min_value=5,
            max_value=52,
            value=st.session_state.get("ema_roc_span", default_ema_roc_span),
            step=1,
            key="ema_roc_span",
            help="Smoothing span for the price ratio and for the change in the Performance Index.",
        )
        roc_shift = st.slider(
            "ROC Shift Period (k)",
            min_value=5,
            max_value=52,
            value=st.session_state.get("roc_shift", default_roc_shift),
            step=1,
            key="roc_shift",
            help="How many bars back the Performance Index is compared when the Velocity Index is calculated.",
        )

    # MIDDLE PANE - Sector Rotation Dynamics
    with col_middle:
        chart_slot = st.empty()
        initialize_default_items()
        _render_sector_rotation_dynamics(chart_slot)

    # RIGHT PANE - Selection Buttons and Lists
    with col_right:
        # Three buttons for Index, Stock, ETF (no header to save space)
        btn_col1, btn_col2, btn_col3 = st.columns(3)
        
        with btn_col1:
            btn_type = "primary" if st.session_state.active_tab == "Index" else "secondary"
            if st.button("Index", key="btn_index", width="stretch", type=btn_type):
                st.session_state.active_tab = "Index"
                st.rerun()
        
        with btn_col2:
            btn_type = "primary" if st.session_state.active_tab == "Stock" else "secondary"
            if st.button("Stock", key="btn_stock", width="stretch", type=btn_type):
                st.session_state.active_tab = "Stock"
                st.rerun()
        
        with btn_col3:
            btn_type = "primary" if st.session_state.active_tab == "ETF" else "secondary"
            if st.button("ETF", key="btn_etf", width="stretch", type=btn_type):
                st.session_state.active_tab = "ETF"
                # Force initialization of default ETFs before chart generation
                # This ensures ETFs are populated before chart is generated
                try:
                    if not st.session_state.selected_etfs:
                        all_etfs = get_etfs()
                        for default_symbol in DEFAULT_ETFS:
                            etf_item = next((e for e in all_etfs if e['symbol'] == default_symbol), None)
                            if etf_item and not any(x['symbol'] == etf_item['symbol'] for x in st.session_state.selected_etfs):
                                st.session_state.selected_etfs.append(etf_item)
                except Exception:
                    pass
                # Clear cache to force chart regeneration when switching to ETF tab
                st.session_state.chart_cache_key = None
                st.session_state.cached_chart = None
                st.session_state.cached_items_data = None
                st.session_state.cached_calculator = None
                st.rerun()
        
        # Search box and results based on active tab (removed divider to save space)
        if st.session_state.active_tab == "Index":
            # Search box for indices
            st.markdown("<h4 style='font-size: 1.0em; margin-bottom: 0.2em;'>Search Indices</h4>", unsafe_allow_html=True)
            search_query = st.text_input(
                "Search indices query",
                key="search_index",
                placeholder="e.g., Nifty Bank, Nifty IT, Nifty 50",
                label_visibility="collapsed",
            )
            
            if search_query and len(search_query.strip()) >= 1:
                # Search and filter indices
                try:
                    with st.spinner("Searching indices..."):
                        results = search_indices(search_query.strip(), limit=100)
                    
                    if results:
                        # Create options for multiselect
                        index_options = {f"{idx['name']} ({idx['symbol']})": idx for idx in results}
                        st.markdown("<h4 style='font-size: 1.0em; margin-bottom: 0.2em;'>Select Indices</h4>", unsafe_allow_html=True)
                        selected_index_keys = st.multiselect(
                            "Indices matching search",
                            options=list(index_options.keys()),
                            key="multiselect_indices_search",
                            label_visibility="collapsed",
                        )
                        
                        # Update selected indices
                        if selected_index_keys:
                            for key in selected_index_keys:
                                idx_item = index_options[key]
                                if not any(x['symbol'] == idx_item['symbol'] for x in st.session_state.selected_indices):
                                    st.session_state.selected_indices.append(idx_item)
                                    st.rerun()
                    else:
                        st.info("No indices found. Try a different search term (e.g., Nifty Bank, Nifty IT).")
                except Exception as e:
                    st.error(f"Error searching indices: {str(e)}")
            else:
                # Show all indices if no search query
                all_indices = get_indices()
                index_options = {f"{idx['name']} ({idx['symbol']})": idx for idx in all_indices}
                
                # Multi-select dropdown
                st.markdown("<h4 style='font-size: 1.0em; margin-bottom: 0.2em;'>Select Indices</h4>", unsafe_allow_html=True)
                selected_index_keys = st.multiselect(
                    "Select indices",
                    options=list(index_options.keys()),
                    default=[f"{idx['name']} ({idx['symbol']})" for idx in st.session_state.selected_indices 
                            if f"{idx['name']} ({idx['symbol']})" in index_options],
                    key="multiselect_indices",
                    label_visibility="collapsed",
                )
                
                # Update selected indices based on multiselect
                current_selected_symbols = {idx['symbol'] for idx in st.session_state.selected_indices}
                new_selected_symbols = {index_options[key]['symbol'] for key in selected_index_keys}
                
                # Check if selection changed
                selection_changed = False
                
                # Add new selections
                for key in selected_index_keys:
                    idx_item = index_options[key]
                    if idx_item['symbol'] not in current_selected_symbols:
                        st.session_state.selected_indices.append(idx_item)
                        selection_changed = True
                
                # Remove deselected items
                new_list = [
                    idx for idx in st.session_state.selected_indices 
                    if idx['symbol'] in new_selected_symbols
                ]
                if len(new_list) != len(st.session_state.selected_indices):
                    selection_changed = True
                    st.session_state.selected_indices_customized = True
                st.session_state.selected_indices = new_list
                if selection_changed:
                    st.session_state.pop("sector_rotation_scene_cache", None)
                
                if selection_changed:
                    st.rerun()
        
        elif st.session_state.active_tab == "Stock":
            search_query = st.text_input("Search Stocks", key="search_stock", placeholder="e.g., HDFCBANK, RELIANCE, TCS")
            
            # Tip text below Search Stocks
            st.info("💡 Enter a search term to find stocks")
            
            # Sector Selection Combo Box - always displayed, comes after tip text
            # Get all sectors and sub-sectors
            all_sectors = list(SECTORS.keys())
            all_sub_sectors = list(SUB_SECTORS.keys()) if SUB_SECTORS else []
            sector_options = sorted(all_sectors + all_sub_sectors)
            
            selected_sector = st.selectbox(
                "Select Sector",
                options=[""] + sector_options,
                key="sector_selectbox",
                format_func=lambda x: f"📁 {x}" if x else "Select a sector..."
            )
            
            # Search query handling with Select Stocks multiselect - comes after Select Sector
            if search_query and len(search_query.strip()) >= 1:  # Require at least 1 character
                try:
                    with st.spinner("Searching stocks..."):
                        # Search stocks with improved matching
                        results = search_stocks(search_query.strip(), limit=100)
                    
                    if results:
                        # Create options for multiselect
                        stock_options = {f"{stock['name']} ({stock['symbol']})": stock for stock in results}

                        # If there is only one match, pre-select it in the multiselect
                        options_list = list(stock_options.keys())
                        if len(options_list) == 1:
                            # Force session state so the new single result is shown as selected
                            # (otherwise Streamlit keeps the previous search's selection)
                            st.session_state["multiselect_stocks_search"] = options_list
                            default_selection = options_list
                        else:
                            default_selection = []

                        selected_stock_keys = st.multiselect(
                            "Select Stocks",
                            options=options_list,
                            default=default_selection,
                            key="multiselect_stocks_search"
                        )
                        
                        # Update selected stocks - add to existing list (don't clear)
                        # Silently add to Selected Items without showing additional UI elements
                        if selected_stock_keys:
                            stocks_added_from_search = False
                            for key in selected_stock_keys:
                                stock_item = stock_options[key]
                                if not any(x['symbol'] == stock_item['symbol'] for x in st.session_state.selected_stocks):
                                    st.session_state.selected_stocks.append(stock_item)
                                    stocks_added_from_search = True
                            
                            # Clear cache to force chart regeneration when stocks are added
                            if stocks_added_from_search:
                                st.session_state.chart_cache_key = None
                                st.session_state.cached_chart = None
                                st.session_state.cached_items_data = None
                                st.session_state.cached_calculator = None
                                # Clear precomputed charts cache
                                active_tab_for_search = st.session_state.get('active_tab', 'Stock')
                                precomputed_charts_key = f"precomputed_charts_{active_tab_for_search.lower()}"
                                if precomputed_charts_key in st.session_state:
                                    del st.session_state[precomputed_charts_key]
                                st.rerun()
                    else:
                        # Provide helpful message and try to diagnose
                        st.warning(f"No stocks found for '{search_query}'")
                        
                        # Try to check if scrip master is loading and show sample stocks
                        try:
                            from scrip_master_search import fetch_scrip_master, get_stocks
                            scrip_data = fetch_scrip_master()
                            if scrip_data is None:
                                st.error("⚠️ Unable to load stock data. Please check your internet connection.")
                            else:
                                # Count total stocks
                                nse_stocks = [x for x in scrip_data if x.get('exch_seg') == 'NSE' and x.get('instrumenttype') == 'EQ' and x.get('symbol', '').endswith('-EQ')]
                                st.info(f"💡 Database has {len(nse_stocks)} stocks available.")
                                
                                # Show some sample stocks to help user
                                all_stocks = get_stocks()
                                if all_stocks:
                                    st.write("**Sample stocks in database:**")
                                    sample_stocks = all_stocks[:10]  # Show first 10
                                    for stock in sample_stocks:
                                        st.write(f"- {stock['name']} ({stock['symbol']})")
                                
                                st.markdown("""
                                **Try searching by:**
                                - **Symbol**: HDFCBANK, TCS, RELIANCE, INFY, ICICIBANK
                                - **Name**: HDFC Bank, Tata Consultancy, Reliance Industries  
                                - **Partial match**: HDFC, TATA, REL, INF
                                """)
                        except Exception as e:
                            st.error(f"Error checking stock database: {str(e)}")
                            import traceback
                            st.code(traceback.format_exc())
                except Exception as e:
                    st.error(f"Error searching stocks: {str(e)}")
                    import traceback
                    st.code(traceback.format_exc())
            elif search_query and len(search_query.strip()) == 0:
                st.info("Please enter a search term.")
            
            # Handle sector selection - selected_sector is already defined above (always displayed)
            if selected_sector and selected_sector != "":
                # Check if this sector was just processed to avoid duplicate processing
                last_processed_sector = st.session_state.get('last_processed_sector', None)
                if selected_sector != last_processed_sector:
                    with st.spinner(f"Adding stocks from {selected_sector}..."):
                        # Clear existing stocks first when a sector is selected
                        st.session_state.selected_stocks = []
                        
                        stocks_added = 0
                        sector_symbols = []
                        
                        # Check if it's a main sector or sub-sector
                        if selected_sector in SECTORS:
                            sector_symbols = SECTORS[selected_sector]
                        elif SUB_SECTORS and selected_sector in SUB_SECTORS:
                            sector_symbols = SUB_SECTORS[selected_sector]
                        
                        # Add stocks from the sector - create stock items directly from symbols
                        for symbol in sector_symbols:
                            # Try to get stock info from scrip master first
                            # Try with original symbol format first (with -EQ if present)
                            stock_item = get_item_by_symbol(symbol)
                            
                            # If not found with original format, try without -EQ suffix
                            if not stock_item and symbol.endswith('-EQ'):
                                symbol_clean = symbol.replace('-EQ', '')
                                stock_item = get_item_by_symbol(symbol_clean)
                            
                            # If still not found, create a basic stock item from the symbol
                            if not stock_item:
                                # Try to get token using original symbol format first
                                token = get_token(symbol)
                                # If token not found, try without -EQ
                                if not token and symbol.endswith('-EQ'):
                                    symbol_clean = symbol.replace('-EQ', '')
                                    token = get_token(symbol_clean)
                                
                                # Use the original symbol format (with -EQ if it was there)
                                # This ensures it matches the scrip master format
                                stock_item = {
                                    'symbol': symbol,  # Keep original format (e.g., "HDFCBANK-EQ")
                                    'name': symbol.replace('-EQ', '').replace('-', ' ').title(),
                                    'exch_seg': 'NSE',
                                    'instrumenttype': 'EQ',
                                    'token': token if token else None
                                }
                            else:
                                # Ensure token exists in stock_item, fetch if missing
                                if 'token' not in stock_item or not stock_item.get('token'):
                                    # Try with the symbol from stock_item first, then original symbol
                                    token = get_token(stock_item.get('symbol', symbol))
                                    if not token:
                                        token = get_token(symbol)
                                    if token:
                                        stock_item['token'] = token
                            
                            # Add stock to selected stocks (no need to check duplicates since we cleared the list)
                            if stock_item:
                                st.session_state.selected_stocks.append(stock_item)
                                stocks_added += 1
                        
                        if stocks_added > 0:
                            st.success(f"✅ Added {stocks_added} stocks from {selected_sector}")
                            # Mark this sector as processed
                            st.session_state.last_processed_sector = selected_sector
                            # Clear cache to force chart regeneration
                            st.session_state.chart_cache_key = None
                            st.session_state.cached_chart = None
                            st.session_state.cached_items_data = None
                            st.session_state.cached_calculator = None
                            # Clear precomputed charts cache
                            active_tab_for_sector = st.session_state.get('active_tab', 'Stock')
                            precomputed_charts_key = f"precomputed_charts_{active_tab_for_sector.lower()}"
                            if precomputed_charts_key in st.session_state:
                                del st.session_state[precomputed_charts_key]
                            st.rerun()
                        else:
                            st.info(f"No stocks found for {selected_sector}")
                            st.session_state.last_processed_sector = selected_sector
                elif selected_sector == last_processed_sector:
                    # Sector was already processed, don't show message again
                    pass
        
        elif st.session_state.active_tab == "ETF":
            # Search box for ETFs
            search_query = st.text_input("Search ETFs", key="search_etf", placeholder="e.g., NIFTYBEES, GOLDBEES, BANKBEES")
            
            if search_query and len(search_query.strip()) >= 1:
                # Search and filter ETFs
                try:
                    with st.spinner("Searching ETFs..."):
                        results = search_etfs(search_query.strip(), limit=100)
                    
                    if results:
                        # Create options for multiselect
                        etf_options = {f"{etf['name']} ({etf['symbol']})": etf for etf in results}
                        selected_etf_keys = st.multiselect(
                            "Select ETFs",
                            options=list(etf_options.keys()),
                            key="multiselect_etfs_search"
                        )
                        
                        # Update selected ETFs
                        if selected_etf_keys:
                            for key in selected_etf_keys:
                                etf_item = etf_options[key]
                                if not any(x['symbol'] == etf_item['symbol'] for x in st.session_state.selected_etfs):
                                    st.session_state.selected_etfs.append(etf_item)
                                    st.rerun()
                    else:
                        st.info("No ETFs found. Try a different search term (e.g., NIFTYBEES, GOLDBEES, BANKBEES).")
                except Exception as e:
                    st.error(f"Error searching ETFs: {str(e)}")
            else:
                # Show all ETFs if no search query
                all_etfs = get_etfs()
                etf_options = {f"{etf['name']} ({etf['symbol']})": etf for etf in all_etfs}
                
                # Multi-select dropdown
                selected_etf_keys = st.multiselect(
                    "Select ETFs",
                    options=list(etf_options.keys()),
                    default=[f"{etf['name']} ({etf['symbol']})" for etf in st.session_state.selected_etfs 
                            if f"{etf['name']} ({etf['symbol']})" in etf_options],
                    key="multiselect_etfs"
                )
                
                # Update selected ETFs based on multiselect
                current_selected_symbols = {etf['symbol'] for etf in st.session_state.selected_etfs}
                new_selected_symbols = {etf_options[key]['symbol'] for key in selected_etf_keys}
                
                # Check if selection changed
                selection_changed = False
                
                # Add new selections
                for key in selected_etf_keys:
                    etf_item = etf_options[key]
                    if etf_item['symbol'] not in current_selected_symbols:
                        st.session_state.selected_etfs.append(etf_item)
                        selection_changed = True
                
                # Remove deselected items
                new_list = [
                    etf for etf in st.session_state.selected_etfs 
                    if etf['symbol'] in new_selected_symbols
                ]
                if len(new_list) != len(st.session_state.selected_etfs):
                    selection_changed = True
                    st.session_state.selected_etfs_customized = True
                st.session_state.selected_etfs = new_list
                if selection_changed:
                    st.session_state.pop("sector_rotation_scene_cache", None)
                
                if selection_changed:
                    st.rerun()
        
        # Display selected items (only for active tab) - scrollable container (removed divider to save space)
        st.markdown("<h4 style='font-size: 1.0em; margin-bottom: 0.3em;'>Selected Items</h4>", unsafe_allow_html=True)
        
        # Use Streamlit's native scrollable container with fixed height
        max_height = 300  # pixels
        
        if st.session_state.active_tab == "Index":
            if st.session_state.selected_indices:
                # Use Streamlit container with fixed height for scrolling
                with st.container(height=max_height, border=True):
                    for idx in st.session_state.selected_indices:
                        col_name, col_btn = st.columns([3, 1])
                        with col_name:
                            st.write(f"• {idx['name']} ({idx['symbol']})")
                        with col_btn:
                            st.button(
                                "❌",
                                key=f"rm_idx_{idx['symbol']}",
                                on_click=_forget_selected,
                                args=(
                                    "selected_indices",
                                    idx["symbol"],
                                    "multiselect_indices",
                                    "multiselect_indices_search",
                                ),
                            )
            else:
                st.info("No indices selected")
        
        elif st.session_state.active_tab == "Stock":
            if st.session_state.selected_stocks:
                # Use Streamlit container with fixed height for scrolling
                with st.container(height=max_height, border=True):
                    for stock in st.session_state.selected_stocks:
                        col_name, col_btn = st.columns([3, 1])
                        with col_name:
                            st.write(f"• {stock['name']} ({stock['symbol']})")
                        with col_btn:
                            st.button(
                                "❌",
                                key=f"rm_stock_{stock['symbol']}",
                                on_click=_forget_selected,
                                args=("selected_stocks", stock["symbol"], "multiselect_stocks_search"),
                            )
            else:
                st.info("No stocks selected")
        
        elif st.session_state.active_tab == "ETF":
            if st.session_state.selected_etfs:
                # Use Streamlit container with fixed height for scrolling
                with st.container(height=max_height, border=True):
                    for etf in st.session_state.selected_etfs:
                        col_name, col_btn = st.columns([3, 1])
                        with col_name:
                            st.write(f"• {etf['name']} ({etf['symbol']})")
                        with col_btn:
                            st.button(
                                "❌",
                                key=f"rm_etf_{etf['symbol']}",
                                on_click=_forget_selected,
                                args=("selected_etfs", etf["symbol"], "multiselect_etfs", "multiselect_etfs_search"),
                            )
            else:
                st.info("No ETFs selected")

        redraw_col_left, redraw_col_center, redraw_col_right = st.columns([1, 2, 1])
        with redraw_col_center:
            if st.button("Refresh", key="refresh_landscape"):
                st.session_state.pop("sector_rotation_scene_cache", None)
                st.session_state.chart_cache_key = None
                st.session_state.cached_chart = None
                st.session_state.cached_items_data = None
                st.session_state.cached_calculator = None

                # Clear any precomputed charts cache for the active tab
                active_tab_for_precompute = st.session_state.get('active_tab', 'Index')
                precomputed_charts_key = f"precomputed_charts_{active_tab_for_precompute.lower()}"
                if precomputed_charts_key in st.session_state:
                    del st.session_state[precomputed_charts_key]

                # Reset animation state
                st.session_state.animation_date_index = None
                st.session_state.is_animating = False

                # Trigger rerun so the chart is regenerated based on current selections
                st.rerun()
    
    # Readings, the calculation, and how to read the landscape.
    tab1, tab2, tab3 = st.tabs(["Current Readings", "Computation Method", "About Visualization"])

    with tab1:
        readings = st.session_state.get("latest_readings") or []
        if readings:
            st.dataframe(pd.DataFrame(readings), width="stretch", hide_index=True)
            st.caption("Latest completed date. 100 is the benchmark on every index. A name on a benchmark plane is exactly 100 on at least one index.")
        else:
            st.info("Readings appear after the landscape has a completed date.")

    with tab2:
        formula_dir = Path(__file__).resolve().parent / "imgs"
        st.markdown("""
        ## Computation Method

        Both the Performance Index and the Velocity Index use an exponential moving average. The span **m** defaults to 14 on every timeframe. The smoothing weight is

        ```
        α = 2 / (m + 1)
        ```

        The Velocity Index also uses a shift **k**. Changing the timeframe restores k to 20 on daily bars, 10 on weekly bars, and 3 on monthly bars. Both spans can be moved in Data Settings.

        ### Performance Index

        The price ratio is the sector close divided by the benchmark close. That ratio is smoothed, then compared with its own rolling mean over the same span m.
        """)
        image_col, _spacer = st.columns([3, 2])
        image_col.image(str(formula_dir / "performance_index.png"))
        st.markdown("""
        Formulas in text:

        ```
        PriceRatio(t) = Close_sector(t) / Close_benchmark(t)

        Smoothed(t) = α × PriceRatio(t) + (1 − α) × Smoothed(t − 1)
                      where α = 2 / (m + 1)

        PerformanceIndex(t) = 100 × Smoothed(t) / RollingMean(Smoothed, m)
        ```

        A reading of 100 means the smoothed price ratio is at its own recent average. A reading of 105 means that smoothed ratio is 5% above its rolling mean. It is not a percent price return against the benchmark.

        The exponential average gives more weight to recent closes than an equal-weighted average of the same window, so the index turns when the price ratio leaves its recent baseline.

        ### Velocity Index

        The change compares the Performance Index with its value k bars earlier. That change is smoothed with the same span m, then placed on a scale where 100 means no change.
        """)
        image_col, _spacer = st.columns([3, 2])
        image_col.image(str(formula_dir / "velocity_index.png"))
        st.markdown("""
        Formulas in text:

        ```
        Change(t) = (PerformanceIndex(t) − PerformanceIndex(t − k)) / PerformanceIndex(t − k)

        SmoothedChange(t) = α × Change(t) + (1 − α) × SmoothedChange(t − 1)
                            where α = 2 / (m + 1)

        VelocityIndex(t) = 100 + 100 × SmoothedChange(t)
        ```

        A reading of 100 means the smoothed change was zero. A reading of 102 means that smoothed change was +0.02, which is a 2% rise in the Performance Index over the k-bar shift, after smoothing. It is not a price return.

        k is the ROC Shift Period in Data Settings. The default looks back far enough to see the current swing and not a full year of older bars.

        ### Acceleration Index

        Acceleration is the one-bar change in the Velocity Index, placed on the same 100 origin. It is not smoothed again.
        """)
        image_col, _spacer = st.columns([3, 2])
        image_col.image(str(formula_dir / "acceleration_index.png"))
        st.markdown("""
        Formulas in text:

        ```
        AccelerationIndex(t) = 100 + (VelocityIndex(t) − VelocityIndex(t − 1))
        ```

        A reading of 100 means the Velocity Index was unchanged from the previous completed bar. A calendar gap leaves that change missing, so a hole in the history is not treated as a real step.

        Above 100, the Velocity Index rose on the latest bar. That rise is what later shows up as a higher Performance Index, so it is the near-term signal on the landscape.

        ### How a reading sits in the cube

        | Index | At 100 | Above 100 |
        |---|---|---|
        | Performance Index | The smoothed price ratio is at its rolling mean | The smoothed ratio is above that mean |
        | Velocity Index | The smoothed change in the Performance Index was zero | The Performance Index has been rising |
        | Acceleration Index | The Velocity Index was unchanged on the last bar | The Velocity Index rose on the last bar |

        Position score is the average of the three distances from 100:

        ```
        PositionScore = ((PerformanceIndex − 100) + (VelocityIndex − 100) + (AccelerationIndex − 100)) / 3
        ```

        The five highest scores on the selected date are the top performers. Ties share a rank. Emerging names are the three sectors outside those five with the highest Acceleration Index.

        | Region | Performance | Velocity | Acceleration | Name |
        |---|---|---|---|---|
        | P1 | Above | Above | Above | Full Throttle |
        | P2 | Below | Above | Above | Building Strength |
        | P3 | Below | Below | Above | Early Recovery |
        | P4 | Above | Below | Above | Velocity Rebuilding |
        | P5 | Above | Above | Below | Losing Steam |
        | P6 | Below | Below | Below | Under Pressure |
        | P7 | Below | Above | Below | Recovery Slowing |
        | P8 | Above | Below | Below | Weakening Trend |

        A sector sitting exactly on 100 along any axis is on a benchmark plane, not inside a region.
        """)

    with tab3:
        st.markdown("""
        ## About Visualization

        Sector Rotation Dynamics places each sector in a cube centred on the benchmark.

        | Axis | Reading | At 100 |
        |---|---|---|
        | Performance Index | Smoothed price ratio against its own baseline | The ratio is at its recent baseline |
        | Velocity Index | Smoothed change in the Performance Index | That change was zero |
        | Acceleration Index | 100 plus the latest one-bar change in the Velocity Index | The Velocity Index was unchanged |

        The benchmark reference is **(100, 100, 100)**. Dotted planes through that point divide the cube into eight regions. A sector sitting exactly on 100 along any axis is on a plane, not inside a region.

        | Region | Name | Performance | Velocity | Acceleration |
        |---|---|---|---|---|
        | P1 | Full Throttle | Above | Above | Above |
        | P2 | Building Strength | Below | Above | Above |
        | P3 | Early Recovery | Below | Below | Above |
        | P4 | Velocity Rebuilding | Above | Below | Above |
        | P5 | Losing Steam | Above | Above | Below |
        | P6 | Under Pressure | Below | Below | Below |
        | P7 | Recovery Slowing | Below | Above | Below |
        | P8 | Weakening Trend | Above | Below | Below |

        The arrow shows the step from the previous reading to the current one. Tail Count changes how much of that history is drawn. It does not change the arrow. The lists on the right rank the current date by position score, the average of the three distances from 100.
        """)


def main():
    render_dashboard()


if __name__ == "__main__":
    main()
