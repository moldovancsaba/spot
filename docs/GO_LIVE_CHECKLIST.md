> **Retired pipeline (up to 0.5.x).** This describes the system replaced on 2026-12-01. It is kept as a record.
> **Do not follow its operating steps on the live Mac:** they start old services that compete with the 24/7
> checker for memory, or resume the old run. Current documents: [README](../README.md) and
> [checker runbook](CHECKER_RUNBOOK.md).

# Go-live checklist (go-live task 19) — decision preparation

Fill each line before the launch decision; both parties record approval.

| # | Open item | Blocks launch? | Responsible | Deadline | Approver |
|---|---|---|---|---|---|
| 1 | Data owner and deputy named (task 01) | yes | TEV lead | | |
| 2 | Sources and coverage recorded (task 02) | yes | TEV data owner | | |
| 3 | Sample export + field description (task 03) | yes | TEV data owner | | |
| 4 | Handover schedule approved (task 04) | yes | TEV + SPOT | | |
| 5 | Seven categories confirmed (task 05) | yes | TEV professional owner | | |
| 6 | Edge cases and priority rules (task 06) | yes | TEV professional owner | | |
| 7 | First per-locale check samples delivered (task 07) | yes | TEV + SPOT | | |
| 8 | Acceptance criteria recorded (task 08) | yes | TEV + SPOT | | |
| 9 | Expert owner, deputy, response times (task 09) | yes | TEV professional lead | | |
| 10 | Trial review round-trip completed (task 10) | yes | TEV + SPOT | | |
| 11 | Weekly pattern review scheduled (task 11) | no | TEV + SPOT | | |
| 12 | Rule-update approval path exercised (task 12) | yes | TEV professional owner | | |
| 13 | Closed channel + revocation trial (task 13) | yes | TEV + SPOT | | |
| 14 | Retention and deletion schedule approved (task 14) | yes | TEV responsible + SPOT | | |
| 15 | Fictional priority-case drill (task 15) | yes | TEV legal + SPOT | | |
| 16 | Forwarding decision record (task 16) | yes | TEV legal owner | | |
| 17 | Result package accepted (task 17) | yes | TEV analyst | | |
| 18 | Defect log + missed-handover drill (task 18) | yes | TEV + SPOT | | |
| 19 | Backup/restore drill recorded (deck p.11) | yes | SPOT | | |
| 20 | Fifth-workday review scheduled (task 20) | no | TEV + SPOT | | |

**Launch date proposal:** the first common workday after both parties record approval.

**Approvals**

- TEV decision maker: ____________ (date ____________)
- SPOT operator: ____________ (date ____________)

Suggested launch: first shared business day after approval; fifth-business-day review with
`script/weekly_metrics.py` (task 20).
