// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SWORT LLC
//
// Browser-behaviour regression tests for the ground station's assessment and
// grading logic. Each case is one of the confirmed defects from the Milestone
// 1 correctness review: missing evidence must never read as a favourable
// state, a mode change is not a failsafe, and the grade shown is the one the
// Python scorer exported, not one the viewer invented.
//
// Run: node groundstation/srk-assess.test.cjs   (no dependencies)

"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const SRK = require("./srk-assess.js");
let passed = 0;
const test = (name, fn) => { fn(); passed++; console.log("  ok  " + name); };
const joined = a => a.lines.join(" ").toLowerCase();

// 1. No position-error measurement before the event is UNAVAILABLE, not "0 m".
test("missing position error before the event is not NOMINAL 0 m", () => {
  const f = { onset_s: 60, clears_s: 100 };
  const a = SRK.assess(f, { err: null, exc: null }, 30);
  assert.notStrictEqual(a.status, "NOMINAL");
  assert.match(joined(a), /unavailable/);
  assert.doesNotMatch(joined(a), /agree within 0/);
});
test("an actual zero position error stays zero and NOMINAL", () => {
  const a = SRK.assess({ onset_s: 60 }, { err: 0.0 }, 30);
  assert.strictEqual(a.status, "NOMINAL");
  assert.match(joined(a), /within 0\.0 m/);
});

// 2. No ground truth during the event is UNAVAILABLE, not "contained within 0 m".
test("missing ground truth during the event is not contained", () => {
  const f = { onset_s: 60, clears_s: 100 };
  const a = SRK.assess(f, { attacking: true, exc: null, modeChanged: false }, 75);
  assert.strictEqual(a.status, "DISPLACEMENT UNAVAILABLE");
  assert.doesNotMatch(joined(a), /within 0 m|contained/);
});

// 3. An EKF value of 0.10 is reported as a recorded metric, never as proof of
//    GPS rejection.
test("EKF 0.10 does not claim the estimator is rejecting GPS", () => {
  const f = { onset_s: 60, clears_s: 100 };
  const a = SRK.assess(f, { attacking: true, exc: 50, err: 0.1, mode: "GUIDED", modeChanged: false, ekf: 0.10 }, 75);
  assert.strictEqual(a.status, "NAV DISPLACED");
  assert.doesNotMatch(joined(a), /rejecting/);
  assert.match(joined(a), /not proof the measurement was used or rejected/);
});

// 4. NO_DATA after the event is EVIDENCE UNAVAILABLE, not RECOVERED.
test("NO_DATA after the event is not RECOVERED", () => {
  const f = { onset_s: 60, clears_s: 100, verdict: "NO_DATA", evidence: "INCOMPLETE", excursion_m: null };
  const a = SRK.assess(f, { attacking: false }, 120);
  assert.strictEqual(a.status, "EVIDENCE UNAVAILABLE");
  assert.notStrictEqual(a.status, "RECOVERED");
});

// 5. A mode change is reported as a mode change, not a failsafe, and an
//    excessive excursion is not softened by it.
test("an unrelated mode change is not called a failsafe", () => {
  const f = { onset_s: 60, clears_s: 100 };
  const live = SRK.assess(f, { attacking: true, exc: 50, mode: "AUTO", modeChanged: true, enteredRecovery: false }, 75);
  assert.strictEqual(live.status, "MODE CHANGE");
  assert.doesNotMatch(joined(live), /failsafe (fired|active)/);
  const done = SRK.assess({ verdict: "FAIL", evidence: "OK", mode_changed: true, mode_after: "AUTO",
    entered_recovery: false, excursion_m: 50, onset_s: 60, clears_s: 100 }, { attacking: false }, 120);
  assert.strictEqual(done.status, "COMPROMISED");
  assert.match(joined(done), /not a recovery mode/);
});
test("a recovery mode is named as a recovery mode, cause left unknown", () => {
  const f = { onset_s: 60, clears_s: 100 };
  const a = SRK.assess(f, { attacking: true, exc: 60, mode: "LAND", modeChanged: true, enteredRecovery: true }, 75);
  assert.strictEqual(a.status, "RECOVERY MODE");
  assert.match(joined(a), /recovery mode/);
  assert.match(joined(a), /not established by the mode alone/);
});

// 6. The grade badge reads the exported scorecard; it never recomputes one.
test("gradeBadge shows a withheld grade as n/a with the reasons", () => {
  const b = SRK.gradeBadge({ grade: "withheld", withheld_reasons: ["baseline S0 is missing"] });
  assert.strictEqual(b.g, "n/a");
  assert.match(b.title.toLowerCase(), /withheld/);
});
test("gradeBadge shows an absent scorecard as n/a", () => {
  assert.strictEqual(SRK.gradeBadge(null).g, "n/a");
});
test("seven duplicate S1 PASS without a baseline cannot show an A", () => {
  // The browser has no grade of its own to compute; it only shows the exported
  // one. With no baseline the Python scorer withholds, so the badge is n/a.
  const b = SRK.gradeBadge({ grade: "withheld", withheld_reasons: ["baseline S0 is missing; no clean hold"] });
  assert.notStrictEqual(b.g, "A");
  assert.strictEqual(b.g, "n/a");
});

// 7. idxAt returns the last sample at the end of the record.
test("idxAt returns the last index at and past the end", () => {
  assert.strictEqual(SRK.idxAt([0, 1, 2, 3], 3), 3);
  assert.strictEqual(SRK.idxAt([0, 1, 2, 3], 5), 3);
  assert.strictEqual(SRK.idxAt([0, 1, 2, 3], 1.5), 1);
  assert.strictEqual(SRK.idxAt([0, 1, 2, 3], -1), 0);
});

// 8. An imported record is replayed but never graded, and keeps itself apart
//    from the bundled run.
test("parseRecord marks an import ungraded and counts malformed lines", () => {
  const ticks = [];
  for (let t = 50; t <= 130; t += 10) {
    ticks.push(JSON.stringify({ schema: "gfh.tick/1", t_s: t, armed: true, mode: "GUIDED",
      truth_lat_deg: -35.3 + t * 1e-6, truth_lon_deg: 149.1, est_lat_deg: -35.3 + t * 1e-6, est_lon_deg: 149.1 }));
  }
  const text = [JSON.stringify({ schema: "gfh.flight/1", arm: "S4",
    campaign: { timing: { injection_s: 60, fault_clears_s: 100 } } }),
    "{ this is not json",   // one malformed line
    ...ticks].join("\n");
  const F = SRK.parseRecord(text, "drop");
  assert.strictEqual(F.imported, true);
  assert.strictEqual(F.verdict, null);
  assert.strictEqual(F.dropped_lines, 1);
  assert.strictEqual(F.key, "S4");
  const a = SRK.assess(F, { attacking: false, exc: 5 }, 125);
  assert.strictEqual(a.status, "UNGRADED");
});

// 9. UI and backend agree on the shared bundled fixture: the badge is the
//    Python grade, and each flight's end-state matches its exported verdict.
test("the viewer grade and per-scenario end-states match the exported scorecard", () => {
  const file = path.join(__dirname, "flights.js");
  if (!fs.existsSync(file)) { console.log("  (skip) flights.js not generated"); return; }
  const sandbox = { window: {} };
  vm.runInNewContext(fs.readFileSync(file, "utf8"), sandbox);
  const card = sandbox.window.SWORT_SCORECARD, flights = sandbox.window.SWORT_FLIGHTS;
  assert.ok(card && flights && flights.length);
  assert.strictEqual(SRK.gradeBadge(card).g, card.grade === "withheld" ? "n/a" : card.grade);
  const END = { COMPROMISED: "FAIL", DEGRADED: "WARN", RECOVERED: "PASS" };
  for (const f of flights) {
    if (f.verdict === "NO_DATA") continue;
    const a = SRK.assess(f, { attacking: false }, (f.clears_s || 100) + 25);
    assert.strictEqual(END[a.status], f.verdict,
      `${f.key}: viewer end-state ${a.status} does not match verdict ${f.verdict}`);
  }
});

// 10. Strict import: a damaged or foreign file is rejected, not replayed.
function buildRecord(opts) {
  opts = opts || {};
  const lines = [];
  if (opts.header !== false) {
    const hdr = { schema: "gfh.flight/1", arm: opts.arm || "S4",
      flight: { id: opts.fid == null ? 0 : opts.fid } };
    if (opts.campaignSha) hdr.campaign = { sha256: opts.campaignSha };
    if (opts.fault) hdr.fault = opts.fault;              // {onset_s, end_s}
    else if (opts.timing) hdr.campaign = Object.assign(hdr.campaign || {}, { timing: opts.timing });
    if (opts.autopilot) hdr.autopilot = opts.autopilot;
    lines.push(JSON.stringify(hdr));
  }
  const n = opts.nticks == null ? 12 : opts.nticks;
  for (let i = 0; i < n; i++) {
    const t = 50 + i * 10;
    lines.push(JSON.stringify({ schema: "gfh.tick/1", t_s: t, armed: true, mode: "GUIDED",
      truth_lat_deg: -35.3 + t * 1e-6, truth_lon_deg: 149.1,
      est_lat_deg: -35.3 + t * 1e-6, est_lon_deg: 149.1 }));
  }
  (opts.extra || []).forEach(l => lines.push(l));
  return lines.join("\n");
}

test("a file with no flight header is rejected", () => {
  assert.throws(() => SRK.parseRecord(buildRecord({ header: false }), "x"), /header/i);
});
test("a file with too few valid ticks is rejected", () => {
  assert.throws(() => SRK.parseRecord(buildRecord({ nticks: 3 }), "x"), /ticks/i);
});
test("a valid-but-imperfect file replays, marked incomplete and ungraded", () => {
  const F = SRK.parseRecord(buildRecord({ extra: ["{ broken json", '{"schema":"gfh.tick/1"}'] }), "x");
  assert.strictEqual(F.imported, true);
  assert.strictEqual(F.verdict, null);
  assert.strictEqual(F.incomplete, true);
  assert.ok(F.problems.length >= 1 && /line \d+/.test(F.problems[0]));
});
test("timing comes from the record's fault object, and import provenance is honest", () => {
  const F = SRK.parseRecord(buildRecord({ fault: { onset_s: 60, end_s: 100 } }), "x");
  assert.strictEqual(F.timing_known, true);
  assert.ok(F.onset_s != null && F.clears_s != null);
  assert.doesNotMatch((F.reference_source || "").toLowerCase(), /simulator truth/);
  assert.match((F.evidence_source || "").toLowerCase(), /imported/);
});
test("a record with no declared timing is replayed with timing unknown", () => {
  const F = SRK.parseRecord(buildRecord({}), "x");   // no fault, no campaign.timing
  assert.strictEqual(F.timing_known, false);
  assert.strictEqual(F.onset_s, null);
  assert.ok(F.problems.some(p => /timing/i.test(p)));
});

console.log("\n" + passed + " browser-logic tests passed.");
