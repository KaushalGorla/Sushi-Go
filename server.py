"""Sushi Go-inspired multiplayer game, standard-library Python 3.10+."""
import json, random, secrets, string, time, threading, os
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from collections import Counter

ROOT=Path(__file__).parent/'public'
LOCK=threading.RLock(); ROOMS={}
TYPES={'tempura':14,'sashimi':14,'dumpling':14,'maki1':6,'maki2':12,'maki3':8,'egg':5,'salmon':10,'squid':5,'pudding':10,'wasabi':6,'chopsticks':4}
NIGIRI={'egg':1,'salmon':2,'squid':3}; ALPHABET='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'

def deck():
    d=[{'id':i,'type':t} for i,t in enumerate(t for t,n in TYPES.items() for _ in range(n))]; random.SystemRandom().shuffle(d); return d

def player(name, bot=False):
    return {'name':name,'token':secrets.token_urlsafe(24),'id':secrets.token_hex(5),'bot':bot,'hand':[],'table':[],'pudding':0,'score':0,'pick':None,'seen':time.time()}

def new_room(name, bots=0):
    while True:
        code=''.join(secrets.choice(ALPHABET) for _ in range(5))
        if code not in ROOMS: break
    p=player(name); r={'code':code,'players':[p],'host':p['id'],'phase':'lobby','round':0,'turn':0,'deck':[],'reveal':[],'results':[],'history':[],'created':time.time(),'updated':time.time(),'deadline':0,'winners':[]}; ROOMS[code]=r
    for i in range(bots): add_bot(r)
    return r,p

def add_bot(r):
    names=['Mochi','Wasabi','Nori','Miso','Bento']; used={p['name'] for p in r['players']}; r['players'].append(player(next(n for n in names if n not in used),True))

def start_round(r):
    r['round']+=1; r['turn']=1; r['phase']='draft'; r['reveal']=[]; r['results']=[]; n=12-len(r['players'])
    for p in r['players']:
        p['hand']=[r['deck'].pop() for _ in range(n)]; p['table']=[]; p['pick']=None
    bots_pick(r)

def count(p,t): return sum(c['type']==t for c in p['table'])
def available_wasabi(p): return any(c['type']=='wasabi' and not c.get('used') for c in p['table'])

def bot_value(p,c,r):
    t=c['type']; left=len(p['hand']); n=count(p,t)
    if t in NIGIRI: v=NIGIRI[t]*(3 if available_wasabi(p) else 1)
    elif t=='tempura': v=5 if n%2 else (2.7 if left>2 else 0)
    elif t=='sashimi': v=10 if n%3==2 else (3.7 if n%3==1 and left>2 else 2.2 if left>4 else .1)
    elif t=='dumpling': v=min(n+1,5) if n<5 else .1; v+=.8 if left>3 and n<5 else 0
    elif t=='wasabi': v=3.6 if left>2 and not available_wasabi(p) else .1
    elif t=='chopsticks': v=2.3 if left>3 and not count(p,t) else .1
    elif t=='pudding': v=2.2+(r['round']-1)*.5+(.8 if p['pudding']<=min(q['pudding'] for q in r['players']) else 0)
    else: v=int(t[-1])*.95
    return v+random.random()*1.6

def bots_pick(r):
    for p in r['players']:
        if p['bot'] and p['pick'] is None:
            ranked=sorted(p['hand'],key=lambda c:bot_value(p,c,r),reverse=True)
            k=2 if len(ranked)>1 and count(p,'chopsticks') and (len(ranked)==2 or random.random()<.55) else 1
            p['pick']=[c['id'] for c in ranked[:k]]

def play_cards(p):
    picked=[next(c for c in p['hand'] if c['id']==i) for i in p['pick']]; ids=set(p['pick']); p['hand']=[c for c in p['hand'] if c['id'] not in ids]
    if len(picked)==2:
        chop=next(c for c in p['table'] if c['type']=='chopsticks'); p['table'].remove(chop); p['hand'].append(chop)
    # Preserve selection order for wasabi/nigiri resolution.
    for c in picked:
        if c['type'] in NIGIRI:
            w=next((w for w in p['table'] if w['type']=='wasabi' and not w.get('used')),None)
            if w: w['used']=True; c['boost']=True
        if c['type']=='pudding': p['pudding']+=1
        p['table'].append(c)
    return picked

def base_score(p):
    cs=Counter(c['type'] for c in p['table']); d=min(cs['dumpling'],5)
    return {'Tempura':cs['tempura']//2*5,'Sashimi':cs['sashimi']//3*10,'Dumplings':d*(d+1)//2,'Nigiri':sum(NIGIRI[c['type']]*(3 if c.get('boost') else 1) for c in p['table'] if c['type'] in NIGIRI),'Maki':0,'Pudding':0}

def round_score(r):
    ps=r['players']; details=[base_score(p) for p in ps]; maki=[sum(int(c['type'][-1]) for c in p['table'] if c['type'].startswith('maki')) for p in ps]
    high=max(maki); top=[i for i,v in enumerate(maki) if v==high and v>0]
    if top:
        for i in top: details[i]['Maki']=6//len(top)
        if len(top)==1:
            second=max((v for v in maki if v<high),default=0); runners=[i for i,v in enumerate(maki) if v==second and v>0]
            for i in runners: details[i]['Maki']=3//len(runners)
    if r['round']==3:
        pud=[p['pudding'] for p in ps]
        if max(pud)!=min(pud):
            top=[i for i,v in enumerate(pud) if v==max(pud)]; low=[i for i,v in enumerate(pud) if v==min(pud)]
            for i in top: details[i]['Pudding']=6//len(top)
            if len(ps)>2:
                for i in low: details[i]['Pudding']=-(6//len(low))
    r['results']=[]
    for p,detail in zip(ps,details):
        total=sum(detail.values()); p['score']+=total; r['results'].append({'id':p['id'],'name':p['name'],'detail':detail,'points':total,'score':p['score'],'pudding':p['pudding']})
    r['history'].append(r['results']); r['phase']='finished' if r['round']==3 else 'round_end'
    if r['phase']=='finished':
        best=max((p['score'],p['pudding']) for p in ps); r['winners']=[p['id'] for p in ps if (p['score'],p['pudding'])==best]

def advance(r):
    ps=r['players']
    if r['phase']=='draft' and all(p['pick'] is not None for p in ps):
        r['reveal']=[{'id':p['id'],'name':p['name'],'cards':play_cards(p)} for p in ps]; r['phase']='reveal'; r['deadline']=time.time()+2.6
    elif r['phase']=='reveal' and time.time()>=r['deadline']:
        if not ps[0]['hand']: round_score(r)
        else:
            hands=[p['hand'] for p in ps]
            for i,p in enumerate(ps): p['hand']=hands[(i-1)%len(ps)]; p['pick']=None
            r['turn']+=1; r['phase']='draft'; bots_pick(r)

def snapshot(r,p):
    advance(r)
    return {'code':r['code'],'you':p['id'],'host':r['host'],'phase':r['phase'],'round':r['round'],'turn':r['turn'],'players':[{'id':q['id'],'name':q['name'],'bot':q['bot'],'score':q['score'],'pudding':q['pudding'],'table':q['table'],'ready':q['pick'] is not None,'online':q['bot'] or time.time()-q['seen']<30} for q in r['players']],'hand':p['hand'],'pick':p['pick'],'canDouble':count(p,'chopsticks')>0 and len(p['hand'])>1,'reveal':r['reveal'],'results':r['results'],'history':r['history'],'winners':r['winners']}

class Handler(BaseHTTPRequestHandler):
    def send_json(self,data,status=200):
        b=json.dumps(data).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=='/api/state':
            q=parse_qs(u.query); self.api('state',{k:v[0] for k,v in q.items()}); return
        path=ROOT / {'/':'index.html','/app.js':'app.js','/style.css':'style.css'}.get(u.path,'__missing__')
        if not path.exists(): self.send_error(404); return
        data=path.read_bytes(); self.send_response(200); self.send_header('Content-Type',{' .html':'text/html','.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8'}[path.suffix]); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        if not self.path.startswith('/api/'): self.send_error(404); return
        try:
            length=int(self.headers.get('Content-Length',0)); assert 0<length<16000; data=json.loads(self.rfile.read(length)); assert isinstance(data,dict)
        except Exception: self.send_json({'error':'Invalid request'},400); return
        self.api(self.path.split('/')[-1],data)
    def api(self,action,data):
        try:
            with LOCK:
                now=time.time()
                for code in list(ROOMS):
                    if now-ROOMS[code]['updated']>86400: del ROOMS[code]
                if action in ('create','join'):
                    name=str(data.get('name','')).strip()[:20] or 'Chef'
                    if action=='create':
                        if len(ROOMS)>=1000: raise ValueError('Server is full. Try later.')
                        r,p=new_room(name)
                        if data.get('practice'):
                            for _ in range(max(1,min(4,int(data.get('bots',2))))): add_bot(r)
                            r['deck']=deck(); start_round(r)
                    else:
                        r=ROOMS.get(str(data.get('code','')).strip().upper())
                        if not r: raise ValueError('Room not found. Check your code.')
                        if r['phase']!='lobby': raise ValueError('This game has already started.')
                        if len(r['players'])>=5: raise ValueError('Room is full.')
                        p=player(name); r['players'].append(p)
                    r['updated']=now; self.send_json({'token':p['token'],'state':snapshot(r,p)}); return
                r=ROOMS.get(str(data.get('code','')).upper()); p=next((p for p in r['players'] if secrets.compare_digest(p['token'],str(data.get('token','')))),None) if r else None
                if not p: self.send_json({'error':'Session expired or room unavailable.'},403); return
                p['seen']=now; r['updated']=now; advance(r)
                if action=='state': pass
                elif action=='pick':
                    if r['phase']!='draft' or p['pick'] is not None or data.get('round')!=r['round'] or data.get('turn')!=r['turn']: raise ValueError('That turn has already ended.')
                    ids=data.get('ids'); hand={c['id'] for c in p['hand']}
                    if not isinstance(ids,list) or not 1<=len(ids)<=2 or any(type(i)!=int or i not in hand for i in ids) or len(set(ids))!=len(ids): raise ValueError('Select valid cards.')
                    if len(ids)==2 and not count(p,'chopsticks'): raise ValueError('You need chopsticks to pick twice.')
                    p['pick']=ids
                elif action in ('start','bot','next','rematch'):
                    if p['id']!=r['host']: raise ValueError('Only the host can do that.')
                    if action=='bot' and r['phase']=='lobby' and len(r['players'])<5: add_bot(r)
                    elif action=='start' and r['phase']=='lobby' and 2<=len(r['players'])<=5: r['deck']=deck(); start_round(r)
                    elif action=='next' and r['phase']=='round_end': start_round(r)
                    elif action=='rematch' and r['phase']=='finished':
                        for q in r['players']: q.update(score=0,pudding=0,table=[],hand=[],pick=None)
                        r.update(round=0,history=[],winners=[],deck=deck()); start_round(r)
                    else: raise ValueError('Action not available right now.')
                else: raise ValueError('Unknown action.')
                self.send_json({'state':snapshot(r,p)})
        except (ValueError,TypeError,KeyError) as e: self.send_json({'error':str(e)},400)
    def log_message(self, format, *args):
        if '/api/state' not in str(args[0] if args else ''):
            super().log_message(format, *args)

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

if __name__=='__main__':
    port=int(os.environ.get('PORT','8000')); print(f'Sushi room running on http://localhost:{port}',flush=True); ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
