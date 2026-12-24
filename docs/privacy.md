# Privacy: what is stored, who sees it, how it is deleted

The prototype holds synthetic data only. This page describes how it works today and what is proposed. **It is not a statement of legal compliance**; no lawyer or data protection officer has reviewed it.

## What is stored

| Data | Where | Personal? |
|---|---|---|
| Case: time, position, landmark, free text, number injured, state, priority and reasons | `incidents` | The place and time of a crash can identify people; free text can hold anything |
| Record of every step: who, when, old value, new value, reason | `incident_events`, append-only | Staff user names; repeats reasons and edited text |
| Units, their last position, assignments | `resources`, `resource_assignments` | A crew's position while on duty |
| Hospital referral and MIST card (mechanism, injuries, signs, treatment) | `facility_referrals` | **Health data**, without a name field |
| Photos and voice notes from the public report | folder `uploads/`, listed in `media` | Yes: people, number plates, voices |
| Typed transcript of a voice note | `media` | Possibly |
| Staff accounts: user name, display name, password hash (PBKDF2, salted), role | `users` | Yes |
| Admin changes, media deletions, exports of the record | `audit_log` | Staff user names |

There is no field for the name, phone number or identity number of a caller or patient, and the intake refuses unknown fields. Free text could still contain them. The rate limiter keeps addresses of public reporters in memory for about a minute; they are not written to the database. A web server in front of the API may log them.

**On devices:** the browser of a signed-in user keeps the login token, and the crew page keeps the current assignments and unsent steps so that it works offline. Signing out removes the token and the stored assignments. The citizen's browser keeps the random keys of its own reports.

**Sent to others:** map tiles come from OpenStreetMap and, with the 3D button, OpenFreeMap, which see the address of the browser and the map area viewed. Weather requests to Open-Meteo carry rounded coordinates. The optional WhatsApp alerts (off by default) send "[DEMO]", the case number and a link through Twilio.

## Who can see it

Checked for every endpoint and screen by `backend/tests/test_access_matrix.py`; a mismatch fails the test run.

| | Operator | Crew | Hospital desk | Admin | Public |
|---|---|---|---|---|---|
| Cases and their record | all | **all (reading)** | **all (reading)** | all | own report's progress, with its random key |
| Photos, voice notes, transcripts | yes | no | no | yes | no |
| Assignments | through the case | own unit | through the case | all | no |
| Referral list | through the case | through the case | own facility | all | no |
| Users, audit log, export of the record, deletion of media | no | no | no | yes | no |

**Known weakness:** the crew and hospital screens show only their own work, but the API lets these roles read every case. A real deployment must limit this to the cases they handle.

## Photos and voice notes

- At most 3 photos (3 MB each) and one voice note (1 MB); file type checked by content, not by name.
- Photos are decoded and written again as JPEG of at most 1,600 pixels. This removes location, device and other metadata.
- Voice notes are checked for type and size but **stored as received**, so metadata inside the audio file remains.
- Stored outside the web folder under a random name, served only to operators and admins.
- **Nothing is analysed by software:** no recognition of faces or plates, no injury assessment, no transcription. A person looks, listens and may type a transcript.

## Retention

Only the media period is built. The others are **proposed values** to discuss with the responsible authority; nothing deletes this data today.

| Data | Period | Status |
|---|---|---|
| Photos, voice notes and their transcripts | 7 days (`MEDIA_RETENTION_DAYS`) | Built: checked every 10 minutes |
| Backups | 30 days | Proposed. **A backup also holds media that the live system has already deleted** |
| Positions of units (only the last one is kept) | replaced by the next one | Built |
| MIST card and free text | 90 days after closure, then removed or anonymised | Proposed |
| Case record without free text | 3 years | Proposed; the archive period quoted for ERSS 2.0 in this project, not verified as binding for this use |
| Audit log | 3 years | Proposed |

## Deletion

- **Media:** an admin deletes one photo or voice note, or the retention job removes it. A manual deletion is written to the audit log. The record keeps only the fact that a file was added.
- **Record:** it cannot be edited or deleted through the app, and the SQLite database refuses it too. This protects the evidence, and it also means that **a request to erase personal text from the record cannot be met today**. A real system needs an approved way, for example keeping personal text outside the record and deleting it there.
- **Whole database:** delete the database file, the `uploads/` folder and all backups.

## Export

An admin can export the record of one case or of a period as CSV (admin page, or `GET /api/admin/record.csv`). Each export is written to the audit log. The file can contain personal text: handle it like the database.

## What a real deployment would need to review

1. Legal basis and the roles of the parties under the Digital Personal Data Protection Act 2023 and its rules, and the health data rules that apply.
2. Retention periods and the erasure procedure, against evidence and medical record duties.
3. A data protection impact assessment, and a notice to people who report or are treated.
4. Reading rights per case, single sign-on, personal accounts instead of shared ones, a limit on login attempts, shorter sessions.
5. Encryption in transit and at rest. Today: HTTP, and a plain database file and backups.
6. Contracts with map, weather and message providers, and where the data is stored.
7. Who may export, and how exports and backups are protected and destroyed.
8. Photos of crash victims: whether they are needed at all.
