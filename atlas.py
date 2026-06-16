import streamlit as st
import requests
import json
import pandas as pd
import urllib3

urllib3.disable_warnings()

# ==============================================================
# 1. GELİŞMİŞ ANALİZ MOTORU (V2)
# ==============================================================
class AtlasBrainV2:
    def __init__(self):
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://www.tradingview.com/"
        })

    def fetch_market_data(self, tf="D", range_limit=150):
        url = "https://scanner.tradingview.com/turkey/scan"
        # Yeni indikatörler (VWAP, BB.lower, BB.upper) sisteme eklendi
        payload = {
            "filter": [{"left": "volume", "operation": "greater", "right": 10000}],
            "columns": [
                "name", "close", "change", "volume", "RSI", "CCI20", "P.SAR", 
                "relative_volume_10d_calc", "EMA10", "EMA20", "ATR", "ADX", 
                "high", "low", "Recommend.All", "open", "High.1M", "Low.1M", 
                "MACD.macd", "MACD.signal", "Mom", "VWAP", "BB.lower", "BB.upper"
            ],
            "sort": {"sortBy": "change", "sortOrder": "desc"}, "range": [0, range_limit], "resolution": tf
        }
        try:
            r = self.session.post(url, json=payload, timeout=12)
            return r.json().get("data", [])
        except: 
            return []

    def calculate_advanced_score(self, d):
        try:
            # Veri indeksleri: 
            # 1:close, 4:RSI, 7:RelVol, 8:EMA10, 9:EMA20, 18:MACD, 19:MACD.sig, 21:VWAP, 22:BB Alt, 23:BB Üst
            close, rsi, rvol, ema10, ema20 = d[1], d[4], d[7], d[8], d[9]
            macd, msig, vwap, bb_lower, bb_upper = d[18], d[19], d[21], d[22], d[23]
            
            score = 0.0
            
            # 1. Klasik Atlas Kuralları (60 Puan)
            if 50 < rsi < 70: score += 20
            if macd > msig: score += 20
            if rvol > 1.1: score += 20
            
            # 2. Yeni Kurallar: Trend ve Kurumsal Maliyet (30 Puan)
            if ema10 > ema20 and close > ema10: score += 15 # Güçlü Yükseliş Trendi
            if close > vwap: score += 15 # Fiyat, ağırlıklı ortalamanın üstünde
            
            # 3. Yeni Kural: Bollinger Sıkışması (10 Puan)
            if bb_upper > 0 and close > 0:
                bb_width = (bb_upper - bb_lower) / close
                if bb_width < 0.15: # Bantlar arası %15'ten darsa patlama yakındır
                    score += 10
                    
            return min(round(score, 1), 100.0) # Maksimum 100 ile sınırla
        except: 
            return 0.0

    def generate_smart_analysis(self, sym):
        try:
            sym_upper = sym.upper().strip()
            if not ".IS" in sym_upper and len(sym_upper) <= 5: 
                sym_upper = f"{sym_upper}.IS"
            
            data = self.fetch_market_data("D", 200)
            d = next((i['d'] for i in data if str(i['d'][0]).split(":")[-1] == sym_upper.replace(".IS","")), None)
            
            if not d: 
                return f"❌ {sym_upper} bulunamadı veya veri çekilemedi.", False
            
            close, vwap = d[1], d[21]
            score = self.calculate_advanced_score(d)
            atr = d[10]
            
            karar = "GÜÇLÜ AL 🚀" if score >= 80 else "AL 👍" if score >= 60 else "BEKLE ⏳"
            
            # VWAP durumunu metne dök
            vwap_durumu = "🟢 Olumlu (Kurumsal Maliyetin Üstünde)" if close > vwap else "🔴 Riskli (Maliyetin Altında)"
            
            report = f"""
### ATLAS PRO V2 ANALİZ: {sym_upper}
---
* **FIYAT:** {close:.2f} ₺ (%{d[2]:.2f})
* **AVWAP DEĞERİ:** {vwap:.2f} ₺ -> {vwap_durumu}
* **GELİŞMİŞ AI SKORU:** {score}/100
* **KARAR:** **{karar}**
* **HEDEF:** {close+atr*2:.2f} ₺
* **STOP:** {close-atr*1.5:.2f} ₺
            """
            return report, True
        except Exception as e: 
            return f"Hata: {str(e)}", False

# ==============================================================
# 2. STREAMLIT ARAYÜZÜ (V2 İÇİN YENİ GÖRÜNÜM)
# ==============================================================
st.set_page_config(page_title="Atlas Pro V2", page_icon="⚡", layout="centered")

st.title("⚡ ATLAS PRO V2")
st.markdown("*AVWAP, Bollinger ve EMA destekli Gelişmiş Motor*")

@st.cache_resource
def get_brain():
    return AtlasBrainV2()

brain = get_brain()

tab1, tab2 = st.tabs(["📊 Pro Taramalar", "💬 Detaylı Analiz"])

with tab1:
    st.subheader("Gelişmiş Radara Girenler (Skor > 70)")
    if st.button("Piyasayı Derin Tara 🔄", use_container_width=True):
        with st.spinner("Gelişmiş indikatörler hesaplanıyor..."):
            data = brain.fetch_market_data()
            results = []
            for item in data:
                d = item['d']
                score = brain.calculate_advanced_score(d)
                # V2'de filtreyi biraz daha sıkı tuttuk (70 üstü)
                if score >= 70:
                    results.append({
                        "Sembol": d[0].split(":")[-1],
                        "Fiyat": f"{d[1]:.2f}",
                        "Değişim (%)": f"{d[2]:.1f}",
                        "V2 Skoru": score
                    })
            
            if results:
                df = pd.DataFrame(results)
                st.dataframe(df.sort_values(by="V2 Skoru", ascending=False), use_container_width=True, hide_index=True)
            else:
                st.info("Şu an zorlu kriterlere uyan süper hisse bulunamadı.")

with tab2:
    st.subheader("AVWAP Destekli Analiz")
    hisse_kodu = st.text_input("Hisse Kodunu Girin (Örn: ASELS):")
    
    if st.button("Analiz Et 🔍", use_container_width=True):
        if hisse_kodu:
            with st.spinner(f"{hisse_kodu.upper()} derinlemesine inceleniyor..."):
                report, success = brain.generate_smart_analysis(hisse_kodu)
                if success:
                    st.success("Analiz Tamamlandı!")
                    st.markdown(report)
                else:
                    st.error(report)
        else:
            st.warning("Lütfen bir hisse kodu yazın.")
