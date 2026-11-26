import json
import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st
from google import genai
from google.genai import types

# Page Setup
st.set_page_config(page_title="AI FinOps Audit Dashboard", page_icon="🛡️", layout="wide")
import os 
from dotenv import load_dotenv
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Company Approved Contract Rates
approved_rates = {
    "office printer": 12000,
    "packaging boxes": 150,
    "dell monitor": 11000
}

def clean_number(val):
    return float(str(val).replace("Rs.", "").replace("Rs", "").replace(",", "").strip())

def get_connection():
    conn = sqlite3.connect("finops_audit.db")
    conn.execute("""
    CREATE TABLE IF NOT EXISTS processed_invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_number TEXT,
        vendor_name TEXT,
        item TEXT,
        qty REAL,
        billed_rate REAL,
        total_amount REAL,
        status TEXT,
        fraud_reason TEXT,
        money_saved REAL
    )
    """)
    return conn

# ---------------------------------------------------------
# HEADER
# ---------------------------------------------------------
st.title("🛡️ Autonomous AI FinOps & Invoice Audit Engine")
st.markdown("**Real-Time Vendor Billing Audit, Fraud Detection & Financial Leakage Analytics**")
st.divider()

# ---------------------------------------------------------
# SIDEBAR: LIVE PDF UPLOAD & AI AUDIT
# ---------------------------------------------------------
st.sidebar.header("📤 Upload New PDF Invoice")
st.sidebar.write("Koi bhi naya PDF bill upload karein—AI turant audit karke database update karega.")

uploaded_file = st.sidebar.file_uploader("Choose a PDF bill", type=["pdf"])

if uploaded_file is not None and st.sidebar.button("🔍 Audit This Invoice"):
    with st.spinner("Gemini AI bill padh raha hai aur fraud check chal raha hai..."):
        pdf_bytes = uploaded_file.read()
        prompt = """
        Is PDF invoice ko padho aur sirf ek JSON object return karo jisme yeh keys hon:
        invoice_number, vendor_name, item, qty, rate, total_amount
        Numbers mein sirf digits hon.
        """
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"), prompt],
            config=types.GenerateContentConfig(response_mime_type="application/json")
        )

        data = json.loads(response.text)
        if isinstance(data, list):
            data = data[0]

        inv_no = str(data["invoice_number"]).strip()
        vendor = str(data["vendor_name"]).strip()
        item = str(data["item"]).strip()
        qty = clean_number(data["qty"])
        rate = clean_number(data["rate"])
        total = qty * rate

        conn = get_connection()
        existing = pd.read_sql_query("SELECT invoice_number FROM processed_invoices", conn)["invoice_number"].tolist()

        status = "APPROVED"
        reason = "None"
        saved = 0.0

        if inv_no in existing:
            status = "FLAGGED"
            reason = "DUPLICATE_INVOICE"
            saved = total
        elif item.lower() not in approved_rates:
            status = "FLAGGED"
            reason = "UNAPPROVED_ITEM"
            saved = total
        elif rate > approved_rates[item.lower()]:
            status = "FLAGGED"
            reason = "OVERBILLING"
            saved = (rate - approved_rates[item.lower()]) * qty

        conn.execute("""
            INSERT INTO processed_invoices 
            (invoice_number, vendor_name, item, qty, billed_rate, total_amount, status, fraud_reason, money_saved)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (inv_no, vendor, item, qty, rate, total, status, reason, saved))
        conn.commit()
        conn.close()

        if status == "FLAGGED":
            st.sidebar.error(f"🚨 FRAUD CAUGHT ({reason})! Saved Rs. {saved:,.2f}")
        else:
            st.sidebar.success(f"✅ APPROVED ({inv_no})! Bill 100% sahi hai.")

# ---------------------------------------------------------
# LOAD DATA FROM SQL DATABASE
# ---------------------------------------------------------
conn = get_connection()
df = pd.read_sql_query("SELECT * FROM processed_invoices", conn)
conn.close()

if df.empty:
    st.warning("Database abhi khali hai. Pehle `python step3_enterprise_pipeline.py` run karein.")
else:
    # 1. KPI METRIC CARDS
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("📄 Total Invoices Audited", len(df))
    col2.metric("✅ Approved Bills", len(df[df["status"] == "APPROVED"]))
    col3.metric("🚨 Frauds Caught", len(df[df["status"] == "FLAGGED"]))
    col4.metric("💰 Total Leakage Saved", f"₹ {df['money_saved'].sum():,.0f}")

    st.divider()

    # 2. CHARTS (Plotly Interactive Graphs)
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("Vendor-Wise Billed Amount vs. Fraud Saved")
        vendor_df = df.groupby("vendor_name")[["total_amount", "money_saved"]].sum().reset_index()
        fig1 = px.bar(
            vendor_df,
            x="vendor_name",
            y=["total_amount", "money_saved"],
            barmode="group",
            labels={"value": "Amount (INR)", "vendor_name": "Vendor"},
            color_discrete_sequence=["#3b82f6", "#ef4444"]
        )
        st.plotly_chart(fig1)

    with chart_col2:
        st.subheader("Fraud Types Breakdown")
        fraud_df = df[df["status"] == "FLAGGED"]
        if not fraud_df.empty:
            fig2 = px.pie(
                fraud_df,
                names="fraud_reason",
                values="money_saved",
                hole=0.4,
                color_discrete_sequence=["#ef4444", "#f59e0b", "#8b5cf6"]
            )
            st.plotly_chart(fig2)
        else:
            st.info("Abhi tak koi fraud flag nahi hua hai.")

    st.divider()

    # 3. LIVE SQL AUDIT LOG TABLE
    st.subheader("📋 Complete SQL Audit Ledger")
    st.dataframe(df.sort_values(by="id", ascending=False))