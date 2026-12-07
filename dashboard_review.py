from pathlib import Path

import psycopg
import streamlit as st
from dotenv import dotenv_values
from psycopg.rows import dict_row
from pydantic import ValidationError

from review_schemas import ReviewDecision
from review_service import apply_review

ROOT = Path(__file__).resolve().parent


def connect_reviewer():
    url = dotenv_values(ROOT / ".env").get("REVIEWER_DATABASE_URL")
    if not url:
        raise RuntimeError("Reviewer configuration is missing.")

    connection = psycopg.connect(url, connect_timeout=5)
    try:
        connection.execute("SET LOCAL statement_timeout = '5s'")
        identity = connection.execute("SELECT current_user").fetchone()[0]
        if identity != "bridge_reviewer_app":
            raise RuntimeError("Restricted reviewer account required.")
        return connection
    except Exception:
        connection.close()
        raise


def render_review():
    st.subheader("Human review")
    st.caption(
        "Inspect the source before deciding. Approval creates a validated "
        "ticket; rejection records the reason without creating one."
    )

    message = st.session_state.pop("review_message", None)
    if message:
        st.success(message)

    try:
        with connect_reviewer() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("""
                    SELECT id, ticket_id, source_text, reason, candidate
                    FROM bridge.review_queue
                    WHERE review_status = 'pending'
                    ORDER BY id
                    LIMIT 20
                """)
                rows = cursor.fetchall()
    except (psycopg.Error, RuntimeError):
        st.error("Could not load reviews. Check reviewer settings and database.")
        return

    if not rows:
        st.info("No pending reviews.")
        return

    st.caption("Showing up to 20 oldest pending entries.")
    by_id = {row["id"]: row for row in rows}
    selected = st.selectbox(
        "Pending entry",
        list(by_id),
        format_func=lambda value: (
            f"Review {value} · {by_id[value]['ticket_id']}"
        ),
    )
    row = by_id[selected]
    candidate = row["candidate"] or {}

    st.write("**Original source**")
    st.text(row["source_text"])
    with st.expander("Extraction candidate and routing reason"):
        st.write(row["reason"])
        st.json(candidate)

    with st.form(f"review_{selected}"):
        decision = st.radio("Decision", ["reject", "approve"], horizontal=True)
        reviewer = st.text_input("Reviewer audit label")
        reason = st.text_area("Decision reason")

        st.write("**Corrected ticket — required only for approval**")
        st.caption(
            "Use evidence from the source or documented clarification. "
            "Ticket ID is fixed to this queue entry."
        )
        categories = ["billing", "technical", "account", "other"]
        priorities = ["low", "medium", "high"]
        category = st.selectbox(
            "Category", categories,
            index=categories.index(candidate.get("category", "other")),
        )
        priority = st.selectbox(
            "Priority", priorities,
            index=priorities.index(candidate.get("priority", "medium")),
        )
        summary = st.text_area("Corrected summary", value=candidate.get("summary", ""))
        action = st.text_area(
            "Explicit requested action",
            value=candidate.get("requested_action") or "",
        )
        confirmed = st.checkbox(
            "I reviewed the source and confirm this decision should be saved."
        )
        submitted = st.form_submit_button("Save decision", type="primary")

    if not submitted:
        return
    if not confirmed:
        st.warning("Confirm your review before saving.")
        return

    try:
        corrected = None
        if decision == "approve":
            corrected = {
                "ticket_id": row["ticket_id"],
                "category": category,
                "priority": priority,
                "summary": summary,
                "requested_action": action,
                "missing_fields": [],
            }

        validated = ReviewDecision.model_validate({
            "review_id": selected,
            "decision": decision,
            "reviewer": reviewer,
            "reason": reason,
            "corrected_ticket": corrected,
        })
        with connect_reviewer() as connection:
            status = apply_review(connection, validated)

        st.session_state["review_message"] = (
            f"Review {selected} committed as {status}."
        )
        st.rerun()
    except ValidationError:
        st.error("Check the reviewer, reason, and required approval fields.")
    except ValueError as error:
        st.error(str(error))
    except psycopg.errors.UniqueViolation:
        st.error("Ticket ID already exists. Approval was rolled back.")
    except (psycopg.Error, RuntimeError):
        st.error("Database operation failed; a saved decision was not confirmed.")
