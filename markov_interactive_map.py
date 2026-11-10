"""Build a standalone, interactive 7-day step Markov forecast map.

Only the seven-day training matrix is used. P7, P7^2 and P7^3 correspond
to day 7, day 14 and day 21. No scipy/pandas dependencies.

Run from Kuroshio_Python_Files:
    python ivy_model/markov_interactive_map.py --model-dir <06-7d> --results-dir <07-7d>

Creates ivy_model/interactive_markov_map.html.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def read_matrix(path: Path):
    with path.open('r', encoding='utf-8-sig', newline='') as handle:
        reader = csv.reader(handle)
        header = next(reader)
        destinations = header[1:]
        values = {}
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f'Unexpected number of CSV columns in {path}: {row[0]}')
            values[row[0]] = [None if v.strip().lower() in ('', 'nan') else float(v) for v in row[1:]]
    return destinations, values


def build_payload(model_dir: Path, results_dir: Path, resolution: str, threshold: int) -> dict:
    label = f'{resolution}deg'
    geo_path = model_dir / f'water_states_{label}.geojson'
    support_path = model_dir / f'endpoint_water_state_support_train_{label}.csv'
    matrix_path = results_dir / f'endpoint_transition_matrix_train_{label}.csv'
    counts_path = results_dir / f'endpoint_transition_counts_train_{label}.csv'
    for path in (geo_path, support_path, matrix_path, counts_path):
        if not path.is_file():
            raise FileNotFoundError(f'Missing required input: {path}')
    features = json.loads(geo_path.read_text(encoding='utf-8-sig'))['features']
    states = [f['properties']['state_id'] for f in features]
    state_set = set(states)
    if len(states) != len(state_set):
        raise ValueError(f'Duplicate water state in {geo_path}')
    support = {r['state_id']: r for r in load_csv(support_path)}
    columns, raw = read_matrix(matrix_path)
    count_columns, count_raw = read_matrix(counts_path)
    if columns != count_columns:
        raise ValueError(f'Counts and probabilities columns do not match: {label}')
    if len(columns) != len(set(columns)):
        raise ValueError(f'Duplicate destination columns: {matrix_path}')
    out_cols = [c for c in columns if c.startswith('OUT_AT_DAY')]
    if out_cols != ['OUT_AT_DAY7'] or 'UNRESOLVED' not in columns:
        raise ValueError(f'Expected OUT_AT_DAY7 and UNRESOLVED in {matrix_path}; got {out_cols}')
    unexpected = set(columns) - state_set - {'OUT_AT_DAY7', 'UNRESOLVED'}
    if unexpected:
        raise ValueError(f'Unknown destination states: {sorted(unexpected)[:5]}')
    transition = {}
    for state in states:
        if state not in support or state not in raw or state not in count_raw:
            raise ValueError(f'Missing support or transition matrix row for {state}')
        n = int(float(support[state].get('train_valid_drifters', 0) or 0))
        row = raw[state]
        if all(v is None for v in row) or n < threshold:
            continue
        if any(v is None or not math.isfinite(v) or v < -1e-12 for v in row):
            raise ValueError(f'Invalid P7 transition row: {state}')
        if abs(sum(row)-1) > 1e-7:
            raise ValueError(f'P7 row sum is not 1 for {state}: {sum(row)}')
        transition[state] = {dest: max(0, v) for dest, v in zip(columns, row) if v > 0}

    # Missing intermediate rows are treated as unknown at the NEXT step.
    # Both special states are absorbing and are not redrawn over the water grid.
    sinks = {'OUT_AT_DAY7', 'UNRESOLVED'}
    def advance(distribution: dict[str, float]) -> dict[str, float]:
        next_dist = {}
        for state, mass in distribution.items():
            if state in sinks:
                next_dist[state] = next_dist.get(state, 0.) + mass
            elif state in transition:
                for destination, probability in transition[state].items():
                    next_dist[destination] = next_dist.get(destination, 0.) + mass * probability
            else:
                next_dist['UNRESOLVED'] = next_dist.get('UNRESOLVED', 0.) + mass
        if abs(sum(next_dist.values()) - sum(distribution.values())) > 1e-7:
            raise ValueError('Probability mass not conserved in Markov iteration')
        return next_dist

    models = {str(day): {} for day in (7, 14, 21)}
    for origin in transition:
        d = {origin: 1.}
        for step, day in enumerate((7, 14, 21), 1):
            d = advance(d)
            models[str(day)][origin] = {
                'probabilities': {k: v for k,v in d.items() if v > 1e-14},
                'counts': ({dest:int(round(val)) for dest,val in zip(columns,count_raw[origin])
                            if val is not None and val>0} if day==7 else {})
            }

    support_simple = {s: {
        'drifters': int(float(support[s].get('train_valid_drifters', 0) or 0)),
        'segments': int(float(support[s].get('train_valid_segments', 0) or 0)),
    } for s in states}
    return {day: {
        'features': features, 'states': states, 'rows': rows,
        'support': support_simple, 'outcomes': columns,
    } for day, rows in models.items()}


def script_safe(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="UTF-8" /><meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Kuroshio · Markov Transition Map</title>
<style>
:root {font-family:Inter,Segoe UI,Arial,sans-serif;color:#17394c;background:#f5f8fa}
* {box-sizing:border-box} body{margin:0} main{max-width:1340px;margin:0 auto;padding:24px 22px 38px}
h1{margin:0 0 6px;font-size:27px} .sub{margin:0 0 20px;color:#587080;line-height:1.5}
.panel{background:white;border:1px solid #dce5eb;border-radius:14px;box-shadow:0 2px 15px #193b4b09;padding:16px}
.map-wrap{position:relative;overflow:auto} svg{display:block;width:100%;min-width:650px;height:auto;touch-action:manipulation}
.water{cursor:pointer;stroke:#a7b6c0;stroke-width:.65;vector-effect:non-scaling-stroke;transition:fill .2s}
.water:hover{stroke:#b34820;stroke-width:2.2}.water.chosen{stroke:#b34820;stroke-width:2.7}
.land{fill:#d9d5cc;stroke:#948f87;stroke-width:.55;pointer-events:none;vector-effect:non-scaling-stroke}
.dest-label{font-size:9px;font-weight:700;fill:#17394c;pointer-events:none;text-anchor:middle;dominant-baseline:middle;paint-order:stroke;stroke:white;stroke-width:2.5;stroke-linejoin:round}
.grid-guide{stroke:#e1e8ec;stroke-width:.5;pointer-events:none}.axis{font-size:13px;fill:#425d6d}
.controls{display:flex;align-items:center;justify-content:center;gap:12px;padding-top:16px;flex-wrap:wrap}
.toggle{border:1px solid #b7c7d0;background:white;border-radius:9px;padding:10px 21px;font-size:15px;color:#17394c;cursor:pointer}
.toggle.active{background:#102e79;color:white;border-color:#102e79}
.legend{display:flex;gap:13px;align-items:center;flex-wrap:wrap;margin-top:8px;color:#4e6372;font-size:13px}
.gradient{width:180px;height:11px;border-radius:4px;background:linear-gradient(90deg,#eef3ff,#a7c1f1,#3865bc,#081f5b)}
.swatch{width:15px;height:15px;display:inline-block;border:1px solid #c5d0d6;vertical-align:-2px;margin-right:5px}
.info{display:grid;grid-template-columns:1fr 1.35fr;gap:15px;margin-top:16px}.info h2{font-size:18px;margin:0 0 12px}
.kpi{line-height:1.75;font-size:14px}.kpi strong{font-size:16px} .muted{color:#687f8c}
.table-scroll{max-height:370px;overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px;text-align:left}
th,td{padding:8px;border-bottom:1px solid #eaf0f3}th{position:sticky;top:0;background:white} td.num{text-align:right;font-variant-numeric:tabular-nums}
.projection-note{margin:12px auto 10px;padding:9px 14px;text-align:center;font-size:14px;font-weight:700;color:#102e79;background:#eef3ff;border:1px solid #d1def9;border-radius:8px;max-width:520px}
.note{font-size:12px;color:#5d7280;margin:12px 0 0;line-height:1.55}
#hover{position:absolute;left:14px;top:12px;background:#fffffff2;padding:7px 10px;border:1px solid #ced9df;border-radius:7px;font-size:12px;pointer-events:none;max-width:260px}
@media(max-width:750px){.info{grid-template-columns:1fr}main{padding:15px 10px}h1{font-size:22px}}
</style></head><body><main>
<h1>Kuroshio · Markov Transition Map</h1>
<p class="sub">Choose P₇, P₇² or P₇³, then click an origin grid. All predictions are computed using only the seven-day transition matrix.</p>
<section class="panel"><div class="map-wrap"><div id="hover">Click a water grid to begin</div><svg id="map" viewBox="-65 -31 1052 497" role="img" aria-label="Interactive Kuroshio grid map"></svg></div>
<div class="controls"><strong>Markov iteration:</strong><button id="seven" class="toggle" type="button">P₇ · 7 days</button><button id="fourteen" class="toggle" type="button">P₇² · 14 days</button><button id="twentyeight" class="toggle" type="button">P₇³ · 21 days</button></div>
<div class="controls"><strong>Grid resolution:</strong><button id="one" class="toggle" type="button">1° × 1°</button><button id="two" class="toggle" type="button">2° × 2°</button></div>
<p id="projection-note" class="projection-note" aria-live="polite"></p>
<div class="legend"><span><i class="swatch" style="background:#fff"></i>0% / no destination probability</span><span><i class="swatch" style="background:#e5e9ec"></i>Insufficient origin data</span><span><i class="swatch" style="background:#d9d5cc"></i>Land</span><div class="gradient"></div><span>Low → High probability (0–100%)</span><span><i class="swatch" style="background:#fff;border:2px solid #b34820"></i>Selected origin</span></div>
</section>
<div class="info"><section class="panel"><h2>Selected origin</h2><div id="summary" class="kpi muted">Choose a water grid on the map.</div></section>
<section class="panel"><h2>Destination report</h2><div class="table-scroll"><table><thead><tr><th>Destination</th><th style="text-align:right">Probability</th><th style="text-align:right">Observed pairs (P₇ only)</th></tr></thead><tbody id="results"><tr><td colspan="3">No origin selected</td></tr></tbody></table></div></section></div>
<p class="note">Markov forecast based ONLY on the empirical seven-day P₇ matrix. P₇² and P₇³ are calculated by consecutive matrix multiplication (14 and 21 days). OUT_AT_DAY7 is treated as an absorbing out-of-domain state and UNRESOLVED as an absorbing unknown state. When an intermediate water grid has no fitted transition row, its mass becomes UNRESOLVED at the next step. This is a modelling convention, not observed drifter movement. Grey origins have insufficient training support. The forecast assumes first-order, time-homogeneous transitions; it has not been independently validated against observed 14-/21-day endpoints.</p>
</main><script>
const DATA = __PAYLOAD__;
const MAP=document.getElementById('map'), HOVER=document.getElementById('hover');
let resolution='2', days='7', selected=null;
const NS='http://www.w3.org/2000/svg', W=960,H=432;
function elem(tag,attrs={},text=null){const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);if(text!==null)el.textContent=text;return el;}
function xy(c){return [(c[0]-124)*40,(36-c[1])*48]}
function polyPath(rings){return rings.map(ring=>ring.map((p,i)=>{const [x,y]=xy(p);return (i?'L':'M')+x.toFixed(2)+','+y.toFixed(2)}).join(' ')+' Z').join(' ')}
function geomPath(g){if(!g)return '';if(g.type==='Polygon')return polyPath(g.coordinates);if(g.type==='MultiPolygon')return g.coordinates.map(polyPath).join(' ');if(g.type==='GeometryCollection')return g.geometries.map(geomPath).join(' ');return ''}
function insideRing(point,ring){
 let inside=false;
 for(let i=0,j=ring.length-1;i<ring.length;j=i++){
  const a=ring[i],b=ring[j];
  if(((a[1]>point[1])!==(b[1]>point[1])) &&
     point[0]<(b[0]-a[0])*(point[1]-a[1])/(b[1]-a[1])+a[0])inside=!inside;
 }
 return inside;
}
function insideWater(point,g){
 if(!g)return false;
 const polygons=g.type==='Polygon'?[g.coordinates]:g.type==='MultiPolygon'?g.coordinates:[];
 return polygons.some(rings=>rings.length&&insideRing(point,rings[0])&&
  !rings.slice(1).some(hole=>insideRing(point,hole)));
}
function centerOf(g,props){
 const match=String(props.cell_id||'').match(/^g(1|2)_r(\d+)_c(\d+)$/);
 if(match){
   const step=Number(match[1]),row=Number(match[2]),col=Number(match[3]);
   const west=124+col*step,east=Math.min(148,west+step);
   const south=27+row*step,north=Math.min(36,south+step);
   // Separate water components within the same cell must not share a label location.
   if(Number(props.components_in_cell||1)===1){
     const midpoint=[(west+east)/2,(south+north)/2];
     // Avoid labels on land or in the wrong disconnected water component.
     if(insideWater(midpoint,g))return xy(midpoint);
   }
 }
 const lon=Number(props.representative_lon),lat=Number(props.representative_lat);
 if(Number.isFinite(lon)&&Number.isFinite(lat))return xy([lon,lat]);
 const ring=g.type==='Polygon'?g.coordinates[0]:g.type==='MultiPolygon'?g.coordinates[0][0]:[];
 const avg=ring.reduce((a,p)=>[a[0]+p[0],a[1]+p[1]],[0,0]);
 return ring.length?xy(avg.map(v=>v/ring.length)):[0,0];
}
function mix(a,b,t){return a.map((v,i)=>Math.round(v*(1-t)+b[i]*t))}
function hex(rgb){return '#'+rgb.map(v=>v.toString(16).padStart(2,'0')).join('')}
const stops=[[238,243,255],[167,193,241],[56,101,188],[8,31,91]];
function color(p){if(!p)return '#ffffff';const q=Math.max(0,Math.min(1,p))*3;const i=Math.min(2,Math.floor(q));return hex(mix(stops[i],stops[i+1],q-i));}
function text(id,text){document.getElementById(id).textContent=text}
function displayState(id){
 // Keep the original state ID internally; only change its display label.
 const m=String(id).match(/^g([12])_r(\d+)_c(\d+)_w(\d+)$/);
 if(!m)return id;
 const step=Number(m[1]), row=Number(m[2]), col=Number(m[3]);
 const west=124+col*step, east=Math.min(148,west+step);
 const south=27+row*step, north=Math.min(36,south+step);
 const cellKey=`g${m[1]}_r${m[2]}_c${m[3]}_`;
 const d=DATA.models[days].grids[resolution];
 const componentCount=d.features.filter(f=>String(f.properties.state_id).startsWith(cellKey)).length;
 const area=componentCount>1?` · Water area ${Number(m[4])}`:'';
 return `${west}–${east}°E, ${south}–${north}°N${area}`;
}
function draw(){const d=DATA.models[days].grids[resolution];MAP.replaceChildren();
 for(let lon=124;lon<=148;lon+=(resolution==='1'?1:2))MAP.append(elem('line',{x1:(lon-124)*40,y1:0,x2:(lon-124)*40,y2:H,class:'grid-guide'}));
 for(let lat=27;lat<=36;lat+=(resolution==='1'?1:2))MAP.append(elem('line',{x1:0,y1:(36-lat)*48,x2:W,y2:(36-lat)*48,class:'grid-guide'}));
 const results=selected&&d.rows[selected];const available=!!results;
 for(const f of d.features){const id=f.properties.state_id, supported=Object.hasOwn(d.rows,id), p=available?(results.probabilities[id]||0):0;
 const fill=available?color(p):(supported?'#fff':'#e5e9ec');
 const path=elem('path',{d:geomPath(f.geometry),fill,class:'water'+(id===selected?' chosen':''),'fill-rule':'evenodd','data-id':id});
 path.addEventListener('click',()=>{selected=id;draw()});
 path.addEventListener('mouseenter',()=>{const s=d.support[id];HOVER.textContent=`${displayState(id)} · ${s.drifters} drifters / ${s.segments} training pairs`+(supported?'':' · INSUFFICIENT DATA')});
 path.addEventListener('mouseleave',()=>{HOVER.textContent=selected?`Selected: ${displayState(selected)}`:'Click a water grid to begin'});
 MAP.append(path);
 }
 for(const f of DATA.land){const path=geomPath(f.geometry);if(path)MAP.append(elem('path',{d:path,class:'land','fill-rule':'evenodd'}));}
 if(available){for(const f of d.features){const id=f.properties.state_id,p=results.probabilities[id]||0;if(p<=0)continue;
 const [x,y]=centerOf(f.geometry,f.properties);
 // Only label small areas if their probability matters; detailed values always appear in the report.
 // Every positively coloured water state must have a probability label.
 // Tiny probabilities are shown as <0.01% rather than silently omitted.
 if(p>0){
   const isObserved=days==='7';
   const percent=p*100;
   const probabilityLabel=percent<0.01?'<0.01%':`${percent.toFixed(percent<1?2:1)}%`;
   const g=elem('text',{x,y:isObserved?y-6:y,class:'dest-label','text-anchor':'middle','dominant-baseline':'middle'});
   g.append(elem('tspan',{x,dy:0},probabilityLabel));
   if(isObserved){const count=results.counts[id]||0;g.append(elem('tspan',{x,dy:12},`n=${count}`));}
   MAP.append(g);
 }
 }}
 for(const [lon,lat] of [[124,27],[130,27],[136,27],[142,27],[148,27]]){const [x]=xy([lon,27]);MAP.append(elem('text',{x,y:454,'text-anchor':'middle',class:'axis'},lon+'°E'))}
 for(const lat of [27,30,33,36]){const [,y]=xy([124,lat]);MAP.append(elem('text',{x:-8,y:y+4,'text-anchor':'end',class:'axis'},lat+'°N'))}
 document.getElementById('seven').classList.toggle('active',days==='7');document.getElementById('fourteen').classList.toggle('active',days==='14');document.getElementById('twentyeight').classList.toggle('active',days==='21');
 document.getElementById('one').classList.toggle('active',resolution==='1');document.getElementById('two').classList.toggle('active',resolution==='2');
 document.getElementById('projection-note').textContent=days==='7'?'P₇ — observed seven-day training samples (n shown on the map).':'Model projection — no additional observed samples';
 report();}
function report(){const d=DATA.models[days].grids[resolution], tbody=document.getElementById('results'), summary=document.getElementById('summary');tbody.replaceChildren();
 if(!selected){summary.textContent='Choose a water grid. Light grey = insufficient training support.';addRow('No origin selected','','');return}
 const s=d.support[selected],row=d.rows[selected];
 if(!row){summary.replaceChildren();let b=document.createElement('b');b.textContent='Insufficient data';summary.append(b,document.createElement('br'),document.createTextNode(`Grid: ${displayState(selected)}`),document.createElement('br'),document.createTextNode(`${s.drifters} distinct training drifters; ${s.segments} valid seven-day training pairs. Minimum ${DATA.models[days].threshold} distinct drifters required for an origin row.`));addRow('No reliable probability estimate','','');return}
 const outside=row.probabilities['OUT_AT_DAY7']||0,unknown=row.probabilities['UNRESOLVED']||0;
 summary.replaceChildren();let b=document.createElement('b');b.textContent=displayState(selected);summary.append(b,document.createElement('br'),document.createTextNode(`${s.drifters} source drifters · ${s.segments} seven-day training pairs (P₇ base)`),document.createElement('br'),document.createTextNode(`Inside R after ${days} days: ${((1-outside-unknown)*100).toFixed(1)}%`),document.createElement('br'),document.createTextNode(`OUT after ${days} days: ${(outside*100).toFixed(1)}%`),document.createElement('br'),document.createTextNode(`UNRESOLVED: ${(unknown*100).toFixed(1)}%`));
 const entries=Object.entries(row.probabilities).filter(([,p])=>p>0).sort((a,b)=>b[1]-a[1]);
 if(!entries.length){addRow('No positive destinations','','');return}for(const [id,p] of entries)addRow(displayState(id),(p*100).toFixed(p<.01?2:1)+'%',days==='7'?String(row.counts[id]||0):'—');}
function addRow(dest,p,n){const tr=document.createElement('tr');for(const [val,isnum] of [[dest,false],[p,true],[n,true]]){const td=document.createElement('td');td.textContent=val;if(isnum)td.className='num';tr.append(td)}document.getElementById('results').append(tr)}
function switchTo(value){resolution=value;selected=null;HOVER.textContent='Click a water grid to begin';draw()}
function switchDays(value){days=value;selected=null;HOVER.textContent='Click a water grid to begin';draw()}
document.getElementById('seven').addEventListener('click',()=>switchDays('7'));
document.getElementById('fourteen').addEventListener('click',()=>switchDays('14'));
document.getElementById('twentyeight').addEventListener('click',()=>switchDays('21'));
document.getElementById('one').addEventListener('click',()=>switchTo('1'));
document.getElementById('two').addEventListener('click',()=>switchTo('2'));
draw();
</script></body></html>'''

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-dir', type=Path, required=True, help='7d 06 endpoint check output folder (GeoJSON + training support)')
    parser.add_argument('--results-dir', type=Path, required=True, help='7d 07 baseline output folder (training matrices)')
    parser.add_argument('--land', type=Path, default=PROJECT/'assets'/'kuroshio_land_10m.geojson')
    parser.add_argument('--output', type=Path, default=BASE/'interactive_markov_map.html')
    args = parser.parse_args()
    for p in (args.model_dir, args.results_dir, args.land):
        if not p.exists():
            parser.error(f'Input not found: {p}')
    summary_path = args.results_dir / 'endpoint_model_summary.json'
    if not summary_path.is_file():
        parser.error(f'Missing baseline summary: {summary_path}')
    summary = json.loads(summary_path.read_text(encoding='utf-8-sig'))
    threshold = int(summary['support_threshold'])
    print(f'P7 minimum training drifters: {threshold}')
    land = json.loads(args.land.read_text(encoding='utf-8-sig'))['features']
    grid_sets = {res: build_payload(args.model_dir,args.results_dir,res,threshold) for res in ('1','2')}
    models = {day: {'grids': {res: grid_sets[res][day] for res in ('1','2')}, 'threshold': threshold} for day in ('7','14','21')}
    for res in ('1', '2'):
        n = len(grid_sets[res]['7']['rows'])
        print(f'{res} degree grid: {n} origins with valid fitted P7 rows; produced P7, P7^2, P7^3')
    payload = {'land': land, 'models': models}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(HTML.replace('__PAYLOAD__',script_safe(payload)),encoding='utf-8')
    print('Created standalone Markov map:',args.output.resolve())
    print('Open the HTML in a browser; no web server required.')


if __name__ == '__main__':
    main()
