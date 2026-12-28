# site-content queue (shared). Config: ./config.json. No delete operation by design.
import json,sys,os,re,fcntl
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlsplit
os.chdir(Path(__file__).resolve().parent)
os.umask(0o077)
CFG=json.loads(Path('config.json').read_text())
SITE=Path(CFG.get('site_root','../public_html'))
PREFIX=CFG['prefix']            # '/news/' or '/novosti/'
HOUR=int(CFG.get('publish_hour',0))
CLEAN=bool(CFG.get('clean_urls',True))
STEP=int(CFG.get('step_days',1))
DAILY_FIRST=int(CFG.get('daily_first',0))   # first N articles go daily, then every STEP days
NOW_PER_DAY=int(CFG.get('publish_now_per_day',2))
REQ='slug title summary body source seo_title seo_description primary_keyword'.split()
OPT='secondary_keywords sources related'.split()
LIM=[('slug',4,90),('title',10,160),('summary',30,400),('body',600,20000),('source',10,700),
     ('seo_title',35,70),('seo_description',100,170),('primary_keyword',3,80)]
BAD=re.compile(r'[<>\x00-\x08]')
def norm(s):return re.sub(r'\s+',' ',s).strip().casefold()
def https(u):
    p=urlsplit(u)
    return p.scheme=='https' and re.fullmatch(r'[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',p.netloc or '')
def now():return datetime.now(ZoneInfo('Europe/Moscow'))
def is_live(x,n):
    t=n.date().isoformat()
    return x['day']<t or (x['day']==t and (n.hour>=HOUR or x.get('now')==t))
def site_pages():
    out={}
    for dp,_,fs in os.walk(SITE,followlinks=True):
        for nm in fs:
            if not nm.endswith('.html') or '.bak' in nm:continue
            f=Path(dp)/nm;rel='/'+f.relative_to(SITE).as_posix()
            if rel.startswith('/assets') or re.search(r'/(yandex_?|google)[0-9a-f]+\.html$',rel):continue
            m=re.search(r'<title>([^<]*)',f.read_text(errors='ignore'))
            t=re.split(r'\s+[|—–-]\s+',m.group(1))[0].strip() if m else ''
            if rel.endswith('/index.html'):out[rel[:-10]]=t
            if CLEAN:out[rel[:-5]]=t
            else:out[rel]=t
    return out
def check(d,q,pages,replace=False):
    if type(d)!=dict:raise ValueError('item must be object')
    miss=[k for k in REQ if k not in d];extra=[k for k in d if k not in REQ+OPT]
    if miss:raise ValueError('missing '+','.join(miss))
    if extra:raise ValueError('unknown '+','.join(extra))
    s=d.get('slug','?')
    for k,lo,hi in LIM:
        v=d[k]
        if type(v)!=str:raise ValueError(s+': '+k+' must be string')
        d[k]=v=v.strip()
        if not lo<=len(v)<=hi:raise ValueError('%s: %s length %d, need %d-%d'%(s,k,len(v),lo,hi))
        if BAD.search(v):raise ValueError(s+': '+k+' has < > or control chars')
    if not re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*',s):raise ValueError(s+': slug format')
    if not https(d['source']):raise ValueError(s+': source must be https URL')
    if norm(d['seo_title'])==norm(d['title']):raise ValueError(s+': seo_title must differ from title (H1)')
    for k,mx,lo,hi in [('secondary_keywords',10,3,80),('sources',5,10,700),('related',3,1,120)]:
        v=d.get(k,[])
        if type(v)!=list or len(v)>mx or any(type(x)!=str or not lo<=len(x.strip())<=hi or BAD.search(x) for x in v):
            raise ValueError('%s: %s must be list of up to %d strings'%(s,k,mx))
        d[k]=[x.strip() for x in v]
        if not d[k]:d.pop(k)
    for u in d.get('sources',[]):
        if not https(u):raise ValueError(s+': sources must be https URLs')
    news={PREFIX+x['slug'] for x in q}
    for r in d.get('related',[]):
        if r not in pages and r not in news:
            raise ValueError(s+': related page not found '+r+' (examples: '+', '.join(sorted(pages)[:8])+')')
    lines=[l.strip() for l in d['body'].splitlines() if l.strip()]
    if len([l for l in lines if l.startswith('## ')])<2:raise ValueError(s+': body needs at least 2 subheadings "## ..."')
    if lines[0].startswith('#'):raise ValueError(s+': body must start with a paragraph (direct answer), not a heading')
    if any(l.startswith('# ') or l.startswith('####') for l in lines):raise ValueError(s+': only "## " and "### " headings allowed')
    if any(p.rstrip('/').rsplit('/',1)[-1].replace('.html','')==s for p in pages):raise ValueError(s+': slug collides with site page')
    pt={norm(t):p for p,t in pages.items() if t}
    for k in ('seo_title','title'):
        if norm(d[k]) in pt:raise ValueError('%s: %s equals title of site page %s'%(s,k,pt[norm(d[k])]))
    for x in q:
        if x['slug']==s:
            if replace:continue
            raise ValueError('duplicate slug '+s+' (use replace)')
        if norm(x['title'])==norm(d['title']):raise ValueError(s+': duplicate title with '+x['slug'])
        if x.get('seo_title') and norm(x['seo_title'])==norm(d['seo_title']):raise ValueError(s+': duplicate seo_title with '+x['slug'])
        if x.get('primary_keyword') and norm(x['primary_keyword'])==norm(d['primary_keyword']):
            raise ValueError(s+': primary_keyword already used by '+x['slug']+' (cannibalization)')
        if x['body'].strip()==d['body']:raise ValueError(s+': duplicate body with '+x['slug'])
    warn=[]
    kw=norm(d['primary_keyword']).split()
    if kw and kw[0][:5] not in norm(d['seo_title']):warn.append(s+': primary_keyword not near seo_title')
    if not d.get('related'):warn.append(s+': no related links, default ones will be used')
    return warn
def history(x,why):
    h=Path('history')/x['slug'];h.mkdir(parents=True,exist_ok=True)
    (h/(now().strftime('%Y%m%d-%H%M%S-')+why+'.json')).write_text(json.dumps(x,ensure_ascii=False))
def save(q):
    with open('queue.tmp','w') as f:
        json.dump(q,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
    os.replace('queue.tmp','queue.json')
def url(x):return CFG['base']+PREFIX+x['slug']
def run():
    data=json.loads(sys.stdin.buffer.read(2000001))
    lock=open('queue.lock','a');fcntl.flock(lock,fcntl.LOCK_EX)
    path=Path('queue.json')
    q=json.loads(path.read_text()) if path.exists() else []
    n=now();today=n.date().isoformat()
    act=data.get('action','add') if type(data)==dict and 'action' in data else ('status' if data=='status' else 'add')
    out=dict(action=act,done=[],warnings=[])
    if act=='list':
        print(json.dumps([dict(slug=x['slug'],day=x['day'],published=is_live(x,n),url=url(x),title=x['title'],
            seo_title=x.get('seo_title'),primary_keyword=x.get('primary_keyword'),seo_ready=bool(x.get('seo_title'))) for x in q],ensure_ascii=False));return
    if act=='get':
        x=[x for x in q if x['slug']==data.get('slug')]
        if not x:raise ValueError('not found')
        print(json.dumps(x[0],ensure_ascii=False));return
    if act=='pages':
        print(json.dumps(site_pages(),ensure_ascii=False));return
    if act in ('add','replace'):
        items=data.get('items') if type(data)==dict else (data if type(data)==list else [data])
        if type(items)!=list or not 1<=len(items)<=200:raise ValueError('batch size 1-200')
        pages=site_pages();new=list(q)
        for d in items:
            out['warnings']+=check(d,new,pages,act=='replace')
            if act=='replace':
                i=[k for k,x in enumerate(new) if x['slug']==d['slug']]
                if not i:raise ValueError(d['slug']+': not in queue, use add')
                old=new[i[0]];history(old,'replace')
                d['day']=old['day'];d['modified']=today
                if old.get('now'):d['now']=old['now']
                if old['day']>today:d.pop('modified')
                new[i[0]]=d
            else:
                plus=lambda day,n:(datetime.fromisoformat(day)+timedelta(days=n)).date().isoformat()
                step=1 if len(new)<DAILY_FIRST else STEP
                d['day']=max([plus(x['day'],step) for x in new]+[plus(today,1)])
                new.append(d)
            out['done'].append([d['slug'],d['day']])
        save(new);q=new
    elif act=='publish_now':
        slugs=data.get('slugs') or [data.get('slug')]
        used=sum(1 for x in q if x.get('now')==today)
        if used+len(slugs)>NOW_PER_DAY:raise ValueError('publish_now limit %d per day, used %d'%(NOW_PER_DAY,used))
        for s in slugs:
            pend=sorted([x for x in q if not is_live(x,n)],key=lambda x:x['day'])
            x=[x for x in pend if x['slug']==s]
            if not x:raise ValueError(str(s)+': not pending')
            days=[p['day'] for p in pend]
            rest=[p for p in pend if p is not x[0]]
            for p,dd in zip(rest,days):p['day']=dd
            x[0]['day']=today;x[0]['now']=today
            out['done'].append([s,today,url(x[0])])
        save(q)
    elif act!='status':raise ValueError('unknown action '+str(act))
    pend=sorted([x for x in q if not is_live(x,n)],key=lambda x:x['day'])
    out.update(site=CFG['base'],published=len(q)-len(pend),pending=len(pend),pending_without_seo=sum(1 for d in pend if not d.get('seo_title')),
        next_day=pend[0]['day'] if pend else None,last_day=pend[-1]['day'] if pend else None,
        publish_time='%02d:00 Europe/Moscow'%HOUR,every_days=STEP,**({'daily_first':DAILY_FIRST} if DAILY_FIRST else {}),publish_now_left_today=NOW_PER_DAY-sum(1 for x in q if x.get('now')==today))
    print(json.dumps(out,ensure_ascii=False))
try:run()
except (ValueError,TypeError,KeyError,AttributeError) as e:sys.exit('Rejected (whole batch, nothing saved): '+str(e)[:400])
