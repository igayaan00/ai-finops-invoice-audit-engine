import os
import json
from google import genai
from google.genai import types
from reportlab.pdfgen import canvas
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# 1. 'bills' folder banayein aur 2 nakli PDF bills generate karein
os.makedirs("bills", exist_ok=True)

def make_pdf(filename, inv_no, vendor, item, qty, rate):
    c = canvas.Canvas(f"bills/{filename}")
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 780, f"TAX INVOICE - {vendor}")
    c.setFont("Helvetica", 12)
    c.drawString(50, 750, f"Invoice Number: {inv_no}")
    c.drawString(50, 730, f"Item: {item}")
    c.drawString(50, 710, f"Quantity: {qty}")
    c.drawString(50, 690, f"Rate per unit: Rs. {rate}")
    c.drawString(50, 670, f"Total Amount: Rs. {qty * rate}")
    c.save()

# Bill 1: Sahi bill (Asli rate 12000)
make_pdf("bill_1.pdf", "INV-101", "Sharma Electronics", "Office Printer", 2, 12000)

# Bill 2: Fraud bill (Vendor ne 12000 ki jagah 15500 laga diya!)
make_pdf("bill_2.pdf", "INV-102", "Sharma Electronics", "Office Printer", 2, 15500)

print("✅ 2 PDF bills 'bills' folder mein ban gaye hain!\n")

# 2. Company ki Approved Rate List (Contract rate)
approved_rates = {
    "Office Printer": 12000
}

# Text ko clean number mein badalne ka function (Data Cleaning)
def clean_number(val):
    cleaned = str(val).replace("Rs.", "").replace("Rs", "").replace(",", "").strip()
    return float(cleaned)

# 3. Har PDF bill ko AI se padhwana aur Python se audit karna
for file in sorted(os.listdir("bills")):
    if file.endswith(".pdf"):
        with open(f"bills/{file}", "rb") as f:
            pdf_data = f.read()

        prompt = """
        Is PDF bill ko padho aur sirf ek JSON object return karo jisme yeh keys hon:
        invoice_number, vendor_name, item, qty, rate, total_amount
        Note: qty, rate, aur total_amount sirf numbers mein hone chahiye.
        """

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[
                types.Part.from_bytes(data=pdf_data, mime_type="application/pdf"),
                prompt
            ],
            config=types.GenerateContentConfig(response_mime_type="application/json")
        )

        bill_data = json.loads(response.text)
        if isinstance(bill_data, list):
            bill_data = bill_data[0]

        item_name = bill_data["item"]
        billed_rate = clean_number(bill_data["rate"])
        qty = clean_number(bill_data["qty"])
        asli_rate = approved_rates.get(item_name, 0)

        print(f"--- Checking {file} ({bill_data['invoice_number']}) ---")
        if billed_rate > asli_rate:
            extra = (billed_rate - asli_rate) * qty
            print(f"🚨 FRAUD ALERT: Vendor ne Rs. {billed_rate} charge kiya (Asli rate: Rs. {asli_rate}).")
            print(f"💰 Company ke Rs. {extra} bachaye gaye!\n")
        else:
            print(f"✅ APPROVED: Bill 100% sahi hai. Payment pass kar sakte hain.\n")