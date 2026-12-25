import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import urllib.parse
import requests
from datetime import datetime

# পেজ সেটআপ ও ব্র্যান্ডিং
st.set_page_config(
    page_title="Stock Wealth - Pro Options Signal",
    page_icon="📈",
    layout="wide"
)

st.markdown("""
    <style>
    .main-title {font-size: 26px; font-weight: bold; color: #1E3A8A;}
    .sub-title {font-size: 13px; color: #4B5563; margin-bottom: 16px;}
    .signal-card {
        border: 1.5px solid #E5E7EB;
        border-radius: 12px;
        padding: 14px;
        margin-bottom: 14px;
        background-color: #F9FAFB;
    }
    .bull-card {border-left: 6px solid #16A34A;}
    .bear-card {border-left: 6px solid #DC2626;}
    .card-title {font-size: 18px; font-weight: bold; margin-bottom: 6px;}
    .card-row {font-size: 14px; margin: 3px 0; color: #111827;}
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">📈 Stock Wealth — Pro Signal & Options Card</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">পরিষ্কার CMP vs Entry Trigger | Exit (T1/T2) | Stop-Loss | Risk | Timeframe | কেন ট্রেড নেবেন</div>', unsafe_allow_html=True)

# অ্যাসেট তালিকা
NIFTY_50_STOCKS = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS",
    "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "KOTAKBANK.NS",
    "LT.NS", "AXISBANK.NS", "ASIANPAINT.NS", "MARUTI.NS", "TITAN.NS",
    "SUNPHARMA.NS", "BAJFINANCE.NS", "ULTRACEMCO.NS", "NESTLEIND.NS", "WIPRO.NS",
    "TATAMOTORS.NS", "M&M.NS", "TATASTEEL.NS", "NTPC.NS", "POWERGRID.NS",
    "ADANIENT.NS", "ADANIPORTS.NS", "COALINDIA.NS", "JSWSTEEL.NS", "HCLTECH.NS"
]

SENSEX_STOCKS = [
    "RELIANCE.BO", "TCS.BO", "HDFCBANK.BO", "INFY.BO", "ICICIBANK.BO",
    "HINDUNILVR.BO", "ITC.BO", "SBIN.BO", "BHARTIARTL.BO", "KOTAKBANK.BO",
    "LT.BO", "AXISBANK.BO", "MARUTI.BO", "TITAN.BO", "SUNPHARMA.BO",
    "BAJFINANCE.BO", "ULTRACEMCO.BO", "NESTLEIND.BO", "TATAMOTORS.BO", "TATASTEEL.BO"
]

OPTIONS_ASSETS = [
    "^NSEI",       # Nifty 50
    "^NSEBANK",    # Bank Nifty
    "CL=F",        # Crude Oil (WTI -> MCX Crude Oil Mini bias)
]

# সাইডবার কন্ট্রোল প্যানেল
st.sidebar.header("⚙️ অপশন ও স্ক্যানার সেটিংস")

asset_choice = st.sidebar.selectbox(
    "কী স্ক্যান করবেন?",
    (
        "Options: Nifty, Bank Nifty & Crude Oil Mini",
        "Nifty 50 (Top 30 Stocks)",
        "Sensex (Top 20 Stocks)"
    )
)

strategy_choice = st.sidebar.selectbox(
    "স্ট্র্যাটেজি বেছে নিন:",
    (
        "SMC (BOS / Liquidity Sweep + FVG)",
        "EMA + RSI + Volume Breakout",
        "Momentum Breakout (High Volume + Price Action)"
    )
)

timeframe_choice = st.sidebar.selectbox(
    "টাইমফ্রেম বেছে নিন:",
    ("5m (Scalping/Options)", "15m (Intraday)", "1h (Positional)", "1d (Swing)")
)

st.sidebar.markdown("---")
st.sidebar.subheader("🛢️ MCX Crude Oil Mini প্রাইস")
mcx_crude_price = st.sidebar.number_input(
    "ব্রোকার অ্যাপে চলা MCX Crude Oil-এর দাম (₹):",
    min_value=1000, max_value=20000, value=6200, step=10
)

vol_multiplier = st.sidebar.slider(
    "ভলিউম মাল্টিপ্লায়ার",
    min_value=1.0, max_value=3.0, value=1.0, step=0.1
)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 WhatsApp অ্যালার্ট (ঐচ্ছিক)")
enable_callmebot = st.sidebar.checkbox("CallMeBot দিয়ে অটো মেসেজ পাঠান")
callmebot_apikey = ""
if enable_callmebot:
    callmebot_apikey = st.sidebar.text_input("CallMeBot API Key:", type="password")
    wa_phone = st.sidebar.text_input("WhatsApp নম্বর (91 সহ):", value="917063747719")

# ইন্ডিকেটর ফাংশন
def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def calculate_atr(df, period=14):
    high_low = df['High'] - df['Low']
    high_close = np.abs(df['High'] - df['Close'].shift())
    low_close = np.abs(df['Low'] - df['Close'].shift())
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = ranges.max(axis=1)
    return true_range.rolling(window=period).mean()

def round_to_step(price, step):
    return int(round(price / step) * step)

def send_whatsapp_callmebot(phone, apikey, message):
    try:
        encoded = urllib.parse.quote(message)
        url = f"https://api.callmebot.com/whatsapp.php?phone={phone}&text={encoded}&apikey={apikey}"
        requests.get(url, timeout=10)
        return True
    except Exception:
        return False

# স্ক্যানার ইঞ্জিন
def run_scanner(stock_list, strategy, timeframe, vol_mult, crude_spot):
    results = []
    progress_bar = st.progress(0)
    status_text = st.empty()

    if "5m" in timeframe:
        period, interval = "5d", "5m"
        fast_ema, slow_ema = 9, 21
    elif "15m" in timeframe:
        period, interval = "5d", "15m"
        fast_ema, slow_ema = 9, 21
    elif "1h" in timeframe:
        period, interval = "1mo", "1h"
        fast_ema, slow_ema = 20, 50
    else:
        period, interval = "6mo", "1d"
        fast_ema, slow_ema = 20, 50

    total = len(stock_list)

    for idx, ticker in enumerate(stock_list):
        status_text.text(f"স্ক্যান হচ্ছে ({idx+1}/{total}): {ticker}...")

        try:
            df = yf.download(ticker, period=period, interval=interval, progress=False)
            if df.empty or len(df) < 35:
                continue

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            df['EMA_Fast'] = df['Close'].ewm(span=fast_ema, adjust=False).mean()
            df['EMA_Slow'] = df['Close'].ewm(span=slow_ema, adjust=False).mean()
            df['RSI'] = calculate_rsi(df['Close'], 14)
            df['Vol_Avg'] = df['Volume'].rolling(window=20).mean()
            df['ATR'] = calculate_atr(df, 14)
            df['Prev_High_20'] = df['High'].shift(1).rolling(window=20).max()
            df['Prev_Low_20'] = df['Low'].shift(1).rolling(window=20).min()

            last = df.iloc[-1]
            c1, c3 = df.iloc[-3], df.iloc[-1]

            cmp_price = float(last['Close'])
            candle_high = float(last['High'])
            candle_low = float(last['Low'])
            volume = float(last['Volume'])
            vol_avg = float(last['Vol_Avg']) if not np.isnan(last['Vol_Avg']) else 1.0
            rsi_val = float(last['RSI'])
            atr_val = float(last['ATR'])
            ema_f = float(last['EMA_Fast'])
            ema_s = float(last['EMA_Slow'])

            if np.isnan(atr_val) or np.isnan(rsi_val):
                continue

            vol_ok = (vol_avg == 0) or (volume >= vol_mult * vol_avg)
            direction = None
            reason_text = ""

            # ১. SMC
            if "SMC" in strategy:
                bull_fvg = float(c3['Low']) > float(c1['High'])
                bear_fvg = float(c3['High']) < float(c1['Low'])
                bull_bos = cmp_price > float(last['Prev_High_20'])
                bear_bos = cmp_price < float(last['Prev_Low_20'])
                bull_sweep = candle_low < float(last['Prev_Low_20']) and cmp_price > float(last['Prev_Low_20'])
                bear_sweep = candle_high > float(last['Prev_High_20']) and cmp_price < float(last['Prev_High_20'])

                if bull_bos or bull_fvg or bull_sweep:
                    direction = "BULL"
                    tags = []
                    if bull_bos: tags.append("Break of Structure (BOS) Up")
                    if bull_fvg: tags.append("Bullish Fair Value Gap (FVG)")
                    if bull_sweep: tags.append("Low Liquidity Sweep")
                    reason_text = " + ".join(tags)
                elif bear_bos or bear_fvg or bear_sweep:
                    direction = "BEAR"
                    tags = []
                    if bear_bos: tags.append("Break of Structure (BOS) Down")
                    if bear_fvg: tags.append("Bearish Fair Value Gap (FVG)")
                    if bear_sweep: tags.append("High Liquidity Sweep")
                    reason_text = " + ".join(tags)

            # ২. EMA + RSI
            elif "EMA + RSI" in strategy:
                if ema_f > ema_s and (48 <= rsi_val <= 78) and vol_ok:
                    direction = "BULL"
                    reason_text = f"EMA {fast_ema} > EMA {slow_ema} & RSI {round(rsi_val,1)} (Bullish Momentum)"
                elif ema_f < ema_s and (22 <= rsi_val <= 52) and vol_ok:
                    direction = "BEAR"
                    reason_text = f"EMA {fast_ema} < EMA {slow_ema} & RSI {round(rsi_val,1)} (Bearish Momentum)"

            # ৩. Momentum
            else:
                body = abs(cmp_price - float(last['Open']))
                candle_range = candle_high - candle_low
                strong_candle = candle_range > 0 and (body / candle_range) >= 0.55

                if strong_candle and cmp_price > float(last['Open']) and rsi_val > 52 and vol_ok:
                    direction = "BULL"
                    reason_text = "শক্তিশালী বুলিশ ক্যান্ডেল ও হাই ভলিউম ব্রেকআউট"
                elif strong_candle and cmp_price < float(last['Open']) and rsi_val < 48 and vol_ok:
                    direction = "BEAR"
                    reason_text = "শক্তিশালী বিয়ারিশ ক্যান্ডেল ও হাই ভলিউম ব্রেকডাউন"

            # অপশনের জন্য ফলব্যাক বায়াস
            if direction is None and ticker in OPTIONS_ASSETS:
                if ema_f >= ema_s:
                    direction = "BULL"
                    reason_text = f"EMA {fast_ema} ওপরে থাকায় আপ-ট্রেন্ড বায়াস (RSI {round(rsi_val,1)})"
                else:
                    direction = "BEAR"
                    reason_text = f"EMA {fast_ema} নিচে থাকায় ডাউন-ট্রেন্ড বায়াস (RSI {round(rsi_val,1)})"

            if direction:
                opt_type = "CE" if direction == "BULL" else "PE"
                emoji = "🟢" if direction == "BULL" else "🔴"

                if ticker == "^NSEI":
                    strike = round_to_step(cmp_price, 50)
                    trade_call = f"{emoji} NIFTY {strike} {opt_type} BUY"
                    currency = "₹"
                elif ticker == "^NSEBANK":
                    strike = round_to_step(cmp_price, 100)
                    trade_call = f"{emoji} BANKNIFTY {strike} {opt_type} BUY"
                    currency = "₹"
                elif ticker == "CL=F":
                    strike = round_to_step(crude_spot, 50)
                    trade_call = f"{emoji} CRUDEOILM {strike} {opt_type} BUY"
                    currency = "$"
                else:
                    clean_name = ticker.replace(".NS", "").replace(".BO", "")
                    trade_call = f"{emoji} {clean_name} {'BUY' if direction == 'BULL' else 'SELL'}"
                    currency = "₹"

                cmp_rounded = round(cmp_price, 2)
                risk_pts = round(1.5 * atr_val, 2)
                buffer_pts = round(0.1 * atr_val, 2)

                if direction == "BULL":
                    entry_price = round(max(candle_high, cmp_price) + buffer_pts, 2)
                    sl = round(entry_price - risk_pts, 2)
                    exit_t1 = round(entry_price + (1.5 * risk_pts), 2)
                    exit_t2 = round(entry_price + (2.5 * risk_pts), 2)
                    entry_text = f"{currency}{entry_price} (এর ওপরে গেলে এন্ট্রি)"
                else:
                    entry_price = round(min(candle_low, cmp_price) - buffer_pts, 2)
                    sl = round(entry_price + risk_pts, 2)
                    exit_t1 = round(entry_price - (1.5 * risk_pts), 2)
                    exit_t2 = round(entry_price - (2.5 * risk_pts), 2)
                    entry_text = f"{currency}{entry_price} (এর নিচে গেলে এন্ট্রি)"

                results.append({
                    "direction": direction,
                    "trade": trade_call,
                    "timeframe": timeframe,
                    "reason": reason_text,
                    "cmp": f"{currency}{cmp_rounded}",
                    "entry": entry_text,
                    "sl": f"{currency}{sl}",
                    "t1": f"{currency}{exit_t1}",
                    "t2": f"{currency}{exit_t2}",
                    "risk": f"{currency}{risk_pts} pts",
                    "rr": "1:1.5 / 1:2.5",
                    "rsi": round(rsi_val, 1)
                })
        except Exception:
            continue

        progress_bar.progress((idx + 1) / total)

    progress_bar.empty()
    status_text.empty()
    return results

# ড্যাশবোর্ড
if "Options:" in asset_choice:
    selected_list = OPTIONS_ASSETS
elif "Nifty 50" in asset_choice:
    selected_list = NIFTY_50_STOCKS
else:
    selected_list = SENSEX_STOCKS

if st.button("🚀 লাইভ সিগন্যাল বের করুন (Entry / Exit / SL)", type="primary", use_container_width=True):
    with st.spinner("মার্কেট ডেটা অ্যানালাইসিস করা হচ্ছে..."):
        signals = run_scanner(selected_list, strategy_choice, timeframe_choice, vol_multiplier, mcx_crude_price)

    scan_time = datetime.now().strftime("%d-%b-%Y %I:%M %p")

    if signals:
        st.success(f"✅ মোট {len(signals)} টি সিগন্যাল পাওয়া গেছে! | টাইমফ্রেম: {timeframe_choice} | সময়: {scan_time}")

        wa_message = f"📈 *Stock Wealth Pro Signal*\n🕒 {scan_time}\n⏱ Timeframe: {timeframe_choice}\n📊 Strategy: {strategy_choice}\n"

        for s in signals:
            card_class = "bull-card" if s['direction'] == "BULL" else "bear-card"
            st.markdown(f"""
                <div class="signal-card {card_class}">
                    <div class="card-title">{s['trade']}</div>
                    <div class="card-row">⏱ <b>টাইমফ্রেম:</b> {s['timeframe']}</div>
                    <div class="card-row">🧠 <b>কেন নেবেন (Reason):</b> {s['reason']}</div>
                    <div class="card-row">📍 <b>বর্তমান দাম (CMP):</b> {s['cmp']}</div>
                    <div class="card-row">🚪 <b>কোথায় এন্ট্রি (Entry):</b> {s['entry']}</div>
                    <div class="card-row">🎯 <b>এক্সিট / টার্গেট:</b> T1: {s['t1']} | T2: {s['t2']}</div>
                    <div class="card-row">🛑 <b>স্টপ-লস (SL):</b> {s['sl']} &nbsp;|&nbsp; ⚠️ <b>Risk:</b> {s['risk']} (R:R {s['rr']})</div>
                </div>
            """, unsafe_allow_html=True)

            wa_message += (
                f"\n*{s['trade']}*\n"
                f"• কেন নেবেন: {s['reason']}\n"
                f"• CMP (বর্তমান): {s['cmp']}\n"
                f"• Entry: {s['entry']}\n"
                f"• Exit (T1): {s['t1']} | T2: {s['t2']}\n"
                f"• Stop-Loss: {s['sl']}\n"
                f"• Risk: {s['risk']} (R:R {s['rr']})\n"
            )

        wa_message += "\n⚠️ *Disclaimer:* শিক্ষামূলক ও চার্ট অ্যানালাইসিসের জন্য।"
        wa_link = f"https://wa.me/?text={urllib.parse.quote(wa_message)}"
        st.link_button("📲 ১-ক্লিকে WhatsApp গ্রুপে শেয়ার করুন", wa_link, use_container_width=True)

        if enable_callmebot and callmebot_apikey:
            if send_whatsapp_callmebot(wa_phone, callmebot_apikey, wa_message):
                st.toast("আপনার WhatsApp-এ অ্যালার্ট পাঠানো হয়েছে!", icon="📩")
            else:
                st.error("CallMeBot মেসেজ পাঠানো যায়নি।")

        with st.expander("📋 WhatsApp মেসেজ প্রিভিউ"):
            st.code(wa_message, language="text")
    else:
        st.warning("এই মুহূর্তে কোনো সিগন্যাল পাওয়া যায়নি। অন্য টাইমফ্রেম বা স্ট্র্যাটেজি দিয়ে চেষ্টা করুন।")

st.markdown("---")
st.caption("দ্রষ্টব্য: Entry, Exit এবং Stop-Loss স্পট/ফিউচার্স চার্ট অনুযায়ী দেখানো হয়। অপশনে ট্রেড নেওয়ার আগে ব্রোকারের লাইভ প্রিমিয়াম ও নিজের ক্যাপিটাল রিস্ক মিলিয়ে নেবেন।")
