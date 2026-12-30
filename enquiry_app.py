import json

import streamlit as st

import enquiry_store as store
from extract_enquiry import extract
from slot_assistant import check_availability

# Self-directed fictional-data demo. Nothing here sends email or books anything.
store.init_db()


# The availability reply, but only if the model really ran find_slots and every run succeeded.
def checked_reply(outcome: dict | None) -> str | None:
    if not outcome or not outcome["tool_calls"] or not outcome["reply"]:
        return None
    if not all(step["result"]["ok"] for step in outcome["tool_calls"]):
        return None
    return outcome["reply"]


# Ask the model to check availability with find_slots, and keep the steps for the panel.
def run_availability(enquiry_id: int, message: str) -> None:
    try:
        outcome = check_availability(message)
        st.session_state[f"slots_{enquiry_id}"] = outcome
        reply = checked_reply(outcome)
        if reply:
            # Fill the review box with the answer based on real slot data.
            st.session_state[f"draft_{enquiry_id}"] = reply
    except Exception as exc:
        st.session_state.pop(f"slots_{enquiry_id}", None)
        st.error(f"Availability check failed: {type(exc).__name__}")


# Run the model on an existing enquiry ID and record the outcome on that same row.
def process(enquiry_id: int, message: str) -> None:
    try:
        checked = extract(message)
    except Exception as exc:
        # Store only the error type: the full text may echo customer or model content.
        store.save_failure(enquiry_id, type(exc).__name__)
        st.error(f"Processing failed: {type(exc).__name__}. Enquiry #{enquiry_id} saved as failed.")
        return
    store.save_result(enquiry_id, checked.model_dump_json(), checked.draft_reply)
    st.success(f"Enquiry #{enquiry_id} checked and waiting for staff review.")
    # Check availability automatically, but only when there is something to look up.
    if checked.service and checked.preferred_date:
        with st.spinner("Checking availability..."):
            run_availability(enquiry_id, message)
    else:
        st.info("Availability not checked: the service or date is still unknown.")


st.title("Customer Enquiry Desk")
st.caption("Self-directed demo with fictional data. Drafts are never emailed.")

# --- New enquiry -------------------------------------------------------------
message = st.text_area("Customer message", max_chars=3000)
if st.button("Create draft"):
    if not message.strip():
        st.error("Enter a message first")
    else:
        # Save the original text first, so it survives a model failure.
        new_id = store.create_enquiry(message)
        st.session_state["current_id"] = new_id
        st.session_state["selected_id"] = new_id
        process(new_id, message)

# --- History and staff review ------------------------------------------------
st.divider()
st.header("History")
rows = store.list_enquiries()
if not rows:
    st.info("No enquiries saved yet.")
    st.stop()

labels = {r["id"]: f"#{r['id']} · {r['status']} · {r['original_message'][:40]}" for r in rows}
if st.session_state.get("selected_id") not in labels:
    st.session_state["selected_id"] = rows[0]["id"]
selected_id = st.selectbox(
    "Saved enquiry", list(labels), format_func=labels.get, key="selected_id"
)
record = store.get_enquiry(selected_id)

st.markdown(f"**Status:** `{record['status']}` · created {record['created_at']} UTC")
st.markdown("**Original message**")
st.text(record["original_message"])

# --- Availability check (tool calling) ----------------------------------------
with st.expander("Check availability", expanded=f"slots_{selected_id}" in st.session_state):
    st.caption("Read-only search of fictional test slots. Nothing is booked.")
    # Runs automatically after Create draft; this button checks again on demand.
    if st.button("Ask the model", key=f"ask_slots_{selected_id}"):
        with st.spinner("Asking the model..."):
            run_availability(selected_id, record["original_message"])
    outcome = st.session_state.get(f"slots_{selected_id}")
    if outcome is not None:
        if not outcome["tool_calls"]:
            st.info("The model answered without requesting find_slots.")
        for n, step in enumerate(outcome["tool_calls"], start=1):
            st.markdown(f"**{n}. Model requested** `{step['name']}`")
            st.json(step["arguments"])
            result = step["result"]
            if not result["ok"]:
                st.error(f"Refused by our code: {result['error']}")
            elif result["slots"]:
                st.markdown("**Our code ran it and found:**")
                st.dataframe(result["slots"], hide_index=True)
            else:
                st.warning("Our code ran it: no free slots.")
        st.markdown("**Model's reply**")
        st.text(outcome["reply"] or "(empty reply)")

if record["status"] in ("failed", "pending"):
    if record["error"]:
        st.warning(f"Last failure: {record['error']}")
    # Retry reuses the stored message and the same ID: no new enquiry is created.
    if st.button("Retry", key=f"retry_{selected_id}"):
        process(selected_id, record["original_message"])
        st.rerun()
    st.stop()

st.markdown("**Checked fields**")
st.json(json.loads(record["checked_json"]))

st.markdown("**Original draft (model)**")
st.text(record["original_draft"])

if record["status"] == "needs_review":
    draft_key = f"draft_{selected_id}"
    slot_reply = checked_reply(st.session_state.get(f"slots_{selected_id}"))
    # Start from the availability reply when there is one, otherwise the original draft.
    if draft_key not in st.session_state:
        st.session_state[draft_key] = slot_reply or record["original_draft"]
    if slot_reply:
        st.caption("Pre-filled from the availability check (find_slots), not the original draft.")
    else:
        st.caption("Pre-filled from the original draft. Availability was not checked.")
    edited = st.text_area("Reply to approve (edit as needed)", key=draft_key, max_chars=1000)
    approve, reject = st.columns(2)
    if approve.button("Approve", key=f"approve_{selected_id}", type="primary"):
        store.save_review(selected_id, "approved", edited)
        st.rerun()
    if reject.button("Reject", key=f"reject_{selected_id}"):
        store.save_review(selected_id, "rejected", edited)
        st.rerun()
else:
    st.markdown(f"**Reviewed text ({record['status']})**")
    st.text(record["reviewed_text"])
    st.caption("Draft only. Nothing has been emailed and no appointment was booked.")
