# Runbook: when the system is down

For a pilot. Today RoadResQ is a demo with simulated data; nobody depends on it. Times and intervals marked "proposed" are not tested in a control room.

**The rule: if in doubt, use the phone and the radio. Never wait for the software. RoadResQ only sits on top of 112, 1033 and 108, which keep working without it.**

## 1. Recognise it

| Sign | Meaning | Do |
|---|---|---|
| Badge "disconnected" | No live updates; the page shows old data | Reload once. Still there after one minute: section 2 |
| Message "The database did not answer in time. Nothing was saved" | Database locked or slow | Try once more (safe). Again: section 2 |
| Cases do not appear, or timers pass and nothing alerts | Background jobs stopped | Section 2. **No alert does not mean that all is well** |
| Crew page shows NOT SENT YET | The crew has no signal | The crew goes on working and reports by phone or radio |

## 2. Operators: work as before

1. Say aloud: "RoadResQ is down, we work by phone and radio." Note the time.
2. Phone the crew of **every open case** and ask for its status. Start with cases that nobody has accepted, then those with a patient on board.
3. Take new calls on paper. Per case: time of call, place, number injured, unit and the time it accepted, left, arrived; hospital, who accepted and when; time of handover.
4. Accept a dispatch only when the crew says so. Write down name and time. Set your own timer, for example 60 seconds, to call again.
5. Phone the hospital before the patient arrives.
6. Tell the people in section 5.

## 3. Bring it back (technical contact)

1. Look at the API's output and at <http://127.0.0.1:8000/api/health>.
2. Restart the API. Open cases, due times and the record are in the database and continue. Limits that passed while it was down raise an alert within seconds of the start. Tested: see [performance.md](performance.md).
3. If the database is damaged or missing, restore it:

   ```
   python scripts/backup.py verify  backups/<name>
   python scripts/backup.py restore backups/<name> --to restored
   ```

   `restore` checks the copy (integrity, references, protection against edits, hash chain) and never overwrites a folder. It prints the two settings (`DATABASE_URL`, `MEDIA_DIR`) to start the API with. Keep the damaged file for the investigation.
4. **Everything after the last backup is missing.** Steps that crews had already sent are not sent again. Re-enter them from paper (section 4).
5. Tell the operators only after a test case went through: report, verify, cancel with the reason "test after restart".

## 4. Re-enter cases afterwards

1. One person enters, a second one checks against the paper.
2. **Cases already in the system:** compare each open case with the paper. Let the crew and the hospital desk press their own missing steps, or have an admin do it. Give "entered after outage" as the reason where one is asked for.
3. **New cases that are still running:** create them first, with "ENTERED AFTER OUTAGE, call received 14:05" in the description.
4. **New cases that are finished:** create them the same way. Close them with a justified exception that names the paper form.
5. The system stamps the time of entry, not the real time, and the record cannot be back-dated. **Leave re-entered cases out of response-time figures**, and keep the paper forms with the case number on them.
6. Duplicate flags are likely. Review them; nothing is merged automatically.

## 5. Who to alert

Fill in before a pilot. No real contacts are stored in this repository.

| Who | When | Name and phone |
|---|---|---|
| Shift supervisor | at once | |
| Technical contact on duty | at once | |
| Crews and hospital desks on open cases | at once, by the operators | |
| 112, 1033 and 108 control rooms | when cases may have been lost or delayed | |
| Data protection contact | lost, stolen or wrongly shared data | |

## 6. Before it happens

- **Back up:** `python scripts/backup.py backup --to backups/<date-time>`. It works while the app runs. Proposed: every hour, with a copy on another machine. Nothing schedules it yet. The interval is the amount of work you may have to re-enter.
- **Keep a copy of each `manifest.json` elsewhere.** The hash chain shows a changed, missing or reordered event only if the manifest itself was not changed.
- A backup contains photos and health data. Protect it like the system, and delete old ones ([privacy.md](privacy.md)).
- **Drill** (proposed: every three months): restore the newest backup into an empty folder, start it on another port, compare the number of cases. `python scripts/failure_tests.py` runs the same drill on test data.
- Keep paper forms and an up-to-date phone list of crews and hospitals in the control room.
