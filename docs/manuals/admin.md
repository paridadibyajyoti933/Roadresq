# Admin: one page

Prototype with simulated data. In a real emergency, dial 112.

**Every shift**
- **System health and latency** on the admin page. Many STALE units at once usually means that the GPS feed stopped.
- **Escalations and overrides:** many overrides mean that the ranking does not fit the work. Talk to people before you change a value.
- **Fast-forward badge:** it must not be visible outside a demo.

**Data**
- **Settings:** values can be changed only within safe ranges, and each change goes to the audit log. Escalation cannot be switched off.
- **Units and hospitals:** correct status and capabilities. Set "last verified" only after a real check.
- **Record export:** CSV for one case or a period. The export is logged. The file can contain health data.
- **Media:** deleted after 7 days by default. You can delete a file earlier; this is logged.

**Keep it safe**
- Outside a demo: `DEMO_MODE=false`, a real `SECRET_KEY`, new passwords. The API refuses to start with the public defaults.
- Back up and test the restore: [runbook](../runbook.md).
- Run one API process only. Several would not share live updates and limits.

**Team alerts** (`[DEMO]`, case number and link) are not dispatch. "Stop all alerts" switches them off at once. The setup for WhatsApp is in the in-app Help.
