# Demo script: two minutes

One story, scenario 2: the first crew stays silent, RoadResQ notices, a second crew brings the patient in. The scenario plays itself; you open pages and talk. Times were measured on one run and may shift by a few seconds.

## Before
1. Stop `scripts/dev` if it runs.
2. Run `.\scripts\demo.ps1 2 --delay 45`.
3. Open <http://localhost:5173> and click **Operator (demo)**. The footer line "Prototype. Data is simulated. In an emergency, dial 112." must stay in the picture.
4. Start recording when the terminal prints "Operator records a call".

## Story

| Time | Screen | Say |
|---|---|---|
| 0:00 | Dashboard, the incident appears | "This is a simulation; nothing real is dispatched. A crash is reported on NH-16. An SOS alone does not bring help. RoadResQ coordinates what happens next." |
| 0:05 | Click **Open** on the incident, scroll to the timeline entry "Ranked first: ..." | "The operator has verified the report, set the priority and assigned a unit. The app ranks units by road time, capability and GPS age, and gives the reason. A person decides." |
| 0:25 | Assigned unit and its dispatch message | "The message was delivered. Delivered is not acknowledged, and the app never mixes the two." |
| 0:40 | Checklist with the countdown | "Every step has an owner and a limit. This crew has 60 seconds. This wait is real time." |
| 0:55 | "Missing before closure" | "This list shows what is still open. The case cannot be closed before it is empty." |
| 1:08 | The red escalation message appears | "No answer. The case escalates by itself, and the task stays open. Nobody has to remember it." |
| 1:12 | Assigned unit changes | "The operator replaces the unit with a reason. The silent one is now ruled out." |
| 1:17 | Map: the unit drives | "The second crew accepts and drives. This is fast-forward, 60 times; the badge says so. The timers are real time. The ETA uses static road speeds, no live traffic." |
| 1:35 | Click **Facility options, handover and closure** | "The operator compares hospitals side by side. These capabilities are sample data." |
| 1:39 | Referral status | "Contacted, accepted, team ready, handed over: four separate facts, each from the person who did it." |
| 1:52 | Handover confirmed | "The hospital confirms the handover, and only then the ambulance is free." |
| 1:56 | State CLOSED | "Every step is done, so the case closes, with a complete timeline." |

## If there is time
- **Ranking table:** it is visible only while a case needs a unit, about one second in this run. To show it, send a report through **Public SOS**, then open it as operator, verify it and set a priority.
- **Analytics:** "One silent crew cost about a minute; the chart shows where the time went." Use the number on the screen.
- **Experiment:** "In a simulation of 100 incidents, repeated with 30 seeds, none was left without an owner; with simple dispatch rules a median of 14 to 15 were. That assumes 15% of dispatches go unanswered; with none, there is no difference. It is not faster." Always say "simulation".

## Do not say
- That RoadResQ is connected to 112, NHAI, 108, police or a hospital.
- That it saves lives, shortens real response times or detects crashes.
- "Live traffic" or "live beds".
- Arrival times from the fast-forward demo: the units drive 60 times too fast. For real-time movement start it with `--speed 1`.
