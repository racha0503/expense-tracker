import streamlit as st
from streamlit_gsheets import GSheetsConnection
from google import genai
from pydantic import BaseModel
from PIL import Image
import pandas as pd
import json
from datetime import date

# Page setup for desktop & mobile browsers
st.set_page_config(page_title="AI Receipt & Expense Tracker", page_icon="💸", layout="centered")
st.title("💸 AI Expense Tracker")

# Connect to Google Sheets and Gemini AI
conn = st.connection("gsheets", type=GSheetsConnection)
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

# Structure for AI extraction
class ExpenseData(BaseModel):
    date: str
    amount: float
    category: str
    note: str

# Load existing expenses from Google Sheets
df = conn.read(worksheet="Expenses", ttl=0).dropna(how="all")

def save_expense(exp_date, amount, category, note):
    new_row = pd.DataFrame([{
        "Date": str(exp_date),
        "Amount": float(amount),
        "Category": category,
        "Note": note
    }])
    updated_df = pd.concat([df, new_row], ignore_index=True)
    conn.update(worksheet="Expenses", data=updated_df)
    st.success(f"Saved ₹{amount:,.2f} under {category}!")
    st.rerun()

# --- APP TABS ---
tab1, tab2 = st.tabs(["📸 Scan Receipt / Screenshot", "✍️ Manual Entry"])

with tab1:
    st.write("Upload any **receipt photo**, **GPay/PhonePe screenshot**, or **WhatsApp payment image**.")
    uploaded_img = st.file_uploader("Choose an image", type=["png", "jpg", "jpeg", "webp"])

    if uploaded_img:
        img = Image.open(uploaded_img)
        st.image(img, caption="Uploaded Image", width=250)

        if st.button("Read Image & Save Expense", type="primary", use_container_width=True):
            with st.spinner("AI is reading your receipt..."):
                prompt = f"""
                Read this receipt or payment screenshot and extract the transaction details:
                - date: in YYYY-MM-DD format (use {date.today()} if no date is visible).
                - amount: total paid amount as a plain number (no ₹ or commas).
                - category: pick strictly one from [Food & Dining, Groceries, Transport, Bills & Utilities, Shopping, Entertainment, Hospital, Pharmacy, Other].
                - note: store name, UPI recipient name, or main item purchased.
                """
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=[prompt, img],
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": ExpenseData,
                    },
                )
                extracted = json.loads(response.text)
                save_expense(extracted["date"], extracted["amount"], extracted["category"], extracted["note"])

with tab2:
    with st.form("manual_entry", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            exp_date = st.date_input("Date", value=date.today())
            amount = st.number_input("Amount (₹)", min_value=1.0, step=10.0, format="%.2f")
        with col2:
            category = st.selectbox("Category", ["Food & Dining", "Groceries", "Transport", "Bills & Utilities", "Shopping", "Entertainment", "Pharmacy", "Hospital", "Other"])
            note = st.text_input("Note", placeholder="e.g., Coffee, Auto fare")
        
        if st.form_submit_button("Save Expense", use_container_width=True):
            save_expense(exp_date, amount, category, note)

# --- DASHBOARD & CHARTS ---
if not df.empty:
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce")
    st.divider()
    st.metric(label="Total Spending", value=f"₹{df['Amount'].sum():,.2f}")

    st.subheader("Spending by Category")
    st.bar_chart(df.groupby("Category")["Amount"].sum())

    st.subheader("Recent Expenses")
    st.dataframe(df.iloc[::-1], use_container_width=True, hide_index=True)
else:
    st.info("No expenses yet! Upload a receipt image above to test it out.")
