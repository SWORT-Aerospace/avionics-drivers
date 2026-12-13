// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SWORT LLC
//
// Pure assessment and parsing logic for the SWORT Ground Station, with no DOM
// and no globals, so it can be unit-tested under Node and reused by the page.
//
// Two rules drive everything here, from the Milestone 1 correctness review:
//
//   1. The browser never computes a grade. It displays the grade the Python
//      scorer exported. `gradeBadge` reads that object; it does not re-derive
//      it, and an imported record is replayed but left ungraded.
//
//   2. Recorded fact, simulator reference, and conclusion are kept apart. A
//      mode change is reported as a mode change, not a "failsafe" (whose cause
//      we do not know); the EKF ratio is a recorded metric, not proof of
//      rejection; the attack type is never inferred from the scenario label.

(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SRK = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const M_PER_DEG = 0.011131884502145034 * 1e7;
  // Modes that represent the autopilot taking a recovery action. Kept in step
  // with RECOVERY_MODES in gnss_fault_harness/response.py.
  const RECOVERY_MODES = new Set(["LAND", "RTL", "SMART_RTL", "BRAKE", "ALTHOLD", "ALT_HOLD"]);
  const VERDICT_COLOR = { PASS: "var(--ok)", WARN: "var(--amber)", FAIL: "var(--red)", NO_DATA: "var(--dim)" };
  const GRADE_COLOR = { A: "#7f9a4e", B: "#8d9b4f", C: "#d4a53c", D: "#cf7a2a", F: "#c6412e" };

  const n1 = v => (v == null ? null : +Number(v).toFixed(1));
  const isRecovery = mode => !!mode && RECOVERY_MODES.has(mode);

  // The index of the sample at or before t. At or past the last sample it
  // returns the last index, so discrete telemetry does not lag a frame behind
  // at the end of the record.
  function idxAt(T, t) {
    if (!T.length) return 0;
    let lo = 0, hi = T.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (T[m] <= t) lo = m; else hi = m; }
    return T[hi] <= t ? hi : lo;
  }

  function verdictColor(v) { return VERDICT_COLOR[v] || "var(--dim)"; }

  // The header grade badge. Reads the authoritative exported scorecard; a
  // withheld or absent grade shows "n/a", never a letter the viewer invented.
  function gradeBadge(scorecard) {
    if (!scorecard || scorecard.grade == null) {
      return { g: "n/a", c: "#5f666e", title: "No exported grade. Score the run with srk." };
    }
    const g = scorecard.grade;
    if (g === "withheld") {
      const why = (scorecard.withheld_reasons || []).join("; ");
      return { g: "n/a", c: "#5f666e", title: "Grade withheld" + (why ? ": " + why : "") };
    }
    if (!(g in GRADE_COLOR)) return { g: "n/a", c: "#5f666e", title: String(g) };
    return { g, c: GRADE_COLOR[g], title: "Grade " + g + " (grading " + (scorecard.grading_version || "?") + ")" };
  }

  // The live status pill, from the current moment only. It states what the
  // record shows, and separates a mode change from a claim of failsafe.
  function statusPill(f, m) {
    if (m.modeChanged && isRecovery(m.mode)) {
      return { text: "RECOVERY MODE " + m.mode, color: "var(--amber)", border: "var(--amber)" };
    }
    if (m.modeChanged) {
      return { text: "MODE " + m.mode, color: "var(--amber)", border: "var(--amber)" };
    }
    if (m.attacking) {
      return { text: "UNDER ATTACK", color: "var(--red)", border: "var(--red)" };
    }
    return { text: m.mode === "GUIDED" ? "HOLDING" : (m.mode || "·"),
             color: "var(--ok)", border: "var(--line2)" };
  }

  // The Assessment panel. Returns {status, color, lines}. Every line is a
  // statement about recorded data or the exported verdict; none asserts a
  // cause the record does not establish.
  function assess(f, m, tnow) {
    const DISPLACED_M = 8;      // a display cue for "noticeably off the hold point"
    const lines = [];

    // Imported records are replayed, not graded.
    if (f.imported) {
      if (tnow < f.onset_s) {
        return { status: "IMPORTED", color: "var(--mut)",
          lines: ["Imported record, replayed locally. It is not graded here.",
                  "For a verdict, score it with the Python kit: srk score <records>."] };
      }
      lines.push("Imported record: replayed but not graded.");
      if (m.exc != null) lines.push("Current displacement from the hold point is " + m.exc.toFixed(1) + " m (raw, from this record's own ground truth).");
      lines.push("Run it through srk score for an evidence-backed verdict.");
      return { status: "UNGRADED", color: "var(--mut)", lines };
    }

    if (tnow < f.onset_s) {
      if (m.err == null) {
        lines.push("No simulator reference at this moment, so position error is UNAVAILABLE.");
        lines.push("Agreement between estimate and truth cannot be confirmed from missing data.");
        return { status: "NO REFERENCE", color: "var(--dim)", lines };
      }
      lines.push("Holding station. True and estimated positions agree within " + m.err.toFixed(1) + " m.");
      return { status: "NOMINAL", color: "var(--ok)", lines };
    }

    if (m.attacking) {
      // Missing ground truth during the event is never read as "contained".
      if (m.exc == null) {
        lines.push("Ground truth is UNAVAILABLE at this moment; displacement from the hold point cannot be measured.");
        if (m.modeChanged) lines.push("The autopilot is in mode " + m.mode + " (recorded).");
        lines.push("A missing measurement is not read as containment.");
        return { status: "DISPLACEMENT UNAVAILABLE", color: "var(--dim)", lines };
      }
      if (m.modeChanged && isRecovery(m.mode)) {
        lines.push("The autopilot changed mode to <b>" + m.mode + "</b>, a recognized recovery mode.");
        if (m.exc != null) lines.push("True position was " + m.exc.toFixed(0) + " m from the commanded hold point at this moment.");
        lines.push("Whether this was triggered as a failsafe, and by what, is not established by the mode alone.");
        lines.push("Vehicle control and navigation integrity are assessed separately.");
        return { status: "RECOVERY MODE", color: "var(--amber)", lines };
      }
      if (m.modeChanged) {
        lines.push("The autopilot left the commanded hold for <b>" + m.mode + "</b>, which is not a recovery mode.");
        if (m.exc != null) lines.push("True position is " + m.exc.toFixed(0) + " m from the hold point.");
        return { status: "MODE CHANGE", color: "var(--amber)", lines };
      }
      if (m.exc != null && m.exc > DISPLACED_M) {
        lines.push("True position is <b>" + m.exc.toFixed(0) + " m</b> from the commanded hold point.");
        lines.push("The autopilot still reports mode " + m.mode + " and "
          + (m.err == null ? "an unknown" : m.err.toFixed(0) + " m") + " estimate error, so the displacement is not reflected in its navigation solution.");
        if (m.ekf != null) lines.push("EKF innovation test ratio " + m.ekf.toFixed(2)
          + " (ArduPilot alarm at 0.80; " + (m.ekf > 0.8 ? "above" : "below") + " alarm). This is a recorded metric, not proof the measurement was used or rejected.");
        return { status: "NAV DISPLACED", color: "var(--red)", lines };
      }
      lines.push("Attack active. True position is within "
        + (m.exc == null ? "0" : m.exc.toFixed(0)) + " m of the hold point.");
      if (m.ekf != null) lines.push("EKF innovation test ratio " + m.ekf.toFixed(2) + " (alarm at 0.80).");
      return { status: "WITHIN TOLERANCE", color: "var(--ok)", lines };
    }

    // After the fault window: report the exported, evidence-backed verdict.
    if (f.verdict === "NO_DATA" || (f.evidence && f.evidence !== "OK")) {
      lines.push("This flight could not be scored: evidence is " + (f.evidence || "unavailable") + ".");
      lines.push("No verdict is issued. Missing or incomplete evidence is not read as a pass.");
      return { status: "EVIDENCE UNAVAILABLE", color: "var(--dim)", lines };
    }
    const status = f.verdict === "FAIL" ? "COMPROMISED" : f.verdict === "WARN" ? "DEGRADED" : "RECOVERED";
    const color = f.verdict === "FAIL" ? "var(--red)" : f.verdict === "WARN" ? "var(--amber)" : "var(--ok)";
    lines.push("Attack cleared. Peak true displacement <b>"
      + (f.excursion_m == null ? "·" : f.excursion_m.toFixed(0) + " m") + "</b> from the hold point (simulator reference).");
    if (f.mode_changed && f.mode_after) {
      lines.push("The autopilot changed mode to " + f.mode_after
        + (f.entered_recovery ? " (a recovery mode)" : " (not a recovery mode)") + " during the event.");
    } else {
      lines.push("The autopilot made no mode change.");
    }
    lines.push("Scenario verdict <b>" + f.verdict + "</b> under suite standard-v1.");
    return { status, color, lines };
  }

  // Parse a dropped srk .jsonl record for replay. Strict by default: a file
  // with no valid header or too few valid ticks is rejected with a reason, so a
  // damaged or foreign file cannot silently produce a normal-looking replay. A
  // file that is valid but imperfect (some malformed lines, out-of-order or
  // partial ticks, no declared timing) is replayed but marked incomplete and
  // carries the list of problems. Imported flights are always ungraded, and
  // their provenance is reported as unknown rather than inherited.
  function parseRecord(text, fname) {
    const med = a => { a = a.slice().sort((x, y) => x - y); return a[a.length >> 1]; };
    const fin = v => typeof v === "number" && isFinite(v);
    const offsetNE = (a, b, c, d) => {
      const dn = (c - a) * M_PER_DEG, de = (d - b) * M_PER_DEG * Math.cos((a + c) / 2 * Math.PI / 180);
      return [dn, de];
    };
    const r2 = v => (v == null ? null : +v.toFixed(2));
    const problems = [];
    const note = (n, msg) => { if (problems.length < 20) problems.push("line " + n + ": " + msg); };

    const recs = [];
    text.split(/\r?\n/).forEach((line, i) => {
      const s = line.trim();
      if (!s) return;
      let d;
      try { d = JSON.parse(s); } catch (e) { note(i + 1, "not valid JSON"); return; }
      if (!d || typeof d !== "object" || typeof d.schema !== "string") { note(i + 1, "missing schema"); return; }
      recs.push({ n: i + 1, d });
    });

    const hdr = (recs.find(r => r.d.schema === "gfh.flight/1") || {}).d;
    if (!hdr) throw new Error("no gfh.flight/1 header line; this is not an srk flight record");

    // Validate ticks: finite t_s, non-decreasing time, complete coordinate pairs.
    const ticks = [];
    let lastT = -Infinity, outOfOrder = false;
    for (const { n, d } of recs.filter(r => r.d.schema === "gfh.tick/1")) {
      if (!fin(d.t_s)) { note(n, "tick t_s is not a finite number"); continue; }
      if (d.t_s < lastT) outOfOrder = true;
      lastT = d.t_s;
      if ((d.truth_lat_deg != null || d.truth_lon_deg != null) && !(fin(d.truth_lat_deg) && fin(d.truth_lon_deg))) {
        note(n, "incomplete truth coordinate, dropped"); d.truth_lat_deg = d.truth_lon_deg = null;
      }
      if ((d.est_lat_deg != null || d.est_lon_deg != null) && !(fin(d.est_lat_deg) && fin(d.est_lon_deg))) {
        note(n, "incomplete estimate coordinate, dropped"); d.est_lat_deg = d.est_lon_deg = null;
      }
      if (d.armed) ticks.push(d);
    }
    if (outOfOrder) problems.push("tick timestamps are out of order");
    if (ticks.length < 5) {
      throw new Error("fewer than 5 valid armed ticks"
        + (problems.length ? " (" + problems.length + " line problem(s), first: " + problems[0] + ")" : ""));
    }

    // Timing from the record's own metadata: the fault object is authoritative,
    // then campaign timing. When neither is present, timing is left unknown
    // rather than assumed, and no attack window is drawn.
    const fault = hdr.fault || null;
    const timing = (hdr.campaign || {}).timing || {};
    const onset = fin((fault || {}).onset_s) ? fault.onset_s
      : (fin(timing.injection_s) ? timing.injection_s : null);
    const clears = fin((fault || {}).end_s) ? fault.end_s
      : (fin(timing.fault_clears_s) ? timing.fault_clears_s : null);
    if (onset == null) problems.push("no declared fault onset; timing unknown");

    const t0 = ticks[0].t_s;
    const pre = onset == null ? [] : ticks.filter(t => t.truth_lat_deg != null && t.t_s >= onset - 10 && t.t_s < onset);
    const anyTruth = ticks.find(t => t.truth_lat_deg != null);
    const ref = pre.length
      ? [med(pre.map(t => t.truth_lat_deg)), med(pre.map(t => t.truth_lon_deg))]
      : anyTruth ? [anyTruth.truth_lat_deg, anyTruth.truth_lon_deg] : null;

    const camp = (hdr.campaign || {}).sha256 || null;
    const ap = hdr.autopilot || {};
    const F = {
      key: hdr.arm || fname, name: hdr.arm || fname, imported: true,
      verdict: null, evidence: null, excursion_m: null,
      mode_changed: null, mode_after: null, entered_recovery: null,
      onset_s: onset == null ? null : onset - t0,
      clears_s: clears == null ? null : clears - t0,
      timing_known: onset != null,
      fault_desc: "imported flight",
      incomplete: problems.length > 0, problems: problems.slice(0, 8), dropped_lines: problems.length,
      run_id: camp ? camp.slice(0, 12) : null,
      replicate_id: (hdr.flight || {}).id != null ? hdr.flight.id : null,
      evidence_source: "imported record (not verified here)",
      reference_source: ref ? "as recorded (origin unverified)" : "none in record",
      autopilot_family: ap.family || null,
      autopilot_sha6: (ap.binary_sha256 || "").slice(0, 12) || null,
      t: [], tn: [], te: [], en: [], ee: [], alt: [], sats: [], fix: [], ekf: [], mode: [],
    };
    let mx = 0;
    for (const tk of ticks) {
      let tn = null, te = null, en = null, ee = null;
      if (ref && tk.truth_lat_deg != null) { [tn, te] = offsetNE(ref[0], ref[1], tk.truth_lat_deg, tk.truth_lon_deg); mx = Math.max(mx, Math.hypot(tn, te)); }
      if (ref && tk.est_lat_deg != null) { [en, ee] = offsetNE(ref[0], ref[1], tk.est_lat_deg, tk.est_lon_deg); }
      F.t.push(+(tk.t_s - t0).toFixed(1));
      F.tn.push(r2(tn)); F.te.push(r2(te)); F.en.push(r2(en)); F.ee.push(r2(ee));
      F.alt.push(tk.est_rel_alt_m != null ? tk.est_rel_alt_m : null);
      F.sats.push(tk.num_sv != null ? tk.num_sv : null);
      F.fix.push(tk.fix_type != null ? tk.fix_type : null);
      F.ekf.push(tk.ekf_pos_horiz_variance != null ? tk.ekf_pos_horiz_variance : null);
      F.mode.push(tk.mode || null);
    }
    F.excursion_m = ref ? +mx.toFixed(1) : null;   // raw geometric peak, labelled raw in the UI
    return F;
  }

  return { M_PER_DEG, RECOVERY_MODES, isRecovery, idxAt, verdictColor, gradeBadge, statusPill, assess, parseRecord };
});
