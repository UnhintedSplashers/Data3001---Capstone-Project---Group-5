"""Build a standalone interactive 7-/14-/28-day endpoint map from Kyle's 06/07 outputs.

Run from Kuroshio_Python_Files, supplying the three horizons' output folders:
    python ivy_model/interactive_map.py --model-dir-7 <06-7d> --results-dir-7 <07-7d> --model-dir-14 <06-14d> --results-dir-14 <07-14d> --model-dir-28 <06-28d> --results-dir-28 <07-28d>

Creates ivy_model/interactive_endpoint_map.html. Python standard library only.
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


def build_payload(model_dir: Path, results_dir: Path, resolution: str, support_threshold: int) -> dict:
    label = f'{resolution}deg'
    geo_path = model_dir / f'water_states_{label}.geojson'
    support_path = model_dir / f'endpoint_water_state_support_train_{label}.csv'
    counts_path = results_dir / f'endpoint_transition_counts_train_{label}.csv'
    matrix_path = results_dir / f'endpoint_transition_matrix_train_{label}.csv'
    for path in (geo_path, support_path, counts_path, matrix_path):
        if not path.is_file():
            raise FileNotFoundError(f'Missing expected Kyle 06/07 output: {path}')
    features = json.loads(geo_path.read_text(encoding='utf-8-sig'))['features']
    states = [feature['properties']['state_id'] for feature in features]
    support = {row['state_id']: row for row in load_csv(support_path)}
    prob_cols, prob_rows = read_matrix(matrix_path)
    count_cols, count_rows = read_matrix(counts_path)
    if prob_cols != count_cols:
        raise ValueError(f'Counts and probabilities have mismatched columns for {label}')
    for state in states:
        if state not in prob_rows or state not in count_rows or state not in support:
            raise ValueError(f'Missing model entry for {state} in {label}')
    # Use the fixed P7 drifter threshold for every horizon.
    # A P14 origin must STILL have an actual fitted probability row to be selectable.
    model_rows = {}
    for state in states:
        row = prob_rows[state]
        if all(value is None for value in row):
            continue
        n_drifters = int(float(support[state].get('train_valid_drifters', 0) or 0))
        if n_drifters < support_threshold:
            continue
        if any(value is None or not math.isfinite(value) or value < 0 for value in row):
            raise ValueError(f'Partially missing or invalid probability row: {state}')
        if abs(sum(row)-1) > 1e-7:
            raise ValueError(f'Probability row does not sum to 1: {state}')
        model_rows[state] = {
            'probabilities': {dest: val for dest, val in zip(prob_cols, row) if val > 0},
            'counts': {dest: int(round(val)) for dest, val in zip(count_cols, count_rows[state]) if val is not None and val > 0},
        }
    return {
        'features': features,
        'states': states,
        'rows': model_rows,
        'support': {state: {
            'drifters': int(float(support[state].get('train_valid_drifters', 0) or 0)),
            'segments': int(float(support[state].get('train_valid_segments', 0) or 0)),
        } for state in states},
        'outcomes': prob_cols,
    }


def script_safe(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="UTF-8" /><meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Kuroshio · Endpoint Probability Map</title>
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
.toggle.active{background:#17394c;color:white;border-color:#17394c}
.legend{display:flex;gap:13px;align-items:center;flex-wrap:wrap;margin-top:8px;color:#4e6372;font-size:13px}
.gradient{width:180px;height:11px;border-radius:4px;background:linear-gradient(90deg,#edf5f8,#78bac4,#197b8e,#123d5b)}
.swatch{width:15px;height:15px;display:inline-block;border:1px solid #c5d0d6;vertical-align:-2px;margin-right:5px}
.info{display:grid;grid-template-columns:1fr 1.35fr;gap:15px;margin-top:16px}.info h2{font-size:18px;margin:0 0 12px}
.kpi{line-height:1.75;font-size:14px}.kpi strong{font-size:16px} .muted{color:#687f8c}
.table-scroll{max-height:370px;overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px;text-align:left}
th,td{padding:8px;border-bottom:1px solid #eaf0f3}th{position:sticky;top:0;background:white} td.num{text-align:right;font-variant-numeric:tabular-nums}
.note{font-size:12px;color:#5d7280;margin:12px 0 0;line-height:1.55}
#hover{position:absolute;left:14px;top:12px;background:#fffffff2;padding:7px 10px;border:1px solid #ced9df;border-radius:7px;font-size:12px;pointer-events:none;max-width:260px}
@media(max-width:750px){.info{grid-template-columns:1fr}main{padding:15px 10px}h1{font-size:22px}}
</style></head><body><main>
<h1>Kuroshio · Endpoint Probability Map</h1>
<p class="sub">Choose P₇, P₁₄ or P₂₈, then click a water grid to view its observed endpoint distribution. Select the model and grid resolution <b>below the map</b>.</p>
<section class="panel"><div class="map-wrap"><div id="hover">Click a water grid to begin</div><svg id="map" viewBox="-65 -31 1052 497" role="img" aria-label="Interactive Kuroshio grid map"></svg></div>
<div class="controls"><strong>Endpoint model:</strong><button id="seven" class="toggle" type="button">P₇ · 7 days</button><button id="fourteen" class="toggle" type="button">P₁₄ · 14 days</button><button id="twentyeight" class="toggle" type="button">P₂₈ · 28 days</button></div>
<div class="controls"><strong>Grid resolution:</strong><button id="one" class="toggle" type="button">1° × 1°</button><button id="two" class="toggle" type="button">2° × 2°</button></div>
<div class="legend"><span><i class="swatch" style="background:#fff"></i>0% / no observed destination</span><span><i class="swatch" style="background:#e5e9ec"></i>Insufficient origin data</span><span><i class="swatch" style="background:#d9d5cc"></i>Land</span><div class="gradient"></div><span>Low → High probability (0–100%)</span><span><i class="swatch" style="background:#fff;border:2px solid #b34820"></i>Selected origin</span></div>
</section>
<div class="info"><section class="panel"><h2>Selected origin</h2><div id="summary" class="kpi muted">Choose a water grid on the map.</div></section>
<section class="panel"><h2>Destination report</h2><div class="table-scroll"><table><thead><tr><th>Destination</th><th style="text-align:right">Probability</th><th style="text-align:right">Observed pairs</th></tr></thead><tbody id="results"><tr><td colspan="3">No origin selected</td></tr></tbody></table></div></section></div>
<p class="note">Source: Kyle's 06 coastal water-state GeoJSON, training support and 07 training-only transition counts/probability matrices. Grey means the chosen horizon has no usable probability row under the P₇ support rule (minimum 20 distinct training drifters). OUT means outside R at the chosen endpoint. Standard 14- and 28-day models use OUT_AT_DAY14 and OUT_AT_DAY28 respectively; older 14-day results with the legacy OUT_AT_DAY7 label are also supported. This is not a first-exit model. UNRESOLVED is kept separately. White destination grids have zero estimated probability. Values are empirical training estimates, not individual-drifter forecasts.</p>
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
const stops=[[237,245,248],[120,186,196],[25,123,142],[18,61,91]];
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
 const count=results.counts[id]||0;const [x,y]=centerOf(f.geometry,f.properties);
 // Only label small areas if their probability matters; detailed values always appear in the report.
 if(p>=0.001){const g=elem('text',{x,y:y-6,class:'dest-label','text-anchor':'middle','dominant-baseline':'middle'});const t1=elem('tspan',{x,dy:0},`${(p*100).toFixed(p<0.01?2:1)}%`),t2=elem('tspan',{x,dy:12},`n=${count}`);g.append(t1,t2);MAP.append(g)}
 }}
 for(const [lon,lat] of [[124,27],[130,27],[136,27],[142,27],[148,27]]){const [x]=xy([lon,27]);MAP.append(elem('text',{x,y:454,'text-anchor':'middle',class:'axis'},lon+'°E'))}
 for(const lat of [27,30,33,36]){const [,y]=xy([124,lat]);MAP.append(elem('text',{x:-8,y:y+4,'text-anchor':'end',class:'axis'},lat+'°N'))}
 document.getElementById('seven').classList.toggle('active',days==='7');document.getElementById('fourteen').classList.toggle('active',days==='14');document.getElementById('twentyeight').classList.toggle('active',days==='28');
 document.getElementById('one').classList.toggle('active',resolution==='1');document.getElementById('two').classList.toggle('active',resolution==='2');
 report();}
function report(){const d=DATA.models[days].grids[resolution], tbody=document.getElementById('results'), summary=document.getElementById('summary');tbody.replaceChildren();
 if(!selected){summary.textContent='Choose a water grid. Light grey = insufficient training support.';addRow('No origin selected','','');return}
 const s=d.support[selected],row=d.rows[selected];
 if(!row){summary.replaceChildren();let b=document.createElement('b');b.textContent='Insufficient data';summary.append(b,document.createElement('br'),document.createTextNode(`Grid: ${displayState(selected)}`),document.createElement('br'),document.createTextNode(`${s.drifters} distinct training drifters; ${s.segments} valid training pairs at day ${days}. P₇ support standard: at least ${DATA.models[days].threshold} distinct drifters, and a fitted row for the selected horizon.`));addRow('No reliable probability estimate','','');return}
 const outside=row.probabilities['OUT_AT_DAY'+days]||row.probabilities['OUT_AT_DAY7']||0,unknown=row.probabilities['UNRESOLVED']||0;
 summary.replaceChildren();let b=document.createElement('b');b.textContent=displayState(selected);summary.append(b,document.createElement('br'),document.createTextNode(`${s.drifters} contributing drifters · ${s.segments} training pairs`),document.createElement('br'),document.createTextNode(`Inside R at day ${days}: ${((1-outside-unknown)*100).toFixed(1)}%`),document.createElement('br'),document.createTextNode(`OUT at day ${days}: ${(outside*100).toFixed(1)}%`),document.createElement('br'),document.createTextNode(`UNRESOLVED: ${(unknown*100).toFixed(1)}%`));
 const entries=Object.entries(row.probabilities).filter(([,p])=>p>0).sort((a,b)=>b[1]-a[1]);
 if(!entries.length){addRow('No positive destinations','','');return}for(const [id,p] of entries)addRow(displayState(id),(p*100).toFixed(p<.01?2:1)+'%',String(row.counts[id]||0));}
function addRow(dest,p,n){const tr=document.createElement('tr');for(const [val,isnum] of [[dest,false],[p,true],[n,true]]){const td=document.createElement('td');td.textContent=val;if(isnum)td.className='num';tr.append(td)}document.getElementById('results').append(tr)}
function switchTo(value){resolution=value;selected=null;HOVER.textContent='Click a water grid to begin';draw()}
function switchDays(value){days=value;selected=null;HOVER.textContent='Click a water grid to begin';draw()}
document.getElementById('seven').addEventListener('click',()=>switchDays('7'));
document.getElementById('fourteen').addEventListener('click',()=>switchDays('14'));
document.getElementById('twentyeight').addEventListener('click',()=>switchDays('28'));
document.getElementById('one').addEventListener('click',()=>switchTo('1'));
document.getElementById('two').addEventListener('click',()=>switchTo('2'));
draw();
</script></body></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-dir-7', type=Path, required=True, help="Kyle's 06 7-day output directory")
    parser.add_argument('--results-dir-7', type=Path, required=True, help="Kyle's 07 7-day output directory")
    parser.add_argument('--model-dir-14', type=Path, required=True, help="Kyle's 06 14-day output directory")
    parser.add_argument('--results-dir-14', type=Path, required=True, help="Kyle's 07 14-day output directory")
    parser.add_argument('--model-dir-28', type=Path, required=True, help="Ivy's 06 28-day output directory")
    parser.add_argument('--results-dir-28', type=Path, required=True, help="Ivy's 07 28-day output directory")
    parser.add_argument('--land', type=Path, default=PROJECT/'assets'/'kuroshio_land_10m.geojson')
    parser.add_argument('--output', type=Path, default=BASE/'interactive_endpoint_map.html')
    args = parser.parse_args()
    for path in (args.model_dir_7, args.results_dir_7, args.model_dir_14, args.results_dir_14, args.model_dir_28, args.results_dir_28, args.land):
        if not path.exists():
            parser.error(f'Input not found: {path}')
    land = json.loads(args.land.read_text(encoding='utf-8-sig'))['features']
    baseline_summary_path = args.results_dir_7 / 'endpoint_model_summary.json'
    if not baseline_summary_path.is_file():
        parser.error(f'Missing seven-day baseline summary: {baseline_summary_path}')
    baseline_summary = json.loads(baseline_summary_path.read_text(encoding='utf-8-sig'))
    baseline_threshold = int(baseline_summary['support_threshold'])
    print(f'Using the P7 origin-support criterion for all horizons: {baseline_threshold} distinct training drifters')
    models = {}
    for days, model_dir, results_dir in (
        ('7', args.model_dir_7, args.results_dir_7),
        ('14', args.model_dir_14, args.results_dir_14),
        ('28', args.model_dir_28, args.results_dir_28),
    ):
        summary_path = results_dir / 'endpoint_model_summary.json'
        if not summary_path.is_file():
            parser.error(f'Missing Kyle model summary: {summary_path}')
        summary = json.loads(summary_path.read_text(encoding='utf-8-sig'))
        expected_hours = 24 * int(days)
        if f'{expected_hours} hours' not in summary.get('primary_target', ''):
            parser.error(f'Expected {days}-day (t + {expected_hours} hours) model in {results_dir}; got {summary.get("primary_target")!r}')
        threshold = baseline_threshold
        grids = {r: build_payload(model_dir, results_dir, r, threshold) for r in ('1', '2')}
        for r, data in grids.items():
            outside_columns = [c for c in data['outcomes'] if c.startswith('OUT_AT_DAY')]
            expected_out = f'OUT_AT_DAY{days}'
            # The previous, already working P14 model used a legacy DAY7 column.
            allowed = {expected_out} | ({'OUT_AT_DAY7'} if days == '14' else set())
            if len(outside_columns) != 1 or outside_columns[0] not in allowed:
                parser.error(f'Unexpected OUT column in {days}d {r}°: {outside_columns}. Expected one of {sorted(allowed)}')
        for r, data in grids.items():
            n = sum(state in data['rows'] for state in data['states'])
            print(f'{days}d {r}°: {len(data["states"])} water states; {n} supported origins')
            for state in data['states']:
                if state in data['rows'] and data['support'][state]['drifters'] < threshold:
                    raise ValueError(f'Origin model row violates seven-day support threshold: {days}d {r}° {state}')
        models[days] = {'grids': grids, 'threshold': threshold}
    payload = {'land': land, 'models': models}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(HTML.replace('__PAYLOAD__',script_safe(payload)),encoding='utf-8')
    print('Created standalone HTML map:',args.output.resolve())
    print('Open this .html file in your browser; no web server is required.')

if __name__=='__main__':
    main()
