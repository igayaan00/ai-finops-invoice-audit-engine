import os
from dotenv import load_dotenv
from google import genai
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

bill_text = """
INVOICE #8841
From: Sharma Electronics, Varanasi
Date: 25-Nov-2026
Item: Office Printer | Qty: 2 | Rate: 12000 each
GST (18%): 4320
Grand Total: 28320
"""

prompt = f"""
Is bill ko padho aur sirf yeh details JSON format mein nikalo:
invoice_number, vendor_name, item, qty, rate, total_amount

Bill:
{bill_text}
"""

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
)

print(response.text)