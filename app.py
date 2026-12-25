import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import urllib.parse
import requests
from datetime import datetime

# পেজ সেটআপ ও ব্র্যান্ডিং
st.set_page_config(
    page_title="Stock Wealth - Pro Signal Scanner",
    page_icon="📈",
    layout="wide"
)

st.markdown("""
    <style>
    .main-title {font-size: 28px; font-weight: bold; color: #1E3A8A;}
    .sub-title {font-size: 14px; color: #4B5563; margin-bottom: 18px;}
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">📈 Stock Wealth — Pro Signal & SMC Scanner</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Strategies: EMA+RSI | SMC (BOS & FVG) | VWAP/Momentum | Assets: Nifty, Sensex & Crude Oil Options</div>', unsafe_allow_html=True)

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

COMMODITY_AND_INDEX = [
    "CL=F",        # Crude Oil Futures (WTI)
    "BZ=F",        # Brent Crude Oil
    "GC=F",        # Gold Futures
    "^NSEI",       # Nifty 50 Index
    "^NSEBANK"     # Bank Nifty Index
]

# সাইডবার কন্ট্রোল প্যানেল
st.sidebar.header("⚙️ প্রো স্ক্যানার সেটিংস")

asset_choice = st.sidebar.selectbox(
    "কী স্ক্যান করবেন?",
    (
        "Nifty 50 (Top 30 Stocks)",
        "Sensex (Top 20 Stocks)",
        "Crude Oil, Gold & Index (Options Bias)"
    )
)

strategy_choice = st.sidebar.selectbox(
    "স্ট্র্যাটেজি বেছে নিন:",
    (
        "EMA + RSI + Volume Breakout",
        "SMC (BOS / Liquidity Sweep + FVG)",
        "Momentum Breakout (High Volume + Price Action)"
    )
)

timeframe_choice = st.sidebar.selectbox(
    "টাইমফ্রেম বেছে নিন:",
    ("5m (Scalping/Options)", "15m (Intraday)", "1h (Positional)", "1d (Swing)")
)

vol_multiplier = st.sidebar.slider(
    "ভলিউম মাল্টিপ্লায়ার (গড়ের কত গুণ)",
    min_value=1.0, max_value=3.0, value=1.2, step=0.1
)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 WhatsApp অ্যালার্ট (ঐচ্ছিক)")
enable_callmebot = st.sidebar.checkbox("CallMeBot দিয়ে অটো মেসেজ পাঠান")
callmebot_apikey = ""
if enable_callmebot:
    callmebot_apikey = st.sidebar.text_input("CallMeBot API Key:", type="password")
    wa_phone = st.sidebar.text_input("WhatsApp নম্বর (91 সহ):", value="917063747719")

# ইন্ডিকেটর ফাংশনসমূহ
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

def send_whatsapp_callmebot(phone, apikey, message):
    try:
        encoded = urllib.parse.quote(message)
        url = f"https://api.callmebot.com/whatsapp.php?phone={phone}&text={encoded}&apikey={apikey}"
        requests.get(url, timeout=10)
        return True
    except Exception:
        return False

def get_display_name(ticker):
    mapping = {
        "CL=F": "CRUDE OIL (WTI)",
        "BZ=F": "BRENT CRUDE",
        "GC=F": "GOLD FUTURES",
        "^NSEI": "NIFTY 50 INDEX",
        "^NSEBANK": "BANK NIFTY"
    }
    return mapping.get(ticker, ticker.replace(".NS", "").replace(".BO", ""))

# মূল স্ক্যানার ইঞ্জিন
def run_scanner(stock_list, strategy, timeframe, vol_mult):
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
        clean_name = get_display_name(ticker)
        status_text.text(f"স্ক্যান হচ্ছে ({idx+1}/{total}): {clean_name}...")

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
            c1, c2, c3 = df.iloc[-3], df.iloc[-2], df.iloc[-1]

            close_price = float(last['Close'])
            volume = float(last['Volume'])
            vol_avg = float(last['Vol_Avg']) if not np.isnan(last['Vol_Avg']) else 1.0
            rsi_val = float(last['RSI'])
            atr_val = float(last['ATR'])
            ema_f = float(last['EMA_Fast'])
            ema_s = float(last['EMA_Slow'])

            if np.isnan(atr_val) or np.isnan(rsi_val):
                continue

            vol_ok = (vol_avg == 0) or (volume >= vol_mult * vol_avg)
            is_index_or_cmd = ticker in COMMODITY_AND_INDEX
            currency = "$" if ticker in ["CL=F", "BZ=F", "GC=F"] else "₹"

            signal = None
            setup_note = ""

            # স্ট্র্যাটেজি ১: EMA + RSI + Volume
            if "EMA + RSI" in strategy:
                if ema_f > ema_s and (50 <= rsi_val <= 75) and vol_ok:
                    signal = "🟢 BUY CE (Call)" if is_index_or_cmd else "🟢 BUY"
                    setup_note = "EMA Bullish + RSI"
                elif ema_f < ema_s and (25 <= rsi_val <= 50) and vol_ok:
                    signal = "🔴 BUY PE (Put)" if is_index_or_cmd else "🔴 SELL"
                    setup_note = "EMA Bearish + RSI"

            # স্ট্র্যাটেজি ২: SMC (BOS + FVG + Liquidity Sweep)
            elif "SMC" in strategy:
                bull_fvg = float(c3['Low']) > float(c1['High'])
                bear_fvg = float(c3['High']) < float(c1['Low'])
                bull_bos = close_price > float(last['Prev_High_20'])
                bear_bos = close_price < float(last['Prev_Low_20'])
                bull_sweep = float(last['Low']) < float(last['Prev_Low_20']) and close_price > float(last['Prev_Low_20'])
                bear_sweep = float(last['High']) > float(last['Prev_High_20']) and close_price < float(last['Prev_High_20'])

                if bull_bos or bull_fvg or bull_sweep:
                    signal = "🟢 BUY CE (Call)" if is_index_or_cmd else "🟢 BUY"
                    tags = []
                    if bull_bos: tags.append("BOS")
                    if bull_fvg: tags.append("Bull FVG")
                    if bull_sweep: tags.append("Sweep")
                    setup_note = "SMC: " + "+".join(tags)
                elif bear_bos or bear_fvg or bear_sweep:
                    signal = "🔴 BUY PE (Put)" if is_index_or_cmd else "🔴 SELL"
                    tags = []
                    if bear_bos: tags.append("BOS")
                    if bear_fvg: tags.append("Bear FVG")
                    if bear_sweep: tags.append("Sweep")
                    setup_note = "SMC: " + "+".join(tags)

            # স্ট্র্যাটেজি ৩: Momentum Breakout
            else:
                body = abs(float(last['Close']) - float(last['Open']))
                candle_range = float(last['High']) - float(last['Low'])
                strong_candle = candle_range > 0 and (body / candle_range) >= 0.6

                if strong_candle and float(last['Close']) > float(last['Open']) and rsi_val > 55 and vol_ok:
                    signal = "🟢 BUY CE (Call)" if is_index_or_cmd else "🟢 BUY"
                    setup_note = "Strong Bull Momentum"
                elif strong_candle and float(last['Close']) < float(last['Open']) and rsi_val < 45 and vol_ok:
                    signal = "🔴 BUY PE (Put)" if is_index_or_cmd else "🔴 SELL"
                    setup_note = "Strong Bear Momentum"

            if signal:
                entry = round(close_price, 2)
                if "BUY CE" in signal or signal == "🟢 BUY":
                    sl = round(entry - (1.5 * atr_val), 2)
                    risk = entry - sl
                    t1 = round(entry + (1.5 * risk), 2)
                    t2 = round(entry + (2.5 * risk), 2)
                else:
                    sl = round(entry + (1.5 * atr_val), 2)
                    risk = sl - entry
                    t1 = round(entry - (1.5 * risk), 2)
                    t2 = round(entry - (2.5 * risk), 2)

                vol_ratio = f"{round(volume / vol_avg, 2)}x" if vol_avg > 0 else "N/A"
                results.append({
                    "Asset": clean_name,
                    "Signal": signal,
                    "Setup": setup_note,
                    "Entry": f"{currency}{entry}",
                    "Stop-Loss": f"{currency}{sl}",
                    "Target 1": f"{currency}{t1}",
                    "Target 2": f"{currency}{t2}",
                    "RSI": round(rsi_val, 1),
                    "Vol Ratio": vol_ratio
                })
        except Exception:
            continue

        progress_bar.progress((idx + 1) / total)

    progress_bar.empty()
    status_text.empty()
    return pd.DataFrame(results)

# ড্যাশবোর্ড
if "Nifty 50" in asset_choice:
    selected_list = NIFTY_50_STOCKS
elif "Sensex" in asset_choice:
    selected_list = SENSEX_STOCKS
else:
    selected_list = COMMODITY_AND_INDEX

if st.button("🚀 লাইভ স্ক্যান শুরু করুন (Find Signals)", type="primary", use_container_width=True):
    with st.spinner("মার্কেট ডেটা অ্যানালাইসিস করা হচ্ছে..."):
        df_results = run_scanner(selected_list, strategy_choice, timeframe_choice, vol_multiplier)

    scan_time = datetime.now().strftime("%d-%b-%Y %I:%M %p")

    if not df_results.empty:
        st.success(f"✅ মোট {len(df_results)} টি সেটআপ পাওয়া গেছে! ({timeframe_choice} | {scan_time})")
        st.dataframe(df_results, use_container_width=True, hide_index=True)

        wa_message = f"📈 *Stock Wealth Pro Alert*\n🕒 {scan_time}\n📊 {strategy_choice} ({timeframe_choice})\n"
        for _, row in df_results.iterrows():
            wa_message += (
                f"\n*{row['Asset']}* — {row['Signal']}\n"
                f"• Setup: {row['Setup']}\n"
                f"• Entry: {row['Entry']} | SL: {row['Stop-Loss']}\n"
                f"• T1: {row['Target 1']} | T2: {row['Target 2']}\n"
                f"• RSI: {row['RSI']} | Vol: {row['Vol Ratio']}\n"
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
        st.warning("এই মুহূর্তে কোনো অ্যাসেটে নির্ধারিত কন্ডিশন ম্যাচ করেনি। অন্য টাইমফ্রেম বা স্ট্র্যাটেজি দিয়ে চেষ্টা করুন।")

st.markdown("---")
st.caption("দ্রষ্টব্য: Crude Oil-এর প্রাইস গ্লোবাল WTI (`CL=F`) ডলারে দেখানো হয়, যার ট্রেন্ড ও SMC সেটআপ দেখে আপনি MCX Crude Oil অপশনে (CE/PE) ট্রেড প্ল্যান করতে পারবেন।")
