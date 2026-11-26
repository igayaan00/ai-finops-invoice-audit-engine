import os
import time
import json
import shutil
import sqlite3
from dotenv import load_dotenv
from google import genai
from google.genai import types
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# .env file se secure API key load karna
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

WATCH_FOLDER = "auto_drop_folder"
ARCHIVE_FOLDER = "processed_archive"
os.makedirs(WATCH_FOLDER, exist_ok=True)
os.makedirs(ARCHIVE_FOLDER, exist_ok=True)

approved_rates = {
    "office printer": 12000,
    "packaging boxes": 150,
    "dell monitor": 11000
}

def clean_number(val):
    return float(str(val).replace("Rs.", "").replace("Rs", "").replace(",", "").strip())

def audit_pdf_automatically(filepath):
    filename = os.path.basename(filepath)
    print(f"\n📥 Naya Bill Detect Hua: {filename} -> AI Audit Shuru...")

    # Windows file copy poori hone ke liye 1.5 sec wait
    time.sleep(1.5)

    with open(filepath, "rb") as f:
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

    conn = sqlite3.connect("finops_audit.db")
    cursor = conn.cursor()
    existing = [row[0] for row in cursor.execute("SELECT invoice_number FROM processed_invoices").fetchall()]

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

    cursor.execute("""
        INSERT INTO processed_invoices 
        (invoice_number, vendor_name, item, qty, billed_rate, total_amount, status, fraud_reason, money_saved)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (inv_no, vendor, item, qty, rate, total, status, reason, saved))
    conn.commit()
    conn.close()

    # Processed bill ko archive folder mein move karna
    shutil.move(filepath, os.path.join(ARCHIVE_FOLDER, filename))

    if status == "FLAGGED":
        print(f"🚨 FRAUD CAUGHT [{inv_no} - {vendor}]: {reason} | Saved: Rs. {saved:,.2f}")
    else:
        print(f"✅ APPROVED [{inv_no} - {vendor}]: Payment Cleared.")
    print(f"📦 File moved to '{ARCHIVE_FOLDER}/' & SQL Database Updated!")

class InvoiceDropHandler(FileSystemEventHandler):
    def on_created(self, event):
        if not event.is_directory and event.src_path.lower().endswith(".pdf"):
            try:
                audit_pdf_automatically(event.src_path)
            except Exception as e:
                print(f"❌ Error processing {event.src_path}: {e}")

if __name__ == "__main__":
    observer = Observer()
    observer.schedule(InvoiceDropHandler(), WATCH_FOLDER, recursive=False)
    observer.start()
    print("=" * 60)
    print(f"👀 24/7 AI FINOPS WATCHER ACTIVE!")
    print(f"👉 Kisi bhi PDF bill ko '{WATCH_FOLDER}/' folder mein daalein...")
    print("   (Band karne ke liye Ctrl + C dabayein)")
    print("=" * 60)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()