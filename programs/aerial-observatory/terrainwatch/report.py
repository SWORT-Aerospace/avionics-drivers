# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
"""Build the self-contained review page for a run.

One HTML file, no network and no external assets. It shows where the data came
from, what was and was not observed, how the surveys were aligned and what the
detection limit rests on, then the candidates with their limits, a before/after
cross-section, and three deliberately separate fields per candidate:

* measurement state  -- what the comparison measured;
* review state       -- what a human reviewer decided;
* customer priority  -- what the customer's own rule says, if they supplied one.

Unobserved cells are drawn and labelled as not observed. Nothing is called
safe, stable or "no change".
"""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path

import numpy as np

from . import measure as M
from .io import png_rgb

MAX_TABLE = 200       # candidates listed in the page (all are in findings.json)
MAX_PROFILES = 60     # candidates with an embedded cross-section


def _hillshade(z: np.ndarray, cell: float) -> np.ndarray:
    zz = np.where(np.isfinite(z), z, np.nanmean(z) if np.isfinite(z).any() else 0.0)
    gy, gx = np.gradient(zz, cell)
    norm = np.sqrt(gx * gx + gy * gy + 1.0)
    # light from the north-west, 45 degrees up; rows increase southward
    lx, ly, lz = -0.5, 0.5, 0.7071
    shade = (-gx * lx - gy * (-ly) + lz) / norm
    return np.clip(shade, 0.0, 1.0)


def _map_png(arr: dict, cell: float, stride: int) -> bytes:
    z, d, st = arr["z_to"], arr["d"], arr["state"]
    h = (z.shape[0] // stride) * stride
    w = (z.shape[1] // stride) * stride

    def blocks(a):
        return a[:h, :w].reshape(h // stride, stride, w // stride, stride)

    shade = _hillshade(z, cell)[:h:stride, :w:stride]
    g = (35 + 150 * shade).astype(np.uint8)
    rgb = np.stack([g, g, g], axis=-1)
    stb, db = blocks(st), blocks(np.nan_to_num(d))
    det = stb == M.DETECTED
    in_cand = blocks(arr["labels"]) > 0
    any_det = det.any(axis=(1, 3))
    any_cand = in_cand.any(axis=(1, 3))
    net = (db * det).sum(axis=(1, 3))
    all_nodata = (stb == M.NO_DATA).all(axis=(1, 3))
    withheld = (stb == M.WITHHELD).any(axis=(1, 3)) & ~any_det
    # Candidates in full colour; isolated over-limit cells (smaller than the
    # minimum candidate size) only faintly, so noise speckle is not read as a finding.
    for sign_mask, col in ((net < 0, (214, 92, 52)), (net >= 0, (72, 148, 222))):
        for mask, wgt in ((any_cand & sign_mask, 0.80), (any_det & ~any_cand & sign_mask, 0.22)):
            for k in range(3):
                ch = rgb[..., k]
                ch[mask] = ((1 - wgt) * ch[mask] + wgt * col[k]).astype(np.uint8)
    for k, v in enumerate((96, 88, 52)):
        ch = rgb[..., k]
        ch[withheld] = (0.6 * ch[withheld] + 0.4 * v).astype(np.uint8)
    rgb[all_nodata] = (16, 17, 20)
    return png_rgb(np.ascontiguousarray(rgb))


def _profile(arr: dict, grid: dict, cand: dict) -> dict:
    cell, x0, y0 = grid["cell_m"], grid["x0"], grid["y0"]
    nrows, ncols = arr["d"].shape
    row = int(np.clip((y0 - cand["centroid"]["y"]) / cell, 0, nrows - 1))
    c0 = int((cand["bbox"]["xmin"] - x0) / cell)
    c1 = int((cand["bbox"]["xmax"] - x0) / cell)
    margin = max(6, (c1 - c0) // 2)
    a, b = max(0, c0 - margin), min(ncols, c1 + margin + 1)
    step = max(1, (b - a) // 220)
    sl = slice(a, b, step)

    def lst(v):
        return [None if not np.isfinite(t) else round(float(t), 3) for t in v]

    return {"x": [round(float(x0 + (c + 0.5) * cell), 2) for c in range(a, b, step)],
            "y": round(float(y0 - (row + 0.5) * cell), 2),
            "z_from": lst(arr["z_from"][row, sl]), "z_to": lst(arr["z_to"][row, sl]),
            "state": [int(s) for s in arr["state"][row, sl]]}


def build_report(findings: dict, arrays: dict, out_path: Path) -> Path:
    grid = findings["grid"]
    stride = max(1, int(np.ceil(max(grid["nrows"], grid["ncols"]) / 1100)))
    payload = {"findings": findings, "maps": {}, "profiles": {}, "stride": stride,
               "max_table": MAX_TABLE}
    for iv in findings["intervals"]:
        arr = arrays[iv["interval_id"]]
        payload["maps"][iv["interval_id"]] = base64.b64encode(
            _map_png(arr, grid["cell_m"], stride)).decode("ascii")
        for c in iv["candidates"][:MAX_PROFILES]:
            payload["profiles"][c["id"]] = _profile(arr, grid, c)
    # asset geometry for the overlay, if any, is carried in findings["assets_geometry"]
    doc = _TEMPLATE.replace("/*__PAYLOAD__*/", json.dumps(payload).replace("</", "<\\/"))
    doc = doc.replace("__TITLE__", html.escape(findings["project"]["title"]))
    Path(out_path).write_text(doc, encoding="utf-8")
    return Path(out_path)


_TEMPLATE = r"""<!doctype html>
<!-- SPDX-License-Identifier: Apache-2.0 -->
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Terrain Watch review: __TITLE__</title>
<style>
:root{--bg:#0b0c0d;--panel:#121417;--panel2:#171a1e;--line:#282c31;--line2:#333942;--ink:#e8eaed;--mut:#9aa1a9;--dim:#6b727a;
 --amber:#d4a53c;--low:#d65c34;--gain:#4894de;--ok:#8fa85a;--mono:"DejaVu Sans Mono",ui-monospace,Menlo,Consolas,monospace}
*{box-sizing:border-box}html,body{margin:0}
body{background:var(--bg);color:var(--ink);font:14px/1.55 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
a{color:var(--amber)}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px 56px}
.strip{font-family:var(--mono);font-size:11px;letter-spacing:1.4px;color:var(--mut);padding:8px 16px;border-bottom:1px solid var(--line);background:#090a0b;display:flex;gap:12px;flex-wrap:wrap;justify-content:space-between}
h1{font-size:20px;margin:18px 0 2px;letter-spacing:.3px}
h2{font-family:var(--mono);font-size:12px;letter-spacing:2px;text-transform:uppercase;color:var(--mut);margin:28px 0 10px;border-bottom:1px solid var(--line);padding-bottom:6px}
h3{font-size:14px;margin:16px 0 6px}
.sub{color:var(--mut);font-size:13px}
.banner{border:1px solid var(--line2);border-left-width:5px;border-radius:4px;padding:10px 14px;margin:12px 0;background:var(--panel)}
.banner.synth{border-left-color:var(--amber)}.banner.real{border-left-color:var(--ok)}.banner.warn{border-left-color:var(--low)}
.banner b{font-family:var(--mono);letter-spacing:1px}
table{width:100%;border-collapse:collapse;font-size:13px;background:var(--panel)}
th,td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-family:var(--mono);font-size:10.5px;letter-spacing:1px;text-transform:uppercase;color:var(--mut);background:var(--panel2);white-space:nowrap}
td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:4px}
.grid2{display:grid;grid-template-columns:1.25fr 1fr;gap:14px}
@media (max-width:900px){.grid2{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:5px;padding:12px 14px;min-width:0}
canvas{width:100%;height:auto;display:block;background:#101114;border:1px solid var(--line);border-radius:4px;cursor:crosshair}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--mut);margin-top:8px}
.sw{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:6px;vertical-align:-1px;border:1px solid #0006}
.tag{font-family:var(--mono);font-size:11px;padding:2px 7px;border:1px solid var(--line2);border-radius:3px;white-space:nowrap}
.tag.low{color:var(--low);border-color:var(--low)}.tag.gain{color:var(--gain);border-color:var(--gain)}
tr.sel td{background:#1d2126}
table.cands{font-size:12px}table.cands th,table.cands td{padding:6px 6px}table.cands th{letter-spacing:.04em}table.cands .tag{padding:1px 5px;font-size:10.5px}
tr.cand{cursor:pointer}
select,textarea,button{background:var(--panel2);color:var(--ink);border:1px solid var(--line2);border-radius:4px;font:inherit;padding:5px 8px}
button{font-family:var(--mono);font-weight:700;cursor:pointer}button:hover,select:focus,button:focus-visible{border-color:var(--amber);outline:none}
textarea{width:100%;min-height:54px}
ul{margin:6px 0;padding-left:18px}li{margin:3px 0}
.kv{display:grid;grid-template-columns:max-content 1fr;gap:3px 14px;font-size:13px}
.kv div:nth-child(odd){color:var(--mut)}
.mono{font-family:var(--mono);font-size:12px;word-break:break-all}
svg{width:100%;height:auto;display:block;background:#101114;border:1px solid var(--line);border-radius:4px}
.foot{margin-top:30px;color:var(--dim);font-size:12px;border-top:1px solid var(--line);padding-top:12px}
</style></head><body>
<div class="strip"><span>SWORT TERRAIN WATCH (PROVISIONAL) // REVIEW PAGE</span><span id="stripr"></span></div>
<div class="wrap">
<h1 id="title"></h1><div class="sub" id="subtitle"></div>
<div id="banners"></div>
<h2>Provenance</h2><div class="scroll" id="prov"></div><div class="kv" id="refs" style="margin-top:10px"></div>
<div id="intervals"></div>
<div id="history"></div>
<h2>Export</h2>
<div class="card">
 <p>Review decisions made on this page live in your browser until exported. Download them, then apply them to the findings with
 <span class="mono">terrain review OUT_DIR --apply review.json</span>.</p>
 <button id="dl">Download review.json</button> <span class="sub" id="dlnote"></span>
 <p class="sub">Machine-readable outputs of this run: <span class="mono">findings.json</span>, <span class="mono">findings.csv</span>, <span class="mono">candidates.geojson</span> (written by <span class="mono">terrain export</span>).</p>
</div>
<h2>What this page does not say</h2><ul id="disc"></ul>
<div class="foot" id="foot"></div>
</div>
<script>
"use strict";
const P=/*__PAYLOAD__*/;
const F=P.findings, G=F.grid, $=id=>document.getElementById(id);
const esc=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const f1=(v,d=2)=>v==null||!isFinite(v)?"unavailable":Number(v).toFixed(d);
const review={};  // id -> {review_state,note}
F.intervals.forEach(iv=>iv.candidates.forEach(c=>review[c.id]={review_state:c.review_state||"unreviewed",note:(c.review&&c.review.note)||""}));
const STATE_TEXT={no_data:"not observed",significance_withheld:"difference computed, significance withheld",below_detection_limit:"below detection limit",change_detected:"change detected"};
const DIR_TEXT={surface_lowering:"surface lowering",surface_gain:"surface gain"};

$("title").textContent=F.project.title;
$("subtitle").textContent="Project "+F.project.project_id+" // generated "+F.generated_at+" // "+F.tool+" ("+F.processing_version+")";
$("stripr").textContent=(F.data_status==="real"?"REAL SURVEY DATA":"SYNTHETIC DATA")+" // "+F.intervals[0].backend.toUpperCase()+" BACKEND";
(function banners(){const b=[];
 if(F.data_status==="synthetic")b.push(["synth","SYNTHETIC DATA","These surveys were generated for testing. Nothing on this page is a real survey result or a measure of real-world detection accuracy."]);
 else b.push(["real","REAL SURVEY DATA","The surveys are real, publicly available data. See Provenance for sources and licences. This is a demonstration run, not a customer deliverable, and it has no independent ground truth of change."]);
 if(F.assets&&F.assets.status==="synthetic")b.push(["synth","SYNTHETIC ASSET GEOMETRY","The asset layer is illustrative and does not represent real infrastructure. Asset distances on this page are therefore examples of the workflow, not findings about any asset."]);
 if(!F.assets)b.push(["synth","NO ASSET LAYER","No asset geometry was supplied, so candidates are not associated with assets."]);
 F.intervals.forEach(iv=>iv.warnings.forEach(w=>b.push(["warn","WARNING ("+iv.from_date+" to "+iv.to_date+")",w])));
 $("banners").innerHTML=b.map(x=>'<div class="banner '+x[0]+'"><b>'+esc(x[1])+'</b><br>'+esc(x[2])+'</div>').join("");})();

$("prov").innerHTML='<table><thead><tr><th>Survey</th><th>Acquired</th><th>Kind</th><th>Source</th><th>Licence</th><th>File</th><th>SHA-256</th></tr></thead><tbody>'+
 F.surveys.map(s=>'<tr><td>'+esc(s.id)+'</td><td>'+esc(s.acquisition_date)+'</td><td>'+esc(s.kind)+'</td><td>'+esc(s.source)+'</td><td>'+esc(s.license||"not stated")+'</td><td class="mono">'+esc(s.file)+'</td><td class="mono">'+esc((s.sha256||"").slice(0,16))+'</td></tr>').join("")+'</tbody></table>';
$("refs").innerHTML=[["Coordinate reference",F.project.crs],["Vertical reference",F.project.vertical_reference],["Units",F.project.units],
 ["Grid",G.nrows+" x "+G.ncols+" cells of "+G.cell_m+" m"],
 ["Stable areas",F.stable_areas.mode==="none"?"none declared":(F.stable_areas.mode+", "+F.stable_areas.stable_cells+" cells; "+F.stable_areas.split.alignment_control_cells+" alignment-control, "+F.stable_areas.split.independent_checkpoint_cells+" independent-checkpoint")],
 ["Asset layer",F.assets?(F.assets.file+" ("+F.assets.status+", "+F.assets.assets+" feature(s))"):"none"],
 ["Checksum meaning","a SHA-256 shows the file is unaltered; it does not show the survey is accurate"]
 ].map(r=>"<div>"+esc(r[0])+"</div><div>"+esc(r[1])+"</div>").join("");

function statRow(label,s){return s?'<tr><td>'+label+'</td><td class="n">'+s.n+'</td><td class="n">'+f1(s.median_m,3)+'</td><td class="n">'+f1(s.nmad_m,3)+'</td><td class="n">'+f1(s.p95_abs_m,3)+'</td></tr>':'<tr><td>'+label+'</td><td colspan="4">unavailable</td></tr>';}
function intervalHTML(iv){const c=iv.coverage,a=iv.alignment,u=iv.uncertainty,id=iv.interval_id;
 const pct=x=>(100*x).toFixed(1)+"%";
 let h='<h2>Interval '+esc(iv.from_date)+' to '+esc(iv.to_date)+'</h2><div class="sub">'+esc(iv.method)+'</div>';
 h+='<div class="grid2" style="margin-top:10px"><div class="card"><h3 style="margin-top:0">Coverage and exclusions</h3><div class="kv">'+
  [["Compared cells",c.compared_cells+" of "+c.grid_cells+" ("+pct(c.compared_cells/c.grid_cells)+")"],
   ["Overlap of the two surveys",pct(c.overlap_fraction_of_union)+" of their union"],
   ["Observed only in the earlier survey",c.only_in_from+" cells"],["Observed only in the later survey",c.only_in_to+" cells"],
   ["Not observed (no data)",iv.cells.no_data+" cells; not assessed"],
   ["Below detection limit",iv.cells.below_detection_limit+" cells; this is not 'no change'"],
   ["Change detected",iv.cells.change_detected+" cells"],
   ["Significance withheld",iv.cells.significance_withheld+" cells"]].map(r=>"<div>"+r[0]+"</div><div>"+esc(r[1])+"</div>").join("")+'</div></div>';
 h+='<div class="card"><h3 style="margin-top:0">Detection limit</h3><div class="kv">'+
  [["Significance",u.significance],["Basis",u.source+(u.reason?" ("+u.reason+")":"")],["Formula",u.formula||"n/a"],
   ["LoD (95%)",u.lod_all_m!=null?f1(u.lod_all_m,3)+" m over all checkpoints":(u.lod_median_m!=null?"median "+f1(u.lod_median_m,3)+" m (varies per core point)":"unavailable")]]
   .map(r=>"<div>"+r[0]+"</div><div>"+esc(r[1])+"</div>").join("")+'</div>'+
  ((u.by_slope_class||[]).length?'<div class="scroll" style="margin-top:8px"><table><thead><tr><th>Slope class</th><th>Checkpoints</th><th>LoD m</th><th>Basis</th></tr></thead><tbody>'+
   u.by_slope_class.map(k=>'<tr><td>'+k.slope_deg[0]+' to '+k.slope_deg[1]+' deg</td><td class="n">'+k.checkpoints+'</td><td class="n">'+f1(k.lod_m,3)+'</td><td>'+esc(k.basis)+'</td></tr>').join("")+'</tbody></table></div>':"")+'</div></div>';
 h+='<h3>Alignment and stable-area residuals</h3><div class="sub">Method: '+esc(a.method)+(!a.applied?"; nothing applied":(a.coregistration?"; applied "+a.coregistration.implementation+" shift of east "+f1(a.coregistration.shift_east_m)+" m, north "+f1(a.coregistration.shift_north_m)+" m, up "+f1(a.coregistration.shift_up_m)+" m, fitted on alignment-control cells only, to "+a.coregistration.applied_to:"; applied vertical offset "+f1(a.applied_vertical_offset_m,3)+" m, estimated from alignment-control cells only"))+'. Horizontal alignment: '+esc(a.horizontal_alignment)+'.</div>'+
  '<div class="scroll" style="margin-top:6px"><table><thead><tr><th>Residuals (later minus earlier) on stable ground</th><th>Cells</th><th>Median m</th><th>Robust spread m</th><th>95% abs m</th></tr></thead><tbody>'+
  statRow("Alignment controls, before alignment",a.residual_before_control)+statRow("Independent checkpoints, before alignment",a.residual_before_checkpoints)+
  statRow("Alignment controls, after",a.residual_after_control)+statRow("Independent checkpoints, after (basis of the detection limit)",a.residual_after_checkpoints)+'</tbody></table></div>';
 h+='<h3>Map and candidates</h3><div class="grid2"><div><canvas id="cv_'+id+'"></canvas><div class="legend">'+
  '<span><span class="sw" style="background:var(--low)"></span>candidate: surface lowering</span><span><span class="sw" style="background:var(--gain)"></span>candidate: surface gain</span>'+
  '<span><span class="sw" style="background:#6a5a58"></span>faint tint: isolated cells over the limit, smaller than the minimum candidate size</span>'+
  '<span><span class="sw" style="background:#777"></span>shaded relief only: below detection limit (not "no change")</span><span><span class="sw" style="background:#101114"></span>not observed</span>'+
  '<span><span class="sw" style="background:var(--amber)"></span>selected candidate / asset line</span></div></div>'+
  '<div class="card" id="detail_'+id+'"><div class="sub">Select a candidate in the table or on the map.</div></div></div>';
 const shown=iv.candidates.slice(0,P.max_table);
 h+='<div class="sub" style="margin:10px 0 6px">'+iv.candidates.length+' candidate(s)'+(iv.candidates.length>shown.length?"; the "+shown.length+" largest are listed here, all are in findings.json":"")+'. Three separate fields: what was measured, what a reviewer decided, and what the customer\'s own rule says.</div>';
 h+='<div class="scroll"><table class="cands"><thead><tr><th>ID</th><th>Direction</th><th>Area m2</th><th>Mean m</th><th>Median m</th><th>Max abs m</th><th>LoD m</th><th>Nearest asset</th><th>History</th><th>Measurement state</th><th>Review state</th><th>Customer priority</th></tr></thead><tbody>'+
  shown.map(k=>{const as=k.asset;return '<tr class="cand" data-id="'+k.id+'" data-iv="'+id+'"><td class="mono" style="white-space:nowrap">'+k.id+'</td><td><span class="tag '+(k.direction==="surface_lowering"?"low":"gain")+'">'+DIR_TEXT[k.direction]+'</span></td>'+
   '<td class="n">'+f1(k.area_m2,0)+'</td><td class="n">'+f1(k.mean_change_m)+'</td><td class="n">'+f1(k.median_change_m)+'</td><td class="n">'+f1(k.max_abs_change_m)+'</td><td class="n">'+f1(k.mean_lod_m)+'</td>'+
   '<td>'+(as?esc(as.asset_id)+', '+f1(as.distance_m,0)+' m'+(as.asset_status==="synthetic"?' <span class="tag">synthetic asset</span>':''):"no asset layer")+'</td>'+
   '<td>'+esc(k.history?String(k.history.dominant).replace(/_/g," "):"single interval only")+'</td><td>'+STATE_TEXT[k.measurement_state]+'</td>'+
   '<td><select data-rv="'+k.id+'">'+["unreviewed","confirmed","rejected","needs_data"].map(s=>'<option'+(review[k.id].review_state===s?" selected":"")+'>'+s+'</option>').join("")+'</select></td>'+
   '<td>'+esc(k.customer_priority.label.replace(/_/g," "))+'<div class="sub">'+esc(k.customer_priority.source)+'</div></td></tr>';}).join("")+'</tbody></table></div>';
 if(iv.sensitivity&&iv.sensitivity.length){h+='<h3>Sensitivity to processing choices</h3><div class="sub">How the candidate count moves if the detection limit or the minimum candidate size were different. The run used multiplier 1.0 and min cells '+iv.parameters.min_cells+'.</div><div class="scroll" style="margin-top:6px"><table><thead><tr><th>LoD multiplier</th><th>Min cells</th><th>Candidates</th><th>Candidate area m2</th><th>Detected cells</th></tr></thead><tbody>'+
  iv.sensitivity.map(s=>'<tr><td class="n">'+s.lod_multiplier+'</td><td class="n">'+s.min_cells+'</td><td class="n">'+s.candidates+'</td><td class="n">'+f1(s.candidate_area_m2,0)+'</td><td class="n">'+s.detected_cells+'</td></tr>').join("")+'</tbody></table></div>';}
 return h;}
$("intervals").innerHTML=F.intervals.map(intervalHTML).join("");

if(F.history){const H=F.history;const DEF={insufficient_evidence:"at least one interval has no data or withheld significance here; nothing was filled in",no_candidate_in_any_interval:"no candidate in any interval: below the detection limit, or isolated detections smaller than the minimum candidate size; this is not 'stable'",single_interval_change:"change detected in exactly one interval",successive_change:"change of the same direction detected in two or more intervals",reversal:"change detected in opposite directions in different intervals"};
 $("history").innerHTML='<h2>History across dates</h2><div class="sub">'+esc(H.note)+'. With '+F.surveys.length+' dates there are '+F.intervals.length+' intervals: enough to see repetition or reversal, not enough to estimate acceleration or predict anything.</div><div class="scroll" style="margin-top:8px"><table><thead><tr><th>Class</th><th>Cells</th><th>Area m2</th><th>Meaning</th></tr></thead><tbody>'+
 Object.keys(H.classes).map(k=>'<tr><td>'+k.replace(/_/g," ")+'</td><td class="n">'+H.classes[k].cells+'</td><td class="n">'+f1(H.classes[k].area_m2,0)+'</td><td>'+DEF[k]+'</td></tr>').join("")+'</tbody></table></div>'+
 (H.candidate_links.length?'<h3>Candidates sharing ground across intervals</h3><div class="scroll"><table><thead><tr><th>Earlier</th><th>Later</th><th>Shared cells</th><th>Relation</th></tr></thead><tbody>'+H.candidate_links.slice(0,60).map(l=>'<tr><td class="mono">'+l.earlier+'</td><td class="mono">'+l.later+'</td><td class="n">'+l.shared_cells+'</td><td>'+l.relation.replace(/_/g," ")+'</td></tr>').join("")+'</tbody></table></div>':'');}
$("disc").innerHTML=F.disclaimers.map(d=>"<li>"+esc(d)+"</li>").join("");
$("foot").textContent="SWORT Terrain Watch is a provisional name. Public repository, Apache-2.0 licensed; third-party data keep their own licences (see Provenance).";

// ---- maps ----
const sel={};const imgs={};
function toPx(iv,x,y,cv){const s=P.stride*G.cell_m;return [(x-G.x0)/s*(cv.width/imgs[iv].naturalWidth),(G.y0-y)/s*(cv.height/imgs[iv].naturalHeight)];}
function draw(iv){const cv=$("cv_"+iv),im=imgs[iv];if(!im.complete)return;cv.width=im.naturalWidth;cv.height=im.naturalHeight;const cx=cv.getContext("2d");cx.drawImage(im,0,0);
 const I=F.intervals.find(i=>i.interval_id===iv);
 (F.assets_geometry||[]).forEach(g=>{const lines=g.type==="LineString"?[g.coordinates]:g.type==="MultiLineString"?g.coordinates:g.type==="Polygon"?g.coordinates:[];
  cx.strokeStyle="#d4a53c";cx.lineWidth=2;cx.setLineDash([6,4]);lines.forEach(L=>{cx.beginPath();L.forEach((p,i)=>{const q=toPx(iv,p[0],p[1],cv);i?cx.lineTo(q[0],q[1]):cx.moveTo(q[0],q[1]);});cx.stroke();});cx.setLineDash([]);
  if(g.type==="Point"){const q=toPx(iv,g.coordinates[0],g.coordinates[1],cv);cx.fillStyle="#d4a53c";cx.beginPath();cx.arc(q[0],q[1],5,0,7);cx.fill();}});
 I.candidates.slice(0,P.max_table).forEach(k=>{const a=toPx(iv,k.bbox.xmin,k.bbox.ymax,cv),b=toPx(iv,k.bbox.xmax,k.bbox.ymin,cv);const on=sel[iv]===k.id;
  cx.strokeStyle=on?"#d4a53c":"#ffffff66";cx.lineWidth=on?3:1;const w=Math.max(6,b[0]-a[0]),h=Math.max(6,b[1]-a[1]);cx.strokeRect(a[0]-(w-(b[0]-a[0]))/2,a[1]-(h-(b[1]-a[1]))/2,w,h);});}
function profileSVG(id){const p=P.profiles[id];if(!p)return '<div class="sub">Cross-section not embedded for this candidate (only the largest are); see the arrays written by the run.</div>';
 const zs=p.z_from.concat(p.z_to).filter(v=>v!=null);if(!zs.length)return '<div class="sub">No elevations along this section.</div>';
 const W=560,Hh=190,pad=60,x0=p.x[0],x1=p.x[p.x.length-1],z0=Math.min(...zs),z1=Math.max(...zs),zr=(z1-z0)||1;
 const X=x=>pad+(x-x0)/((x1-x0)||1)*(W-pad-8),Y=z=>Hh-22-(z-z0)/zr*(Hh-34);
 const path=a=>{let d="",pen=false;a.forEach((z,i)=>{if(z==null){pen=false;return;}d+=(pen?"L":"M")+X(p.x[i]).toFixed(1)+","+Y(z).toFixed(1);pen=true;});return d;};
 let gaps="";p.state.forEach((s,i)=>{if(s===0)gaps+='<rect x="'+(X(p.x[i])-1.5)+'" y="8" width="3" height="'+(Hh-30)+'" fill="#2a2d33"/>';});
 return '<svg viewBox="0 0 '+W+' '+Hh+'" role="img" aria-label="Before and after cross-section">'+gaps+
  '<path d="'+path(p.z_from)+'" fill="none" stroke="#e8eaed" stroke-width="1.6"/><path d="'+path(p.z_to)+'" fill="none" stroke="#d4a53c" stroke-width="1.6" stroke-dasharray="5 3"/>'+
  '<text x="'+pad+'" y="'+(Hh-6)+'" fill="#9aa1a9" font-size="10" font-family="monospace">west to east at northing '+p.y+', '+(x1-x0).toFixed(0)+' m long</text>'+
  '<text x="4" y="14" fill="#9aa1a9" font-size="10" font-family="monospace">'+z1.toFixed(1)+' m</text><text x="4" y="'+(Hh-24)+'" fill="#9aa1a9" font-size="10" font-family="monospace">'+z0.toFixed(1)+' m</text></svg>'+
  '<div class="legend"><span><span class="sw" style="background:#e8eaed"></span>earlier survey (solid)</span><span><span class="sw" style="background:#d4a53c"></span>later survey (dashed)</span><span><span class="sw" style="background:#2a2d33"></span>not observed</span></div>';}
function select(iv,id){sel[iv]=id;draw(iv);document.querySelectorAll('tr.cand[data-iv="'+iv+'"]').forEach(r=>r.classList.toggle("sel",r.dataset.id===id));
 const I=F.intervals.find(i=>i.interval_id===iv),k=I.candidates.find(c=>c.id===id);if(!k)return;const as=k.asset;
 $("detail_"+iv).innerHTML='<h3 style="margin-top:0"><span class="mono">'+k.id+'</span> <span class="tag '+(k.direction==="surface_lowering"?"low":"gain")+'">'+DIR_TEXT[k.direction]+'</span></h3>'+
  '<div class="kv">'+[["Measurement state",STATE_TEXT[k.measurement_state]],["Mean / median / max",f1(k.mean_change_m)+" / "+f1(k.median_change_m)+" / "+f1(k.max_abs_change_m)+" m"],["Detection limit here",f1(k.mean_lod_m)+" m"],
   ["Area",f1(k.area_m2,0)+" m2 ("+k.n_cells+" cells)"],["Centre",f1(k.centroid.x,1)+", "+f1(k.centroid.y,1)+" ("+F.project.crs+")"],
   ["Net volume",k.net_volume_m3!=null?f1(k.net_volume_m3,0)+" m3, bound +/- "+f1(k.volume_bound_m3,0)+" m3 (indicative)":"not reported for this backend"],
   ["Nearest asset",as?(as.asset_id+" at "+f1(as.distance_m,0)+" m (resolution "+as.distance_resolution_m+" m); source "+as.asset_source+", "+as.asset_status):"no asset layer"],
   ["Asset meaning",as?as.meaning:"n/a"],["History",k.history?JSON.stringify(k.history.fractions).replace(/[{}"]/g,"").replace(/_/g," "):"single interval only"],
   ["Customer priority",k.customer_priority.label.replace(/_/g," ")+" ("+k.customer_priority.source+")"]].map(r=>"<div>"+r[0]+"</div><div>"+esc(r[1])+"</div>").join("")+'</div>'+
  '<h3>Before / after cross-section</h3>'+profileSVG(id)+'<h3>Measurement limitations</h3><ul>'+k.limitations.map(l=>"<li>"+esc(l)+"</li>").join("")+'</ul>'+
  '<h3>Reviewer note</h3><textarea data-note="'+k.id+'" placeholder="What you checked and why you decided">'+esc(review[k.id].note)+'</textarea>';
 const ta=document.querySelector('textarea[data-note="'+k.id+'"]');ta.oninput=()=>{review[k.id].note=ta.value;};}
F.intervals.forEach(iv=>{const id=iv.interval_id,im=new Image();imgs[id]=im;im.onload=()=>draw(id);im.src="data:image/png;base64,"+P.maps[id];
 $("cv_"+id).addEventListener("click",e=>{const cv=e.currentTarget,r=cv.getBoundingClientRect(),px=(e.clientX-r.left)/r.width*cv.width,py=(e.clientY-r.top)/r.height*cv.height;
  let best=null,bd=1e18;iv.candidates.slice(0,P.max_table).forEach(k=>{const q=toPx(id,k.centroid.x,k.centroid.y,cv),d=Math.hypot(q[0]-px,q[1]-py);if(d<bd){bd=d;best=k;}});if(best)select(id,best.id);});});
document.addEventListener("click",e=>{const tr=e.target.closest("tr.cand");if(tr&&e.target.tagName!=="SELECT"&&e.target.tagName!=="OPTION")select(tr.dataset.iv,tr.dataset.id);});
document.addEventListener("change",e=>{const id=e.target.dataset&&e.target.dataset.rv;if(id)review[id].review_state=e.target.value;});
$("dl").onclick=()=>{const now=new Date().toISOString().slice(0,19)+"Z";const out={schema:"swort.terrain_review/1",project_id:F.project.project_id,candidates:{}};
 Object.keys(review).forEach(id=>{out.candidates[id]={review_state:review[id].review_state,note:review[id].note,reviewer:null,reviewed_at:review[id].review_state==="unreviewed"?null:now};});
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,2)],{type:"application/json"}));a.download="review.json";a.click();
 $("dlnote").textContent="saved "+Object.values(review).filter(r=>r.review_state!=="unreviewed").length+" decision(s)";};
F.intervals.forEach(iv=>{if(iv.candidates.length)select(iv.interval_id,iv.candidates[0].id);});
</script></body></html>
"""
