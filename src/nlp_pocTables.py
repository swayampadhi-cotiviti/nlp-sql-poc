import streamlit as st
import psycopg2
import pandas as pd
import requests

# -----------------------------
# 1. Database connection config
# -----------------------------
DB_CONFIG = {
    "dbname": "ingestion",
    "user": "postgres",
    "password": "pqc-postgres@cotiviti.com",
    "host": "postgres-db-postgres-db-nilepltqc.apps.openshift-nonprod.cotiviti.com",
    "port": 32440
}

def run_query(query):
    conn = psycopg2.connect(**DB_CONFIG)
    df = pd.read_sql(query, conn)
    conn.close()
    return df

# -----------------------------
# 2. NL → SQL with Ollama API (Improved)
# -----------------------------
def nl_to_sql(user_question):
    schema_context = """
    Tables available:
    Patients_POC(patient_id, first_name, last_name, gender, date_of_birth, member_id)
    Doctors_POC(doctor_id, first_name, last_name, specialty)
    Claims_POC(claim_id, patient_id, doctor_id, claim_number, service_date, claim_status, billed_amount)
    Payments_POC(payment_id, claim_id, payment_date, payment_amount, payer_name)
    """

    prompt = f"""
    You are a SQL assistant. Convert the following natural language question
    into a valid PostgreSQL SQL query using ONLY the schema provided.

    Rules:
    - Use column aliases with AS to avoid duplicate column names
    - Ensure all tables referenced in SELECT are correctly joined in the FROM clause
    - Only return the SQL query — no explanations, comments, or markdown formatting

    {schema_context}

    Question: {user_question}
    """

    response = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": "llama3.2",
            "messages": [
                {"role": "system", "content": "You are a helpful SQL assistant. Follow instructions exactly and return only raw SQL."},
                {"role": "user", "content": prompt}
            ],
            "stream": False
        }
    )

    data = response.json()

    if "error" in data:
        raise Exception(f"❌ Error generating SQL: {data['error']}")

    full_response = data['message']['content'].strip()

    # Clean up any markdown or extra content
    if "```sql" in full_response:
        full_response = full_response.split("```sql")[1].split("```")[0].strip()
    elif "```" in full_response:
        full_response = full_response.split("```")[1].strip()

    # Strip explanations after semicolon if present
    if ";" in full_response:
        sql_query = full_response.split(";")[0].strip() + ";"
    else:
        sql_query = full_response.strip()

    return sql_query

# -----------------------------
# 3. Streamlit UI
# -----------------------------
st.title("🩺 Healthcare Data Explorer (Ollama + Postgres)")

user_input = st.text_input("Ask a question (e.g., 'Show me all pending claims with patient names')")

if st.button("Run Query") and user_input:
    try:
        sql_query = nl_to_sql(user_input)
        st.code(sql_query, language="sql")

        results = run_query(sql_query)
        st.dataframe(results)
    except Exception as e:
        st.error(f"❌ Error: {e}")