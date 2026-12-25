import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import urllib.parse
import requests
from datetime import datetime

# পেজ সেটআপ ও ব্র্যান্ডিং
st.set_page_config(
    page_title="Stock Wealth - Signal Scanner",
    page_icon="📈",
    layout="wide"
)

st.markdown("""
    <style>
    .main-title {font-size: 28px; font-weight: bold; color: #1E3A8A;}
    .sub-title {font-size: 14px; color: #4B5563; margin-bottom: 20px;}
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">📈 Stock Wealth — Intraday & Swing Signal App</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Strategy: EMA Crossover + RSI + Volume Breakout | Powered by Nifty 50 & Sensex</div>', unsafe_allow_html=True)

# Nifty 50 এবং Sensex স্টক তালিকা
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

# সাইডবার সেটিংস
st.sidebar.header("⚙️ স্ক্যানার কন্ট্রোল প্যানেল")

trade_mode = st.sidebar.radio(
    "ট্রেডিংয়ের ধরন বেছে নিন:",
    ("Intraday (15m Timeframe)", "Swing Trading (Daily Timeframe)")
)

index_choice = st.sidebar.selectbox(
    "কোন ইনডেক্স স্ক্যান করবেন?",
    ("Nifty 50 (Top 30 Stocks)", "Sensex (Top 20 Stocks)")
)

vol_multiplier = st.sidebar.slider(
    "ভলিউম ব্রেকআউট মাল্টিপ্লায়ার (গড় ভলিউমের কত গুণ)",
    min_value=1.0, max_value=3.0, value=1.2, step=0.1
)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 WhatsApp অ্যালার্ট (ঐচ্ছিক)")
enable_callmebot = st.sidebar.checkbox("আমার নিজের WhatsApp-এ অটো মেসেজ পাঠান (CallMeBot)")
callmebot_apikey = ""
if enable_callmebot:
    callmebot_apikey = st.sidebar.text_input("CallMeBot API Key দিন:", type="password")
    wa_phone = st.sidebar.text_input("আপনার WhatsApp নম্বর (91 সহ):", value="917063747719")

# ইন্ডিকেটর ক্যালকুলেশন ফাংশন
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

# স্ক্যানার ইঞ্জিন
def run_scanner(stock_list, mode, vol_mult):
    results = []
    progress_bar = st.progress(0)
    status_text = st.empty()

    if "Intraday" in mode:
        period, interval = "5d", "15m"
        fast_ema, slow_ema = 9, 21
        rsi_buy_min, rsi_sell_max = 50, 50
    else:
        period, interval = "6mo", "1d"
        fast_ema, slow_ema = 20, 50
        rsi_buy_min, rsi_sell_max = 55, 45

    total = len(stock_list)

    for idx, ticker in enumerate(stock_list):
        clean_name = ticker.replace(".NS", "").replace(".BO", "")
        status_text.text(f"স্ক্যান হচ্ছে ({idx+1}/{total}): {clean_name}...")

        try:
            df = yf.download(ticker, period=period, interval=interval, progress=False)
            if df.empty or len(df) < 55:
                continue

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            df['EMA_Fast'] = df['Close'].ewm(span=fast_ema, adjust=False).mean()
            df['EMA_Slow'] = df['Close'].ewm(span=slow_ema, adjust=False).mean()
            df['RSI'] = calculate_rsi(df['Close'], 14)
            df['Vol_Avg'] = df['Volume'].rolling(window=20).mean()
            df['ATR'] = calculate_atr(df, 14)

            last = df.iloc[-1]
            close_price = float(last['Close'])
            volume = float(last['Volume'])
            vol_avg = float(last['Vol_Avg'])
            rsi_val = float(last['RSI'])
            atr_val = float(last['ATR'])
            ema_f = float(last['EMA_Fast'])
            ema_s = float(last['EMA_Slow'])

            if np.isnan(atr_val) or np.isnan(rsi_val) or vol_avg == 0:
                continue

            signal = None
            entry = sl = t1 = t2 = 0.0

            if ema_f > ema_s and (rsi_buy_min <= rsi_val <= 75) and (volume >= vol_mult * vol_avg):
                signal = "🟢 BUY"
                entry = round(close_price, 2)
                sl = round(entry - (1.5 * atr_val), 2)
                risk = entry - sl
                t1 = round(entry + (1.5 * risk), 2)
                t2 = round(entry + (2.5 * risk), 2)

            elif ema_f < ema_s and (25 <= rsi_val <= rsi_sell_max) and (volume >= vol_mult * vol_avg):
                signal = "🔴 SELL"
                entry = round(close_price, 2)
                sl = round(entry + (1.5 * atr_val), 2)
                risk = sl - entry
                t1 = round(entry - (1.5 * risk), 2)
                t2 = round(entry - (2.5 * risk), 2)

            if signal:
                results.append({
                    "Stock": clean_name,
                    "Signal": signal,
                    "Entry Price": f"₹{entry}",
                    "Stop-Loss": f"₹{sl}",
                    "Target 1 (1:1.5)": f"₹{t1}",
                    "Target 2 (1:2.5)": f"₹{t2}",
                    "RSI": round(rsi_val, 1),
                    "Vol Ratio": f"{round(volume / vol_avg, 2)}x"
                })
        except Exception:
            continue

        progress_bar.progress((idx + 1) / total)

    progress_bar.empty()
    status_text.empty()
    return pd.DataFrame(results)

# ড্যাশবোর্ড ও আউটপুট
selected_list = NIFTY_50_STOCKS if "Nifty" in index_choice else SENSEX_STOCKS

if st.button("🚀 লাইভ স্ক্যান শুরু করুন (Find Signals)", type="primary", use_container_width=True):
    with st.spinner("মার্কেট ডেটা অ্যানালাইসিস করা হচ্ছে... অনুগ্রহ করে অপেক্ষা করুন"):
        df_results = run_scanner(selected_list, trade_mode, vol_multiplier)

    scan_time = datetime.now().strftime("%d-%b-%Y %I:%M %p")

    if not df_results.empty:
        st.success(f"✅ মোট {len(df_results)} টি স্টকে স্ট্রং সেটআপ পাওয়া গেছে! (সময়: {scan_time})")
        st.dataframe(df_results, use_container_width=True, hide_index=True)

        wa_message = f"📈 *Stock Wealth Signal Alert*\n🕒 {scan_time}\n📊 Mode: {trade_mode}\n"
        for _, row in df_results.iterrows():
            wa_message += (
                f"\n*{row['Stock']}* — {row['Signal']}\n"
                f"• Entry: {row['Entry Price']}\n"
                f"• SL: {row['Stop-Loss']}\n"
                f"• Target 1: {row['Target 1 (1:1.5)']}\n"
                f"• Target 2: {row['Target 2 (1:2.5)']}\n"
                f"• RSI: {row['RSI']} | Vol: {row['Vol Ratio']}\n"
            )
        wa_message += "\n⚠️ *Disclaimer:* শুধুমাত্র শিক্ষামূলক ও চার্ট অ্যানালাইসিসের জন্য।"

        encoded_wa_msg = urllib.parse.quote(wa_message)
        wa_link = f"https://wa.me/?text={encoded_wa_msg}"

        col1, col2 = st.columns([1, 2])
        with col1:
            st.link_button("📲 ১-ক্লিকে WhatsApp গ্রুপে শেয়ার করুন", wa_link, use_container_width=True)

        if enable_callmebot and callmebot_apikey:
            sent = send_whatsapp_callmebot(wa_phone, callmebot_apikey, wa_message)
            if sent:
                st.toast("আপনার WhatsApp নম্বরে অ্যালার্ট পাঠানো হয়েছে!", icon="📩")
            else:
                st.error("CallMeBot মেসেজ পাঠানো যায়নি। API Key এবং নম্বরটি চেক করুন।")

        with st.expander("📋 WhatsApp মেসেজ প্রিভিউ (কপি করতে পারেন)"):
            st.code(wa_message, language="text")

    else:
        st.warning("এই মুহূর্তে কোনো স্টকে আপনার নির্ধারিত EMA + RSI + Volume Breakout কন্ডিশন ম্যাচ করেনি। সাইডবার থেকে ভলিউম মাল্টিপ্লায়ার কমিয়ে (যেমন 1.0) বা কিছুক্ষণ পর আবার চেষ্টা করুন।")

st.markdown("---")
st.caption("দ্রষ্টব্য: ফ্রি মার্কেট ডেটা (`yfinance`) মার্কেট চলাকালীন সাধারণত ১৫ মিনিট পর্যন্ত ডিলে (delay) দেখাতে পারে। ট্রেড নেওয়ার আগে অবশ্যই আপনার ব্রোকারের লাইভ চার্ট মিলিয়ে নেবেন।")
