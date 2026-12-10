from pathlib import Path

import psycopg
import streamlit as st
from dotenv import dotenv_values

from ingest_ticket import ingest
from storage import list_tickets

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="SchemaBridge",
    page_icon="🌉",
    layout="wide",
) 

st.markdown("""
<style>
.stApp { background: #f4f7fb; }
.block-container { max-width: 1180px; padding-top: 2.5rem; }
h1, h2, h3 { color: #142d45; }
div[data-testid="stForm"] {
    background: white;
    border: 1px solid #dce5ef;
    border-radius: 18px;
    padding: 24px;
}
.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"] {
    background: #087f8c;
    border-color: #087f8c;
}
</style>
""", unsafe_allow_html=True)

st.title("SchemaBridge")
st.write("From unstructured tickets to validated, reviewable records.")
st.caption(
    "Local prototype · Fictional data · Restricted PostgreSQL accounts"
)

with st.sidebar:
    st.header("Workspace")
    page = st.radio("View", ["Extract ticket", "Validated tickets", "Human review"])
    st.divider()
    st.caption(
        "Extraction uses Gemini quota. Browsing stored records "
        "does not call the model."
    )

if page == "Extract ticket":
    st.subheader("Turn a ticket into a structured record")
    st.write(
        "Complete results are stored. Missing information or exhausted "
        "validation repairs send the ticket to human review."
    )

    with st.form("extract_ticket"):
        ticket_id = st.text_input(
            "Unique ticket ID",
            placeholder="TKT-0200",
        )
        text = st.text_area(
            "Fictional support ticket",
            height=160,
            placeholder=(
                "My invoice contains a duplicate charge. "
                "Please refund it. This is not urgent."
            ),
        )
        st.caption(
            "Use an unused ID in TKT-0000 format. Duplicate IDs are "
            "rejected; existing records are preserved."
        )
        confirmed = st.checkbox(
            "This is fictional data, and I want to send it to Gemini."
        )
        submitted = st.form_submit_button(
            "Extract and save", type="primary",
        )

    if submitted:
        st.session_state.pop("last_ingestion", None)
        if not confirmed:
            st.warning("Confirm the fictional-data notice before continuing.")
        else:
            try:
                with st.spinner("Extracting, validating, and saving…"):
                    outcome = ingest(ticket_id, text)
                st.session_state["last_ingestion"] = {
                    "ticket_id": ticket_id,
                    "outcome": outcome,
                }
            except psycopg.errors.UniqueViolation:
                st.error(
                    "This ticket ID already exists. The stored ticket "
                    "was preserved. A model request may already have occurred."
                )
            except ValueError as error:
                st.error(str(error))
            except (psycopg.Error, RuntimeError):
                st.error(
                    "Extraction or storage failed. A successful save was "
                    "not confirmed. Check the database and Gemini settings."
                )

    saved = st.session_state.get("last_ingestion")
    if saved:
        if saved["outcome"] == "stored":
            st.success(f"{saved['ticket_id']} saved as a validated ticket.")
        else:
            st.info(f"{saved['ticket_id']} saved to the human-review queue.")

elif page == "Validated tickets":
    st.subheader("Validated tickets")
    st.caption(
        "Read-only access · Most recent records first · "
        "Schema validation does not establish factual accuracy."
    )
    limit = st.slider("Records to display", 1, 100, 20)

    try:
        url = dotenv_values(ROOT / ".env").get("READER_DATABASE_URL")
        if not url:
            raise RuntimeError("Reader configuration is missing.")

        with psycopg.connect(url, connect_timeout=5) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            connection.execute("SET LOCAL statement_timeout = '5s'")
            identity = connection.execute("SELECT current_user").fetchone()[0]
            if identity != "bridge_reader_app":
                raise RuntimeError("Restricted reader account required.")
            rows = list_tickets(connection, limit=limit)

        st.metric("Records displayed", len(rows))
        if rows:
            st.dataframe(rows, hide_index=True)
        else:
            st.info("No validated tickets have been stored yet.")
    except (psycopg.Error, RuntimeError):
        st.error(
            "Could not load tickets. Check database health "
            "and the reader configuration."
        )

else:
    from dashboard_review import render_review
    render_review()

st.divider()
st.caption(
    "SchemaBridge · Schema-enforced extraction with bounded repair "
    "and human-review routing."
)
