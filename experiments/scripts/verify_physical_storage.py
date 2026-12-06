import json,os,subprocess,shlex,csv
from pathlib import Path
from sqlalchemy import create_engine,text
from experiments.scripts.common import write_csv
from experiments.scripts.run_physical import HOSTS

def main():
 root=Path('experiments/results/physical');e=create_engine(os.environ['DATABASE_URL'])
 with e.connect() as c:
  replicas=[dict(r) for r in c.execute(text("select r.id::text replica_id,r.node_id,r.physical_host_id,r.version_id::text,v.document_id::text,v.version_number,v.size_bytes,v.sha256,d.title from document_replicas r join document_versions v on v.id=r.version_id join documents d on d.id=v.document_id where r.status='healthy'")).mappings()]
 remote_code="""import json,os,hashlib,pathlib,subprocess
p=pathlib.Path(os.getenv('DATA_ROOT','/data')); rows=[]
for f in (p/'documents').glob('*.bin'):
 h=hashlib.sha256()
 with f.open('rb') as src:
  while b:=src.read(1048576):h.update(b)
 rows.append({'storage_id':f.stem,'size_bytes':f.stat().st_size,'sha256':h.hexdigest(),'allocated_bytes':f.stat().st_blocks*512})
print(json.dumps({'files':rows,'data_allocated_bytes':int(subprocess.check_output(['du','-s','-B1',str(p)]).split()[0]),'data_apparent_bytes':int(subprocess.check_output(['du','-sb',str(p)]).split()[0])}))"""
 inventories={};usage=[]
 for node,host in HOSTS.items():
  data=json.loads(subprocess.check_output(['ssh','-o','BatchMode=yes',host,'docker exec '+node+' python -c '+shlex.quote(remote_code)]));inventories[node]={r['storage_id']:r for r in data['files']}
  usage.append({'node':node,'content_files':len(data['files']),'logical_content_bytes':sum(r['size_bytes'] for r in data['files']),'allocated_content_bytes':sum(r['allocated_bytes'] for r in data['files']),'data_allocated_bytes':data['data_allocated_bytes'],'data_apparent_bytes':data['data_apparent_bytes']})
 verified=[]
 for r in replicas:
  storage_id=r['document_id'] if r['version_number']==1 else r['version_id'];actual=inventories[r['node_id']][storage_id];assert actual['sha256']==r['sha256'] and actual['size_bytes']==r['size_bytes']
  verified.append({**r,'verified':True,'allocated_bytes':actual['allocated_bytes']})
 write_csv(root/'physical-replica-integrity.csv',list(verified[0]),verified);write_csv(root/'node-filesystem-content.csv',list(usage[0]),usage)
 docs=list(csv.DictReader((root/'publication-RF3.csv').open()));ids={d['version_id'] for d in docs};matched=[r for r in verified if r['version_id'] in ids];original=sum(int(d['size_bytes']) for d in docs);physical=sum(r['size_bytes'] for r in matched);assert len(matched)==300
 summary={'scenario':'E5','metric':'M5','rf':3,'documents':len(docs),'verified_replicas':len(matched),'original_bytes':original,'replicated_content_bytes':physical,'allocated_content_bytes':sum(r['allocated_bytes'] for r in matched),'content_overhead_percent':(physical-original)/original*100,'scope':'content file blocks only; catalog and Docker layers excluded'}
 write_csv(root/'M5_storage.csv',list(summary),[summary]);print('all_replicas_sha256',len(verified),'experimental',len(matched),'original',len(verified)-len(matched),'overhead',summary['content_overhead_percent'])
if __name__=='__main__':main()
