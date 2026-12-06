# Beacon – Design & Development Log

One entry per build chat, newest at the bottom. Claude drafts each entry at the
end of a chat; I check it, correct it, and add screenshots/test output.
These entries become the Design and Development sections of the write-up.

---

## Entry 0 – Database design (date: ____)
**Layer:** 1 (Data)  **Objectives:** 1, 3, 5, 7
**What was designed:** 17-table schema + 2 views; reference seed data.
**Key decisions and why:**
- Dated group memberships so pupils can move groups without losing history (client problem 2).
- Statuses as a lookup table with counts_as_possible / awards_full_marks flags,
  replacing ~20 free-text spellings found in the workbook.
- max_score per value and max_possible per record, so a switch from /9 to /3 is a data change.
**Validation:** CHECK constraints (scores 0-3, total <= max), UNIQUE pupil/date/session, FKs.
**Testing:** Loaded schema + seed; reproduced S2 Monday = 36/63, S3 absent = no marks possible, S19 AP = 63/63.
**Evidence to add:** ERD screenshot, test output.
**Problems found:** AP first counted as not possible, giving no % – fixed by setting counts_as_possible = 1.

---

<!-- TEMPLATE – copy for each new entry
## Entry N – <feature / layer> (date: ____)
**Layer:**   **Objectives:**
**What was built:** files created/changed and what each does
**Key decisions and why:**
**Algorithm (pseudocode):**
**Data structures / validation:**
**Testing:** test | input | expected | actual | pass?
**Evidence to add:** screenshots to take, test output to paste
**Problems found and how they were fixed:**
**Client feedback (if shown):**
-->
