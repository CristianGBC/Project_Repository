import csv,json,math,statistics
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from experiments.scripts.common import write_csv

def main():
 root=Path('experiments/results/physical'); plots=Path('experiments/plots/physical');plots.mkdir(parents=True,exist_ok=True)
 rows=list(csv.DictReader((root/'M1-M4_requests.csv').open()));events=json.loads((root/'events.json').read_text());groups=defaultdict(list)
 for r in rows:groups[(r['scenario'],r['phase'],r['size_bytes'])].append(r)
 summaries=[]
 for (scenario,phase,size),items in groups.items():
  good=[r for r in items if r['success'].lower()=='true'];vals=[float(r['download_latency_ms']) for r in good];ordered=sorted(vals)
  summaries.append({'scenario':scenario,'phase':phase,'rf':3,'size_bytes':size,'requests':len(items),'successes':len(good),'sr_percent':100*len(good)/len(items),'mean_ms':statistics.fmean(vals) if vals else '', 'median_ms':statistics.median(vals) if vals else '', 'sd_ms':statistics.stdev(vals) if len(vals)>1 else '', 'min_ms':min(vals) if vals else '', 'max_ms':max(vals) if vals else '', 'p95_ms':ordered[max(0,math.ceil(.95*len(ordered))-1)] if vals else ''})
 write_csv(root/'M1-M4_summary.csv',list(summaries[0]),summaries)
 failures=[r for r in rows if r['success'].lower()!='true']
 if failures:write_csv(root/'M1_failed_requests.csv',list(failures[0]),failures)
 detections=[];recoveries=[]
 for ev in events:
  if ev['phase']=='down':
   start=next(e for e in reversed(events[:events.index(ev)]) if e['scenario']==ev['scenario'] and e['phase']=='unavailable_after_stop')
   parse=lambda s:datetime.fromisoformat(s.replace('Z','+00:00'))
   detections.append({'scenario':ev['scenario'],'node':ev['node'],'unavailable_confirmed_at':start['timestamp_utc'],'down_at':ev['down_at'],'detection_ms':(parse(ev['down_at'])-parse(start['timestamp_utc'])).total_seconds()*1000,'command_to_down_observed_ms':ev['command_to_down_observed_ms'],'poll_uncertainty_ms':ev['poll_uncertainty_ms'],'method':'stop completion bounds unavailability; DOWN persisted timestamp; clocks local client and PostgreSQL'})
  if ev['phase']=='rf_restored':recoveries.append({'scenario':ev['scenario'],'failure_to_rf_ms':ev['failure_to_rf_ms'],'down_to_rf_ms':ev['down_to_rf_ms'],'sha256_verified_accessible_hosts':3})
 if detections:write_csv(root/'M2_detection.csv',list(detections[0]),detections)
 if recoveries:write_csv(root/'M3_recovery.csv',list(recoveries[0]),recoveries)
 temporal=[]
 for metric,items,column in [('M2',detections,'detection_ms'),('M3',recoveries,'failure_to_rf_ms'),('M3-after-DOWN',recoveries,'down_to_rf_ms')]:
  values=[float(r[column]) for r in items]
  if values:
   temporal.append({'metric':metric,'n':len(values),'mean_ms':statistics.fmean(values),'median_ms':statistics.median(values),'sd_ms':statistics.stdev(values) if len(values)>1 else '', 'minimum_ms':min(values),'maximum_ms':max(values),'p95_ms':sorted(values)[math.ceil(.95*len(values))-1]})
 if temporal:write_csv(root/'M2-M3_summary.csv',list(temporal[0]),temporal)
 from experiments.scripts.consolidate_results import write_latex
 if temporal:write_latex(root/'table-M2-M3.tex',temporal,['metric','n','mean_ms','median_ms','sd_ms','minimum_ms','maximum_ms'],'Physical detection and recovery times (ms).','tab:physical-times')
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.style.use('seaborn-v0_8-whitegrid')
 def save(name,labels,values,ylabel,title):
  labels=[s.replace('logical_replicas_unavailable','copies unavailable').replace('_',' ') for s in labels]
  fig,ax=plt.subplots(figsize=(7,4));ax.bar(labels,values,color='#176b96');ax.set(ylabel=ylabel,title=title);ax.tick_params(axis='x',rotation=25,labelsize=8)
  for i,v in enumerate(values):ax.annotate(f'{v:.1f}',(i,v),ha='center',va='bottom',fontsize=8)
  fig.tight_layout();fig.savefig(plots/(name+'.png'),dpi=300);fig.savefig(plots/(name+'.pdf'));plt.close(fig)
 e1=[s for s in summaries if s['scenario']=='E1'];save('M1_retrieval_latency',[str(round(int(s['size_bytes'])/1024))+' KiB' for s in e1],[s['mean_ms'] for s in e1],'Mean successful download latency (ms)','M1: Physical RF3 Retrieval Latency')
 if detections:save('M2_failure_detection',[s['scenario'] for s in detections],[s['detection_ms']/1000 for s in detections],'Detection time (s)','M2: Physical Failure Detection Time')
 if recoveries:save('M3_replica_recovery',[s['scenario'] for s in recoveries],[s['failure_to_rf_ms']/1000 for s in recoveries],'Failure-to-RF recovery time (s)','M3: Physical Replica Recovery Time')
 byscenario=defaultdict(list)
 for r in rows:byscenario[r['scenario']+(' '+r['phase'] if r['scenario']=='E4' else '')].append(r)
 save('M4_successful_request_rate',list(byscenario),[100*sum(r['success'].lower()=='true' for r in a)/len(a) for a in byscenario.values()],'Successful requests (%)','M4: Physical RF3 Successful Request Rate')
 if (root/'M5_storage.csv').exists():
  storage=list(csv.DictReader((root/'M5_storage.csv').open()));save('M5_storage_overhead',['RF3 observed'],[float(storage[0]['content_overhead_percent'])],'Content storage overhead (%)','M5: Physical RF3 Storage Overhead')
  write_latex(root/'table-M5.tex',storage,['rf','documents','verified_replicas','original_bytes','replicated_content_bytes','content_overhead_percent'],'Measured physical content storage overhead.','tab:physical-storage')
 lines=['\\begin{table}[t]','\\centering','\\caption{Physical RF3 retrieval results.}','\\resizebox{\\columnwidth}{!}{%','\\begin{tabular}{lrrrr}','\\hline','Condition & n & Mean (ms) & P95 (ms) & SR (\\%) \\\\','\\hline']
 for s in summaries:
  f=lambda v: f'{v:.2f}' if isinstance(v,(int,float)) else '--'
  condition=(s['scenario']+' '+s['phase']+' '+s['size_bytes']).replace('_','\\_')
  lines.append(condition+' & '+str(s['requests'])+' & '+f(s['mean_ms'])+' & '+f(s['p95_ms'])+' & '+f(s['sr_percent'])+' \\\\')
 lines+=['\\hline','\\end{tabular}}','\\end{table}'];(root/'physical-results.tex').write_text('\n'.join(lines)+'\n')
 print('requests',len(rows),'successes',sum(r['success'].lower()=='true' for r in rows),'detections',len(detections),'recoveries',len(recoveries))
if __name__=='__main__':main()
