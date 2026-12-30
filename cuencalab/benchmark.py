"""Leakage-aware weekly CAMELS-CL streamflow benchmark (stdlib only)."""
from __future__ import annotations
import csv, datetime as dt, json, math, statistics, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STREAM_ZIP = ROOT / 'data/streamflow.zip'
ATTR_ZIP = ROOT / 'data/attributes.zip'
START, END = dt.date(1990, 1, 1), dt.date(2016, 12, 31)
MIN_COVERAGE, N_BASINS, HORIZON, STEP = .90, 6, 7, 7
TRAIN_END = START + dt.timedelta(days=int(((END - START).days + 1) * .70) - 1)

def _date(s): return dt.date.fromisoformat(s)
def _parse_table(archive, suffix):
    with zipfile.ZipFile(archive) as z:
        name = next(n for n in z.namelist() if n.endswith(suffix))
        with z.open(name) as f:
            rows = csv.reader((line.decode('utf-8') for line in f), delimiter='\t', quotechar='"')
            header = next(rows)
            return header, list(rows)

def load_data(stream_path=STREAM_ZIP, attr_path=ATTR_ZIP):
    # Two-pass scan keeps memory proportional to six basins, not 516 x 100 years.
    with zipfile.ZipFile(stream_path) as z:
        name = next(n for n in z.namelist() if n.endswith('_streamflow_m3s.txt'))
        counts = {}; totals = 0
        with z.open(name) as f:
            rows = csv.reader((line.decode('utf-8') for line in f), delimiter='\t', quotechar='"')
            header = next(rows); ids = [x.strip() for x in header[1:]]
            counts = {g:0 for g in ids}
            for row in rows:
                d = _date(row[0].strip())
                if not START <= d <= TRAIN_END: continue
                totals += 1
                for g, raw in zip(ids,row[1:]):
                    if raw.strip():
                        try: v=float(raw)
                        except ValueError: v=-1
                        if math.isfinite(v) and v>=0: counts[g]+=1
    candidates=sorted((g,c/totals) for g,c in counts.items() if totals and c/totals>=MIN_COVERAGE)
    if len(candidates)<N_BASINS: raise ValueError(f'Only {len(candidates)} basins meet coverage >= {MIN_COVERAGE:.0%}; need {N_BASINS}')
    chosen=[g for g,_ in candidates[:N_BASINS]]
    dates=[]; values={g:[] for g in chosen}
    with zipfile.ZipFile(stream_path) as z, z.open(name) as f:
        rows=csv.reader((line.decode('utf-8') for line in f),delimiter='\t',quotechar='"')
        header=next(rows); positions={g:header.index(g) for g in chosen}
        for row in rows:
            d=_date(row[0].strip())
            if not START<=d<=END: continue
            dates.append(d)
            for g in chosen:
                raw=row[positions[g]].strip()
                try: v=float(raw) if raw else None
                except ValueError: v=None
                values[g].append(v if v is not None and math.isfinite(v) and v>=0 else None)
    ah, ar = _parse_table(attr_path, '_attributes.txt')
    attrs = {g:{row[0].strip():row[j+1].strip() for row in ar} for j,g in enumerate([x.strip() for x in ah[1:]])}
    attrs['_selection_candidates']={'count':len(candidates)}
    return dates,values,attrs

def select_basins(dates, values, attrs, n=N_BASINS):
    idx = [i for i,d in enumerate(dates) if START <= d <= END]
    candidates=[]
    for gid, series in values.items():
        idx = [i for i in idx if dates[i] <= TRAIN_END]
        valid=sum(series[i] is not None for i in idx)
        coverage=valid/len(idx) if idx else 0
        if coverage >= MIN_COVERAGE: candidates.append((gid, coverage))
    # Predefined deterministic rule: lexical gauge ID among basins meeting coverage threshold.
    candidates.sort(key=lambda x:x[0])
    if len(candidates)<n: raise ValueError(f'Only {len(candidates)} basins meet coverage >= {MIN_COVERAGE:.0%}; need {n}')
    return [{'gauge_id':g,'coverage':c,'name':attrs.get(g,{}).get('gauge_name',g)} for g,c in candidates[:n]]

def _features(series, i, dates):
    prev=series[i-30:i]
    if len(prev)!=30 or any(v is None for v in prev): return None
    doy=dates[i].timetuple().tm_yday
    return [1.0, series[i-1], statistics.fmean(series[i-7:i]), statistics.fmean(prev), math.sin(2*math.pi*doy/365.25), math.cos(2*math.pi*doy/365.25)]

def _solve(a,b):
    n=len(b); m=[list(a[i])+[b[i]] for i in range(n)]
    for c in range(n):
        p=max(range(c,n),key=lambda r:abs(m[r][c]))
        if abs(m[p][c])<1e-12: m[c][c]+=1e-8; p=c
        m[c],m[p]=m[p],m[c]
        q=m[c][c]
        for j in range(c,n+1): m[c][j]/=q
        for r in range(n):
            if r==c: continue
            q=m[r][c]
            for j in range(c,n+1): m[r][j]-=q*m[c][j]
    return [m[i][n] for i in range(n)]
def _fit(rows, ys):
    p=len(rows[0]); a=[[sum(x[i]*x[j] for x in rows)+(1e-6 if i==j else 0) for j in range(p)] for i in range(p)]
    b=[sum(x[i]*y for x,y in zip(rows,ys)) for i in range(p)]
    return _solve(a,b)
def _dot(a,b): return sum(x*y for x,y in zip(a,b))
def _clim(train, date):
    target=date.timetuple().tm_yday
    pool=[v for d,v in train if min(abs(d.timetuple().tm_yday-target),365-abs(d.timetuple().tm_yday-target))<=15]
    return statistics.fmean(pool) if pool else statistics.fmean(v for _,v in train)
def _q(values,q):
    s=sorted(values)
    if not s:return None
    pos=(len(s)-1)*q; lo=math.floor(pos); hi=math.ceil(pos)
    return s[lo]*(hi-pos)+s[hi]*(pos-lo)

def score(y,p):
    mae=statistics.fmean(abs(a-b) for a,b in zip(y,p))
    base=statistics.fmean(abs(a-statistics.fmean(y)) for a in y) if y else None
    return {'mae_m3s':mae, 'skill_vs_mean':(1-mae/base) if base and base>0 else None}

def evaluate(dates, values, attrs, out_path=None):
    selected=select_basins(dates,values,attrs)
    window=[i for i,d in enumerate(dates) if START<=d<=END]
    if len(window)<100: raise ValueError('Benchmark period too short')
    cut=int(len(window)*.70); train_end=window[cut]
    test_start=window[int(len(window)*.85)]
    result={'dataset':'CAMELS-CL streamflow (m3/s)','period':[START.isoformat(),END.isoformat()], 'split':{'train_end':dates[train_end].isoformat(),'test_start':dates[test_start].isoformat(),'train_fraction':.70,'validation_fraction':.15,'test_fraction':.15},'horizon_days':HORIZON,'step_days':STEP,'selection':{'minimum_coverage':MIN_COVERAGE,'rule':'first 6 gauge IDs lexically among basins with >=90% nonmissing observations in the training period only'},'basins':[],'disclaimer':'Historical benchmark only. Not an operational forecast or current water-status assessment.'}
    pooled={m:[] for m in ('persistence','climatology','regression')}; all_y=[]; all_missing=0; all_expected=0
    for basin in selected:
        gid=basin['gauge_id']; s=values[gid]
        train_indices=[i for i in window if i<train_end]
        # Train solely before validation/test cut; all context and targets must be observed.
        train_pairs=[(dates[i],s[i]) for i in train_indices if s[i] is not None]
        X=[]; Y=[]
        for i in train_indices:
            f=_features(s,i,dates)
            if f and i+HORIZON<=train_end and all(v is not None for v in s[i:i+HORIZON]):
                X.append(f); Y.append(statistics.fmean(s[i:i+HORIZON]))
        coef=_fit(X,Y) if len(X)>=20 else None
        row={'gauge_id':gid,'name':basin['name'],'selection_coverage':basin['coverage'],'training_q10_m3s':_q([v for _,v in train_pairs],.10),'weekly':[],'metrics':{},'coverage':0.0,'missing_fraction':0.0}
        starts=[i for i in range(test_start,len(dates)-HORIZON+1,STEP) if dates[i]<=END]
        valid_count=0; basin_y=[]; basin_p={m:[] for m in pooled}
        for i in starts:
            truth=s[i:i+HORIZON]
            if any(v is None for v in truth): all_missing += sum(v is None for v in truth); all_expected += HORIZON; continue
            f=_features(s,i,dates)
            if not f: all_missing += HORIZON; all_expected += HORIZON; continue
            y=statistics.fmean(truth); pers=s[i-1]
            if pers is None: all_missing+=HORIZON;all_expected+=HORIZON;continue
            clim=_clim(train_pairs,dates[i]); reg=max(0.0,_dot(coef,f)) if coef else pers
            preds={'persistence':pers,'climatology':clim,'regression':reg}
            valid_count+=1; all_expected+=HORIZON; basin_y.append(y); all_y.append(y)
            for model,pred in preds.items(): basin_p[model].append(pred); pooled[model].append((y,pred))
            row['weekly'].append({'start':dates[i].isoformat(),'dates':[(dates[i]+dt.timedelta(days=k)).isoformat() for k in range(HORIZON)],'observed':list(truth),'persistence':[pers]*HORIZON,'climatology':[clim]*HORIZON,'regression':[reg]*HORIZON})
        expected=len(starts); row['coverage']=valid_count/expected if expected else 0; row['missing_fraction']=1-row['coverage']
        row['metrics']={m:score(basin_y,basin_p[m]) for m in pooled} if basin_y else {}
        row['train_windows']=len(X); row['test_windows']=expected; row['scored_windows']=valid_count
        result['basins'].append(row)
    result['aggregate']={m:{'mae_m3s':score([a for a,_ in pairs],[b for _,b in pairs])['mae_m3s'],'skill_vs_persistence':(1-score([a for a,_ in pairs],[b for _,b in pairs])['mae_m3s']/score([a for a,_ in pairs],[b for _,b in pairs])['mae_m3s']) if m=='persistence' and pairs else None,'n_windows':len(pairs)} for m,pairs in pooled.items()}
    pers_mae=result['aggregate']['persistence']['mae_m3s']
    for m,pairs in pooled.items():
        mae=result['aggregate'][m]['mae_m3s']; result['aggregate'][m]['skill_vs_persistence']=(1-mae/pers_mae) if pers_mae else None
    result['aggregate']['observed_p10_m3s']=_q(all_y,.10); result['aggregate']['coverage']=sum(b['scored_windows'] for b in result['basins'])/max(1,sum(b['test_windows'] for b in result['basins']));result['aggregate']['missing_fraction']=1-result['aggregate']['coverage'];result['aggregate']['all_test_days_missing_fraction']=all_missing/max(1,all_expected)
    result['data_integrity']={'streamflow_sha256':'7f74cf1aadb6a0694cfd9b04509f077cbdc5a26177ae8070ee6bb205821c1760','attributes_sha256':'7d2480b2cd8767ed2a2361c7d8217059faad15b1590f46ee5db226a042d67f3f','selection_candidates':attrs.get('_selection_candidates',{}).get('count',len(values))}
    if out_path: Path(out_path).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result

def run(stream_path=STREAM_ZIP,attr_path=ATTR_ZIP,out_path=None): return evaluate(*load_data(stream_path,attr_path),out_path)
