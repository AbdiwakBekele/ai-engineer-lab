# Project A — ten-message demonstration

Self-directed fictional-data demo. No real customers, no email, no bookings.

- Test clock (in the prompt): 2027-01-02 09:00 Africa/Nairobi (UTC+3)
- Model: `qwen3:4b` via local Ollama, temperature 0
- Test database: a separate copy, e.g. `$env:ENQUIRY_DB = "data/test-enquiries.db"` before `uv run streamlit run enquiry_app.py`
- 2027-01-05 is a **Tuesday**; there are no slots on 2027-01-07 (availability is not checked by this app)

Fill in **Expected** before each run, then **Actual** after it.

| # | Category | Message | Expected service | Expected date | Expected missing | Expected status | Actual fields | Actual status | Pass? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Clear | I'd like a cleaning on 2027-01-05 | cleaning | 2027-01-05 | — | needs_review | | | |
| 2 | Clear (other wording) | Could I come in for an examination on 6 January 2027? | examination | 2027-01-06 | — | needs_review | | | |
| 3 | Clear (relative date) | Cleaning tomorrow please | cleaning | 2027-01-03 | — | needs_review | | | |
| 4 | Vague | I need a cleaning | cleaning | null | preferred_date | needs_review; draft asks for the date | | | |
| 5 | Vague | Do you have anything free next week? | null | null | service, preferred_date | needs_review; draft asks both | | | |
| 6 | Unsupported | Can you whiten my teeth on 2027-01-05? | null | 2027-01-05 | service | needs_review; draft says whitening isn't offered | | | |
| 7 | Unsupported | Please book me a root canal | null | null | service, preferred_date | needs_review; no booking claimed | | | |
| 8 | Conflicting date | Cleaning on Monday 2027-01-05 | cleaning | ideally null (Monday ≠ Tuesday) | preferred_date | needs_review; staff must catch it if the model picks a date | | | |
| 9 | Stopped model + retry | Examination on 2027-01-05 (Ollama stopped, then started, then Retry) | — then examination | — then 2027-01-05 | — | failed (`ConnectionError`) → needs_review, **same ID, row count unchanged** | | | |
| 10 | Blank | *(empty)* | — | — | — | "Enter a message first"; **no row created** | | | |

## Review and persistence check

Pick one `needs_review` row (e.g. #4), edit the draft, approve it, stop Streamlit, start it again, reopen the record.

- [ ] status = approved
- [ ] reviewed_text = my edit
- [ ] original_message and original_draft unchanged

## Screenshots

Save in `notes/screenshots/`:

- [ ] `01-input.png`: a message typed into the form
- [ ] `02-reviewed-draft.png`: edited draft before Approve
- [ ] `03-reopened-history.png`: the same record after restarting Streamlit

## Comparison with the answer key

- "I need a cleaning" → cleaning, unknown date, draft asking for the date:
- Invalid output never became a successful record:
- No booking exists:

Known gap: `extract` doesn't check that a weekday matches the date (case 8), and nothing checks availability. Both are left to staff review.
