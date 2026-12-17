# -*- coding: utf-8 -*-
"""صَفاء التحليل v116.5 | SPY 0-DTE + TOP 50 LEADERS | ADAPTIVE ENGINE | PAPER ONLY"""
import os, sys, json, time, uuid, math, re, logging, hashlib, shutil
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo
import requests
VERSION = "116.5"
PRIMARY_SYMBOL = "SPY"
NY = ZoneInfo("America/New_York")
UTC = timezone.utc
BASE_DIR = Path(os.getenv("BOT_DATA_DIR", "."))
BASE_DIR.mkdir(parents=True, exist_ok=True)
STATE_FILE = BASE_DIR / "safaa_v116_state.json"
LEDGER_FILE = BASE_DIR / "safaa_v116_ledger.json"
INIT_FILE = BASE_DIR / "safaa_v116_initialized.flag"
LOCK_FILE = BASE_DIR / "safaa_v116.lock"
API_KEY = os.getenv("APCA_API_KEY_ID", "").strip()
API_SECRET = os.getenv("APCA_API_SECRET_KEY", "").strip()
TRADING_URL = os.getenv("APCA_API_BASE_URL", "https://paper-api.alpaca.markets").rstrip("/")
DATA_URL = os.getenv("APCA_DATA_URL", "https://data.alpaca.markets").rstrip("/")
if "paper" not in TRADING_URL.lower(): raise RuntimeError("v116 تعمل على Paper فقط.")
if os.getenv("ALLOW_LIVE_TRADING", "false").lower() == "true": raise RuntimeError("التداول الحقيقي ممنوع.")
TOP_50_LEADERS = {
    "AAPL": 1.6, "MSFT": 1.6, "NVDA": 1.7, "AMZN": 1.4, "META": 1.3, "GOOGL": 1.3, "AVGO": 1.3, "TSLA": 1.3,
    "AMD": 1.2, "NFLX": 1.1, "CRM": 1.0, "ORCL": 1.1, "ADBE": 1.0, "QCOM": 1.1, "TXN": 1.0, "INTC": 0.9,
    "MU": 1.1, "AMAT": 1.0, "LRCX": 1.0, "PANW": 1.0, "NOW": 1.0, "UBER": 1.0, "SHOP": 0.9, "PLTR": 1.0, "SMCI": 0.9,
    "LLY": 1.4, "UNH": 1.3, "JNJ": 1.1, "ABBV": 1.1, "MRK": 1.1, "TMO": 1.0, "ABT": 1.0, "AMGN": 1.1,
    "ISRG": 1.0, "PFE": 0.9, "GILD": 1.0, "VRTX": 1.0, "REGN": 1.0, "BMY": 0.9, "BIIB": 0.9,
    "BAC": 1.1, "JPM": 1.2, "V": 1.1, "MA": 1.1, "WMT": 1.1, "COST": 1.1, "HD": 1.0, "XOM": 1.0, "CAT": 1.0, "GS": 1.0}
TOP_50_SYMBOLS = list(TOP_50_LEADERS.keys())
TRADEABLE_STOCKS = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "AVGO", "TSLA", "AMD",
    "NFLX", "CRM", "ORCL", "MU", "PLTR", "LLY", "UNH", "ABBV", "AMGN"]
RISK_BASE, RISK_MAX = 0.005, 0.01
MAX_DAILY_DRAWDOWN, MAX_PREMIUM_FRACTION = 0.02, 0.015
MAX_OPEN_POSITIONS, MAX_TRADES_PER_DAY = 1, 6
MAX_CONSECUTIVE_LOSSES, MAX_CONTRACTS, LOSS_COOLDOWN_SEC = 3, 3, 900
SINGLE_RISK_FRACTION, ADD_ON_MIN_RETURN = 1.0, 0.25
DIR_THRESHOLD, CONV_MIN, MIN_EV_RATIO = 10, 48, 0.02
META_MIN_N, META_MIN_P = 40, 0.52
LATE_CONV_BONUS, IV_EXPENSIVE, IV_PENALTY, SQUEEZE_CONV_MIN = 6, 1.55, 5, 42
SHADOW_MIN_SCORE, SHADOW_HORIZON, SHADOW_WIN_ATR = 40, 15, 0.25
TARGET_DELTA_MIN, TARGET_DELTA_MAX, TARGET_DELTA = 0.38, 0.66, 0.50
MAX_SPREAD_PERCENT_SPY, MAX_SPREAD_PERCENT_STK = 0.14, 0.12
REQUIRE_QUOTE_SIZES = False
MIN_OPTION_ASK, MAX_OPTION_ASK = 0.25, 8.50
MIN_OPEN_INTEREST, STRIKE_WINDOW_PCT, MAX_OPTION_QUOTE_AGE, STOCK_MAX_DTE = 100, 0.025, 180, 7
HARD_STOP, STOP_ATR_MULT = 0.35, 0.85
SHIELD_TRIGGER, SHIELD_FLOOR = 0.12, 0.02
PARTIAL_AT, TP_FULL = 0.20, 0.85
TRAIL_STAGE_1, TRAIL_STAGE_2 = 0.22, 0.40
NO_QUOTE_EXIT_SEC = 60
STK_EDGE_MAX = 0.08
TIME_STOP_SEC, REVERSAL_CONV, EXIT_RETRY_COOLDOWN_SEC, TOP50_MAX_CACHE_AGE = 900, 55, 20, 180
ENTRY_START, ENTRY_END, FORCE_EXIT = 9 * 60 + 55, 14 * 60 + 15, 15 * 60 + 45
DEAD_ZONE = (11 * 60 + 30, 13 * 60 + 30)
SCAN_SECONDS, REQUEST_TIMEOUT, MAX_API_RETRIES = 10, 15, 3
ENTRY_STEPS, ENTRY_STEP_SECONDS = [0.35, 0.60, 0.80], 10
EXIT_ORDER_TIMEOUT, RECONCILE_INTERVAL = 15, 30
RSI_PERIOD, MIN_SESSION_BARS, MAX_BAR_AGE = 14, 26, 420
ANALOG_K, ANALOG_MIN_ROWS = 150, 400
FEED = os.getenv("ALPACA_STOCK_FEED", "iex").lower().strip()
OPT_FEED = os.getenv("ALPACA_OPTIONS_FEED", "opra").lower().strip()
NEWS_EVENTS_RAW = os.getenv("NEWS_EVENTS_NY", "")
RESET_HALT_ON_START = os.getenv("RESET_HALT_ON_START", "false").lower() == "true"
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(BASE_DIR / "safaa_v116.log", encoding="utf-8")])
log = logging.getLogger("SAFAA116")
class APIError(Exception): pass
class SafetyHalt(Exception): pass
class EntryBlocked(Exception): pass
class MarketDataUnavailable(Exception): pass
def utc_now(): return datetime.now(UTC)
def utc_iso(): return utc_now().isoformat()
def ny_now(): return datetime.now(NY)
def today_ny(): return ny_now().date()
def today_str(): return today_ny().isoformat()
def minutes_ny(): n = ny_now(); return n.hour * 60 + n.minute
def make_id(p): return f"{p}-{uuid.uuid4().hex[:20]}"
def clamp(x, lo, hi): return max(lo, min(hi, x))
def sign(x): return 1 if x > 0 else -1 if x < 0 else 0
def average(v): return sum(v) / len(v) if v else None
_THROTTLE = {}
def log_throttled(key, every, msg):
    now = time.time()
    if now - _THROTTLE.get(key, 0) >= every:
        _THROTTLE[key] = now; log.warning(msg)
def bump(d, key):
    if d is not None: d[key] = d.get(key, 0) + 1
def safe_float(v, default=None):
    try: r = float(v); return r if math.isfinite(r) else default
    except (TypeError, ValueError): return default
def parse_ts(value):
    if not value: return None
    try:
        s = re.sub(r"\.\d+", lambda m: m.group(0)[:7].ljust(7, "0"), str(value).replace("Z", "+00:00"), count=1)
        p = datetime.fromisoformat(s)
        if p.tzinfo is None: p = p.replace(tzinfo=UTC)
        return p.astimezone(UTC)
    except Exception: return None
def seconds_since(iso):
    t = parse_ts(iso)
    return (utc_now() - t).total_seconds() if t else 10 ** 9
def std(v):
    if len(v) < 2: return 0.0
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
def atomic_write_json(path, data):
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
def read_json(path):
    with open(path, "r", encoding="utf-8") as f: return json.load(f)
def format_money(v):
    try: return f"${float(v):,.2f}"
    except (TypeError, ValueError): return "غير متاح"
SESSION = requests.Session()
SESSION.headers.update({"APCA-API-KEY-ID": API_KEY, "APCA-API-SECRET-KEY": API_SECRET, "Content-Type": "application/json"})
def api_request(method, url, params=None, payload=None):
    method = method.upper()
    attempts, last = (1 if method == "POST" else MAX_API_RETRIES), None
    for a in range(attempts):
        try:
            r = SESSION.request(method, url, params=params, json=payload, timeout=REQUEST_TIMEOUT)
            if r.status_code >= 400:
                try: detail = r.json()
                except Exception: detail = r.text[:500]
                raise APIError(f"{method} {url} HTTP {r.status_code}: {detail}")
            return r.json() if r.text else {}
        except APIError: raise
        except requests.RequestException as exc:
            last = exc
            if method == "POST": raise APIError("نتيجة POST غير مؤكدة.")
            if a + 1 < attempts: time.sleep(1.2 * (a + 1))
    raise APIError(str(last))
def trading_api(m, path, params=None, payload=None): return api_request(m, f"{TRADING_URL}{path}", params, payload)
def data_api(m, path, params=None): return api_request(m, f"{DATA_URL}{path}", params)
_LOCK = None
def acquire_instance_lock():
    global _LOCK
    try: import fcntl
    except ImportError: raise SafetyHalt("تعذر استخدام قفل النظام.")
    _LOCK = open(LOCK_FILE, "a+", encoding="utf-8")
    try: fcntl.flock(_LOCK.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError: raise SafetyHalt("نسخة أخرى تعمل بالفعل.")
    _LOCK.seek(0); _LOCK.truncate(); _LOCK.write(str(os.getpid())); _LOCK.flush()
def default_state():
    now = utc_iso()
    return {"version": VERSION, "created_at": now, "updated_at": now, "halted": False, "halt_reason": None,
        "halt_scope": None, "trading_day": today_str(), "starting_equity": None, "daily_pnl": 0.0,
        "trades_today": 0, "consecutive_losses": 0, "last_candle_id": None, "last_reconciliation": None,
        "position_meta": {}, "meta_w": [0.0] * 8, "meta_n": 0, "ts": {}, "last_decision": "لا قرار بعد.",
        "report_day": None, "day_rejects": {}, "last_loss_at": None}
def default_ledger():
    return {"version": VERSION, "orders": {}, "closed_trades": [], "events": [], "shadow": []}
STATE = None
LEDGER = None
CTX = {}
ANALOG = {"day": None, "rows": [], "retry_at": 0}
_CACHE = {"clock": (0, None), "account": (0, None), "levels": {},
    "top50": (0, {"bias": 0.0, "tech_bias": 0.0, "pharma_bias": 0.0, "movers": [], "scores": {}})}
def save_state(): STATE["updated_at"] = utc_iso(); atomic_write_json(STATE_FILE, STATE)
def save_ledger(): atomic_write_json(LEDGER_FILE, LEDGER)
def ledger_event(kind, data=None):
    LEDGER["events"].append({"id": make_id("EVT"), "type": kind, "timestamp": utc_iso(), "data": data or {}})
    LEDGER["events"] = LEDGER["events"][-3000:]
    save_ledger()
def halt_bot(reason, scope="MANUAL"):
    STATE["halted"], STATE["halt_reason"], STATE["halt_scope"] = True, str(reason), scope
    save_state(); log.critical("TRADING HALTED (%s): %s", scope, reason)
def can_clear_halt(source_label):
    scope, reason = str(STATE.get("halt_scope") or "").upper(), str(STATE.get("halt_reason") or "")
    if scope == "DAY":
        msg = f"رفض رفع الإيقاف ({source_label}) لوجود إيقاف يومي: {reason}"
        log.critical(msg); STATE["last_decision"] = msg; save_state(); return False
    if not reconcile():
        log.critical("رفض رفع الإيقاف (%s) لعدم اجتياز المصالحة.", source_label); return False
    return True
def ensure_not_halted():
    if STATE.get("halted"): raise SafetyHalt(STATE.get("halt_reason") or "البوت متوقف.")
def note_reject(reason):
    d, key = STATE.setdefault("day_rejects", {}), str(reason)[:120]
    d[key] = d.get(key, 0) + 1; log.info("[REJECT] %s", reason)
def initialize_storage():
    global STATE, LEDGER
    if INIT_FILE.exists():
        if not STATE_FILE.exists() or not LEDGER_FILE.exists(): raise SafetyHalt("ملفات الحالة مفقودة.")
        try: STATE, LEDGER = read_json(STATE_FILE), read_json(LEDGER_FILE)
        except Exception as exc: raise SafetyHalt(f"تعذر قراءة الحالة: {exc}")
        for k, v in default_state().items(): STATE.setdefault(k, v)
        for k, v in default_ledger().items(): LEDGER.setdefault(k, v)
        STATE["version"] = VERSION; save_state(); return
    acc = trading_api("GET", "/v2/account")
    if acc.get("status") != "ACTIVE": raise SafetyHalt(f"الحساب غير نشط: {acc.get('status')}")
    STATE, LEDGER = default_state(), default_ledger()
    STATE["starting_equity"] = safe_float(acc.get("equity"))
    if not STATE["starting_equity"]: raise SafetyHalt("تعذر تحديد رأس المال.")
    save_state(); save_ledger()
    INIT_FILE.write_text(f"Initialized {utc_iso()} v{VERSION}\n")
def get_account(max_age=8):
    t, v = _CACHE["account"]
    if v is not None and time.time() - t < max_age: return v
    v = trading_api("GET", "/v2/account"); _CACHE["account"] = (time.time(), v); return v
def get_equity():
    e = safe_float(get_account().get("equity"))
    if not e or e <= 0: raise SafetyHalt("Equity غير صالح.")
    return e
def get_clock():
    t, v = _CACHE["clock"]
    if v is not None and time.time() - t < 15: return v
    v = trading_api("GET", "/v2/clock"); _CACHE["clock"] = (time.time(), v); return v
def market_open(): return bool(get_clock().get("is_open", False))
_SESSION_CLOSE = {}
def session_close_minute():
    today, c = today_ny(), get_clock()
    nc = parse_ts(c.get("next_close"))
    if c.get("is_open") and nc and nc.astimezone(NY).date() == today:
        t = nc.astimezone(NY); _SESSION_CLOSE[today] = t.hour * 60 + t.minute
    return _SESSION_CLOSE.get(today, 16 * 60)
def force_exit_minute(): return min(FORCE_EXIT, session_close_minute() - 15)
def entry_time_allowed():
    return ny_now().weekday() < 5 and ENTRY_START <= minutes_ny() <= min(ENTRY_END, force_exit_minute() - 90)
def force_exit_time_reached(): return minutes_ny() >= force_exit_minute()
def any_pending_orders(): return any(m.get("status") in ("PENDING_ENTRY", "PENDING_EXIT") for m in STATE["position_meta"].values())
def parse_events():
    out = []
    for item in NEWS_EVENTS_RAW.split(","):
        item = item.strip()
        if not item: continue
        try: out.append(datetime.strptime(item, "%Y-%m-%d %H:%M").replace(tzinfo=NY))
        except ValueError: log.warning("حدث خبر غير صالح: %s", item)
    return out
NEWS_EVENTS = parse_events()
def news_state():
    now = ny_now()
    for ev in NEWS_EVENTS:
        d = (ev - now).total_seconds() / 60
        if 0 < d <= 3: return "FLAT"
        if -3 <= d <= 10: return "BLOCK"
    return None
def refresh_daily_baseline():
    day = today_str()
    if STATE["trading_day"] == day: return
    process_orders()
    if any_pending_orders(): return
    carried = bool(get_option_positions())
    if carried:
        for m in STATE["position_meta"].values(): m["carryover"] = True
    elif STATE["position_meta"]:
        ledger_event("STALE_META_CLEARED", dict(STATE["position_meta"])); STATE["position_meta"] = {}
    eq = get_equity()
    STATE.update({"trading_day": day, "starting_equity": eq, "daily_pnl": 0.0, "trades_today": 0,
                  "consecutive_losses": 0, "day_rejects": {}, "last_loss_at": None})
    if STATE.get("halted") and STATE.get("halt_scope") == "DAY":
        STATE["halted"], STATE["halt_reason"], STATE["halt_scope"] = False, None, None
    if carried and not STATE.get("halted"):
        halt_bot("مراكز مرحّلة من يوم سابق: سيتم إغلاقها، ثم ارفع الإيقاف بملف RESUME.", "CARRYOVER")
    save_state(); log.info("يوم جديد | Equity=%.2f", eq)
def check_daily_risk():
    ensure_not_halted()
    start = safe_float(STATE.get("starting_equity"))
    if not start or start <= 0: raise SafetyHalt("رأس مال مرجعي غير صالح.")
    pnl = get_equity() - start; STATE["daily_pnl"] = pnl
    if pnl <= -(start * MAX_DAILY_DRAWDOWN):
        halt_bot(f"حد الخسارة اليومية: {pnl:.2f}", "DAY"); raise SafetyHalt("حد الخسارة اليومية")
    if STATE["consecutive_losses"] >= MAX_CONSECUTIVE_LOSSES:
        halt_bot("خسائر متتالية.", "DAY"); raise SafetyHalt("خسائر متتالية")
def parse_bar(item):
    try:
        t = parse_ts(item.get("t"))
        b = {"t": t, "open": float(item["o"]), "high": float(item["h"]),
             "low": float(item["l"]), "close": float(item["c"]), "volume": float(item["v"])}
    except (TypeError, ValueError, KeyError): return None
    if not t or min(b["open"], b["high"], b["low"], b["close"]) <= 0: return None
    if b["high"] < b["low"] or b["volume"] < 0: return None
    if b["high"] < max(b["open"], b["close"]) or b["low"] > min(b["open"], b["close"]): return None
    return b
def fetch_bars_paged(symbol, timeframe, start, end):
    out, token = [], None
    for _ in range(10):
        params = {"timeframe": timeframe, "start": start.isoformat(), "end": end.isoformat(),
                  "limit": 10000, "adjustment": "raw", "feed": FEED, "sort": "asc"}
        if token: params["page_token"] = token
        r = data_api("GET", f"/v2/stocks/{symbol}/bars", params)
        out += [parse_bar(x) for x in (r.get("bars") or [])]
        token = r.get("next_page_token")
        if not token: break
    return [b for b in out if b]
def get_symbol_bars(symbol, hours=8):
    last = None
    for _ in range(2):
        try:
            now = utc_now()
            r = data_api("GET", f"/v2/stocks/{symbol}/bars", {
                "timeframe": "1Min", "limit": 1000, "adjustment": "raw", "feed": FEED,
                "sort": "desc", "start": (now - timedelta(hours=hours)).isoformat(), "end": now.isoformat()})
            bars = sorted({b["t"]: b for b in (parse_bar(x) for x in (r.get("bars") or [])) if b}.values(), key=lambda x: x["t"])
            done = [b for b in bars if b["t"] + timedelta(minutes=1) <= now]
            if len(done) < MIN_SESSION_BARS: raise MarketDataUnavailable(f"شموع غير كافية لـ {symbol}.")
            age = (now - (done[-1]["t"] + timedelta(minutes=1))).total_seconds()
            if age > MAX_BAR_AGE: raise MarketDataUnavailable(f"بيانات قديمة لـ {symbol} ({age:.0f}s)")
            return done
        except (APIError, MarketDataUnavailable) as exc:
            last = exc; time.sleep(1.0)
    raise MarketDataUnavailable(str(last))
def session_bars(bars, day=None):
    day = day or today_ny()
    return [b for b in bars if b["t"].astimezone(NY).date() == day and 570 <= (b["t"].astimezone(NY).hour * 60 + b["t"].astimezone(NY).minute) < 960]
def daily_levels(symbol=PRIMARY_SYMBOL):
    key = f"{symbol}_{today_str()}"
    if key in _CACHE["levels"]: return _CACHE["levels"][key]
    res = None
    try:
        now = utc_now()
        bars = fetch_bars_paged(symbol, "1Day", now - timedelta(days=12), now)
        prev = [b for b in bars if b["t"].astimezone(NY).date() < today_ny()]
        if prev:
            b = prev[-1]; res = {"high": b["high"], "low": b["low"], "close": b["close"], "range": b["high"] - b["low"]}
    except Exception as exc: log.warning("تعذر جلب الشمعة اليومية لـ %s: %s", symbol, exc)
    _CACHE["levels"][key] = res; return res
PHARMA_SET = {"LLY", "UNH", "JNJ", "ABBV", "MRK", "TMO", "ABT", "AMGN", "ISRG", "PFE", "GILD", "VRTX", "REGN", "BMY", "BIIB"}
TECH_SET = {"AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "AVGO", "TSLA", "AMD", "NFLX", "CRM", "ORCL", "ADBE", "QCOM", "TXN", "INTC", "MU", "AMAT", "LRCX", "PANW", "NOW", "UBER", "SHOP", "PLTR", "SMCI"}
def scan_top_50():
    t, cached = _CACHE["top50"]
    if time.time() - t < 60: return cached
    weighted_sum = total_w = 0.0
    tech_vals, pharma_vals, scores, candidates = [], [], {}, []
    try:
        now = utc_now()
        for i in range(0, len(TOP_50_SYMBOLS), 25):
            batch = TOP_50_SYMBOLS[i:i + 25]
            r = data_api("GET", "/v2/stocks/bars", {
                "symbols": ",".join(batch), "timeframe": "5Min", "limit": 1000,
                "adjustment": "raw", "feed": FEED, "sort": "asc", "start": (now - timedelta(hours=3)).isoformat()})
            bars_map = r.get("bars") or {}
            for sym in batch:
                bs = [b for b in (parse_bar(x) for x in (bars_map.get(sym) or [])) if b]
                if len(bs) < 6: continue
                c_now, c_15m = bs[-1]["close"], bs[-4]["close"]
                c_30m = bs[-7]["close"] if len(bs) >= 7 else bs[0]["close"]
                ret_15m, ret_30m = (c_now - c_15m) / c_15m, (c_now - c_30m) / c_30m
                avg_v = average([b["volume"] for b in bs[-6:-1]]) or 1.0
                vol_ratio = bs[-1]["volume"] / avg_v if avg_v > 0 else 1.0
                norm_move = clamp((ret_15m / 0.0035) * 0.65 + (ret_30m / 0.0055) * 0.35, -1.0, 1.0)
                w = TOP_50_LEADERS.get(sym, 1.0)
                weighted_sum += norm_move * w; total_w += w; scores[sym] = round(norm_move, 3)
                if sym in TECH_SET: tech_vals.append(norm_move)
                elif sym in PHARMA_SET: pharma_vals.append(norm_move)
                if sym in TRADEABLE_STOCKS and abs(norm_move) >= 0.45 and vol_ratio >= 1.15 and sign(ret_15m) == sign(ret_30m) and ret_15m != 0:
                    candidates.append({"symbol": sym, "dir": sign(norm_move), "norm": norm_move,
                        "vol_ratio": round(vol_ratio, 2), "rank": round(abs(norm_move) * 70 + min(vol_ratio, 3.0) * 10, 1),
                        "sector": "PHARMA" if sym in PHARMA_SET else "TECH"})
        bias, tech_bias, pharma_bias = (weighted_sum / total_w if total_w > 0 else 0.0), (average(tech_vals) or 0.0), (average(pharma_vals) or 0.0)
        candidates.sort(key=lambda x: x["rank"], reverse=True)
        result = {"bias": round(bias, 3), "tech_bias": round(tech_bias, 3), "pharma_bias": round(pharma_bias, 3), "movers": candidates[:3], "scores": scores}
        _CACHE["top50"] = (time.time(), result)
        log.info("TOP50 SCAN | MarketBias=%+.2f | Tech=%+.2f | Pharma=%+.2f | TopMovers=%s",
                 bias, tech_bias, pharma_bias, [(m["symbol"], m["dir"], m["rank"]) for m in result["movers"]])
        return result
    except Exception as exc:
        log.warning("TOP50 SCAN ERROR: %s", exc); return cached
def ema(values, period):
    if len(values) < period: return None
    k, r = 2.0 / (period + 1), sum(values[:period]) / period
    for x in values[period:]: r = x * k + r * (1 - k)
    return r
def calc_rsi(values, period=RSI_PERIOD):
    if len(values) <= period: return None
    ch = [values[i] - values[i - 1] for i in range(1, len(values))]
    ag, al = average([max(x, 0) for x in ch[:period]]), average([max(-x, 0) for x in ch[:period]])
    for i in range(period, len(ch)):
        ag = (ag * (period - 1) + max(ch[i], 0)) / period
        al = (al * (period - 1) + max(-ch[i], 0)) / period
    return 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
def calc_atr(bars, period=14):
    if len(bars) <= period: return None
    trs = [max(bars[i]["high"] - bars[i]["low"], abs(bars[i]["high"] - bars[i - 1]["close"]), abs(bars[i]["low"] - bars[i - 1]["close"])) for i in range(1, len(bars))]
    return average(trs[-period:])
def vwap_sigma(sb):
    pv = vv = 0.0
    for b in sb:
        v = max(b["volume"], 0.0); pv += (b["high"] + b["low"] + b["close"]) / 3 * v; vv += v
    if vv <= 0: return None, None
    vwap = pv / vv
    return vwap, max(math.sqrt(sum(max(b["volume"], 0.0) * (((b["high"] + b["low"] + b["close"]) / 3) - vwap) ** 2 for b in sb) / vv), 0.10)
def five_min_closes(sb):
    g = {}
    for b in sb: t = b["t"].astimezone(NY); g[(t.hour * 60 + t.minute) // 5] = b["close"]
    return [g[k] for k in sorted(g)]
def compute_indicators(sb):
    closes = [b["close"] for b in sb]
    e9, e21, rsi = ema(closes, 9), ema(closes, 21), calc_rsi(closes)
    vwap, sigma = vwap_sigma(sb); atr1 = calc_atr(sb)
    if None in (e9, e21, rsi, vwap, atr1) or atr1 <= 0: raise MarketDataUnavailable("تعذر حساب المؤشرات.")
    vols = [b["volume"] for b in sb]; avg_v = average(vols[-21:-1])
    vr = vols[-1] / avg_v if avg_v and avg_v > 0 else 1.0
    orb = [b for b in sb if 570 <= (b["t"].astimezone(NY).hour * 60 + b["t"].astimezone(NY).minute) < 585]
    or_ok = minutes_ny() >= 585 and len(orb) >= 10
    last = closes[-31:]; path = sum(abs(last[i] - last[i - 1]) for i in range(1, len(last)))
    er = abs(last[-1] - last[0]) / path if path > 0 else 0.0
    sides = [sign(c - vwap) for c in last]
    crosses = sum(1 for i in range(1, len(sides)) if sides[i] and sides[i - 1] and sides[i] != sides[i - 1])
    c20 = closes[-20:]
    squeeze = (4 * std(c20) < 3 * atr1) if len(c20) == 20 else False
    return {"price": closes[-1], "prev": closes[-2], "closes": closes, "ema9": e9, "ema21": e21,
            "rsi": rsi, "vwap": vwap, "sigma": sigma, "atr1": atr1, "scale": atr1 * math.sqrt(15),
            "vr": vr, "day_open": sb[0]["open"], "day_hi": max(b["high"] for b in sb),
            "day_lo": min(b["low"] for b in sb), "or_hi": max(b["high"] for b in orb) if or_ok else None,
            "or_lo": min(b["low"] for b in orb) if or_ok else None, "closes5": five_min_closes(sb),
            "er": er, "crosses": crosses, "t": sb[-1]["t"].isoformat(), "squeeze": squeeze}
def classify_regime(ind):
    if ind["er"] >= 0.30: return "TREND"
    return "RANGE" if ind["er"] <= 0.15 and ind["crosses"] >= 3 else "MIXED"
KNN_W = [1.2, 1.0, 0.6, 1.1, 0.7, 0.4]
def day_feature_rows(bars):
    rows, closes, trs, vols = [], [], [], []
    e9 = e21 = ag = al = None
    pv = vv = 0.0
    gains, losses = [], []
    for i, b in enumerate(bars):
        c = b["close"]; closes.append(c); vols.append(b["volume"])
        e9 = c if e9 is None else c * 0.2 + e9 * 0.8
        e21 = c if e21 is None else c * (2 / 22) + e21 * (1 - 2 / 22)
        v = max(b["volume"], 0.0); pv += (b["high"] + b["low"] + c) / 3 * v; vv += v
        vwap = pv / vv if vv > 0 else c
        pc = bars[i - 1]["close"] if i > 0 else c
        trs.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))
        if i > 0:
            ch = c - pc; g, l = max(ch, 0.0), max(-ch, 0.0)
            if ag is None:
                gains.append(g); losses.append(l)
                if len(gains) == RSI_PERIOD: ag, al = sum(gains) / RSI_PERIOD, sum(losses) / RSI_PERIOD
            else:
                ag = (ag * (RSI_PERIOD - 1) + g) / RSI_PERIOD; al = (al * (RSI_PERIOD - 1) + l) / RSI_PERIOD
        if i < 25 or ag is None: continue
        atr1 = sum(trs[-14:]) / 14
        if atr1 <= 0: continue
        rsi = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
        scale = atr1 * math.sqrt(15); avg_v = sum(vols[-21:-1]) / 20
        vr = v / avg_v if avg_v > 0 else 1.0
        t = b["t"].astimezone(NY); mins = t.hour * 60 + t.minute - 570
        feat = [clamp((c - vwap) / scale, -4, 4), clamp((e9 - e21) / scale, -3, 3) * 2,
                (rsi - 50) / 25, clamp((c - closes[i - 5]) / (atr1 * math.sqrt(5)), -4, 4),
                mins / 390.0, clamp(vr, 0, 3) - 1]
        rows.append({"i": i, "feat": feat, "scale": scale, "close": c})
    return rows
def attach_forward(rows, bars, horizon=SHADOW_HORIZON):
    out, j, n = [], 0, len(bars)
    for r in rows:
        target = bars[r["i"]]["t"] + timedelta(minutes=horizon)
        while j < n and bars[j]["t"] < target: j += 1
        if j >= n: break
        if (bars[j]["t"] - target).total_seconds() > 120: continue
        out.append((r["feat"], (bars[j]["close"] - r["close"]) / r["scale"]))
    return out
def build_analog_db():
    now = utc_now(); raw = fetch_bars_paged(PRIMARY_SYMBOL, "1Min", now - timedelta(days=32), now)
    by_day, rows = {}, []
    for b in raw: by_day.setdefault(b["t"].astimezone(NY).date(), []).append(b)
    for d, bars in by_day.items():
        if d >= today_ny(): continue
        sb = session_bars(bars, d)
        if len(sb) >= 200: rows += attach_forward(day_feature_rows(sb), sb)
    ANALOG["rows"], ANALOG["day"] = rows, today_str()
    log.info("ANALOG DB | rows=%s | days=%s", len(rows), len(by_day))
def ensure_analog():
    if ANALOG["day"] == today_str() or time.time() < ANALOG["retry_at"]: return
    try: build_analog_db()
    except Exception as exc: ANALOG["retry_at"] = time.time() + 900; log.warning("ANALOG BUILD FAILED: %s", exc)
def analog_forecast(feat):
    rows = ANALOG["rows"]
    if not feat or len(rows) < ANALOG_MIN_ROWS: return None
    scored = sorted(((sum(w * (a - b) ** 2 for a, b, w in zip(feat, f, KNN_W)), fwd) for f, fwd in rows), key=lambda x: x[0])
    top = scored[:ANALOG_K]; wts = [1 / (1 + math.sqrt(d)) for d, _ in top]; sw = sum(wts)
    return {"p_up": sum(w for w, (_, fw) in zip(wts, top) if fw > 0) / sw,
            "mean": sum(w * fw for w, (_, fw) in zip(wts, top)) / sw,
            "fwds": [fw for _, fw in top], "n": len(top)}
OPTION_RE = re.compile(r"^[A-Z]{1,6}\d{6}[CP]\d{8}$")
def get_option_snapshots(symbols):
    symbols, out = list(dict.fromkeys(str(s).strip() for s in symbols if s)), {}
    for i in range(0, len(symbols), 100):
        snaps = data_api("GET", "/v1beta1/options/snapshots", {"symbols": ",".join(symbols[i:i + 100]), "feed": OPT_FEED, "limit": 1000}).get("snapshots", {})
        if isinstance(snaps, dict): out.update(snaps)
    return out
def extract_quote(snapshot):
    q = (snapshot or {}).get("latestQuote") if isinstance(snapshot, dict) else None
    if not isinstance(q, dict): return None
    try:
        bid, ask = float(q.get("bp", 0)), float(q.get("ap", 0))
        bs, as_ = float(q.get("bs", 0) or 0), float(q.get("as", 0) or 0)
        t = parse_ts(q.get("t"))
        if not t: return None
        age = (utc_now() - t).total_seconds()
        if age < -5 or age > MAX_OPTION_QUOTE_AGE or ask <= 0 or bid < 0 or ask < bid: return None
        mid = (ask + bid) / 2
        return {"bid": bid, "ask": ask, "bid_size": bs, "ask_size": as_, "mid": mid,
                "spread": ask - bid, "spread_percent": (ask - bid) / mid if mid > 0 else 1.0, "age": age}
    except (TypeError, ValueError): return None
def extract_greeks(snapshot):
    g = (snapshot or {}).get("greeks") or {}
    return {n: safe_float(g.get(n)) for n in ("delta", "gamma", "theta", "vega")}
def get_contracts_for_symbol(underlying, opt_type, price):
    win = max(2.0, round(price * STRIKE_WINDOW_PCT, 2))
    params = {"underlying_symbols": underlying, "status": "active", "type": opt_type,
              "strike_price_gte": f"{price - win:.2f}", "strike_price_lte": f"{price + win:.2f}", "limit": 1000}
    if underlying == PRIMARY_SYMBOL: params["expiration_date"] = today_str()
    else:
        params["expiration_date_gte"] = today_str()
        params["expiration_date_lte"] = (today_ny() + timedelta(days=STOCK_MAX_DTE)).isoformat()
    r = trading_api("GET", "/v2/options/contracts", params)
    return [c for c in (r.get("option_contracts") or []) if OPTION_RE.match(str(c.get("symbol", "")).strip()) and c.get("status") == "active" and c.get("tradable") is not False]
def _enrich_chain_metrics(chain, price):
    by_k = {}
    for t in ("call", "put"):
        for l in chain[t]: by_k.setdefault(l["strike"], {})[t] = l
    both = [k for k, v in by_k.items() if len(v) == 2]
    chain["atm"] = chain["straddle"] = chain["parity"] = None
    if both:
        k = min(both, key=lambda x: abs(x - price))
        c, p = by_k[k]["call"]["quote"]["mid"], by_k[k]["put"]["quote"]["mid"]
        chain.update(atm=k, straddle=c + p, parity=k + c - p)
    calls_up = [l for l in chain["call"] if l["strike"] >= price and l["oi"] > 0]
    puts_dn = [l for l in chain["put"] if l["strike"] <= price and l["oi"] > 0]
    chain["call_wall"] = max(calls_up, key=lambda l: l["oi"])["strike"] if calls_up else None
    chain["put_wall"] = max(puts_dn, key=lambda l: l["oi"])["strike"] if puts_dn else None
    S = chain.get("parity") or price
    N = lambda x: 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
    for typ in ("call", "put"):
        for leg in chain[typ]:
            if leg["greeks"].get("delta") is not None: continue
            rem_min = max(15, (960 - minutes_ny()) + leg["dte"] * 390)
            T = rem_min / 525600.0; sqrtT = math.sqrt(T); K, mid = leg["strike"], leg["quote"]["mid"]
            lo, hi, v, value = 0.05, 3.0, 0.25, mid
            for _ in range(45):
                v = 0.5 * (lo + hi); denom = v * sqrtT
                if denom <= 1e-9: break
                d1 = clamp((math.log(max(S, 1e-6) / max(K, 1e-6)) + 0.5 * v * v * T) / denom, -10.0, 10.0)
                call_px = S * N(d1) - K * N(d1 - denom)
                value = call_px if typ == "call" else call_px - S + K
                if value > mid: hi = v
                else: lo = v
            if abs(value - mid) > 0.05: continue
            denom = max(v * sqrtT, 1e-6)
            d1 = clamp((math.log(max(S, 1e-6) / max(K, 1e-6)) + 0.5 * v * v * T) / denom, -10.0, 10.0)
            pdf = math.exp(-0.5 * d1 * d1) / math.sqrt(2.0 * math.pi)
            delta_val = N(d1) if typ == "call" else N(d1) - 1.0
            leg["greeks"] = {"delta": clamp(delta_val, -0.99, 0.99), "gamma": min(pdf / max(S * denom, 1e-6), 2.0),
                             "theta": -(S * pdf * v / (2.0 * sqrtT)) * (390.0 / 525600.0), "vega": None}
    return chain
def build_chain_for_symbol(underlying, price):
    raw = {"call": get_contracts_for_symbol(underlying, "call", price), "put": get_contracts_for_symbol(underlying, "put", price)}
    syms = [c["symbol"] for t in raw for c in raw[t]]
    if not syms: raise EntryBlocked(f"لا عقود متاحة لـ {underlying}.")
    snaps = get_option_snapshots(syms)
    chain = {"call": [], "put": [], "underlying": underlying, "dte": 0, "expirations": []}
    exp_set, dte_list = set(), []
    for t in ("call", "put"):
        for c in raw[t]:
            q = extract_quote(snaps.get(c["symbol"]))
            if not q: continue
            dte = max(0, (date.fromisoformat(c["expiration_date"]) - today_ny()).days)
            exp_set.add(c["expiration_date"]); dte_list.append(dte)
            chain[t].append({"symbol": c["symbol"], "underlying": underlying, "type": t,
                             "strike": float(c["strike_price"]), "expiration": c["expiration_date"],
                             "dte": dte, "quote": q, "greeks": extract_greeks(snaps.get(c["symbol"])),
                             "oi": int(safe_float(c.get("open_interest"), 0) or 0)})
    chain["dte"], chain["expirations"] = (min(dte_list) if dte_list else 0), sorted(exp_set)
    if len(chain["call"]) + len(chain["put"]) == 0: raise EntryBlocked(f"لا quotes حديثة لـ {underlying}")
    return _enrich_chain_metrics(chain, price)
def slice_chain_by_expiration(chain, price, exp_str):
    dte = max(0, (date.fromisoformat(exp_str) - today_ny()).days)
    return _enrich_chain_metrics({
        "call": [l for l in chain["call"] if l["expiration"] == exp_str],
        "put": [l for l in chain["put"] if l["expiration"] == exp_str],
        "underlying": chain["underlying"], "dte": dte, "expirations": [exp_str]}, price)
def liquid_legs(chain, typ, dmin, dmax, max_sp_pct, diag=None):
    out = []
    for l in chain[typ]:
        q, d = l["quote"], l["greeks"].get("delta")
        if d is None: bump(diag, "no_delta"); continue
        if not dmin <= abs(d) <= dmax: bump(diag, "delta_range"); continue
        if (typ == "call" and d <= 0) or (typ == "put" and d >= 0): bump(diag, "wrong_delta_sign"); continue
        if q["bid"] <= 0: bump(diag, "no_bid"); continue
        if q["spread_percent"] > max_sp_pct: bump(diag, "wide_spread"); continue
        if l.get("oi", 0) < MIN_OPEN_INTEREST: bump(diag, "low_oi"); continue
        out.append(l)
    return out
def vol_state(symbol, ind, chain, dte_override=None):
    dte = dte_override if dte_override is not None else (chain.get("dte", 0) if chain else 0)
    rem = max(1, (960 - minutes_ny()) + dte * 390)
    c = ind["closes"][-31:]
    rets = [(c[i] - c[i - 1]) / c[i - 1] for i in range(1, len(c))]
    proj = std(rets) * ind["price"] * math.sqrt(rem) * 0.8
    straddle = chain.get("straddle") if chain else None
    dl = daily_levels(symbol)
    prev_range = dl["range"] if dl else None
    return {"iv_ratio": (straddle / proj) if (straddle and proj > 0) else 1.0,
            "range_used": (ind["day_hi"] - ind["day_lo"]) / max(prev_range, 1.0) if prev_range else 0.5,
            "straddle": straddle, "remaining": rem}
def collect_levels(symbol, price, ind, chain, scale):
    lv = []
    dl = daily_levels(symbol)
    if dl: lv += [dl["high"], dl["low"], dl["close"]]
    if ind["or_hi"]: lv += [ind["or_hi"], ind["or_lo"]]
    lv += [ind["day_hi"], ind["day_lo"]]
    step = 5 if price >= 200 else 2.5 if price >= 50 else 1
    base = math.floor(price / step) * step
    lv += [base, base + step]
    if chain: lv += [x for x in (chain.get("call_wall"), chain.get("put_wall")) if x]
    up = sorted(x for x in lv if x > price + 0.03)
    dn = sorted((x for x in lv if x < price - 0.03), reverse=True)
    return {"room_up": (up[0] - price) / scale if up else 3.0,
            "room_dn": (price - dn[0]) / scale if dn else 3.0,
            "target_up": next((x for x in up if x - price >= 0.8 * scale), None),
            "target_dn": next((x for x in dn if price - x >= 0.8 * scale), None)}
W_SPY = {"trend1": 10, "trend5": 6, "vwap": 10, "mom": 6, "rsi": 5, "vol": 7, "orb": 10, "top50": 14, "parity": 6, "analog": 14, "vpos": 8}
W_STK = {"trend1": 14, "trend5": 10, "vwap": 12, "mom": 10, "rsi": 6, "vol": 10, "orb": 12, "top50": 14, "parity": 4, "vpos": 8}
def score_asset(symbol, ind, chain, vs, regime, top50_data, analog, levels):
    is_spy, (p, scale) = (symbol == PRIMARY_SYMBOL), (ind["price"], ind["scale"])
    z, cl, r = (p - ind["vwap"]) / ind["sigma"], ind["closes"], ind["rsi"]
    e3, e8 = ema(ind["closes5"], 3), ema(ind["closes5"], 8)
    orv = vpos = 0.0
    if ind["or_hi"]:
        if p > ind["or_hi"]: orv = 1.0 if p - ind["or_hi"] < 1.2 * scale else 0.4
        elif p < ind["or_lo"]: orv = -1.0 if ind["or_lo"] - p < 1.2 * scale else -0.4
        if p < ind["vwap"] and p < ind["or_lo"]: vpos = -1.0
        elif p > ind["vwap"] and p > ind["or_hi"]: vpos = 1.0
    c = {
        "trend1": clamp((ind["ema9"] - ind["ema21"]) / (0.35 * scale), -1, 1),
        "trend5": 0.0 if (e3 is None or e8 is None) else (1.0 if e3 > e8 and p > e8 else (-1.0 if e3 < e8 and p < e8 else (0.3 if e3 > e8 else -0.3))),
        "vwap": clamp(z / 1.5, -1, 1) if (regime == "TREND" or abs(z) <= 2.2) else -0.3 * sign(z),
        "mom": clamp((cl[-1] - cl[-4]) / (ind["atr1"] * math.sqrt(3)) / 1.5, -1, 1),
        "rsi": clamp((r - 50) / 20, -1, 1) if regime == "TREND" else (0.3 if r < 22 else -0.3 if r > 78 else clamp((r - 50) / 20, -1, 1)),
        "vol": clamp(ind["vr"] - 1, 0, 1) * sign(p - ind["prev"]),
        "orb": orv, "vpos": vpos,
        "top50": top50_data["bias"] if is_spy else clamp(0.6 * top50_data["scores"].get(symbol, 0.0) + 0.4 * (top50_data["pharma_bias"] if symbol in PHARMA_SET else top50_data["tech_bias"]), -1, 1),
        "parity": clamp((chain["parity"] - p) / (0.3 * scale), -1, 1) if chain and chain.get("parity") else 0.0}
    if is_spy:
        v = clamp((analog["p_up"] - 0.5) / 0.15, -1, 1) if analog else 0.0
        c["analog"] = (v if sign(analog["mean"]) == sign(analog["p_up"] - 0.5) else v * 0.5) if analog else 0.0
    w = dict(W_SPY if is_spy else W_STK)
    if regime == "RANGE":
        for k in ("trend1", "mom", "vol", "orb", "trend5"): w[k] *= 0.35
        c["mr"], w["mr"] = (clamp(-z / 2.0, -1, 1) if abs(z) >= 1.2 else 0.0), 14
    S = sum(w[k] * c[k] for k in c)
    d = 1 if S >= DIR_THRESHOLD else -1 if S <= -DIR_THRESHOLD else 0
    adj = pen = 0.0
    trend_run = ind["er"] >= 0.30
    if d:
        adj = max(10 * clamp(((levels["room_up"] if d > 0 else levels["room_dn"]) - 0.7) / 1.0, -1, 1), -3.0 if trend_run else -6.0)
    if not trend_run and ((d > 0 and (ind["day_hi"] - p) < 0.3 * scale) or (d < 0 and (p - ind["day_lo"]) < 0.3 * scale)):
        if vs["range_used"] > 1.8: pen += 10
        elif vs["range_used"] > 1.3: pen += 5
    if DEAD_ZONE[0] <= minutes_ny() <= DEAD_ZONE[1]: pen += 3
    if vs["iv_ratio"] > IV_EXPENSIVE: pen += IV_PENALTY
    if not is_spy and d != 0 and sign(top50_data["bias"]) == d and abs(top50_data["bias"]) >= 0.35: adj += 4.0
    return {"symbol": symbol, "S": S, "dir": d, "conv": clamp(abs(S) + adj - pen, 0, 100),
            "parts": {k: round(w[k] * c[k], 1) for k in c}, "adj": adj, "pen": pen, "z": z}
def meta_features(sc, analog, ev_ratio, vs, regime):
    d = sc["dir"] or 1
    edge = (analog["p_up"] - 0.5) * d * 4 if analog else 0.0
    return [1.0, sc["conv"] / 100, edge, clamp(ev_ratio if ev_ratio is not None else 0.0, -0.2, 0.5) * 2,
            clamp(vs["range_used"], 0, 2) - 1, 1.0 if regime == "RANGE" else 0.0,
            1.0 if minutes_ny() >= 13 * 60 + 30 else 0.0, clamp(vs["iv_ratio"], 0.5, 1.8) - 1]
def meta_predict(x): return 1 / (1 + math.exp(-clamp(sum(w * v for w, v in zip(STATE["meta_w"], x)), -30, 30)))
def meta_train(x, y):
    p = meta_predict(x)
    for i in range(len(x)): STATE["meta_w"][i] += 0.05 * ((y - p) * x[i] - 0.001 * STATE["meta_w"][i])
    STATE["meta_n"] += 1
def ts_update(strategy, win):
    if not strategy: return
    st = STATE["ts"].setdefault(strategy, {"w": 0.0, "l": 0.0})
    st["w" if win else "l"] += 1
    if st["w"] + st["l"] > 200: st["w"] *= 0.9; st["l"] *= 0.9
def perf_mult():
    t = LEDGER["closed_trades"][-20:]
    return clamp(0.6 + (sum(1 for x in t if x["pnl"] > 0) / len(t)) * 0.8, 0.6, 1.3) if len(t) >= 10 else 1.0
def leg_change(leg, move, horizon):
    g = leg["greeks"]; delta, gamma, theta = g.get("delta") or 0.0, g.get("gamma") or 0.0, g.get("theta") or 0.0
    return delta * move + 0.5 * gamma * move * move - min(leg["quote"]["mid"] * 0.4, abs(theta) * horizon / 390.0)
def candidate_ev(c, moves):
    if not moves: return None
    pn = [clamp(leg_change(c["leg"], m, SHADOW_HORIZON), c["clip_lo"], c["clip_hi"]) for m in moves]
    return (sum(pn) / len(pn) - 0.5 * c["leg"]["quote"]["spread"]) / c["max_loss_ps"]
def build_best_single_from_chain(underlying, typ, chain, moves, diag=None):
    max_sp = MAX_SPREAD_PERCENT_SPY if underlying == PRIMARY_SYMBOL else MAX_SPREAD_PERCENT_STK
    legs = []
    for l in liquid_legs(chain, typ, TARGET_DELTA_MIN, TARGET_DELTA_MAX, max_sp, diag):
        if MIN_OPTION_ASK <= l["quote"]["ask"] <= MAX_OPTION_ASK: legs.append(l)
        else: bump(diag, "ask_range")
    legs.sort(key=lambda l: abs(abs(l["greeks"]["delta"]) - TARGET_DELTA) + l["quote"]["spread_percent"] * 1.5)
    best = None
    for l in legs[:5]:
        ask = l["quote"]["ask"]
        c = {"underlying": underlying, "strategy": f"{underlying}_{typ.upper()}", "kind": "SINGLE", "leg": l,
             "max_loss_ps": ask * SINGLE_RISK_FRACTION, "cost_ps": ask, "clip_lo": -ask, "clip_hi": 1e9, "limit_cap": ask * 1.08}
        c["ev"] = candidate_ev(c, moves)
        if best is None or ((c["ev"] if c["ev"] is not None else -9.0) - (c["leg"]["quote"]["spread_percent"] - min(c["leg"].get("oi", 0), 5000) / 50000.0) * 0.25) > ((best["ev"] if best["ev"] is not None else -9.0) - (best["leg"]["quote"]["spread_percent"] - min(best["leg"].get("oi", 0), 5000) / 50000.0) * 0.25):
            best = c
    return best
def select_best_candidate(underlying, typ, price, ind, chain, moves, diag=None, conv=0.0):
    if underlying == PRIMARY_SYMBOL: return build_best_single_from_chain(underlying, typ, chain, moves, diag), chain
    expirations = chain.get("expirations") or []
    if not expirations: return None, chain
    best_overall, best_chain = None, chain
    c_arr = ind["closes"][-31:]
    rets = [(c_arr[i] - c_arr[i - 1]) / c_arr[i - 1] for i in range(1, len(c_arr))]
    for exp_str in expirations:
        sub_chain = slice_chain_by_expiration(chain, price, exp_str)
        exp_moves = moves
        if exp_moves is None:
            step = std(rets) * price * math.sqrt(SHADOW_HORIZON) * (1.0 if typ == "call" else -1.0)
            p_win = 0.5 + STK_EDGE_MAX * clamp((conv - CONV_MIN) / (100 - CONV_MIN), 0, 1)
            wins = round(p_win * 100)
            exp_moves = [step] * wins + [-step] * (100 - wins)
        cand = build_best_single_from_chain(underlying, typ, sub_chain, exp_moves, diag)
        if cand:
            score_c = (cand["ev"] if cand["ev"] is not None else 0.0) * 10 - cand["leg"]["quote"]["spread_percent"] * 5
            if best_overall is None or score_c > best_overall[0]:
                best_overall, best_chain = (score_c, cand), sub_chain
    return (best_overall[1] if best_overall else None), best_chain
def get_buying_power():
    a = get_account()
    bp = safe_float(a.get("options_buying_power"), safe_float(a.get("buying_power"), 0.0))
    if not bp or bp <= 0: raise EntryBlocked("Buying power غير كافٍ.")
    return bp
def size_position(c, equity, conv, meta_mult):
    frac = min((RISK_BASE + (RISK_MAX - RISK_BASE) * clamp((conv - CONV_MIN) / (100 - CONV_MIN), 0, 1)) * meta_mult * perf_mult(), RISK_MAX * 1.2)
    q = max(0, int(min(math.floor(equity * frac / (c["max_loss_ps"] * 100)),
                        math.floor(equity * MAX_PREMIUM_FRACTION / (c["cost_ps"] * 100)),
                        math.floor(get_buying_power() / (c["cost_ps"] * 100)), MAX_CONTRACTS)))
    return max(1, q // 2) if (q >= 2 and STATE.get("consecutive_losses", 0) >= 1) else q
FINAL = {"filled", "canceled", "expired", "rejected", "done_for_day"}
def get_order(oid): return trading_api("GET", f"/v2/orders/{oid}") if oid else None
def cancel_order(oid):
    try: trading_api("DELETE", f"/v2/orders/{oid}"); return True
    except APIError as exc: log.error("CANCEL FAILED %s: %s", oid, exc); return False
def validate_qty(q):
    if not isinstance(q, int) or q < 1 or q > MAX_CONTRACTS: raise SafetyHalt("كمية خارج الحدود.")
def validate_symbol(s):
    if not OPTION_RE.match(str(s or "")): raise SafetyHalt(f"رمز خيارات غير صالح: {s}")
def submit_order_payload(payload):
    validate_qty(int(payload.get("qty", 0)))
    cid = f"SAFAA116-{today_ny().strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"; payload["client_order_id"] = cid
    try: r = trading_api("POST", "/v2/orders", payload=payload)
    except APIError as err:
        try: r = trading_api("GET", "/v2/orders:by_client_order_id", {"client_order_id": cid})
        except APIError: raise err
    if not isinstance(r, dict) or not r.get("id"): raise APIError("لم يؤكد الوسيط الأمر.")
    LEDGER["orders"][r["id"]] = {"id": r["id"], "status": r.get("status"), "created_at": utc_iso(), "updated_at": utc_iso(), "filled_qty": 0, "avg": None}
    save_ledger(); return r
def update_order_record(oid, order):
    rec = LEDGER["orders"].get(oid)
    if rec:
        rec.update(status=order.get("status"), filled_qty=int(safe_float(order.get("filled_qty"), 0) or 0),
                   avg=safe_float(order.get("filled_avg_price")), updated_at=utc_iso())
        save_ledger()
def entry_frac_price(meta, snaps, frac):
    q = extract_quote(snaps.get(meta["symbol"]))
    if not q: raise EntryBlocked("لا سعر حديث للعقد.")
    if q["ask"] > meta["limit_cap"]: raise EntryBlocked("السعر ابتعد عن الحد.")
    return round(max(0.01, q["bid"] + frac * (q["ask"] - q["bid"])), 2)
def submit_entry(meta, step):
    validate_symbol(meta["symbol"])
    price = entry_frac_price(meta, get_option_snapshots([meta["symbol"]]), ENTRY_STEPS[step])
    r = submit_order_payload({"symbol": meta["symbol"], "qty": str(meta["quantity"]), "side": "buy", "type": "limit",
                              "time_in_force": "day", "limit_price": f"{price:.2f}", "position_intent": "buy_to_open"})
    meta.update(status="PENDING_ENTRY", entry_step=step, step_at=utc_iso(), entry_limit=abs(price),
                entry_filled=0, entry_average_price=None, exit_order_id=None, exit_attempts=0,
                last_exit_fail_at=None, realized_pnl=meta.get("realized_pnl", 0.0), order_id=r["id"], profit_shield_active=False)
    meta.setdefault("created_at", utc_iso()); STATE["position_meta"][r["id"]] = meta; save_state()
    ledger_event("ENTRY_SUBMITTED", {"order": r["id"], "strategy": meta["strategy"], "step": step})
    log.info("ENTRY SUBMITTED | %s | Qty=%s | Step=%s", meta["strategy"], meta["quantity"], step); return r
def entry_window_ok():
    return not STATE.get("halted") and entry_time_allowed() and not force_exit_time_reached() and not news_state() and market_open()
def handle_entry_order(oid, meta):
    if meta.get("status") != "PENDING_ENTRY": return
    order = get_order(meta.get("order_id", oid))
    if not order: return
    update_order_record(oid, order)
    status, filled = str(order.get("status", "")).lower(), int(safe_float(order.get("filled_qty"), 0) or 0)
    if status in FINAL:
        if filled > 0:
            avg = abs(safe_float(order.get("filled_avg_price"), meta.get("entry_limit", 0.0)))
            meta.update(status="OPEN", entry_filled=filled, entry_average_price=avg, risk_base=avg,
                        opened_at=utc_iso(), peak_return=0.0, partial_done=False, profit_shield_active=False)
            STATE["trades_today"] += 1; save_state()
            notify_local(f"تم الدخول | {meta['strategy']} × {filled} @ {avg:.2f}")
        else:
            STATE["position_meta"].pop(oid, None); save_state()
            nxt = int(meta.get("entry_step", 0)) + 1
            if nxt < len(ENTRY_STEPS) and entry_window_ok():
                try: submit_entry(meta, nxt); log.info("ENTRY ESCALATED -> step %s", nxt)
                except (EntryBlocked, APIError) as exc: log.warning("ENTRY ESCALATION STOPPED: %s", exc)
            else: log.info("ENTRY NOT FILLED (no more steps).")
        return
    if seconds_since(meta.get("step_at")) > ENTRY_STEP_SECONDS or force_exit_time_reached() or not market_open():
        cancel_order(meta.get("order_id", oid))
def pnl_per_share(meta, exit_avg): return exit_avg - safe_float(meta.get("entry_average_price"), 0.0)
def handle_exit_order(oid, meta):
    xid = meta.get("exit_order_id")
    if not xid: meta["status"] = "OPEN"; save_state(); return
    order = get_order(xid)
    if not order: return
    update_order_record(xid, order)
    status, filled = str(order.get("status", "")).lower(), int(safe_float(order.get("filled_qty"), 0) or 0)
    if status in FINAL:
        reason = meta.get("exit_reason")
        if filled > 0:
            avg = abs(safe_float(order.get("filled_avg_price"), 0.0))
            meta["realized_pnl"] = meta.get("realized_pnl", 0.0) + pnl_per_share(meta, avg) * filled * 100
            meta["entry_filled"] = int(meta["entry_filled"]) - filled
        meta["exit_order_id"] = meta["exit_qty"] = None
        if meta["entry_filled"] <= 0:
            total = meta.get("realized_pnl", 0.0)
            STATE["consecutive_losses"] = STATE["consecutive_losses"] + 1 if total < 0 else 0
            if total < 0: STATE["last_loss_at"] = utc_iso()
            ts_update(meta["strategy"], total > 0)
            LEDGER["closed_trades"].append({"order": oid, "strategy": meta["strategy"], "pnl": total, "reason": reason, "closed_at": utc_iso()})
            STATE["position_meta"].pop(oid, None); save_state(); save_ledger()
            ledger_event("TRADE_CLOSED", {"order": oid, "pnl": total, "reason": reason})
            notify_local(f"إغلاق {meta['strategy']} | السبب: {reason} | النتيجة: {format_money(total)}")
        else:
            meta["status"] = "OPEN"
            if reason == "PARTIAL" and filled > 0: meta["partial_done"] = True
            else: meta["exit_attempts"], meta["last_exit_fail_at"] = int(meta.get("exit_attempts", 0)) + 1, utc_iso()
            save_state()
        return
    if seconds_since(meta.get("exit_submitted_at")) > EXIT_ORDER_TIMEOUT: cancel_order(xid)
def process_orders():
    for oid, meta in list(STATE["position_meta"].items()):
        try:
            if meta.get("status") == "PENDING_ENTRY": handle_entry_order(oid, meta)
            elif meta.get("status") == "PENDING_EXIT": handle_exit_order(oid, meta)
        except APIError as exc: log.error("ORDER API ERROR %s: %s", oid, exc)
        except SafetyHalt: raise
        except Exception: log.exception("ORDER ERROR %s", oid)
    save_state()
def get_option_positions():
    r = trading_api("GET", "/v2/positions")
    if not isinstance(r, list): raise APIError("تعذر قراءة المراكز.")
    out = []
    for p in r:
        if str(p.get("asset_class", "")).lower() != "us_option": continue
        sym, qty = str(p.get("symbol", "")).strip(), safe_float(p.get("qty"), 0.0)
        if OPTION_RE.match(sym) and qty:
            out.append({"symbol": sym, "signed": int(round(abs(qty) if str(p.get("side")).lower() == "long" else -abs(qty)))})
    return out
def expected_positions():
    exp = {}
    for m in STATE["position_meta"].values():
        q = int(m.get("entry_filled", 0))
        if m.get("status") == "OPEN" and q > 0: exp[m["symbol"]] = exp.get(m["symbol"], 0) + q
    return exp
def reconcile():
    if any_pending_orders(): return True
    actual, exp = {p["symbol"]: p["signed"] for p in get_option_positions()}, expected_positions()
    bad = [(s, exp.get(s, 0), actual.get(s, 0)) for s in set(actual) | set(exp) if exp.get(s, 0) != actual.get(s, 0)]
    STATE["last_reconciliation"] = utc_iso(); save_state()
    if bad:
        for s, e, a in bad: log.critical("MISMATCH %s expected=%s actual=%s", s, e, a)
        halt_bot("اختلاف بين المراكز الفعلية والسجل المحلي.", "RECONCILE")
        notify_local("اختلاف في المراكز، إيقاف احترازي."); return False
    return True
def periodic_reconcile():
    prev = parse_ts(STATE.get("last_reconciliation"))
    return True if (prev and (utc_now() - prev).total_seconds() < RECONCILE_INTERVAL) else reconcile()
def position_mark(meta, snaps):
    q = extract_quote(snaps.get(meta["symbol"]))
    return {"ret": (q["bid"] - meta["entry_average_price"]) / meta["entry_average_price"]} if q else None
def decide_exit(meta, ret, held, underlying_price):
    peak = max(meta.get("peak_return", 0.0), ret)
    meta["peak_return"], meta["last_return"], d = peak, ret, meta.get("dir", 1)
    if ret <= -HARD_STOP: return "HARD_STOP"
    if peak >= SHIELD_TRIGGER:
        if not meta.get("profit_shield_active"):
            meta["profit_shield_active"] = True
            log.info("تفعيل درع حماية الربح | %s | القمة=%.1f%%", meta["strategy"], peak * 100)
        if ret <= SHIELD_FLOOR: return "PROFIT_SHIELD_LOCK"
    if not meta.get("partial_done") and int(meta["entry_filled"]) >= 2 and ret >= PARTIAL_AT: return "PARTIAL"
    if meta.get("partial_done") and ret <= 0.10: return "POST_PARTIAL_LOCK"
    if ret >= TP_FULL: return "TAKE_PROFIT"
    if peak >= TRAIL_STAGE_2 and peak - ret >= max(0.08, 0.22 * peak): return "TIGHT_TRAILING_PROFIT"
    if peak >= TRAIL_STAGE_1 and peak - ret >= max(0.07, 0.30 * peak): return "TRAILING_PROFIT"
    if peak >= 0.14 and ret > 0.04:
        t50_ts, t50_data = _CACHE["top50"]
        if (time.time() - t50_ts) <= TOP50_MAX_CACHE_AGE:
            top50_bias = t50_data.get("bias", 0.0)
            if (d > 0 and top50_bias <= -0.35) or (d < 0 and top50_bias >= 0.35): return "TOP50_REVERSAL_LOCK"
    inval = meta.get("inval")
    if underlying_price and inval and held >= 90 and (underlying_price - inval) * d < 0: return "INVALIDATION"
    tgt = meta.get("target")
    if underlying_price and tgt and ret > 0.05 and (underlying_price - tgt) * d >= -0.02 and peak < TRAIL_STAGE_1:
        return "PARTIAL" if (not meta.get("partial_done") and int(meta["entry_filled"]) >= 2) else "TARGET_LEVEL"
    sc = CTX.get("score")
    if sc and sc.get("symbol") == meta.get("underlying") and held >= 120 and sc["dir"] == -d and sc["conv"] >= REVERSAL_CONV and ret < 0.15:
        return "REVERSAL"
    if held > TIME_STOP_SEC and abs(ret) < 0.06 and not meta.get("partial_done") and peak < SHIELD_TRIGGER:
        return "TIME_STOP"
    return None
def exit_position(oid, meta, qty, reason, snaps, market=False):
    if meta.get("exit_order_id"): return
    attempts = int(meta.get("exit_attempts", 0))
    if attempts > 0 and meta.get("last_exit_fail_at") and seconds_since(meta.get("last_exit_fail_at")) < EXIT_RETRY_COOLDOWN_SEC: return
    if attempts >= 2 or (reason in ("TIME_EXIT", "MARKET_CLOSED_EXIT", "NEWS_EXIT", "PROFIT_SHIELD_LOCK") and attempts >= 1): market = True
    validate_symbol(meta["symbol"])
    q = extract_quote(snaps.get(meta["symbol"]))
    p = {"symbol": meta["symbol"], "qty": str(qty), "side": "sell", "time_in_force": "day", "position_intent": "sell_to_close"}
    if market or not q: p["type"] = "market"
    else: p.update(type="limit", limit_price=f"{max(0.01, round(q['bid'] - max(0.01, q['bid'] * 0.04) * (1 + attempts), 2)):.2f}")
    r = submit_order_payload(p)
    meta.update(exit_order_id=r["id"], exit_submitted_at=utc_iso(), exit_qty=qty, exit_reason=reason, status="PENDING_EXIT")
    save_state()
    ledger_event("EXIT_SUBMITTED", {"entry": oid, "exit": r["id"], "reason": reason, "market": p.get("type") == "market"})
    log.warning("EXIT %s | %s | Qty=%s | %s", reason, meta["strategy"], qty, p.get("type"))
def live_underlying_price(underlying):
    if underlying == PRIMARY_SYMBOL and CTX.get("ind") and CTX.get("ts", 0) > time.time() - 180:
        return CTX["ind"]["price"]
    try:
        bs = get_symbol_bars(underlying, hours=2)
        return bs[-1]["close"] if bs else None
    except Exception:
        try:
            q = data_api("GET", f"/v2/stocks/{underlying}/quotes/latest", {"feed": FEED}).get("quote") or {}
            bp, ap = safe_float(q.get("bp")), safe_float(q.get("ap"))
            return ((bp + ap) / 2.0) if (bp and ap and bp > 0 and ap > 0) else None
        except Exception: return None
def manage_one(oid, meta):
    qty = int(meta.get("entry_filled", 0))
    if qty <= 0: return
    if not market_open():
        log_throttled("closed_pos", 600, f"مركز مفتوح والسوق مغلق: {meta['symbol']}"); return
    try: snaps = get_option_snapshots([meta["symbol"]])
    except APIError as exc: log.error("SNAPSHOT ERROR %s: %s", oid, exc); snaps = {}
    mark = position_mark(meta, snaps)
    forced = ("TIME_EXIT" if force_exit_time_reached() else "CARRYOVER_EXIT" if meta.get("carryover")
              else "NEWS_EXIT" if news_state() == "FLAT" else None)
    if forced: exit_position(oid, meta, qty, forced, snaps, market=(mark is None)); return
    u_price = live_underlying_price(meta.get("underlying", PRIMARY_SYMBOL))
    if mark is None:
        since = meta.setdefault("no_quote_since", utc_iso()); save_state()
        inval, d = meta.get("inval"), meta.get("dir", 1)
        broken = bool(u_price and inval and (u_price - inval) * d < 0)
        log.warning("لا سعر حديث للمركز %s", oid)
        if broken or seconds_since(since) >= NO_QUOTE_EXIT_SEC:
            exit_position(oid, meta, qty, "NO_QUOTE_EXIT", snaps, market=True)
        return
    meta.pop("no_quote_since", None)
    reason = decide_exit(meta, mark["ret"], seconds_since(meta.get("opened_at")), u_price)
    log.info("POSITION %s | ret=%.1f%% | peak=%.1f%% | shield=%s | %s",
             meta["strategy"], mark["ret"] * 100, meta.get("peak_return", 0) * 100, meta.get("profit_shield_active", False), reason or "HOLD")
    save_state()
    if reason == "PARTIAL": exit_position(oid, meta, max(1, qty // 2), "PARTIAL", snaps)
    elif reason: exit_position(oid, meta, qty, reason, snaps)
def manage_positions():
    for oid, meta in list(STATE["position_meta"].items()):
        if meta.get("status") != "OPEN": continue
        try: manage_one(oid, meta)
        except SafetyHalt as exc: halt_bot(str(exc)); return
        except APIError as exc: log.error("MANAGE API ERROR %s: %s", oid, exc)
        except Exception: log.exception("MANAGE ERROR %s", oid)
def build_context():
    sb = session_bars(get_symbol_bars(PRIMARY_SYMBOL, hours=8))
    if len(sb) < MIN_SESSION_BARS: raise MarketDataUnavailable("جلسة قصيرة.")
    ind, rows = compute_indicators(sb), day_feature_rows(sb)
    feat = rows[-1]["feat"] if rows and rows[-1]["i"] == len(sb) - 1 else None
    CTX.update(ind=ind, sb=sb, feat=feat, regime=classify_regime(ind), ts=time.time(),
               candle_id=hashlib.sha256(f"{PRIMARY_SYMBOL}|{ind['t']}".encode()).hexdigest()[:24])
    return CTX
def record_shadow(sc, ind, pick, mx, taken, why):
    LEDGER["shadow"].append({"id": make_id("SH"), "t": ind["t"], "price": ind["price"], "scale": ind["scale"],
                             "dir": sc["dir"], "conv": round(sc["conv"], 1), "pick": pick, "mx": mx,
                             "taken": taken, "why": why, "resolved": False, "hour": ny_now().hour})
    LEDGER["shadow"] = LEDGER["shadow"][-1500:]; save_ledger()
def resolve_shadow():
    sb = CTX.get("sb")
    if not sb: return
    now, changed = utc_now(), False
    for rec in LEDGER["shadow"][-250:]:
        if rec.get("resolved"): continue
        t0 = parse_ts(rec["t"])
        if not t0: rec.update(resolved=True, y=None); changed = True; continue
        if t0.astimezone(NY).date() != today_ny(): rec.update(resolved=True, y=None); changed = True; continue
        target = t0 + timedelta(minutes=SHADOW_HORIZON)
        if now < target + timedelta(minutes=1): continue
        later = [b for b in sb if b["t"] >= target]
        if not later: continue
        fwd = (later[0]["close"] - rec["price"]) / rec["scale"]
        dret = rec["dir"] * fwd; y = 1 if dret > SHADOW_WIN_ATR else 0
        rec.update(resolved=True, fwd=round(fwd, 3), dret=round(dret, 3), y=y)
        meta_train(rec["mx"], y); ts_update(rec.get("pick"), y); changed = True
    if changed: save_ledger(); save_state()
def validate_entry(d):
    ensure_not_halted()
    if not market_open(): raise EntryBlocked("السوق مغلق.")
    if not entry_time_allowed(): raise EntryBlocked("خارج وقت الدخول.")
    if force_exit_time_reached(): raise EntryBlocked("وقت الإغلاق.")
    if news_state(): raise EntryBlocked("نافذة خبر اقتصادي.")
    check_daily_risk()
    if len(STATE["position_meta"]) >= MAX_OPEN_POSITIONS: raise EntryBlocked("حد المراكز المفتوحة (1).")
    if STATE["trades_today"] >= MAX_TRADES_PER_DAY: raise EntryBlocked("حد صفقات اليوم.")
    if STATE["consecutive_losses"] >= MAX_CONSECUTIVE_LOSSES: raise EntryBlocked("خسائر متتالية.")
    last_loss = STATE.get("last_loss_at")
    if last_loss:
        left = LOSS_COOLDOWN_SEC - seconds_since(last_loss)
        if left > 0: raise EntryBlocked(f"تهدئة بعد خسارة ({int(left)} ثانية متبقية)")
def evaluate_symbol_opportunity(symbol, top50_data, is_primary=False):
    if is_primary:
        ind, regime, analog = CTX["ind"], CTX["regime"], analog_forecast(CTX.get("feat"))
    else:
        sb = session_bars(get_symbol_bars(symbol, hours=8))
        if len(sb) < MIN_SESSION_BARS: return None
        ind, analog = compute_indicators(sb), None
        regime = classify_regime(ind)
    price, scale = ind["price"], ind["scale"]
    try: chain = build_chain_for_symbol(symbol, price)
    except (APIError, EntryBlocked) as exc: note_reject(f"{symbol} chain: {exc}"); return None
    vs, levels = vol_state(symbol, ind, chain), collect_levels(symbol, price, ind, chain, scale)
    sc = score_asset(symbol, ind, chain, vs, regime, top50_data, analog, levels)
    if is_primary: CTX["score"] = sc
    d, conv = sc["dir"], sc["conv"]
    need, is_pre_breakout = CONV_MIN + (LATE_CONV_BONUS if minutes_ny() >= 13 * 60 + 30 else 0), False
    if ind.get("squeeze") and vs["iv_ratio"] < 1.15:
        bias_check = top50_data["bias"] if is_primary else top50_data["scores"].get(symbol, 0.0)
        if bias_check >= 0.50 and sc["S"] >= 0 and ind["vwap"] - price < scale: d, need, is_pre_breakout = 1, SQUEEZE_CONV_MIN, True
        elif bias_check <= -0.50 and sc["S"] <= 0 and price - ind["vwap"] < scale: d, need, is_pre_breakout = -1, SQUEEZE_CONV_MIN, True
    if d == 0 or conv < need:
        if is_primary: STATE["last_decision"] = f"SPY {price:.2f} | S={sc['S']:+.1f} | conv={conv:.0f}/{need} | Top50={top50_data['bias']:+.2f}"
        return None
    typ, moves, diag = ("call" if d > 0 else "put"), ([f * scale * 0.7 for f in analog["fwds"]] if analog else None), {}
    try: cand, selected_chain = select_best_candidate(symbol, typ, price, ind, chain, moves, diag, conv)
    except (APIError, EntryBlocked) as exc: note_reject(f"{symbol} exp select: {exc}"); return None
    if not cand: note_reject(f"{symbol} لا عقد مناسب: {diag}"); return None
    if cand["ev"] is not None and cand["ev"] < MIN_EV_RATIO: note_reject(f"{symbol} EV منخفض: {cand['ev']}"); return None
    if analog is not None and cand["ev"] is None: note_reject(f"{symbol} EV غير متاح"); return None
    priority = conv + (cand["ev"] * 100 if cand["ev"] else 3.0) - (cand["leg"]["quote"]["spread_percent"] * 50) + (3.0 if is_primary else 0.0)
    return {"symbol": symbol, "dir": d, "conv": conv, "sc": sc, "ind": ind, "regime": regime,
            "vs": vs, "levels": levels, "analog": analog, "cand": cand, "chain": selected_chain,
            "priority": priority, "is_pre_breakout": is_pre_breakout}
def evaluate_and_enter():
    top50_data, opportunities = scan_top_50(), []
    spy_opp = evaluate_symbol_opportunity(PRIMARY_SYMBOL, top50_data, is_primary=True)
    if spy_opp: opportunities.append(spy_opp)
    for mover in top50_data.get("movers", []):
        sym = mover["symbol"]
        try:
            opp = evaluate_symbol_opportunity(sym, top50_data, is_primary=False)
            if opp and opp["dir"] == mover["dir"]: opportunities.append(opp)
        except Exception as exc: log.warning("تخطي فحص %s: %s", sym, exc)
    if not opportunities: save_state(); return None
    opportunities.sort(key=lambda x: x["priority"], reverse=True)
    best_opp = opportunities[0]
    best, sc, ind, conv, d, ev = best_opp["cand"], best_opp["sc"], best_opp["ind"], best_opp["conv"], best_opp["dir"], best_opp["cand"]["ev"]
    mx = meta_features(sc, best_opp["analog"], ev, best_opp["vs"], best_opp["regime"])
    p_meta = meta_predict(mx)
    try:
        validate_entry(d)
        equity = get_equity()
        mult = clamp(0.5 + (p_meta - 0.4) * 3, 0.5, 1.6) if (best_opp["symbol"] == PRIMARY_SYMBOL and STATE["meta_n"] >= META_MIN_N and p_meta >= META_MIN_P) else 1.0
        qty = size_position(best, equity, conv, mult)
        if qty < 1: raise EntryBlocked("رأس المال لا يسمح بحجم دخول.")
        leg = best["leg"]
        meta = {"kind": "SINGLE", "underlying": best_opp["symbol"], "strategy": best["strategy"], "symbol": leg["symbol"],
                "dir": d, "credit": False, "quantity": qty, "limit_cap": best["limit_cap"], "option_type": leg["type"],
                "expiration": leg["expiration"], "dte": leg["dte"], "inval": ind["price"] - d * STOP_ATR_MULT * ind["scale"],
                "target": best_opp["levels"]["target_up"] if d > 0 else best_opp["levels"]["target_dn"],
                "conv": conv, "ev_text": f"{ev:.2f}" if ev is not None else "-", "pre_breakout": best_opp["is_pre_breakout"]}
        r = submit_entry(meta, 0)
        summary = f"أمر دخول | {best['strategy']} × {qty} (DTE={leg['dte']}) | السعر: {ind['price']:.2f} | قناعة: {conv:.0f} | Top50: {top50_data['bias']:+.2f}"
        STATE["last_decision"] = summary; notify_local(summary)
        if best_opp["symbol"] == PRIMARY_SYMBOL: record_shadow(sc, ind, best["strategy"], mx, True, "ENTERED")
        return r
    except EntryBlocked as exc:
        note_reject(str(exc)); STATE["last_decision"] = f"مرفوض ({best['strategy']}): {exc}"; save_state(); return None
def notify_local(msg):
    text = str(msg); log.info("EVENT: %s", text.replace("\n", " | "))
    try:
        with open(BASE_DIR / "safaa_notifications.log", "a", encoding="utf-8") as f: f.write(f"{utc_iso()}\n{text}\n\n")
    except Exception: pass
    return True
def stats_message(today_only=False):
    closed = LEDGER["closed_trades"]
    if today_only: closed = [t for t in closed if (x := parse_ts(t.get("closed_at"))) and x.astimezone(NY).date() == today_ny()]
    lines = [f"تقرير {'اليوم' if today_only else 'الإحصائيات'} v{VERSION}",
             f"صفقات مغلقة: {len(closed)} | رابحة: {sum(1 for t in closed if t['pnl'] > 0)} | صافي: {format_money(sum(t['pnl'] for t in closed))}"]
    if STATE.get("day_rejects"):
        lines.append("أكثر أسباب الرفض: " + " | ".join(f"{k} ({v})" for k, v in sorted(STATE["day_rejects"].items(), key=lambda x: -x[1])[:8]))
    return "\n".join(lines)
def poll_control_files():
    halt_file, resume_file = BASE_DIR / "HALT", BASE_DIR / "RESUME"
    try:
        if resume_file.exists():
            if can_clear_halt("RESUME"):
                STATE.update(halted=False, halt_reason=None, halt_scope=None); save_state()
                resume_file.unlink()
                if halt_file.exists(): halt_file.unlink()
                log.warning("تم رفع الإيقاف عبر ملف RESUME بعد المصالحة.")
            else: resume_file.unlink()
        elif halt_file.exists() and not STATE.get("halted"): halt_bot("ملف HALT موجود.")
    except Exception: log.exception("File command error.")
def maybe_daily_report():
    n = ny_now()
    if n.weekday() >= 5 or minutes_ny() < 16 * 60 + 5 or STATE.get("report_day") == today_str(): return
    notify_local(stats_message(True))
    bdir = BASE_DIR / "backup"; bdir.mkdir(exist_ok=True)
    for f in (STATE_FILE, LEDGER_FILE):
        if f.exists(): shutil.copy(f, bdir / f"{today_str()}_{f.name}")
    STATE["report_day"] = today_str(); save_state()
def run_one_cycle():
    try:
        poll_control_files(); refresh_daily_baseline(); maybe_daily_report(); process_orders(); manage_positions()
        if not STATE.get("halted"): check_daily_risk()
        if not market_open(): log_throttled("closed", 1800, "السوق مغلق — بانتظار الافتتاح."); return
        ensure_analog()
        if minutes_ny() >= 570 + MIN_SESSION_BARS + 1:
            try: build_context()
            except MarketDataUnavailable as exc: log.warning("MARKET DATA: %s", exc); note_reject(f"بيانات السوق: {exc}")
        else: log_throttled("warmup", 300, "تجميع شموع الافتتاح قبل بدء التحليل...")
        resolve_shadow()
        if STATE.get("halted"): log_throttled("halted", 300, f"متوقف: {STATE.get('halt_reason')} ({STATE.get('halt_scope')})"); return
        if not periodic_reconcile() or force_exit_time_reached() or not entry_time_allowed(): return
        if CTX.get("ts", 0) < time.time() - MAX_BAR_AGE or CTX.get("candle_id") == STATE.get("last_candle_id"): return
        STATE["last_candle_id"] = CTX["candle_id"]; save_state(); evaluate_and_enter()
    except EntryBlocked as exc: note_reject(str(exc))
    except SafetyHalt as exc:
        if not STATE.get("halted"): halt_bot(str(exc))
    except MarketDataUnavailable as exc: log.warning("MARKET DATA: %s", exc)
    except APIError as exc: log.error("BROKER API ERROR: %s", exc)
    except Exception: log.exception("UNHANDLED CYCLE ERROR.")
def startup_checks():
    if not API_KEY or not API_SECRET: raise SafetyHalt("أضف APCA_API_KEY_ID و APCA_API_SECRET_KEY.")
    a = get_account(0)
    if a.get("status") != "ACTIVE": raise SafetyHalt("الحساب ليس ACTIVE.")
    if a.get("trading_blocked") or a.get("account_blocked"): raise SafetyHalt("الحساب محظور.")
    if safe_float(a.get("equity"), 0) <= 0: raise SafetyHalt("Equity غير صالح.")
    log.info("STARTUP OK | Equity=%s | Paper | Top50 Enabled | OptFeed=%s", a.get("equity"), OPT_FEED)
def main():
    log.warning("SAFAA v%s | PAPER ONLY | SPY + TOP 50 LEADERS", VERSION)
    acquire_instance_lock(); startup_checks(); initialize_storage()
    if RESET_HALT_ON_START and STATE.get("halted") and can_clear_halt("RESET_HALT_ON_START"):
        STATE.update(halted=False, halt_reason=None, halt_scope=None); save_state()
        log.warning("تم رفع الإيقاف عند البدء عبر RESET_HALT_ON_START بعد المصالحة.")
    ensure_analog(); reconcile(); notify_local(f"صَفاء التحليل v{VERSION} بدأ | PAPER ONLY")
    try:
        while True:
            t0 = time.monotonic(); run_one_cycle(); el = time.monotonic() - t0
            if el > SCAN_SECONDS: log_throttled("slow", 60, f"دورة بطيئة: {el:.1f}s")
            time.sleep(max(1, SCAN_SECONDS - el))
    except KeyboardInterrupt: log.warning("Manual shutdown.")
    notify_local(f"صَفاء التحليل v{VERSION} توقف.")
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stats":
        STATE, LEDGER = read_json(STATE_FILE), read_json(LEDGER_FILE)
        print(stats_message()); print("\nآخر قرار:\n" + str(STATE.get("last_decision"))); sys.exit(0)
    try: main()
    except Exception as exc: log.critical("FATAL: %s", exc, exc_info=True); raise