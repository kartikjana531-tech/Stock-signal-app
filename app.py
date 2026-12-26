
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import urllib.parse
import requests
from datetime import datetime

# পেজ সেটআপ ও মোবাইলে দেখানো নাম
st.set_page_config(
    page_title="Stock Wealth Pro",
    page_icon="👑",
    layout="wide"
)

# প্রিমিয়াম ডার্ক + গোল্ড + রয়্যাল ব্লু থিম
st.markdown("""
    <style>
    .stApp {
        background-color: #0B1120;
        color: #F8FAFC;
    }
    .main-title {
        font-size: 26px;
        font-weight: 800;
        color: #FACC15;
        letter-spacing: 0.5px;
    }
    .sub-title {
        font-size: 13px;
        color: #94A3B8;
        margin-bottom: 16px;
    }
    .signal-card {
        border-radius: 14px;
        padding: 15px;
        margin-bottom: 14px;
        background: linear-gradient(145deg, #1E293B, #0F172A);
        box-shadow: 0 4px 12px rgba(0,0,0,0.4);
    }
    .bull-card {
        border-left: 6px solid #22C55E;
        border-top: 1px solid #334155;
        border-right: 1px solid #334155;
        border-bottom: 1px solid #334155;
    }
    .bear-card {
        border-left: 6px solid #EF4444;
        border-top: 1px solid #334155;
        border-right: 1px solid #334155;
        border-bottom: 1px solid #334155;
    }
    .card-title {
        font-size: 18px;
        font-weight: 700;
        color: #FACC15;
        margin-bottom: 8px;
    }
    .card-row {
        font-size: 14px;
        margin: 4px 0;
        color: #E2E8F0;
    }
    .badge-buy {
        background-color: #166534;
        color: #DCFCE7;
        padding: 2px 8px;
        border-radius: 6px;
        font-size: 12px;
        font-weight: bold;
    }
    .badge-sell {
        background-color: #991B1B;
        color: #FEE2E2;
        padding: 2px 8px;
        border-radius: 6px;
        font-size: 12px;
        font-weight: bold;
    }
    .highlight-entry {
        color: #38BDF8;
        font-weight: bold;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">👑 Stock Wealth Pro — Smart Scanner</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">9:30 AM Mid-Cap Momentum (Buy & Short) | আলাদা CMP ও Entry Trigger | Target (T1/T2) & Stop-Loss</div>', unsafe_allow_html=True)

# মিড-ক্যাপ (₹5,000 Cr - ₹50,000 Cr) ও জনপ্রিয় ইন্ট্রাডে স্টক তালিকা
MIDCAP_STOCKS = [
    "BANDHANBNK.NS", "FEDERALBNK.NS", "IDFCFIRSTB.NS", "RBLBANK.NS", "PNB.NS",
    "BANKINDIA.NS", "CANBK.NS", "UNIONBANK.NS", "ASHOKLEY.NS", "TATAPOWER.NS",
    "BHEL.NS", "BEL.NS", "NMDC.NS", "SAIL.NS", "NATIONALUM.NS",
    "HINDCOPPER.NS", "IEX.NS", "IRCTC.NS", "RVNL.NS", "IRFC.NS",
    "EXIDEIND.NS", "AMARAJABAT.NS", "BIOCON.NS", "AUROPHARMA.NS", "LAURUSLABS.NS",
    "GRANULES.NS", "GLENMARK.NS", "APOLLOTYRE.NS", "BALKRISIND.NS", "CROMPTON.NS",
    "VOLTAS.NS", "HAVELLS.NS", "DIXON.NS", "DEEPAKNTR.NS", "SRF.NS",
    "CHAMBLFERT.NS", "GNFC.NS", "GUJGASLTD.NS", "IGL.NS", "MGL.NS",
    "PETRONET.NS", "MANAPPURAM.NS", "MUTHOOTFIN.NS", "CHOLAFIN.NS", "LICHSGFIN.NS",
    "RECLTD.NS", "PFC.NS", "SUNTV.NS", "ZEEL.NS", "PVRINOX.NS"
]

# সাইডবার কন্ট্রোল প্যানেল
st.sidebar.header("⚙️ Stock Wealth Pro সেটিংস")

scan_mode = st.sidebar.selectbox(
    "কোন স্ক্যানার চালাবেন?",
    (
        "9:30 AM Custom Scanner (Buy + Short উভয়ই)",
        "শুধু Buying Scanner (+1% to +3%)",
        "শুধু Short Scanner (-1% to -3%)"
    )
)

timeframe_choice = st.sidebar.selectbox(
    "ইন্ট্রাডে টাইমফ্রেম:",
    ("15m (9:30 Breakout)", "5m (Fast Scalping)")
)

st.sidebar.markdown("---")
st.sidebar.subheader("📏 আপনার স্ক্যানারের ফিল্টার")
min_mcap = st.sidebar.number_input("Min Market Cap (Cr ₹):", value=5000, step=500)
max_mcap = st.sidebar.number_input("Max Market Cap (Cr ₹):", value=50000, step=1000)
min_vol = st.sidebar.number_input("Min Volume:", value=300000, step=50000)

strict_mcap = st.sidebar.checkbox("Market Cap স্ট্রিক্টলি চেক করুন (একটু সময় বেশি লাগবে)", value=False)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 WhatsApp অ্যালার্ট (ঐচ্ছিক)")
enable_callmebot = st.sidebar.checkbox("CallMeBot দিয়ে অটো মেসেজ পাঠান")
callmebot_apikey = ""
if enable_callmebot:
    callmebot_apikey = st.sidebar.text_input("CallMeBot API Key:", type="password")
    wa_phone = st.sidebar.text_input("WhatsApp নম্বর (91 সহ):", value="917063747719")

# ইন্ডিকেটর ফাংশন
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

# মূল স্ক্যানার ইঞ্জিন
def run_custom_scanner(stock_list, mode, timeframe, mcap_min, mcap_max, vol_min, check_mcap):
    results = []
    progress_bar = st.progress(0)
    status_text = st.empty()

    interval = "15m" if "15m" in timeframe else "5m"
    total = len(stock_list)

    for idx, ticker in enumerate(stock_list):
        clean_name = ticker.replace(".NS", "")
        status_text.text(f"স্ক্যান হচ্ছে ({idx+1}/{total}): {clean_name}...")

        try:
            # ১. ডেইলি ডেটা দিয়ে 1-day Return ও Volume চেক
            df_daily = yf.download(ticker, period="5d", interval="1d", progress=False)
            if df_daily.empty or len(df_daily) < 2:
                continue
            if isinstance(df_daily.columns, pd.MultiIndex):
                df_daily.columns = df_daily.columns.get_level_values(0)

            prev_close = float(df_daily['Close'].iloc[-2])
            today_close = float(df_daily['Close'].iloc[-1])
            today_vol = float(df_daily['Volume'].iloc[-1])

            ret_1d = ((today_close - prev_close) / prev_close) * 100.0

            is_buy = (1.0 < ret_1d < 3.0) and (today_vol > vol_min)
            is_short = (-3.0 < ret_1d < -1.0) and (today_vol > vol_min)

            if "Buying" in mode:
                is_short = False
            elif "Short" in mode:
                is_buy = False

            if not (is_buy or is_short):
                progress_bar.progress((idx + 1) / total)
                continue

            # ২. Market Cap চেক (₹ কোটিতে)
            mcap_cr = None
            if check_mcap:
                info = yf.Ticker(ticker).fast_info
                raw_mcap = getattr(info, "market_cap", None)
                if raw_mcap is None:
                    progress_bar.progress((idx + 1) / total)
                    continue
                mcap_cr = raw_mcap / 1e7  # INR to Crore
                if not (mcap_min < mcap_cr < mcap_max):
                    progress_bar.progress((idx + 1) / total)
                    continue

            # ৩. ইন্ট্রাডে ক্যান্ডেল দিয়ে আলাদা CMP ও Entry Trigger বের করা
            df_intra = yf.download(ticker, period="2d", interval=interval, progress=False)
            if df_intra.empty or len(df_intra) < 10:
                continue
            if isinstance(df_intra.columns, pd.MultiIndex):
                df_intra.columns = df_intra.columns.get_level_values(0)

            df_intra['ATR'] = calculate_atr(df_intra, 10)
            last_candle = df_intra.iloc[-1]
            prev_candle = df_intra.iloc[-2]

            cmp_price = float(last_candle['Close'])
            ref_high = max(float(last_candle['High']), float(prev_candle['High']))
            ref_low = min(float(last_candle['Low']), float(prev_candle['Low']))
            atr_val = float(last_candle['ATR'])
            if np.isnan(atr_val) or atr_val <= 0:
                atr_val = cmp_price * 0.006

            # বাফার যাতে CMP এবং Entry কখনোই এক না হয়
            buffer_pts = max(round(cmp_price * 0.0015, 2), round(0.25 * atr_val, 2))
            risk_pts = round(1.5 * atr_val, 2)

            if is_buy:
                direction = "BUY"
                entry_price = round(ref_high + buffer_pts, 2)
                # নিশ্চিত করা যে Entry অবশ্যই CMP-র ওপরে
                if entry_price <= cmp_price:
                    entry_price = round(cmp_price + buffer_pts, 2)
                sl = round(entry_price - risk_pts, 2)
                t1 = round(entry_price + (1.5 * risk_pts), 2)
                t2 = round(entry_price + (2.5 * risk_pts), 2)
                entry_note = f"₹{entry_price} (এর ওপরে ব্রেকআউট হলে)"
            else:
                direction = "SHORT"
                entry_price = round(ref_low - buffer_pts, 2)
                # নিশ্চিত করা যে Entry অবশ্যই CMP-র নিচে
                if entry_price >= cmp_price:
                    entry_price = round(cmp_price - buffer_pts, 2)
                sl = round(entry_price + risk_pts, 2)
                t1 = round(entry_price - (1.5 * risk_pts), 2)
                t2 = round(entry_price - (2.5 * risk_pts), 2)
                entry_note = f"₹{entry_price} (এর নিচে ব্রেকডাউন হলে)"

            results.append({
                "stock": clean_name,
                "direction": direction,
                "ret_1d": round(ret_1d, 2),
                "vol": int(today_vol),
                "mcap": f"₹{int(mcap_cr)} Cr" if mcap_cr else "Mid-Cap List",
                "cmp": round(cmp_price, 2),
                "entry": entry_price,
                "entry_note": entry_note,
                "sl": sl,
                "t1": t1,
                "t2": t2,
                "risk": risk_pts,
                "volatility": round((atr_val / cmp_price) * 100, 2)
            })
        except Exception:
            continue

        progress_bar.progress((idx + 1) / total)

    progress_bar.empty()
    status_text.empty()
    # মোমেন্টাম ও ভোলারিটি অনুযায়ী সেরা স্টকগুলো উপরে সাজানো
    results.sort(key=lambda x: abs(x['ret_1d']) + x['volatility'], reverse=True)
    return results

# ড্যাশবোর্ড
if st.button("🚀 ৯:৩০ মোমেন্টাম স্ক্যান শুরু করুন", type="primary", use_container_width=True):
    with st.spinner("Mid-Cap স্টকগুলোতে Buy ও Short সেটআপ খোঁজা হচ্ছে..."):
        signals = run_custom_scanner(
            MIDCAP_STOCKS, scan_mode, timeframe_choice,
            min_mcap, max_mcap, min_vol, strict_mcap
        )

    scan_time = datetime.now().strftime("%d-%b-%Y %I:%M %p")

    if signals:
        st.success(f"✅ মোট {len(signals)} টি হাই-মোমেন্টাম স্টক পাওয়া গেছে! | সময়: {scan_time}")

        wa_message = f"👑 *Stock Wealth Pro — 9:30 Scanner*\n🕒 {scan_time}\n⏱ Timeframe: {timeframe_choice}\n"

        for s in signals:
            is_buy = s['direction'] == "BUY"
            card_class = "bull-card" if is_buy else "bear-card"
            badge = '<span class="badge-buy">🟢 BUY SIDE</span>' if is_buy else '<span class="badge-sell">🔴 SHORT SIDE</span>'

            st.markdown(f"""
                <div class="signal-card {card_class}">
                    <div class="card-title">{s['stock']} &nbsp; {badge}</div>
                    <div class="card-row">📊 <b>1-Day Return:</b> {s['ret_1d']}% &nbsp;|&nbsp; 📦 <b>Volume:</b> {s['vol']:,}</div>
                    <div class="card-row">⚡ <b>Volatility (ATR):</b> {s['volatility']}% &nbsp;|&nbsp; 🏢 <b>Market Cap:</b> {s['mcap']}</div>
                    <div class="card-row">📍 <b>বর্তমান দাম (CMP):</b> ₹{s['cmp']}</div>
                    <div class="card-row">🚪 <b>সঠিক এন্ট্রি (Entry Trigger):</b> <span class="highlight-entry">{s['entry_note']}</span></div>
                    <div class="card-row">🎯 <b>এক্সিট / টার্গেট:</b> T1: ₹{s['t1']} &nbsp;|&nbsp; T2: ₹{s['t2']}</div>
                    <div class="card-row">🛑 <b>স্টপ-লস (SL):</b> ₹{s['sl']} &nbsp;|&nbsp; ⚠️ <b>Risk:</b> ₹{s['risk']}/share (R:R 1:1.5 / 1:2.5)</div>
                </div>
            """, unsafe_allow_html=True)

            wa_message += (
                f"\n*{s['stock']}* ({s['direction']})\n"
                f"• 1D Return: {s['ret_1d']}% | Vol: {s['vol']:,}\n"
                f"• CMP: ₹{s['cmp']}\n"
                f"• Entry: {s['entry_note']}\n"
                f"• Target T1: ₹{s['t1']} | T2: ₹{s['t2']}\n"
                f"• SL: ₹{s['sl']} | Risk: ₹{s['risk']}\n"
            )

        wa_message += "\n⚠️ *Disclaimer:* শিক্ষামূলক ও চার্ট অ্যানালাইসিসের জন্য। ট্রেডে ঢোকার আগে অবশ্যই Stop-Loss মেনে চলুন।"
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
        st.warning("এই মুহূর্তে নির্ধারিত +1% থেকে +3% বা -1% থেকে -3% এবং >3,00,000 ভলিউম শর্তে কোনো স্টক পাওয়া যায়নি। বাজার খোলার পর সকাল ৯:৩০-এ আবার স্ক্যান করুন।")

st.markdown("---")
st.caption("দ্রষ্টব্য: বর্তমান দাম (CMP) এবং এন্ট্রি ট্রিগার (Entry) সম্পূর্ণ আলাদা করে দেওয়া হয়েছে। দাম Entry লেভেল ক্রস করে কনফার্মেশন দিলেই কেবল ট্রেডে ঢুকবেন।")

