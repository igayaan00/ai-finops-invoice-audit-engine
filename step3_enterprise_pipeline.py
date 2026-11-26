import os
import json
import time
import sqlite3
import pandas as pd
from google import genai
from google.genai import types
from reportlab.pdfgen import canvas
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
# ---------------------------------------------------------
# 1. DATABASE SETUP (SQLite SQL Database)
# ---------------------------------------------------------
conn = sqlite3.connect("finops_audit.db")
cursor = conn.cursor()
cursor.execute("DROP TABLE IF EXISTS processed_invoices")
cursor.execute("""
CREATE TABLE processed_invoices (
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
conn.commit()

# ---------------------------------------------------------
# 2. GENERATE 8 REALISTIC PDF BILLS (Clean + Fraud Mix)
# ---------------------------------------------------------
os.makedirs("incoming_bills", exist_ok=True)

sample_bills = [
    ("inv_01.pdf", "INV-201", "Sharma Electronics", "Office Printer", 2, 12000),      # Sahi
    ("inv_02.pdf", "INV-202", "Sharma Electronics", "Office Printer", 3, 14500),      # Fraud 1: Overbilling
    ("inv_03.pdf", "INV-203", "Kashi Logistics", "Packaging Boxes", 100, 150),        # Sahi
    ("inv_04.pdf", "INV-201", "Sharma Electronics", "Office Printer", 2, 12000),      # Fraud 2: Duplicate INV-201
    ("inv_05.pdf", "INV-204", "Metro IT Solutions", "Dell Monitor", 5, 11000),        # Sahi
    ("inv_06.pdf", "INV-205", "Metro IT Solutions", "Dell Monitor", 4, 13500),        # Fraud 3: Overbilling
    ("inv_07.pdf", "INV-206", "Verma Stationers", "Gaming Chair", 2, 18000),          # Fraud 4: Unapproved Item
    ("inv_08.pdf", "INV-207", "Kashi Logistics", "Packaging Boxes", 200, 150),        # Sahi
]

for fname, inv, vendor, item, qty, rate in sample_bills:
    c = canvas.Canvas(f"incoming_bills/{fname}")
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, 780, f"TAX INVOICE - {vendor}")
    c.setFont("Helvetica", 12)
    c.drawString(50, 750, f"Invoice Number: {inv}")
    c.drawString(50, 730, f"Item: {item}")
    c.drawString(50, 710, f"Quantity: {qty}")
    c.drawString(50, 690, f"Rate per unit: Rs. {rate}")
    c.drawString(50, 670, f"Total Amount: Rs. {qty * rate}")
    c.save()

print("✅ 8 PDF invoices 'incoming_bills' folder mein generate ho gaye!\n")

# ---------------------------------------------------------
# 3. COMPANY APPROVED RATE LIST (Contract)
# ---------------------------------------------------------
approved_rates = {
    "office printer": 12000,
    "packaging boxes": 150,
    "dell monitor": 11000
}

def clean_number(val):
    return float(str(val).replace("Rs.", "").replace("Rs", "").replace(",", "").strip())

# ---------------------------------------------------------
# 4. AI EXTRACTION + MULTI-RULE FRAUD AUDIT + SQL SAVE
# ---------------------------------------------------------
seen_invoices = set()

for fname in sorted(os.listdir("incoming_bills")):
    if not fname.endswith(".pdf"):
        continue

    with open(f"incoming_bills/{fname}", "rb") as f:
        pdf_bytes = f.read()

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

    # Audit Logic (3 Fraud Checks)
    status = "APPROVED"
    reason = "None"
    saved = 0.0

    if inv_no in seen_invoices:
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

    seen_invoices.add(inv_no)

    # SQL Database mein insert karna
    cursor.execute("""
        INSERT INTO processed_invoices 
        (invoice_number, vendor_name, item, qty, billed_rate, total_amount, status, fraud_reason, money_saved)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (inv_no, vendor, item, qty, rate, total, status, reason, saved))
    conn.commit()

    icon = "🚨" if status == "FLAGGED" else "✅"
    print(f"{icon} {fname} | {inv_no} | {vendor} | {status} ({reason}) | Saved: Rs. {saved}")

    time.sleep(2)  # Free API rate limit se bachne ke liye 2 sec gap

# ---------------------------------------------------------
# 5. PANDAS DATA ANALYTICS & EXCEL REPORT EXPORT
# ---------------------------------------------------------
df = pd.read_sql_query("SELECT * FROM processed_invoices", conn)
df.to_csv("final_audit_report.csv", index=False)

print("\n" + "="*55)
print("📊 EXECUTIVE FINOPS AUDIT SUMMARY (PANDAS ANALYTICS)")
print("="*55)
print(f"Total Invoices Audited : {len(df)}")
print(f"Approved Bills         : {len(df[df['status'] == 'APPROVED'])}")
print(f"Frauds Caught          : {len(df[df['status'] == 'FLAGGED'])}")
print(f"Total Billed Value     : Rs. {df['total_amount'].sum():,.2f}")
print(f"Total Leakage Saved    : Rs. {df['money_saved'].sum():,.2f}")
print("\n--- Vendor Risk Breakdown ---")
print(df.groupby("vendor_name")[["total_amount", "money_saved"]].sum())
print("\n📁 'final_audit_report.csv' file ban gayi hai (Excel mein khol sakte hain)!")

conn.close()