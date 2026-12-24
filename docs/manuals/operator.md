# Operator: one page

Prototype with simulated data. In a real emergency, dial 112. You decide; the software only suggests and reminds.

1. **New case:** open it from the dashboard. Call back if you can, then **verify** it or reject it with a reason.
2. **Duplicate flag:** compare the two reports and confirm or dismiss. Nothing is merged for you.
3. **Priority:** set P1, P2 or P3 and give a reason. The suggested level is only a rule.
4. **Checks:** for P2 and P3 confirm location, number injured and callback. For P1 press "Skip, urgent" and choose a reason.
5. **Unit:** compare road time, equipment and GPS age. No row is selected. Any choice but the first needs a short reason.
6. **Follow up:** "Dispatched" means sent, not accepted. Wait for **acknowledged**. If it does not come, call the crew and then replace the unit.
7. **Hospital:** choose a facility with a reason, and phone it as you do today. "Contacted" is not "accepted".
8. **Close** when every step is done. Otherwise record a justified exception that someone else can understand.

**Red OVERDUE or an escalation:** a person has not acted. Call them. The software never does the step for you.
**STALE position:** the last known one. Do not trust its arrival time.
**Badge "disconnected" or a database message:** use phone and radio, see the [runbook](../runbook.md).
**Shift report:** choose the period; export it as CSV or PDF. The figures come from the record. They are not real service levels.
