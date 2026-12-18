import type { ReactNode } from "react";
/** In-app manuals: one short page per role, plus how humans decide. Static text, no data. */
const COLOURS = (
  <ul>
    <li><span className="chip p1">P1</span> <span className="chip p2">P2</span> <span className="chip p3">P3</span> priority set by a person; <span className="chip pnone">Not set</span> means nobody has decided yet.</li>
    <li><span className="chip late">OVERDUE</span> a step passed its time limit; an escalation follows. A grey <span className="chip state">Due 1:30</span> chip is still in time.</li>
    <li>GPS dots: <b style={{ color: "#009e73" }}>FRESH</b> under 30 s, <b style={{ color: "#56b4e9" }}>DELAYED</b> up to 2 min, <b style={{ color: "#cc79a7" }}>STALE</b> up to 5 min, <b style={{ color: "#555" }}>UNAVAILABLE</b> older or none. A stale position is never shown as live.</li>
  </ul>
);

const MANUALS: { id: string; title: string; body: ReactNode }[] = [
  {
    id: "operator", title: "Operator", body: (<>
      <h3>What you see</h3>
      <p>The dashboard lists open cases with priority, state, time-limit chip and flags (UNVERIFIED, possible duplicate). The map shows cases, units coloured by GPS age and hospitals. Opening a case shows only what its current step needs; the rest is under "More".</p>
      <h3>What you do</h3>
      <ol>
        <li>Verify the report (or cancel it with a reason). Review possible duplicates: both reports stay on record.</li>
        <li>Set the priority. The rule-based suggestion is only an aid; you give a reason.</li>
        <li>Non-urgent cases: confirm three checks (location, injured count, callback number) to unlock the unit options. P1 cases: press "Skip, urgent" and pick a reason; this never blocks.</li>
        <li>Read the ranked unit table. No row is selected for you. Picking any row but the first needs a short reason.</li>
        <li>Follow acknowledgement, departure and arrival. Choose a facility from the options table, again with a reason.</li>
        <li>Close the case when every required step is done, or record a justified exception.</li>
      </ol>
      <h3>Colours</h3>{COLOURS}
      <h3>When something is stale or late</h3>
      <p>An OVERDUE chip or an escalation means a person has not acted in time: call the crew or hospital by your normal channel, then reassign or escalate here. A STALE unit's position is its last known one; do not trust its ETA. If the live badge says "disconnected", the page keeps ageing timers, but refresh before deciding.</p>
    </>),
  },
  {
    id: "crew", title: "Crew", body: (<>
      <h3>What you see</h3>
      <p>"My assignments": the case, its location and route, and the next step button. Steps waiting for a connection are marked NOT SENT YET.</p>
      <h3>What you do</h3>
      <ol>
        <li>Acknowledge the assignment, or reject it with a reason (for example "cannot continue").</li>
        <li>Tap Depart, Arrived, Patient on board in order. Fill the MIST card for the hospital.</li>
        <li>If a reroute suggestion appears, accept or decline it; nothing changes by itself.</li>
      </ol>
      <h3>Colours</h3>{COLOURS}
      <h3>When something is stale or late</h3>
      <p>Without signal, keep tapping steps: they are stored on the phone and sent in order when the signal returns. If a step is refused, it stays visible until you dismiss it. If you are late, the control room is escalated automatically; call them.</p>
    </>),
  },
  {
    id: "hospital", title: "Hospital desk", body: (<>
      <h3>What you see</h3>
      <p>Incoming referrals for your facility, with the patient's MIST card when the crew has sent it, and the road time (static speeds, no traffic).</p>
      <h3>What you do</h3>
      <ol>
        <li>Accept or reject the referral (a reason is required to reject). You may still reject after accepting, until handover.</li>
        <li>Mark the team ready, then confirm the handover when the patient arrives.</li>
      </ol>
      <h3>Colours</h3>{COLOURS}
      <h3>When something is stale or late</h3>
      <p>An unanswered referral escalates to the operator, who may choose another facility. Facility capability shown here is sample data; "last verified: never" means nobody has checked it.</p>
    </>),
  },
  {
    id: "camera", title: "Camera feeds", body: (<>
      <h3>What the label means</h3>
      <p>Every feed says "SIMULATED FEED, recorded clip" and shows a replay time. No real camera is connected. The demo cameras play open-licence traffic clips on a loop; names and positions are invented.</p>
      <h3>What a lead is</h3>
      <p>A lead is a pre-computed "possible crash" label on a clip, not live inference. It creates a case that stays UNVERIFIED, with no priority and no guess about injuries. Watch the clip, then choose: "Open case" takes you to the normal verification steps; "Dismiss with reason" closes it as rejected. Both are written to the case log. Nothing is chosen for you.</p>
      <h3>False alarms</h3>
      <p>The demo clips show ordinary traffic, so most leads are false alarms: dismiss them with a short reason. A lead near another case is flagged as a possible duplicate and never merged automatically.</p>
      <h3>Offline and degraded cameras</h3>
      <p>Offline: the picture is frozen and grey, with the age of the last frame; it never looks live. Degraded: frames arrive late and the chip shows "delayed".</p>
      <h3>Privacy</h3>
      <p>Clips are shown at 480p so number plates and faces cannot be read. No faces or plates are detected, stored or shown. A real camera would need written permission from the authority that owns it.</p>
    </>),
  },
  {
    id: "admin", title: "Admin", body: (<>
      <h3>What you see</h3>
      <p>The admin panel: users and roles, the decision (override) analytics, the alerts log and system health. Analytics shows time per stage and SLA pass rates.</p>
      <h3>What you do</h3>
      <ol>
        <li>Check that demo accounts are not used outside a demo: run with <span className="mono">DEMO_MODE=false</span> and a real <span className="mono">SECRET_KEY</span>.</li>
        <li>Review overrides and their reasons; a high override rate means the ranking does not fit how people work.</li>
        <li>Alerts are team notifications for the demo, never dispatch. Each text is only "[DEMO]", the case number and a link, sent only to numbers in <span className="mono">ALERT_ALLOWLIST</span>. Use "Stop all alerts" (kill switch) if anything looks wrong.</li>
        <li>WhatsApp sandbox, once per team phone: in the Twilio console open Messaging, Try it out, Send a WhatsApp message. From the phone, send the shown "join &lt;two words&gt;" text to the sandbox number. Add that phone in E.164 form (e.g. +9199…) to <span className="mono">ALERT_ALLOWLIST</span>, set <span className="mono">ALERT_CHANNEL=whatsapp</span> and the Twilio keys in <span className="mono">.env</span>, restart the API. A sandbox join expires after 72 hours without messages.</li>
        <li>SMS stays off: Indian SMS needs DLT registration, which takes weeks.</li>
      </ol>
      <h3>Colours</h3>{COLOURS}
      <h3>When something is stale or late</h3>
      <p>Many STALE units at once usually means the GPS feed stopped, not the units. Check system health and the latency table before blaming a crew.</p>
    </>),
  },
];

export function Help() {
  return (
    <div className="stack" style={{ maxWidth: 860 }}>
      <h1>Help</h1>
      <nav className="row">{MANUALS.map((m) => <a key={m.id} href={`#/help#${m.id}`} onClick={(e) => (e.preventDefault(), document.getElementById(m.id)?.scrollIntoView())}>{m.title}</a>)}<a href="#/help/decide">How humans decide here</a></nav>
      <section className="card" id="shortcuts"><h2>Keyboard shortcuts (operator, admin)</h2>
        <ul><li><kbd>/</kbd> focus the search box (case number or unit code)</li><li><kbd>j</kbd> next open case</li>
          <li><kbd>Ctrl</kbd>+<kbd>Enter</kbd> confirm the form you are in (you still press it; nothing confirms by itself)</li></ul></section>
      {MANUALS.map((m) => <section key={m.id} id={m.id} className="card"><h2>{m.title} manual</h2>{m.body}</section>)}
    </div>
  );
}

export function HowHumansDecide() {
  return (
    <div className="card stack" style={{ maxWidth: 860 }}>
      <h1>How humans decide here</h1>
      <p><b>Software advises, humans decide.</b> RoadResQ never selects, confirms or dispatches on its own.</p>
      <ul>
        <li><b>Priority:</b> a fixed rule suggests a level and says why. A person sets the priority and gives a reason.</li>
        <li><b>Unit and facility options:</b> shown as a neutral ranked table with the parts of each score and why or why not. No row is preselected and nothing is badged "recommended".</li>
        <li><b>Close calls:</b> when the top two options are nearly equal, the table says so, so nobody reads the order as a verdict.</li>
        <li><b>Data quality next to every option:</b> GPS age, distance from the road, where the ETA came from (road graph or straight-line estimate) and when the facility was last verified.</li>
        <li><b>Checks before choosing:</b> for non-urgent cases the operator first confirms location, injured count and callback number. For P1 a "Skip, urgent" button with a reason code keeps the flow fast.</li>
        <li><b>Overrides:</b> choosing anything but the first row needs a short reason. Who, when and why go into the append-only log, and the admin sees the override rate.</li>
        <li><b>No automated analysis:</b> no AI triage, no automatic diagnosis of photos or voice, no auto-transcription.</li>
      </ul>
      <p className="muted small">Trade-off: the checks add a few seconds to non-urgent decisions. That is the intent: a moment to catch a wrong location before a unit is sent.</p>
    </div>
  );
}
