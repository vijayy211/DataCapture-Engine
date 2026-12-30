import sys,time; sys.path.insert(0,'ceo_platform')
from pathlib import Path
from services import engine, assistant
from datacapture.repair.config_heal import ConfigHealer
from datacapture.fetchers.registry import get_fetcher
from datacapture.config.loader import load_source
from dataclasses import replace
import concurrent.futures as cf
def one(a):
    k,urls=a; s=load_source(Path(f'configs/sources/{k}.yaml')); out=[]
    for u in urls:
        t=time.time()
        try:
            r=get_fetcher('direct').fetch(replace(s,fetch=replace(s.fetch,url=u,retries=1,timeout=25)),u,{}); out.append((u,r.status_code,len(r.content),round(time.time()-t,1)))
        except Exception as e: out.append((u,type(e).__name__,str(e)[:200]))
    bad=replace(s,fetch=replace(s.fetch,url=urls[1])); t=time.time()
    txt=ConfigHealer()._surroundings(bad)
    return out,round(time.time()-t,1),len(txt),assistant.ranked_links(urls[1],txt)[:6],[l for l in txt.splitlines() if '/api/' in l][:30]
with cf.ThreadPoolExecutor() as p:
    for r in p.map(one,[('amfi_sif_ter',['https://www.amfiindia.com/api/sif-populate-te-rdata-revised','https://www.amfiindia.com/api/sif-populate-te-rdata']),('rbi_current_rates',['https://www.rbi.org.in/','https://www.rbi.org.in/home/current-rates'])]):
        for x in r: print(x)
        print('----')
