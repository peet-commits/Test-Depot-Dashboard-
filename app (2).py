import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import json
import os

# ═══════════════════════════════════════════════════════════════
#  KONFIGURATION
# ═══════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="📈 Mein Depot-Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stMetric { background-color: #1e2130; border-radius: 10px; padding: 10px; }
    div[data-testid="stExpander"] { background-color: #1e2130; border-radius: 10px; }
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════
#  PORTFOLIO-SPEICHERUNG
# ═══════════════════════════════════════════════════════════════
PORTFOLIO_FILE = "portfolio_data.json"

def load_portfolio():
    if os.path.exists(PORTFOLIO_FILE):
        try:
            with open(PORTFOLIO_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return [
        {"ticker": "AAPL",    "name": "Apple Inc.",      "shares": 10,  "buy_price": 145.00},
        {"ticker": "SAP.DE",  "name": "SAP SE",          "shares": 5,   "buy_price": 120.00},
        {"ticker": "ALV.DE",  "name": "Allianz SE",      "shares": 8,   "buy_price": 220.00},
        {"ticker": "MSFT",    "name": "Microsoft Corp.", "shares": 6,   "buy_price": 280.00},
        {"ticker": "VOW3.DE", "name": "Volkswagen AG",   "shares": 15,  "buy_price": 80.00},
    ]

def save_portfolio(portfolio):
    with open(PORTFOLIO_FILE, "w") as f:
        json.dump(portfolio, f, indent=2)

if "portfolio" not in st.session_state:
    st.session_state.portfolio = load_portfolio()

# ═══════════════════════════════════════════════════════════════
#  SIDEBAR – DEPOT VERWALTEN
# ═══════════════════════════════════════════════════════════════
with st.sidebar:
    st.title("📋 Depot verwalten")
    st.caption("Ticker-Symbol: DE-Aktien → .DE anhängen (z.B. SAP.DE)\nUS-Aktien ohne Suffix (AAPL, MSFT)")
    st.divider()

    st.subheader("➕ Position hinzufügen")
    with st.form("add_form", clear_on_submit=True):
        col_a, col_b = st.columns(2)
        new_ticker    = col_a.text_input("Ticker", placeholder="z.B. BMW.DE").strip().upper()
        new_name      = col_b.text_input("Name",   placeholder="z.B. BMW AG")
        col_c, col_d  = st.columns(2)
        new_shares    = col_c.number_input("Stückzahl", min_value=0.001, step=1.0, format="%.3f")
        new_buy_price = col_d.number_input("Kaufkurs (€)", min_value=0.0, step=0.01, format="%.2f")
        add_btn = st.form_submit_button("✅ Hinzufügen", use_container_width=True)
        if add_btn:
            if new_ticker and new_name and new_shares > 0 and new_buy_price > 0:
                existing = [p["ticker"] for p in st.session_state.portfolio]
                if new_ticker in existing:
                    st.warning(f"{new_ticker} bereits im Depot.")
                else:
                    st.session_state.portfolio.append({
                        "ticker": new_ticker, "name": new_name,
                        "shares": new_shares, "buy_price": new_buy_price
                    })
                    save_portfolio(st.session_state.portfolio)
                    st.success(f"✅ {new_name} hinzugefügt!")
                    st.rerun()
            else:
                st.warning("Alle Felder ausfüllen.")

    st.divider()
    st.subheader("✏️ Bearbeiten / Löschen")
    for i, pos in enumerate(st.session_state.portfolio):
        with st.expander(f"🏢 {pos['name']} ({pos['ticker']})"):
            e1, e2 = st.columns(2)
            ns = e1.number_input("Stücke",     value=float(pos["shares"]),    min_value=0.001, step=1.0,  key=f"s{i}", format="%.3f")
            np_ = e2.number_input("Kaufkurs €", value=float(pos["buy_price"]), min_value=0.0,   step=0.01, key=f"p{i}", format="%.2f")
            uc, dc = st.columns(2)
            if uc.button("💾 Speichern", key=f"u{i}", use_container_width=True):
                st.session_state.portfolio[i]["shares"]    = ns
                st.session_state.portfolio[i]["buy_price"] = np_
                save_portfolio(st.session_state.portfolio)
                st.success("Gespeichert!")
                st.rerun()
            if dc.button("🗑️ Löschen", key=f"d{i}", use_container_width=True):
                st.session_state.portfolio.pop(i)
                save_portfolio(st.session_state.portfolio)
                st.rerun()

# ═══════════════════════════════════════════════════════════════
#  HEADER + REFRESH
# ═══════════════════════════════════════════════════════════════
st.title("📈 Mein persönliches Depot-Dashboard")
st.caption(f"Letzte Aktualisierung: {datetime.now().strftime('%d.%m.%Y  %H:%M:%S')} Uhr")

r_col, _ = st.columns([1, 5])
with r_col:
    if st.button("🔄 Jetzt aktualisieren", type="primary", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

if not st.session_state.portfolio:
    st.warning("Depot ist leer. Füge links deine Aktien hinzu.")
    st.stop()

# ═══════════════════════════════════════════════════════════════
#  TECHNISCHE INDIKATOREN
# ═══════════════════════════════════════════════════════════════
def calc_rsi(series, period=14):
    delta = series.diff()
    gain  = delta.clip(lower=0).rolling(period).mean()
    loss  = (-delta.clip(upper=0)).rolling(period).mean()
    rs    = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def calc_macd(series, fast=12, slow=26, signal=9):
    ef = series.ewm(span=fast, adjust=False).mean()
    es = series.ewm(span=slow, adjust=False).mean()
    macd = ef - es
    sig  = macd.ewm(span=signal, adjust=False).mean()
    return macd, sig, macd - sig

def calc_bollinger(series, period=20):
    ma  = series.rolling(period).mean()
    std = series.rolling(period).std()
    return ma + 2*std, ma, ma - 2*std

def get_eur_usd():
    try:
        r = yf.Ticker("EURUSD=X").info.get("regularMarketPrice")
        if r and r > 0:
            return r
    except:
        pass
    return 1.08

# ═══════════════════════════════════════════════════════════════
#  DATEN LADEN
# ═══════════════════════════════════════════════════════════════
@st.cache_data(ttl=3600)
def fetch_all(portfolio_json):
    portfolio = json.loads(portfolio_json)
    eur_usd   = get_eur_usd()
    results   = []

    for pos in portfolio:
        ticker = pos["ticker"]
        try:
            t    = yf.Ticker(ticker)
            info = t.info

            currency  = info.get("currency", "EUR")
            raw_price = info.get("currentPrice") or info.get("regularMarketPrice", 0) or 0
            if currency == "USD":
                price_eur = raw_price / eur_usd
            elif currency == "GBp":
                price_eur = raw_price / 100 / (eur_usd * 0.85)
            else:
                price_eur = raw_price

            hist   = t.history(period="1y")
            prices = hist["Close"] if not hist.empty else pd.Series(dtype=float)

            rsi_val = None
            if len(prices) >= 15:
                rsi_series = calc_rsi(prices)
                rsi_val = rsi_series.iloc[-1] if not pd.isna(rsi_series.iloc[-1]) else None

            macd_l, macd_s, macd_h = calc_macd(prices) if len(prices) >= 30 else (pd.Series(), pd.Series(), pd.Series())
            macd_signal = "bullish" if (len(macd_l) > 0 and len(macd_s) > 0 and macd_l.iloc[-1] > macd_s.iloc[-1]) else "bearish"

            bb_u, bb_m, bb_lo = calc_bollinger(prices) if len(prices) >= 20 else (pd.Series(), pd.Series(), pd.Series())
            bb_pos = None
            if len(bb_u) > 0 and not pd.isna(bb_u.iloc[-1]) and (bb_u.iloc[-1] - bb_lo.iloc[-1]) > 0:
                current_close = prices.iloc[-1]
                bb_pos = (current_close - bb_lo.iloc[-1]) / (bb_u.iloc[-1] - bb_lo.iloc[-1]) * 100

            def perf(days):
                return (prices.iloc[-1] / prices.iloc[-days] - 1) * 100 if len(prices) > days else None

            div_yield  = info.get("dividendYield", 0) or 0
            div_rate   = info.get("dividendRate",  0) or 0
            ex_div_ts  = info.get("exDividendDate", None)
            ex_div_str = None
            if ex_div_ts:
                try:
                    ex_div_str = datetime.fromtimestamp(ex_div_ts).strftime("%d.%m.%Y")
                except:
                    ex_div_str = str(ex_div_ts)

            kgv_t   = info.get("trailingPE", None)
            kgv_f   = info.get("forwardPE",  None)
            kbv     = info.get("priceToBook", None)
            kus     = info.get("priceToSalesTrailing12Months", None)
            peg     = info.get("pegRatio",   None)
            beta    = info.get("beta",       None)
            t_mean  = info.get("targetMeanPrice",  None)
            t_high  = info.get("targetHighPrice",  None)
            t_low   = info.get("targetLowPrice",   None)
            ana_rec = info.get("recommendationKey","n/a")
            ana_cnt = info.get("numberOfAnalystOpinions", 0)
            roe     = info.get("returnOnEquity",   None)
            pm      = info.get("profitMargins",    None)
            de      = info.get("debtToEquity",     None)
            cr      = info.get("currentRatio",     None)
            em      = info.get("ebitdaMargins",    None)
            rg      = info.get("revenueGrowth",    None)
            eg      = info.get("earningsGrowth",   None)

            upside = None
            if t_mean and raw_price and raw_price > 0:
                upside = (t_mean - raw_price) / raw_price * 100

            w52h    = info.get("fiftyTwoWeekHigh", None)
            w52l    = info.get("fiftyTwoWeekLow",  None)
            w52_pos = None
            if w52h and w52l and w52h > w52l and len(prices) > 0:
                w52_pos = (prices.iloc[-1] - w52l) / (w52h - w52l) * 100

            div_rate_eur = div_rate / eur_usd if currency == "USD" else div_rate

            results.append({
                "ticker":  ticker,
                "name":    pos["name"],
                "shares":  pos["shares"],
                "buy_price": pos["buy_price"],
                "price_eur": round(price_eur, 2),
                "currency":  currency,
                "rsi":       round(rsi_val, 1) if rsi_val is not None else None,
                "macd_signal": macd_signal,
                "bb_pos":    round(bb_pos, 1) if bb_pos is not None else None,
                "mom_1m":    round(perf(21),  2) if perf(21)  is not None else None,
                "mom_3m":    round(perf(63),  2) if perf(63)  is not None else None,
                "mom_6m":    round(perf(126), 2) if perf(126) is not None else None,
                "mom_12m":   round(perf(252), 2) if perf(252) is not None else None,
                "div_yield": round(div_yield * 100, 2),
                "div_rate_eur": round(div_rate_eur, 2),
                "ex_div":    ex_div_str,
                "kgv_t":     round(kgv_t, 1) if kgv_t else None,
                "kgv_f":     round(kgv_f, 1) if kgv_f else None,
                "kbv":       round(kbv, 2)   if kbv   else None,
                "kus":       round(kus, 2)   if kus   else None,
                "peg":       round(peg, 2)   if peg   else None,
                "beta":      round(beta, 2)  if beta  else None,
                "upside":    round(upside, 1) if upside is not None else None,
                "ana_rec":   ana_rec,
                "ana_cnt":   ana_cnt,
                "t_mean":    t_mean,
                "t_high":    t_high,
                "t_low":     t_low,
                "roe":       round(roe * 100, 1) if roe else None,
                "pm":        round(pm  * 100, 1) if pm  else None,
                "de":        round(de, 1)         if de  else None,
                "cr":        round(cr, 2)         if cr  else None,
                "em":        round(em  * 100, 1) if em  else None,
                "rg":        round(rg  * 100, 1) if rg  else None,
                "eg":        round(eg  * 100, 1) if eg  else None,
                "w52h":      w52h,
                "w52l":      w52l,
                "w52_pos":   round(w52_pos, 1) if w52_pos is not None else None,
                "hist_prices": prices.tolist(),
                "hist_dates":  [str(d.date()) for d in prices.index],
                "eur_usd":     eur_usd,
            })
        except Exception as e:
            st.warning(f"⚠️ Fehler bei {ticker}: {e}")

    return results

# ═══════════════════════════════════════════════════════════════
#  MULTI-FAKTOR SCORING
# ═══════════════════════════════════════════════════════════════
def compute_score(s):
    score   = 0
    details = []
    risiken = []

    # ── BEWERTUNG (25P) ──────────────────────────────────────
    v = 0
    if s["kgv_t"]:
        kgv = s["kgv_t"]
        if   kgv < 12: v += 7; details.append(f"✅ KGV sehr niedrig ({kgv}) → stark unterbewertet")
        elif kgv < 18: v += 5; details.append(f"✅ KGV günstig ({kgv}) → fair bewertet")
        elif kgv < 25: v += 3; details.append(f"🟡 KGV moderat ({kgv})")
        elif kgv < 35: v += 1; details.append(f"⚠️ KGV erhöht ({kgv}) → leicht überbewertet")
        else:                   details.append(f"🔴 KGV sehr hoch ({kgv}) → überbewertet"); risiken.append(f"📉 Bewertungsrisiko KGV {kgv}")
    if s["peg"]:
        peg = s["peg"]
        if   0 < peg < 1:  v += 7; details.append(f"✅ PEG < 1 ({peg}) → Wachstum günstig eingepreist")
        elif peg < 1.5:    v += 4; details.append(f"🟡 PEG moderat ({peg})")
        elif peg < 2:      v += 2; details.append(f"⚠️ PEG erhöht ({peg})")
        else:                       details.append(f"🔴 PEG hoch ({peg}) → Wachstum teuer")
    if s["kbv"]:
        kbv = s["kbv"]
        if   kbv < 1: v += 6; details.append(f"✅ KBV unter 1 ({kbv}) → unter Buchwert")
        elif kbv < 2: v += 4; details.append(f"✅ KBV günstig ({kbv})")
        elif kbv < 4: v += 2; details.append(f"🟡 KBV moderat ({kbv})")
        else:                  details.append(f"⚠️ KBV hoch ({kbv})")
    if s["kgv_t"] and s["kgv_f"] and s["kgv_t"] > 0 and s["kgv_f"] < s["kgv_t"] * 0.85:
        v += 5; details.append(f"✅ Gewinnwachstum erwartet (Fwd KGV {s['kgv_f']} < Trail. {s['kgv_t']})")
    score += min(v, 25)

    # ── MOMENTUM (20P) ───────────────────────────────────────
    m = 0
    if s["mom_1m"] is not None:
        v1 = s["mom_1m"]
        m += 3 if v1 > 5 else (2 if v1 > 0 else (1 if v1 > -5 else 0))
        details.append(f"📊 1M-Momentum: {v1:+.1f}%")
    if s["mom_3m"] is not None:
        v3 = s["mom_3m"]
        m += 4 if v3 > 10 else (3 if v3 > 3 else (2 if v3 > 0 else (1 if v3 > -10 else 0)))
        details.append(f"📊 3M-Momentum: {v3:+.1f}%")
    if s["mom_6m"] is not None:
        v6 = s["mom_6m"]
        m += 5 if v6 > 15 else (3 if v6 > 5 else (2 if v6 > 0 else 0))
    if s["mom_12m"] is not None:
        v12 = s["mom_12m"]
        m += 5 if v12 > 20 else (4 if v12 > 5 else (2 if v12 > 0 else 0))
        details.append(f"📊 12M-Momentum: {v12:+.1f}%")
    score += min(m, 20)

    # ── TECHNISCH (20P) ──────────────────────────────────────
    tech = 0
    if s["rsi"] is not None:
        rsi = s["rsi"]
        if   rsi < 30: tech += 8; details.append(f"🟢 RSI überverkauft ({rsi:.0f}) → Kaufsignal")
        elif rsi < 45: tech += 6; details.append(f"✅ RSI günstig ({rsi:.0f})")
        elif rsi < 60: tech += 4; details.append(f"🟡 RSI neutral ({rsi:.0f})")
        elif rsi < 70: tech += 2; details.append(f"⚠️ RSI erhöht ({rsi:.0f})")
        else:                      details.append(f"🔴 RSI überkauft ({rsi:.0f}) → Vorsicht"); risiken.append("🔴 Technisch überkauft (RSI > 70)")
    if s["macd_signal"] == "bullish":
        tech += 6; details.append("✅ MACD bullish → Aufwärtstrend aktiv")
    else:
        details.append("⚠️ MACD bearish → Abwärtsdruck")
    if s["bb_pos"] is not None:
        bp = s["bb_pos"]
        if   bp < 20:  tech += 6; details.append(f"✅ Nahe unterem Bollinger Band ({bp:.0f}%) → Kaufzone")
        elif bp > 80:              details.append(f"⚠️ Nahe oberem Bollinger Band ({bp:.0f}%) → überhitzt")
        else:          tech += 3; details.append(f"🟡 Bollinger Position: {bp:.0f}%")
    if s["w52_pos"] is not None:
        wp = s["w52_pos"]
        if   wp < 20:  details.append(f"💎 Nahe 52W-Tief ({wp:.0f}%) → mögliche Kaufchance")
        elif wp > 90:  details.append(f"📍 Nahe 52W-Hoch ({wp:.0f}%) → starkes Momentum, aber Rückschlagsrisiko")
    score += min(tech, 20)

    # ── ANALYSTEN (20P) ──────────────────────────────────────
    ana = 0
    rec = (s["ana_rec"] or "").lower()
    if   "strong_buy" in rec or "strongbuy" in rec: ana += 12; details.append(f"🚀 Analysten: Strong Buy ({s['ana_cnt']} Analysten)")
    elif "buy"        in rec:                        ana += 9;  details.append(f"✅ Analysten: Buy ({s['ana_cnt']} Analysten)")
    elif "hold"       in rec or "neutral" in rec:    ana += 5;  details.append(f"🟡 Analysten: Hold ({s['ana_cnt']} Analysten)")
    elif "sell"       in rec or "underperform" in rec: ana += 1; details.append(f"🔴 Analysten: Sell/Underperform")
    if s["upside"] is not None:
        up = s["upside"]
        if   up > 30:  ana += 8; details.append(f"🚀 Kursziel-Upside: +{up:.1f}%")
        elif up > 15:  ana += 6; details.append(f"✅ Kursziel-Upside: +{up:.1f}%")
        elif up > 5:   ana += 4; details.append(f"🟡 Kursziel-Upside: +{up:.1f}%")
        elif up > -5:  ana += 2; details.append(f"🟡 Kursziel nahe aktuellem Kurs ({up:.1f}%)")
        else:                     details.append(f"🔴 Kursziel unter Kurs ({up:.1f}%)"); risiken.append("📉 Analysten-Downside")
    score += min(ana, 20)

    # ── QUALITÄT (15P) ───────────────────────────────────────
    q = 0
    if s["roe"] is not None:
        roe = s["roe"]
        if   roe > 20: q += 4; details.append(f"✅ Hohe Eigenkapitalrendite ({roe:.1f}%)")
        elif roe > 10: q += 2; details.append(f"🟡 Eigenkapitalrendite ({roe:.1f}%)")
        else:                   details.append(f"⚠️ Niedrige EK-Rendite ({roe:.1f}%)")
    if s["pm"] is not None:
        pm = s["pm"]
        if   pm > 20: q += 4; details.append(f"✅ Starke Gewinnmarge ({pm:.1f}%)")
        elif pm > 10: q += 2; details.append(f"🟡 Gewinnmarge ({pm:.1f}%)")
        elif pm < 0:            details.append(f"🔴 Verlustmarge ({pm:.1f}%)"); risiken.append("🚨 Kein Gewinn – Verlustunternehmen")
    if s["de"] is not None:
        de = s["de"]
        if   de < 50:   q += 4; details.append(f"✅ Geringe Verschuldung (D/E {de:.0f}%)")
        elif de < 100:  q += 2; details.append(f"🟡 Moderate Verschuldung (D/E {de:.0f}%)")
        else:                    details.append(f"⚠️ Hohe Verschuldung (D/E {de:.0f}%)"); risiken.append(f"💸 Hohe Verschuldung D/E {de:.0f}%")
    if s["rg"] is not None:
        rg = s["rg"]
        if   rg > 15: q += 3; details.append(f"✅ Starkes Umsatzwachstum (+{rg:.1f}%)")
        elif rg > 5:  q += 2; details.append(f"🟡 Umsatzwachstum (+{rg:.1f}%)")
        elif rg < 0:            details.append(f"⚠️ Umsatzrückgang ({rg:.1f}%)")
    score += min(q, 15)

    # ── RISIKO-ADD-ONS (keine Punkte, nur Warnungen) ─────────
    if s["beta"] and s["beta"] > 1.5:
        risiken.append(f"⚡ Hohes Marktrisiko (Beta {s['beta']})")
    if s["kgv_t"] and s["kgv_t"] > 40:
        risiken.append(f"📉 Bewertungsrisiko KGV > 40 ({s['kgv_t']})")

    # ── EMPFEHLUNG ───────────────────────────────────────────
    if   score >= 70: emp, col, emo = "🚀 KAUFEN",                   "#00c853", "🚀"
    elif score >= 55: emp, col, emo = "✅ HALTEN / LEICHT KAUFEN",   "#69f0ae", "✅"
    elif score >= 40: emp, col, emo = "🟡 HALTEN",                   "#ffd600", "🟡"
    elif score >= 25: emp, col, emo = "⚠️ BEOBACHTEN",               "#ff9800", "⚠️"
    else:             emp, col, emo = "🔴 VERKAUFEN / REDUZIEREN",   "#ff1744", "🔴"

    return {"score": score, "empfehlung": emp, "color": col, "emoji": emo,
            "details": details, "risiken": risiken}

# ═══════════════════════════════════════════════════════════════
#  DATEN LADEN
# ═══════════════════════════════════════════════════════════════
with st.spinner("📡 Marktdaten werden geladen …"):
    pjson = json.dumps(st.session_state.portfolio)
    data  = fetch_all(pjson)

if not data:
    st.error("Keine Daten geladen. Ticker prüfen.")
    st.stop()

df = pd.DataFrame(data)
df["depotwert"]   = df["shares"] * df["price_eur"]
df["invest"]      = df["shares"] * df["buy_price"]
df["gv"]          = df["depotwert"] - df["invest"]
df["rendite_pct"] = (df["gv"] / df["invest"] * 100).round(2)
df["jahres_div"]  = df["shares"] * df["div_rate_eur"]

total_wert    = df["depotwert"].sum()
total_inv     = df["invest"].sum()
total_gv      = df["gv"].sum()
total_rendite = (total_gv / total_inv * 100) if total_inv > 0 else 0
total_div     = df["jahres_div"].sum()

# ═══════════════════════════════════════════════════════════════
#  KPI-LEISTE
# ═══════════════════════════════════════════════════════════════
st.subheader("💰 Depot-Überblick")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("📊 Depotwert",           f"{total_wert:,.2f} €",     delta=f"{total_gv:+,.2f} €")
c2.metric("💵 Investiertes Kapital", f"{total_inv:,.2f} €")
c3.metric("📈 Gesamtrendite",       f"{total_rendite:+.2f} %",  delta=f"{total_gv:+,.2f} €")
c4.metric("💰 Jährl. Dividenden",   f"{total_div:,.2f} €",
          delta=f"Ø {total_div/total_wert*100:.2f}% Div.-Rdite" if total_wert > 0 else "")
c5.metric("🏢 Positionen",          f"{len(df)}")
st.divider()

# ═══════════════════════════════════════════════════════════════
#  CHARTS: PIE + BALKEN
# ═══════════════════════════════════════════════════════════════
ch1, ch2 = st.columns(2)
with ch1:
    st.subheader("📊 Depot-Gewichtung")
    fig_pie = px.pie(df, values="depotwert", names="name", hole=0.4,
                     color_discrete_sequence=px.colors.qualitative.Set3)
    fig_pie.update_traces(textposition="outside", textinfo="percent+label")
    fig_pie.update_layout(paper_bgcolor="#0e1117", plot_bgcolor="#0e1117",
                          font_color="white", showlegend=False, height=370)
    st.plotly_chart(fig_pie, use_container_width=True)

with ch2:
    st.subheader("📈 Rendite je Position")
    colors_bar = ["#00c853" if v >= 0 else "#ff1744" for v in df["rendite_pct"]]
    fig_bar = go.Figure(go.Bar(
        x=df["name"], y=df["rendite_pct"],
        marker_color=colors_bar,
        text=[f"{v:+.1f}%" for v in df["rendite_pct"]],
        textposition="outside"
    ))
    fig_bar.update_layout(paper_bgcolor="#0e1117", plot_bgcolor="#1e2130",
                          font_color="white", height=370,
                          yaxis_title="Rendite %", xaxis_title="",
                          yaxis_zeroline=True, yaxis_zerolinecolor="#888")
    st.plotly_chart(fig_bar, use_container_width=True)

st.divider()

# ═══════════════════════════════════════════════════════════════
#  POSITIONS-TABELLE
# ═══════════════════════════════════════════════════════════════
st.subheader("📋 Alle Positionen im Detail")
tbl = df[["name","ticker","shares","buy_price","price_eur","depotwert","gv","rendite_pct","kgv_t","kgv_f","div_yield","beta"]].copy()
tbl.columns = ["Name","Ticker","Stücke","Kaufkurs €","Kurs €","Depotwert €","G/V €","Rendite %","KGV","KGV fwd","Div. %","Beta"]
st.dataframe(
    tbl.style
       .format({"Kaufkurs €":"{:.2f}","Kurs €":"{:.2f}",
                "Depotwert €":"{:,.2f}","G/V €":"{:+,.2f}","Rendite %":"{:+.2f}%"})
       .applymap(lambda v: "color:#00c853" if isinstance(v,(int,float)) and v>0 else
                           ("color:#ff1744" if isinstance(v,(int,float)) and v<0 else ""),
                 subset=["G/V €","Rendite %"]),
    use_container_width=True, hide_index=True
)
st.divider()

# ═══════════════════════════════════════════════════════════════
#  KURSHISTORIE + INDIKATOREN
# ═══════════════════════════════════════════════════════════════
st.subheader("📉 Historische Kursentwicklung (1 Jahr) mit Indikatoren")
sel_ticker = st.selectbox(
    "Aktie wählen:",
    options=[d["ticker"] for d in data],
    format_func=lambda t: next((d["name"] for d in data if d["ticker"] == t), t)
)
sel = next(d for d in data if d["ticker"] == sel_ticker)

if sel["hist_prices"]:
    ps = pd.Series(sel["hist_prices"], index=pd.to_datetime(sel["hist_dates"]))
    ml, ms, mh = calc_macd(ps)
    bu, bm, bl = calc_bollinger(ps)
    rs = calc_rsi(ps)

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True,
                        row_heights=[0.55, 0.25, 0.20], vertical_spacing=0.03,
                        subplot_titles=["Kurs + Bollinger Bänder", "MACD", "RSI (14)"])
    fig.add_trace(go.Scatter(x=ps.index, y=ps.values, name="Kurs",
                             line=dict(color="#2196f3", width=2)), row=1, col=1)
    fig.add_trace(go.Scatter(x=bu.index, y=bu.values, name="BB Oben",
                             line=dict(color="#ff9800", width=1, dash="dot")), row=1, col=1)
    fig.add_trace(go.Scatter(x=bl.index, y=bl.values, name="BB Unten",
                             line=dict(color="#ff9800", width=1, dash="dot"),
                             fill="tonexty", fillcolor="rgba(255,152,0,0.07)"), row=1, col=1)
    fig.add_trace(go.Scatter(x=bm.index, y=bm.values, name="MA20",
                             line=dict(color="#9e9e9e", width=1, dash="dash")), row=1, col=1)
    mh_clean = mh.dropna()
    fig.add_trace(go.Bar(x=mh_clean.index, y=mh_clean.values, name="MACD Hist",
                          marker_color=["#00c853" if v >= 0 else "#ff1744" for v in mh_clean.values]), row=2, col=1)
    fig.add_trace(go.Scatter(x=ml.dropna().index, y=ml.dropna().values,
                             name="MACD", line=dict(color="#2196f3")), row=2, col=1)
    fig.add_trace(go.Scatter(x=ms.dropna().index, y=ms.dropna().values,
                             name="Signal", line=dict(color="#ff5722")), row=2, col=1)
    rs_clean = rs.dropna()
    fig.add_trace(go.Scatter(x=rs_clean.index, y=rs_clean.values,
                             name="RSI", line=dict(color="#9c27b0")), row=3, col=1)
    fig.add_hline(y=70, line_dash="dot", line_color="red",   row=3, col=1)
    fig.add_hline(y=30, line_dash="dot", line_color="green", row=3, col=1)
    fig.update_layout(height=580, paper_bgcolor="#0e1117", plot_bgcolor="#1e2130",
                      font_color="white", showlegend=True,
                      legend=dict(orientation="h", yanchor="bottom", y=1.02))
    fig.update_xaxes(gridcolor="#2a2a2a")
    fig.update_yaxes(gridcolor="#2a2a2a")
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# ═══════════════════════════════════════════════════════════════
#  HANDLUNGSEMPFEHLUNGEN
# ═══════════════════════════════════════════════════════════════
st.subheader("🔍 Handlungsempfehlungen & Multi-Faktor-Analyse")
st.caption("Score-Gewichtung: Bewertung 25P · Momentum 20P · Technisch 20P · Analysten 20P · Qualität 15P = max. 100 Punkte")

# Score-Tabelle
scores = [compute_score(s) for s in data]
score_df = pd.DataFrame([{
    "Name": s["name"], "Ticker": s["ticker"],
    "Score": sc["score"], "Empfehlung": sc["empfehlung"],
} for s, sc in zip(data, scores)])
score_df = score_df.sort_values("Score", ascending=False)

st.dataframe(
    score_df.style.background_gradient(subset=["Score"], cmap="RdYlGn"),
    use_container_width=True, hide_index=True
)
st.divider()

for s, result in zip(data, scores):
    with st.expander(
        f"{result['emoji']}  {s['name']} ({s['ticker']})   —   "
        f"Score {result['score']}/100   |   {result['empfehlung']}"
    ):
        top1, top2, top3 = st.columns([2, 1, 1])
        with top1:
            st.markdown(
                f"<div style='background:{result['color']}22;border-left:4px solid {result['color']};"
                f"padding:12px;border-radius:8px;margin-bottom:10px'>"
                f"<span style='font-size:1.3em;font-weight:bold;color:{result['color']}'>{result['empfehlung']}</span><br>"
                f"<span style='color:#aaa;font-size:.9em'>Gesamtscore: {result['score']} / 100</span></div>",
                unsafe_allow_html=True
            )
        with top2:
            st.metric("Aktueller Kurs", f"{s['price_eur']:.2f} €")
            eur_usd = s["eur_usd"]
            if s["t_mean"]:
                t_eur = s["t_mean"] / eur_usd if s["currency"] == "USD" else s["t_mean"]
                st.metric("Ø Kursziel", f"{t_eur:.2f} €",
                          delta=f"{s['upside']:+.1f}%" if s["upside"] is not None else "")
        with top3:
            st.metric("RSI (14T)", f"{s['rsi']:.0f}" if s["rsi"] else "–")
            st.metric("MACD", "▲ Bullish" if s["macd_signal"] == "bullish" else "▼ Bearish")

        d1, d2 = st.columns(2)
        with d1:
            st.markdown("**📋 Analyse-Details:**")
            for det in result["details"]:
                st.write(f"  {det}")
        with d2:
            st.markdown("**🚨 Risikosignale:**")
            if result["risiken"]:
                for r in result["risiken"]:
                    st.write(f"  {r}")
            else:
                st.write("  ✅ Keine wesentlichen Risiken erkannt")

        st.markdown("**📊 Fundamentaldaten im Detail:**")
        fc = st.columns(4)
        fdata = [
            ("KGV (trailing)", s["kgv_t"], ""),   ("KGV (forward)",  s["kgv_f"], ""),
            ("KBV",            s["kbv"],   ""),   ("PEG",            s["peg"],   ""),
            ("Div.-Rendite",   s["div_yield"],"%"),("Beta",           s["beta"],  ""),
            ("ROE",            s["roe"],   "%"),   ("Gewinnmarge",    s["pm"],    "%"),
            ("Verschuld. D/E", s["de"],    "%"),   ("Umsatzwachstum", s["rg"],    "%"),
            ("EBITDA-Marge",   s["em"],    "%"),   ("Kurs/Umsatz",    s["kus"],   ""),
        ]
        for idx, (lbl, val, unit) in enumerate(fdata):
            with fc[idx % 4]:
                st.metric(lbl, f"{val}{unit}" if val is not None else "–")

        st.markdown("**📈 Momentum-Übersicht:**")
        mc = st.columns(4)
        for (lbl, val), col in zip(
            [("1 Monat", s["mom_1m"]), ("3 Monate", s["mom_3m"]),
             ("6 Monate", s["mom_6m"]), ("12 Monate", s["mom_12m"])], mc
        ):
            col.metric(lbl, f"{val:+.1f}%" if val is not None else "–",
                       delta=("▲" if val and val > 0 else "▼") if val is not None else None)

st.divider()

# ═══════════════════════════════════════════════════════════════
#  DIVIDENDEN-KALENDER
# ═══════════════════════════════════════════════════════════════
st.subheader("📅 Dividenden-Kalender")
div_df = df[df["div_yield"] > 0][["name","ticker","shares","div_yield","div_rate_eur","jahres_div","ex_div"]].copy()
div_df.columns = ["Name","Ticker","Stücke","Div.-Rendite %","Div. je Aktie €","Jährl. gesamt €","Nächster Ex-Tag"]
div_df = div_df.sort_values("Div.-Rendite %", ascending=False)
if not div_df.empty:
    st.dataframe(
        div_df.style.format({"Div.-Rendite %":"{:.2f}%","Div. je Aktie €":"{:.2f}","Jährl. gesamt €":"{:.2f}"}),
        use_container_width=True, hide_index=True
    )
    if total_wert > 0:
        st.info(f"💰 Gesamte jährliche Dividenden: **{total_div:,.2f} €**  |  "
                f"Ø Dividenden-Rendite auf Depotwert: **{total_div/total_wert*100:.2f}%**")
else:
    st.info("Keine Dividendenzahler im Depot.")

st.divider()
st.caption("⚠️ Dieses Dashboard dient ausschließlich zur persönlichen Information und stellt keine Anlageberatung dar. "
           "Kursdaten via Yahoo Finance (yfinance) mit marktüblicher Verzögerung. Stand: " + datetime.now().strftime("%d.%m.%Y"))
