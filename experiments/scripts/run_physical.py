"""Authorized physical measurements; restores original storage containers in finally."""
import csv,json,os,signal,subprocess,time,hashlib
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from sqlalchemy import create_engine,text
from experiments.scripts.common import ApiClient,load_config,utc_now,write_csv
from experiments.scripts.retrieval_latency import measure,FIELDS

OUT=Path('experiments/results/physical'); OUT.mkdir(parents=True,exist_ok=True)
HOSTS={'node-bio':'bio-phy@192.168.1.10','node-phy':'bio-phy@192.168.1.10','node-math':'math@192.168.1.33','node-chem':'chem-earth@192.168.1.20','node-earth':'chem-earth@192.168.1.20','node-agro':'cristian@192.168.1.32'}
STOPPED={};EVENTS=[];REQUESTS=[];ENGINE=None;CLIENT=None
def query(sql,**params):
 with ENGINE.connect() as c:return [dict(r) for r in c.execute(text(sql),params).mappings()]
def state():
 nodes=query('select id,health from storage_nodes');versions=query("select v.id,v.target_replicas,count(r.id) filter(where r.status='healthy') healthy,count(distinct r.physical_host_id) filter(where r.status='healthy' and n.health<>'down' and n.is_active and h.is_active) accessible from document_versions v left join document_replicas r on r.version_id=v.id left join storage_nodes n on n.id=r.node_id left join physical_hosts h on h.id=r.physical_host_id where v.status='available' group by v.id,v.target_replicas")
 return {'nodes':nodes,'deficits':sum(v['accessible']<v['target_replicas'] for v in versions),'excess':sum(max(0,v['healthy']-v['target_replicas']) for v in versions)}
def stable(timeout=240):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  s=state()
  if all(n['health']=='up' for n in s['nodes']) and not s['deficits'] and not s['excess']:return
  time.sleep(2)
 raise RuntimeError('baseline stabilization timeout')
def event(scenario,phase,**extra):
 EVENTS.append({'timestamp_utc':utc_now(),'scenario':scenario,'phase':phase,**extra});(OUT/'events.json').write_text(json.dumps(EVENTS,default=str,indent=2))
def stop(node,scenario):
 info=json.loads(subprocess.check_output(['ssh','-o','BatchMode=yes',HOSTS[node],'docker inspect '+node]))[0]
 assert info['Name']=='/'+node and info['State']['Running']
 cid=info['Id'];STOPPED[node]=cid;(OUT/'restore-containers.json').write_text(json.dumps(STOPPED,indent=2))
 start=time.monotonic();ts=utc_now();event(scenario,'stop_command',node=node,container_id=cid)
 subprocess.run(['ssh',HOSTS[node],'docker stop '+cid],check=True,stdout=subprocess.DEVNULL)
 event(scenario,'unavailable_after_stop',node=node,command_started_at=ts)
 return start,ts
def restore():
 for node,cid in list(STOPPED.items()):
  subprocess.run(['ssh',HOSTS[node],'docker start '+cid],check=True,stdout=subprocess.DEVNULL);del STOPPED[node]
 (OUT/'restore-containers.json').write_text(json.dumps(STOPPED))
def sample(doc,scenario,phase):
 row=measure(CLIENT,experiment_id=scenario+'-'+phase,document_id=doc['document_id'],version_id=doc['version_id'],version_number=int(doc['version_number']),rf=3,size_bytes=int(doc['size_bytes']),expected_sha256=doc['sha256'],repetitions=1)[0]
 row.update(scenario=scenario,phase=phase);REQUESTS.append(row);write_csv(OUT/'M1-M4_requests.csv',FIELDS+['scenario','phase'],REQUESTS)
def down(node,start,ts,scenario):
 end=time.monotonic()+60
 while time.monotonic()<end:
  row=query('select health,health_changed_at from storage_nodes where id=:node',node=node)[0]
  if row['health']=='down':
   val={'scenario':scenario,'node':node,'command_started_at':ts,'down_at':str(row['health_changed_at']),'command_to_down_observed_ms':(time.monotonic()-start)*1000,'poll_uncertainty_ms':500};event(scenario,'down',**{k:v for k,v in val.items() if k!='scenario'});return row['health_changed_at']
  time.sleep(.5)
 raise RuntimeError('DOWN timeout')
def replicas(doc):return query('select r.*,n.health,h.ip_address::text,n.port from document_replicas r join storage_nodes n on n.id=r.node_id join physical_hosts h on h.id=r.physical_host_id where version_id=:v',v=doc['version_id'])
def verify_accessible(doc):
 good=set()
 for r in replicas(doc):
  if r['status']!='healthy' or r['health']=='down':continue
  u=f"http://{r['ip_address'].split('/')[0]}:{r['port']}/files/{doc['document_id']}"
  with urlopen(Request(u,headers={'X-Storage-Token':os.environ['STORAGE_INTERNAL_TOKEN']}),timeout=30) as response:data=response.read()
  assert len(data)==int(doc['size_bytes']) and hashlib.sha256(data).hexdigest()==doc['sha256'];good.add(r['physical_host_id'])
 return len(good)
def main():
 global ENGINE,CLIENT
 for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
 ENGINE=create_engine(os.environ['DATABASE_URL']); cfg=load_config('experiments/config/experiment.physical.local.yaml');creds=json.loads(Path('/tmp/yachayrepo-physical-professor.json').read_text());os.environ[cfg.email_env]=creds['email'];os.environ[cfg.password_env]=creds['password'];CLIENT=ApiClient(cfg);CLIENT.login()
 docs=list(csv.DictReader((OUT/'publication-RF3.csv').open()));assert len(docs)==100;stable()
 for doc in docs:
  version=query('select status,target_replicas,size_bytes,sha256 from document_versions where id=:v',v=doc['version_id'])[0]
  assert version['status']=='available' and version['target_replicas']==3 and version['sha256']==doc['sha256'] and version['size_bytes']==int(doc['size_bytes'])
  copies=replicas(doc);assert len(copies)==3 and len({r['physical_host_id'] for r in copies})==3
 assert not query("select id from reconciliation_jobs where status in ('pending','in_progress','retry_wait')")
 (OUT/'initial-state.json').write_text(json.dumps(state(),default=str,indent=2))
 for i,doc in enumerate(docs):sample(doc,'E1','normal');print('E1',i+1,flush=True)
 doc=next(d for d in docs if d['school_id']=='school-math' and int(d['size_bytes'])==102400)
 try:
  start,ts=stop('node-math','E2');sample(doc,'E2','before_down');down('node-math',start,ts,'E2');sample(doc,'E2','after_down_before_repair')
 finally:restore()
 stable();print('E2 complete',flush=True)
 for repeat in range(1,4):
  recovered=False
  scenario=f'E3-r{repeat}';stable();sample(doc,scenario,'before_failure')
  try:
   start,ts=stop('node-math',scenario);down_at=down('node-math',start,ts,scenario);deadline=time.monotonic()+240
   while time.monotonic()<deadline:
    rows=replicas(doc);accessible={r['physical_host_id'] for r in rows if r['status']=='healthy' and r['health']!='down'}
    if len(accessible)>=3 and verify_accessible(doc)>=3:
     event(scenario,'rf_restored',failure_to_rf_ms=(time.monotonic()-start)*1000,down_to_rf_ms=(datetime.now(timezone.utc)-down_at).total_seconds()*1000,replicas=[{'node':r['node_id'],'host':r['physical_host_id']} for r in rows]);recovered=True;break
    time.sleep(1)
   else:event(scenario,'recovery_timeout')
   sample(doc,scenario,'after_repair')
  finally:restore()
  stable();print(scenario,'complete',flush=True)
  if not recovered:break
 repair='yachayrepo-physical-coordinator-replica-repair-1';recon='yachayrepo-physical-coordinator-upload-reconciler-1'
 try:
  subprocess.run(['docker','stop',repair,recon],check=True,stdout=subprocess.DEVNULL);event('E4','repair_reconciliation_paused')
  original=[r['node_id'] for r in replicas(doc) if r['status']=='healthy'];assert len(original)==3
  for count in (1,2,3):
   try:
    for node in original[:count]:stop(node,f'E4-{count}')
    for _ in range(3):sample(doc,'E4',f'{count}_logical_replicas_unavailable')
   finally:restore()
   time.sleep(12)
 finally:
  restore();subprocess.run(['docker','start',repair,recon],check=True,stdout=subprocess.DEVNULL)
 stable();event('FINAL','baseline_restored');print('physical experiments complete',flush=True)
if __name__=='__main__':
 try:main()
 finally:restore()
