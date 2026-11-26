# 🛡️ Autonomous AI FinOps & Vendor Invoice Audit Engine

An end-to-end, event-driven AI and Data Engineering pipeline that automates vendor invoice auditing, detects billing fraud against approved contracts, stores structured records in SQL, and visualizes financial leakage in real time.

## 🎯 Business Problem Solved
Medium and large enterprises process thousands of vendor PDF invoices every month. Manual auditing leads to human errors, duplicate invoice payouts, and vendor overbilling—causing an estimated **2%–5% annual revenue leakage**. 

This system eliminates manual data entry and catches billing anomalies automatically before payments are released.

## 🏗️ System Architecture & Workflow
1. **24/7 Automated Ingestion (`Watchdog`):** Monitors a drop-folder in real time and triggers the audit pipeline the moment a new PDF invoice arrives.
2. **Multimodal AI Extraction (`Google Gemini API`):** Parses unstructured PDF invoices into clean, validated JSON schemas (Invoice Number, Vendor, Line Item, Quantity, Rate, Total).
3. **Multi-Rule Fraud Audit Engine (`Python` + `SQL`):** Cross-checks extracted invoice data against contract rate cards and historical SQL records to flag:
   - **Overbilling:** Unit price billed higher than the contracted rate.
   - **Duplicate Invoices:** Previously processed invoice numbers resubmitted for double payment.
   - **Unapproved Items:** Items billed without an active purchase agreement.
4. **Data Persistence & Reporting (`SQLite` + `Pandas`):** Logs every transaction into a relational SQL database and exports executive audit summaries to CSV/Excel.
5. **Executive BI Dashboard (`Streamlit` + `Plotly`):** Interactive analytics dashboard displaying total spend, fraud breakdown, vendor risk scores, and manual PDF upload testing.

## 🛠️ Tech Stack
- **Language:** Python 3.11+
- **AI / LLM:** Google Gemini Multimodal API (`google-genai`)
- **Data Engineering & Analytics:** SQL (SQLite), Pandas
- **Automation:** Watchdog (Event-driven file system monitoring)
- **Visualization:** Streamlit, Plotly
- **PDF Generation (Synthetic Testing):** ReportLab

## 🚀 How to Run Locally

1. **Install Required Libraries:**
   `pip install -r requirements.txt`

2. **Configure API Key (`.env` file):**
   Create a `.env` file in the root project folder and add your API key:
   `GEMINI_API_KEY=your_api_key_here`

3. **Run Basic PDF Fraud Demo (Step 2):**
   `python step2_pdf_audit.py`

4. **Run Enterprise SQL & Pandas Pipeline (Step 3):**
   `python step3_enterprise_pipeline.py`

5. **Launch Executive BI Dashboard (Step 4):**
   `python -m streamlit run step4_dashboard.py`

6. **Start 24/7 Auto Folder Watcher (Step 5):**
   `python step5_auto_watcher.py`