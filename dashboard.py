import streamlit as st
import sqlite3  # <-- Yeni Motorumuz!
import pandas as pd
import yfinance as yf
import time
import datetime

# --- SAYFA AYARLARI ---
st.set_page_config(page_title="Bulut Finans Paneli", page_icon="☁️", layout="wide")

# --- VERİTABANI BAĞLANTI & KURULUM FONKSİYONU ---
def get_connection():
    # Bu dosya (finans.db) yoksa Python otomatik oluşturur.
    return sqlite3.connect('finans.db')

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Portföy Tablosu (Yoksa oluştur)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Portfoyum (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sembol TEXT,
            tur TEXT,
            alis_fiyati REAL,
            adet REAL,
            hedef_fiyat REAL
        )
    ''')
    
    # Geçmiş Tablosu (Yoksa oluştur)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS FiyatGecmisi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sembol TEXT,
            fiyat REAL,
            kayit_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# Uygulama başlarken veritabanını kontrol et
init_db()

# --- 1. FONKSİYON: PORTFÖY ÇEK ---
def portfoyu_getir():
    try:
        conn = get_connection()
        query = "SELECT id, sembol, tur, alis_fiyati, adet FROM Portfoyum"
        df = pd.read_sql(query, conn)
        conn.close()
        return df
    except Exception as e:
        st.error(f"Veri Çekme Hatası: {e}")
        return pd.DataFrame()

# --- 2. FONKSİYON: EKLE ---
def varlik_ekle(sembol, tur, alis, adet, hedef):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        query = "INSERT INTO Portfoyum (sembol, tur, alis_fiyati, adet, hedef_fiyat) VALUES (?, ?, ?, ?, ?)"
        cursor.execute(query, (sembol, tur, alis, adet, hedef))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        st.error(f"Ekleme Hatası: {e}")
        return False

# --- 3. FONKSİYON: SİL ---
def varlik_sil(id_no):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        query = "DELETE FROM Portfoyum WHERE id = ?"
        cursor.execute(query, (id_no,))
        conn.commit()
        conn.close()
        return True
    except:
        return False

# --- 4. FONKSİYON: GRAFİK VERİSİ ---
def grafik_verisi_getir(sembol):
    try:
        conn = get_connection()
        query = "SELECT kayit_tarihi, fiyat FROM FiyatGecmisi WHERE sembol = ? ORDER BY kayit_tarihi ASC"
        df = pd.read_sql(query, conn, params=[sembol])
        conn.close()
        return df
    except:
        return pd.DataFrame()

# --- ARAYÜZ ---
st.title("☁️ Akif'in Bulut Finans Paneli (SQLite)")

tab1, tab2, tab3 = st.tabs(["📊 Canlı Piyasa", "📈 Grafik Analiz", "➕ Varlık Yönetimi"])

# --- TAB 1: CANLI PİYASA ---
with tab1:
    st.header("Anlık Durum")
    if st.button("Yenile 🔄", key="yenile1"):
        st.rerun()

    df_raw = portfoyu_getir()
    
    if not df_raw.empty:
        guncel_list = []
        kar_zarar_list = []
        
        # Yükleme çubuğu
        my_bar = st.progress(0)
        total = len(df_raw)
        
        for index, row in df_raw.iterrows():
            my_bar.progress((index + 1) / total)
            
            code = row['sembol'] + ("-USD" if row['tur'] == 'COIN' else ".IS")
            try:
                # Cache sorunu olmasın diye anlık çekelim
                ticker = yf.Ticker(code)
                # Fast info daha hızlıdır
                try:
                    guncel = ticker.fast_info['last_price']
                except:
                    guncel = ticker.history(period="1d")['Close'].iloc[-1]
            except:
                guncel = 0
            
            kar = (guncel - row['alis_fiyati']) * row['adet']
            guncel_list.append(guncel)
            kar_zarar_list.append(kar)
            
        my_bar.empty()

        df_raw['Güncel Fiyat'] = guncel_list
        df_raw['Kâr/Zarar'] = kar_zarar_list
        
        toplam_kar = sum(kar_zarar_list)
        col1, col2 = st.columns(2)
        col1.metric("Toplam Varlık", len(df_raw))
        col2.metric("Toplam Kâr/Zarar", f"{toplam_kar:.2f}", delta_color="normal")

        def renk(val):
            return 'color: green' if val > 0 else 'color: red'
        st.dataframe(df_raw.style.map(renk, subset=['Kâr/Zarar']), use_container_width=True)
    else:
        st.info("Veritabanı boş (Yeni oluşturuldu). Lütfen 'Varlık Yönetimi' sekmesinden ekleme yapın.")

# --- TAB 2: GRAFİK ---
with tab2:
    st.header("Geçmiş Veriler")
    st.info("Bu sürümde otomatik kayıt botu yoktur. Burası ileride doldurulabilir.")
    
# --- TAB 3: YÖNETİM ---
with tab3:
    col_a, col_b = st.columns(2)
    
    with col_a:
        st.subheader("Ekle")
        with st.form("ekle"):
            s = st.text_input("Sembol").upper()
            t = st.selectbox("Tür", ["COIN", "HISSE"])
            a = st.number_input("Alış", format="%.2f")
            ad = st.number_input("Adet", format="%.4f")
            h = st.number_input("Hedef", format="%.2f")
            if st.form_submit_button("Kaydet"):
                varlik_ekle(s, t, a, ad, h)
                st.success("Eklendi!")
                time.sleep(0.5)
                st.rerun()

    with col_b:
        st.subheader("Sil")
        if not df_raw.empty:
            secilen = st.selectbox("Seç:", df_raw.apply(lambda x: f"{x['id']} - {x['sembol']}", axis=1))
            if st.button("Sil"):
                idsi = secilen.split(' - ')[0]
                varlik_sil(idsi)
                st.success("Silindi!")
                time.sleep(0.5)
                st.rerun()