import os, sqlite3, json, secrets, hashlib, hmac, time, re, html, datetime, urllib.parse as U
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response, FileResponse
from guide import PAGES,make_pdf
ROOT=Path(__file__).parent; SEED=json.loads((ROOT/'seed.json').read_text()); DB=os.getenv('DATABASE_PATH',str(ROOT/'data'/'portal.db'));Path(DB).parent.mkdir(parents=True,exist_ok=True)
BASE=os.getenv('BASE_URL','http://127.0.0.1:8000').rstrip('/'); OWNER='thekhushaalarora@gmail.com'; SECURE=os.getenv('SECURE_COOKIE','0')=='1'; app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
def conn():
 d=sqlite3.connect(DB,timeout=15);d.row_factory=sqlite3.Row;d.execute('PRAGMA foreign_keys=ON');return d
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def hashkey(x):return hashlib.sha256(x.encode()).hexdigest()
def password(p,s=None):
 s=s or secrets.token_hex(16);return s+':'+hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),600000).hex()
def valid(p,h):return hmac.compare_digest(password(p,h.split(':')[0]),h)
def j(x):return json.dumps(x,ensure_ascii=False)
def log(d,u,a,x):d.execute('INSERT INTO audit VALUES(NULL,?,?,?,?)',(now(),u,a,str(x)))
with conn() as d:
 d.executescript('''PRAGMA journal_mode=WAL;
 CREATE TABLE IF NOT EXISTS users(email TEXT PRIMARY KEY,pw TEXT NOT NULL,role TEXT NOT NULL,referrer TEXT,active INTEGER DEFAULT 1,created TEXT);
 CREATE TABLE IF NOT EXISTS invites(token TEXT PRIMARY KEY,email TEXT,referrer TEXT,expires INTEGER,state TEXT,created TEXT);
 CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,email TEXT,csrf TEXT,expires INTEGER);
 CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,ts TEXT,actor TEXT,action TEXT,detail TEXT);
 CREATE TABLE IF NOT EXISTS stock(id TEXT PRIMARY KEY,name TEXT,site TEXT,source TEXT,usable INTEGER,held INTEGER,home TEXT DEFAULT '',dimensions TEXT DEFAULT '',weight TEXT DEFAULT '',case_id TEXT DEFAULT '',evidence TEXT DEFAULT '',counted TEXT DEFAULT '',by_user TEXT DEFAULT '');
 CREATE TABLE IF NOT EXISTS shows(id TEXT PRIMARY KEY,name TEXT,notes TEXT);
 CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,show_id TEXT REFERENCES shows(id),venue TEXT,loadout TEXT,return_due TEXT,status TEXT DEFAULT 'Open');
 CREATE TABLE IF NOT EXISTS demand(id INTEGER PRIMARY KEY,event TEXT REFERENCES events(id),source_id TEXT,description TEXT,stock_id TEXT REFERENCES stock(id),qty INTEGER,approval TEXT,actor TEXT,ts TEXT,UNIQUE(event,source_id,stock_id));
 CREATE TABLE IF NOT EXISTS moves(id INTEGER PRIMARY KEY,event TEXT REFERENCES events(id),stock_id TEXT REFERENCES stock(id),demand TEXT,qty INTEGER,case_id TEXT,vehicle TEXT,state TEXT,actor TEXT,ts TEXT,intact INTEGER,held INTEGER,missing INTEGER);
 CREATE TABLE IF NOT EXISTS qc(id INTEGER PRIMARY KEY,stock_id TEXT,stage TEXT,result TEXT,note TEXT,actor TEXT,ts TEXT);
 CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY,stock_id TEXT,event TEXT,severity TEXT,note TEXT,actor TEXT,ts TEXT,state TEXT DEFAULT 'Open');
 CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY,owner TEXT,status TEXT,note TEXT,actor TEXT,ts TEXT);
 CREATE TABLE IF NOT EXISTS resources(id INTEGER PRIMARY KEY,title TEXT,url TEXT,actor TEXT);
 CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,n INTEGER,until INTEGER);''')
 for sheet in ['Office stock','Warehouse stock','TLS stock']:
  for r in SEED[sheet]:d.execute('INSERT OR IGNORE INTO stock(id,name,site,source) VALUES(?,?,?,?)',(r['Item ID'],r['Prop / variant'],sheet.replace(' stock',''),j(r)))
 for r in SEED['Show register']:d.execute('INSERT OR IGNORE INTO shows VALUES(?,?,?)',(r['Show ID'],r['Show name'],r.get('Notes','')))

def E(x):return html.escape(str(x if x is not None else 'Not verified'),quote=True)
def a(path,label):return f'<a href="{E(path)}">{E(label)}</a>'
def btn(t):return '<button>'+E(t)+'</button>'
def inp(n,label=None,typ='text',value='',required=True):return f'<label>{E(label or n)}<input type="{typ}" name="{n}" value="{E(value)}" {"required" if required else ""}></label>'
def select(n,opts,label=None):return f'<label>{E(label or n)}<select name="{n}">'+''.join(f'<option value="{E(k)}">{E(v)}</option>' for k,v in opts)+'</select></label>'
def form(u,act,body,title='Save'):return f'<form method="post" action="/action/{act}"><input type="hidden" name="csrf" value="{E(u["csrf"])}">{body}{btn(title)}</form>'
def table(headers,rows):return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+E(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(c)+'</td>' for c in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def rawtable(rows):
 if not rows:return '<p>No records yet.</p>'
 keys=list(dict.fromkeys(k for r in rows for k in r));return table(keys,[[E(r.get(k,'')) for k in keys] for r in rows])
def card(title,body):return f'<section><h2>{E(title)}</h2>{body}</section>'
NAV=[('Dashboard','/'),('Stock','/stock'),('Shows','/shows'),('Requirements','/requirements'),('Events','/events'),('Movement','/movements'),('Storage','/storage'),('Packaging','/packaging'),('QC & repairs','/qc'),('Incidents','/incidents'),('Tasks & decisions','/decisions'),('Training','/training'),('Resources','/resources'),('Team','/team'),('Audit','/audit'),('PDF manual','/manual.pdf')]
CSS='''*{box-sizing:border-box}body{margin:0;background:#f1f4f3;color:#183434;font:15px/1.55 system-ui,sans-serif}header{background:#123330;color:white;padding:20px 4%;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}header b{letter-spacing:3px}header small{color:#b9d9d4}nav{background:#fff;padding:12px 4%;display:flex;flex-wrap:wrap;gap:10px 20px;border-bottom:1px solid #d5e1de;position:sticky;top:0;z-index:2}a{color:#126e72;font-weight:600;text-decoration:none}a:hover{text-decoration:underline}main{max-width:1350px;margin:0 auto;padding:26px 4% 64px}h1{font-size:clamp(25px,4vw,40px);letter-spacing:-1.5px;margin:0 0 12px}h2{font-size:18px;margin:0 0 12px}section{background:white;border:1px solid #d6e2df;border-radius:14px;padding:20px;margin:15px 0;box-shadow:0 4px 12px #12333008}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}.grid section{margin:0}.num{font-size:34px;font-weight:700;display:block}.notice{background:#fff5df;border-left:4px solid #d9a340;padding:12px 16px;margin:16px 0}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:10px 12px;border-bottom:1px solid #e3eae8;text-align:left;vertical-align:top}th{background:#eaf2f0;white-space:nowrap}form{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:14px 0}label{display:flex;flex-direction:column;gap:4px;flex:1 1 170px;font-size:13px;font-weight:600}input,select{width:100%;font:inherit;background:white;border:1px solid #9eb5b0;border-radius:7px;padding:10px}button{border:0;border-radius:7px;padding:11px 17px;color:white;background:#14776d;font:600 14px system-ui;cursor:pointer}code{overflow-wrap:anywhere}small{color:#54716e}.tag{color:#946b12;font-weight:650}footer{color:#54716e;font-size:12px;margin-top:32px}header form{margin:0}header a{color:#b9d9d4}'''
def page(title,body,u=None,status=200):
 nav='<nav>'+''.join(a(p,n) for n,p in NAV if n!='Audit' or u and u['role']=='owner')+'</nav>' if u else ''
 user=(E(u['email'])+' · '+E(u['role'])+form(u,'logout','', 'Sign out')) if u else a('/login','Sign in')
 return HTMLResponse(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{E(title)} | PLAY PAUSE</title><style>{CSS}</style></head><body><header><div><b>PLAY PAUSE</b><br><small>PRODUCTION LOGISTICS / PRIVATE PILOT</small></div><div>{user}</div></header>{nav}<main><h1>{E(title)}</h1>{body}<footer>Source quantities are unverified until physically counted. Field pilot • no public sharing.</footer></main></body></html>',status_code=status)
def redirect(p='/'):return RedirectResponse(p,303)
def session(d,r):
 tok=r.cookies.get('pp','');return d.execute('SELECT u.*,s.csrf FROM sessions s JOIN users u ON u.email=s.email WHERE s.token=? AND s.expires>? AND u.active=1',(hashkey(tok),int(time.time()))).fetchone()
def login_response(d,email):
 token=secrets.token_urlsafe(32);d.execute('INSERT INTO sessions VALUES(?,?,?,?)',(hashkey(token),email,secrets.token_urlsafe(24),int(time.time())+12*3600));res=redirect();res.set_cookie('pp',token,httponly=True,secure=SECURE,samesite='strict',max_age=43200);return res
def rate(d,key):
 t=int(time.time());row=d.execute('SELECT * FROM attempts WHERE key=?',(key,)).fetchone();n=row['n'] if row and row['until']>t else 0
 if n>=8:raise ValueError('Too many attempts; retry in 15 minutes.')
 d.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?)',(key,n+1,row['until'] if n else t+900));d.commit()
def email(s):
 s=s.strip().lower()
 if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',s) or len(s)>254:raise ValueError('Enter a valid email.')
 return s
def packaging(name):
 n=name.lower()
 for terms,fam,q in [(['tv','screen','monitor'],'Fitted screen case; manufacturer upright handling','tv padded transport case'),(['lamp','light','fixture'],'Rigid padded divided crate; protect shade and cable','padded equipment case foam'),(['mug','bowl','glass','cup','jar'],'Divided padded crate; isolate fragile pieces','divided storage box foam'),(['curtain','rug','fabric','roll','cloth'],'Dry labelled roll or padded textile bag','fabric storage bag roll'),(['card','paper','envelope','sticker','sunboard'],'Rigid flat sleeve or document case','rigid document storage box'),(['table','chair','stool','riser','podium','platform'],'Moving blanket, corners, rated dolly; verify load','moving blankets furniture corner protectors'),(['stand','tripod'],'Padded long bag; cap ends','padded tripod stand bag'),(['cable','wire','mic','remote'],'Labelled organiser with padding','cable organiser equipment case')]:
  if any(t in n for t in terms):return fam,'https://www.amazon.in/s?k='+U.quote_plus(q)
 return 'Measure and trial lidded tote or custom insert','https://www.amazon.in/s?k=stackable+lidded+storage+box+foam'
def demand_opts(d):return [(str(x['id']),f"{x['event']} · {x['source_id']} · {x['description']} · {x['qty']} approved") for x in rows(d,"SELECT demand.* FROM demand JOIN events ON events.id=demand.event WHERE events.status='Open' ORDER BY demand.event,demand.id")]
def stock_opts(d):return [(x['id'],x['id']+' · '+x['name']) for x in d.execute('SELECT * FROM stock ORDER BY site,id')]
def event_opts(d):return [(x['id'],x['id']+' · '+x['show_id']) for x in d.execute("SELECT * FROM events WHERE status='Open'")]
def reserved(d,id):return d.execute("SELECT coalesce(sum(qty),0) FROM moves WHERE stock_id=? AND state NOT IN ('Closed','Cancelled')",(id,)).fetchone()[0]
def rows(d,sql,args=()):return d.execute(sql,args).fetchall()
def stock_url(id):return '/prop/'+U.quote(id,safe='')
@app.middleware('http')
async def headers(r,call_next):
 response=await call_next(r);response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff';response.headers['X-Frame-Options']='DENY';response.headers['Referrer-Policy']='no-referrer';response.headers['Content-Security-Policy']="default-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";return response
@app.get('/health')
def health():return {'ok':True}
@app.get('/login')
def login():return page('Sign in','<section><form method="post" action="/auth/login">'+inp('email','Email','email')+inp('password','Password','password')+btn('Sign in')+'</form>'+a('/setup','First owner setup')+'</section>')
@app.get('/setup')
def setup():
 with conn() as d:
  if d.execute('SELECT 1 FROM users LIMIT 1').fetchone():return page('Setup closed',a('/login','Sign in'))
 return page('Activate owner',f'<section><p>Owner: {E(OWNER)}. A private bootstrap token is required.</p><form method="post" action="/auth/setup">'+inp('token','Bootstrap token','password')+inp('password','New password (12+ characters)','password')+btn('Activate')+'</form></section>')
@app.get('/invite/{token}')
def invite(token:str):
 with conn() as d:
  row=d.execute("SELECT * FROM invites WHERE token=? AND state='Pending' AND expires>?",(hashkey(token),int(time.time()))).fetchone()
  if not row:return page('Invitation unavailable','Ask your referrer for a new link.',status=400)
  return page('Accept invitation',f'<section><p>{E(row["email"])} · referred by {E(row["referrer"])}</p><form method="post" action="/auth/invite"><input type="hidden" name="token" value="{E(token)}">'+inp('password','Choose password (12+ characters)','password')+btn('Accept invitation')+'</form></section>')
async def fields(r):
 b=await r.body()
 if len(b)>100000:raise ValueError('Request too large.')
 return {k:v[-1] for k,v in U.parse_qs(b.decode(),keep_blank_values=True).items()}
@app.post('/auth/{kind}')
async def auth(kind:str,r:Request):
 try:
  f=await fields(r);p=f.get('password','');origin=r.headers.get('origin');
  if origin and origin.rstrip('/')!=BASE:raise ValueError('Origin mismatch. Set BASE_URL correctly.')
  if len(p)>256 or not p:raise ValueError('Invalid password.')
  with conn() as d:
   rate(d,kind+':'+(r.client.host if r.client else 'unknown'));d.execute('BEGIN IMMEDIATE')
   if kind=='login':
    e=email(f.get('email',''));row=d.execute('SELECT * FROM users WHERE email=? AND active=1',(e,)).fetchone()
    if not row or not valid(p,row['pw']):raise ValueError('Invalid credentials.')
   elif kind=='setup':
    e=OWNER;secret=os.getenv('BOOTSTRAP_TOKEN','')
    if len(secret)<24 or not hmac.compare_digest(secret,f.get('token','')) or d.execute('SELECT 1 FROM users LIMIT 1').fetchone():raise ValueError('Setup not authorised.')
    if len(p)<12:raise ValueError('Password must be at least 12 characters.')
    d.execute('INSERT INTO users VALUES(?,?,?,?,?,?)',(e,password(p),'owner',None,1,now()));log(d,e,'owner activated',e)
   elif kind=='invite':
    token=hashkey(f.get('token',''));row=d.execute("SELECT i.* FROM invites i JOIN users u ON u.email=i.referrer WHERE i.token=? AND i.state='Pending' AND i.expires>? AND u.active=1",(token,int(time.time()))).fetchone()
    if not row or len(p)<12:raise ValueError('Invalid or expired invite, or password too short.')
    e=row['email'];d.execute('INSERT INTO users VALUES(?,?,?,?,?,?)',(e,password(p),'member',row['referrer'],1,now()));d.execute("UPDATE invites SET state='Accepted' WHERE token=?",(token,));log(d,e,'invite accepted',row['referrer'])
   else:raise ValueError('Unknown action.')
   return login_response(d,e)
 except (ValueError,sqlite3.IntegrityError) as exc:return page('Unable to continue',E(exc)+'<p>'+a('/login','Return to sign in')+'</p>',status=400)
@app.get('/manual.pdf')
def manual(r:Request):
 with conn() as d:
  if not session(d,r):return redirect('/login')
 return Response(make_pdf(BASE),media_type='application/pdf',headers={'Content-Disposition':'inline; filename="PLAY_PAUSE_Portal_Manual.pdf"'})
@app.get('/source/{name}')
def source(name:str,r:Request):
 with conn() as d:
  if not session(d,r):return redirect('/login')
 p=ROOT/'sources'/name
 if p.parent!=ROOT/'sources' or not p.is_file():return page('Not available','File not recovered.',status=404)
 return FileResponse(p,filename=p.name)
@app.get('/backup.json')
def backup(r:Request):
 with conn() as d:
  u=session(d,r)
  if not u:return redirect('/login')
  if u['role']!='owner':return page('Forbidden','Owner only.',u,403)
  data={t:[dict(x) for x in rows(d,'SELECT * FROM '+t)] for t in ['stock','shows','events','demand','moves','qc','incidents','decisions','resources','audit']};data['members']=[dict(x) for x in rows(d,'SELECT email,role,referrer,active,created FROM users')]
  return Response(j(data),media_type='application/json',headers={'Content-Disposition':'attachment; filename="playpause-data.json"'})
@app.get('/prop/{id:path}')
def prop(id:str,r:Request):
 with conn() as d:
  u=session(d,r)
  if not u:return redirect('/login')
  x=d.execute('SELECT * FROM stock WHERE id=?',(id,)).fetchone()
  if not x:return page('Not found','Unknown stock ID.',u,404)
  s=json.loads(x['source']);fam,link=packaging(x['name']);body=card('Source record',rawtable([s]))+card('Verified passport',f'<p>Site: {E(x["site"])} · Counted by: {E(x["by_user"] or "not yet")}, {E(x["counted"] or "not yet")} · Reserved: {reserved(d,id)}</p>'+form(u,'count',f'<input type="hidden" name="id" value="{E(id)}">'+inp('usable','Usable qty','number',x['usable'] if x['usable'] is not None else '')+inp('held','Held qty','number',x['held'] if x['held'] is not None else '')+inp('home','Exact zone/rack/bin',value=x['home'])+inp('dimensions','L × W × H + units',value=x['dimensions'])+inp('weight','Weight + units',value=x['weight'])+inp('case_id','Case / bag ID',value=x['case_id'],required=False)+inp('evidence','Count & QC evidence',value=x['evidence']),'Save verified passport'))+card('Proposed packaging',E(fam)+'<p>'+a(link,'Amazon India search (unverified)')+'</p>')+card('Movement history',rawtable([dict(z) for z in rows(d,'SELECT * FROM moves WHERE stock_id=? ORDER BY id DESC',(id,))]))+card('QC history',rawtable([dict(z) for z in rows(d,'SELECT * FROM qc WHERE stock_id=? ORDER BY id DESC',(id,))]))
  return page(x['id']+' / '+x['name'],body,u)
@app.get('/')
@app.get('/{view}')
def views(r:Request,view:str=''):
 with conn() as d:
  u=session(d,r)
  if not u:return redirect('/login')
  owner=u['role']=='owner';body='';title=dict((p.strip('/'),n) for n,p in NAV).get(view,'Dashboard')
  if view=='':
   metrics=[('Source stock records',d.execute('SELECT count(*) FROM stock').fetchone()[0],'/stock'),('Verified records',d.execute('SELECT count(*) FROM stock WHERE usable IS NOT NULL').fetchone()[0],'/stock'),('Source requirements',len(SEED['Requirements']),'/requirements'),('Open events',d.execute("SELECT count(*) FROM events WHERE status='Open'").fetchone()[0],'/events'),('Active movement lines',d.execute("SELECT count(*) FROM moves WHERE state NOT IN ('Closed','Cancelled')").fetchone()[0],'/movements'),('Open incidents',d.execute("SELECT count(*) FROM incidents WHERE state='Open'").fetchone()[0],'/incidents')];body='<div class="notice">Field pilot: only physically verified records can be reserved. Original workbook preserved; live changes are stored in this portal database.</div><div class="grid">'+''.join(card(n,f'<span class="num">{v}</span>'+a(p,'Open module')) for n,v,p in metrics)+'</div>'+card('Operational flow',' → '.join(a(p,n) for n,p in [('Show','/shows'),('Event','/events'),('Stock','/stock'),('QC','/qc'),('Movement','/movements'),('Incidents','/incidents'),('Review','/decisions')]))+card('Start with the field manual',a('/manual.pdf','Open clickable PDF')+' · '+a('/resources','Original documents'))
  elif view=='stock':
   q=r.query_params.get('q','').strip().lower();site=r.query_params.get('site','');rs=[x for x in rows(d,'SELECT * FROM stock ORDER BY site,id') if (not q or q in (x['id']+' '+x['name']+' '+x['source']).lower()) and (not site or x['site']==site)];body='<form method="get">'+inp('q','Search ID, name, brand',value=q,required=False)+select('site',[('','All sites'),('Office','Office'),('Warehouse','Warehouse'),('TLS','TLS')],'Site')+btn('Search')+'</form><p id="passport">Select an item ID to open its passport.</p>'+table(['ID','Prop','Site','Reported qty','Verified usable','Held','Reserved','Home'],[[a(stock_url(x['id']),x['id']),E(x['name']),E(x['site']),E(json.loads(x['source']).get('PDF quantity','Unknown')),E(x['usable']),E(x['held']),E(reserved(d,x['id'])),E(x['home'] or 'Pending')] for x in rs])+card('Register new physical stock',form(u,'newstock',inp('id','Unique stock ID')+inp('name','Prop name')+select('site',[(s,s) for s in ['Office','Warehouse','TLS','Other']],'Site')+inp('note','Source / purchase evidence'),'Add stock'))
  elif view=='shows':body=rawtable([dict(x) for x in rows(d,'SELECT * FROM shows')])+card('Register show',form(u,'show',inp('id','Stable show code')+inp('name','Official show name')+inp('notes','Lifecycle / aliases / source'),'Add show'))
  elif view=='requirements':body=card('Approve and map event demand',form(u,'demand',select('event',event_opts(d),'Event')+inp('source_id','Source requirement ID / new demand code')+inp('description','Approved prop description')+select('stock',stock_opts(d),'Matched physical stock')+inp('qty','Approved quantity','number')+inp('approval','Producer approval / evidence'),'Record approved demand'))+card('Approved event demand',rawtable([dict(x) for x in rows(d,'SELECT * FROM demand ORDER BY id DESC')]))+card('Original source requirements','<p>Source demand only; do not add these quantities to stock. Confirm producer approval before mapping an event demand.</p>'+rawtable(SEED['Requirements']))
  elif view=='events':body=rawtable([dict(x) for x in rows(d,'SELECT * FROM events')])+card('Create event',form(u,'event',inp('id','Unique event ID')+select('show',[(x['id'],x['name']) for x in rows(d,'SELECT * FROM shows')],'Show')+inp('venue','Venue')+inp('loadout','Load-out','datetime-local')+inp('return_due','Return due','datetime-local'),'Create event'))+card('Close event',form(u,'closeevent',select('event',event_opts(d),'Event')+inp('note','Closure evidence'),'Close after reconciliation'))+card('Approve demand and reserve stock',a('/requirements','Map approved demand')+' · '+a('/movements','Open movement workspace'))
  elif view=='movements':
   body=card('Reserve approved demand',form(u,'reserve',select('event',event_opts(d),'Open event')+select('stock',stock_opts(d),'Stock')+select('demand',demand_opts(d),'Approved event demand')+inp('qty','Quantity','number')+inp('case','Case / bag')+inp('vehicle','Vehicle'),'Reserve'))+card('Movement lines',table(['Line','Event','Stock','Qty','Case','Vehicle','State','Last actor / time','Next action'],[[E(x['id']),E(x['event']),a(stock_url(x['stock_id']),x['stock_id']),E(x['qty']),E(x['case_id']),E(x['vehicle']),E(x['state']),E(x['actor']+' '+x['ts']),form(u,'move',f'<input type="hidden" name="id" value="{x["id"]}">'+select('next',[(z,z) for z in {'Reserved':['QC passed','Cancelled'],'QC passed':['Dispatched','Cancelled'],'Dispatched':['Received'],'Received':['Returned'],'Returned':['Closed']}.get(x['state'],[])],'Transition')+(inp('intact','Intact qty','number')+inp('held','Damaged/held qty','number')+inp('missing','Missing qty','number') if x['state']=='Received' else '')+inp('note','Evidence / receiver / signoff'),'Record') if x['state'] not in ['Closed','Cancelled'] else 'Complete'] for x in rows(d,'SELECT * FROM moves ORDER BY id DESC')]))
  elif view=='storage':body=card('Office open kitchen','Long arm 7.080 ft × 1.975 ft; 1.9 ft clear height reported. Short arm 5.105 ft, sink obstruction ~46% unverified. Upper shelf compartments 2.5 × 1 × 0.89 ft reported. Verify endpoints and actual clear opening.')+card('Chhattarpur warehouse','Keep clear movement routes; trial common, AKG, Lie Hard, fragile, archive, QC hold and staging zones. Trial tape 35.66 m net / 41.01 m with allowance. Not a surveyed plan.')+card('Box trial','One sample then two working boxes; 62 × 45 × 38 cm example, 2–5 possible office positions. No large-box allocation on shallow warehouse racks until fit/load test.')+card('Original planning material',a('/source/Play_Pause_Storage_Vision_Board.pdf','Storage vision board')+' · '+a('/source/Play_Pause_Box_Calculator.xlsx','Box calculator')+' · '+a('/stock','Assign verified homes'))
  elif view=='packaging':body='<div class="notice">New family-level suggestions, not the recovered 123-row matrix. Verify fit, weight and load ratings. No prices or products confirmed.</div>'+table(['Stock','Prop','Proposed packaging','Search'],[[a(stock_url(x['id']),x['id']),E(x['name']),E(packaging(x['name'])[0]),a(packaging(x['name'])[1],'Amazon India')] for x in rows(d,'SELECT * FROM stock')])+card('Movement equipment',' · '.join(a('https://www.amazon.in/s?k='+U.quote_plus(q),q) for q in ['platform trolley','furniture dolly','rated ratchet straps','moving blankets','foam corner guards','label holders','rigid transport cases','cable organiser']))
  elif view=='qc':body=card('Record inspection / repair',form(u,'qc',select('stock',stock_opts(d),'Stock')+select('stage',[(x,x) for x in ['Receipt','Pre-dispatch','Venue','Return','Repair','Retest','Cleaning']],'Stage')+select('result',[(x,x) for x in ['Pass','Fail','Hold','Work recorded']],'Result')+inp('note','Check, evidence and next step'),'Log QC'))+rawtable([dict(x) for x in rows(d,'SELECT * FROM qc ORDER BY id DESC')])+card('Handling guides',rawtable(SEED['Handling guide']))
  elif view=='incidents':body=card('Report urgent issue',form(u,'incident',select('stock',[('','General')]+stock_opts(d),'Stock')+select('event',[('','General')]+event_opts(d),'Event')+select('severity',[(x,x) for x in ['Urgent','High','Normal']],'Priority')+inp('note','Issue, location and immediate action'),'Report'))+table(['ID','Stock','Event','Priority','Issue','Reporter','Status','Close'],[[E(x['id']),E(x['stock_id']),E(x['event']),E(x['severity']),E(x['note']),E(x['actor']),E(x['state']),form(u,'closeincident',f'<input type="hidden" name="id" value="{x["id"]}">'+inp('note','Resolution evidence'),'Close') if owner and x['state']=='Open' else '—'] for x in rows(d,'SELECT * FROM incidents ORDER BY id DESC')])+card('Contingencies',rawtable(SEED['Contingencies']))
  elif view=='decisions':
   merged=[(x['Question ID'],x['Question / missing information']) for x in SEED['Clarifications']]+[(x['Task or issue ID'],x['Action / deliverable']) for x in SEED['Tasks']];ds={x['id']:dict(x) for x in rows(d,'SELECT * FROM decisions')};body=card('Record response',form(u,'decision',select('id',[(k,k+' · '+v[:75]) for k,v in merged],'Decision/task')+inp('owner','Accountable owner')+select('status',[(x,x) for x in ['Open','In progress','Resolved']],'Status')+inp('note','Evidence / response'),'Update'))+table(['ID','Question / task','Owner','Status','Response'],[[E(k),E(v),E(ds.get(k,{}).get('owner','Pending')),E(ds.get(k,{}).get('status','Open')),E(ds.get(k,{}).get('note',''))] for k,v in merged])
  elif view=='training':body=''.join(card(t,E(s)) for t,s in [('01 Sort & count','Separate show, shared, brand, archive and hold. Record each unique ID and physical count.'),('02 Pick & inspect','Retrieve without blocking aisles. Test condition and matching accessories; isolate failures.'),('03 Pack & label','Use fitted protection, case ID, item list, orientation and measured fit.'),('04 Load & restrain','Inspect route and vehicle; use trained handlers, rated equipment, safe load restraint. Never lift beyond capacity.'),('05 Receive & use','Receiver verifies manifest, condition and quantity. Notify production lead of discrepancies.'),('06 Return & restore','Reconcile, clean, repair/retest, pack and return to labelled home. Record exceptions.'),('07 Urgent reporting','Stop unsafe action; call supervisor, secure area, log urgent incident and owner.')])+card('Original crew guidance',a('/source/Play_Pause_Inventory_Operating_Plan.pdf','Operating plan')+' · '+a('/source/Inventory_Team_Consultation_Report_v3.pdf','Consultation report')+' · '+a('/manual.pdf','Portal manual')+'<p>Animated V3 MP4s and original interactive manual not recovered as downloadable files. Register approved links in Resources.</p>')
  elif view=='resources':
   missing=['PLAY_PAUSE_Master_Vision_Book.pdf','PLAY_PAUSE_Master_Package.zip','PLAY_PAUSE_Offline_Hub.html','Field Planning Register','Inventory Control Hub (original Markdown)','Prop Storage Amazon Matrix.xlsx','Complete Prop Storage Amazon Catalogue.pdf','Animated Training V3 MP4 package','Animated Inventory Manual.html','Detailed Movement Engineering PDF','Original field photos/videos and AKG images','Crew Manual and extended clarifications'];body=card('Recovered originals',table(['File','Availability'],[[a('/source/'+U.quote(p.name),p.name),'Bundled original'] for p in sorted((ROOT/'sources').iterdir())]))+card('Pending recovery',table(['Resource','Status'],[[E(x),'Original bytes unavailable; add authorised link'] for x in missing]))+card('Approved external links',table(['Title','Link','Added by'],[[E(x['title']),a(x['url'],'Open resource'),E(x['actor'])] for x in rows(d,'SELECT * FROM resources')]))+(card('Add resource link',form(u,'resource',inp('title','Resource title')+inp('url','Private HTTPS link','url'),'Register link')) if owner else '')+card('Workbook source tabs', ' · '.join(a('/source-tab?name='+U.quote(k),k) for k in SEED))
  elif view=='source-tab':
   title='Source workbook tab';key=r.query_params.get('name','');body=card(key,rawtable(SEED.get(key,[])))
  elif view=='team':
   body=card('Invite a colleague',f'<p>Your referral email: <b>{E(u["email"])}</b>. All active members may invite new members. Owner alone manages access.</p>'+form(u,'invite',inp('email','Invitee email','email'),'Generate private invitation'))+card('Referral directory',table(['Email','Role','Referred by','Status','Action'],[[E(x['email']),E(x['role']),E(x['referrer'] or 'Root owner'),'Active' if x['active'] else 'Disabled',form(u,'toggle',f'<input type="hidden" name="email" value="{E(x["email"])}">','Disable' if x['active'] else 'Enable') if owner and x['role']!='owner' else '—'] for x in rows(d,'SELECT email,role,referrer,active FROM users') if owner or x['email']==u['email'] or x['referrer']==u['email']]))+('<div id="admin">'+card('Admin / pending invitations',table(['Invitee','Referrer','State','Expires','Action'],[[E(x['email']),E(x['referrer']),E(x['state']),E(datetime.datetime.fromtimestamp(x['expires'],datetime.timezone.utc).isoformat()),form(u,'revoke',f'<input type="hidden" name="token" value="{E(x["token"])}">','Revoke') if x['state']=='Pending' else '—'] for x in rows(d,'SELECT * FROM invites')]))+'</div>' if owner else '')
  elif view=='audit':
   if not owner:return page('Forbidden','Owner only.',u,403)
   body=card('Operational backup',a('/backup.json','Download JSON backup (no passwords/tokens)'))+rawtable([dict(x) for x in rows(d,'SELECT * FROM audit ORDER BY id DESC LIMIT 500')])
  else:return page('Not found',a('/','Dashboard'),u,404)
  return page(title,body,u)
@app.post('/action/{kind}')
async def action(kind:str,r:Request):
 try:
  f=await fields(r)
  with conn() as d:
   d.execute('BEGIN IMMEDIATE');u=session(d,r)
   if not u:return redirect('/login')
   actor=u['email'];owner=u['role']=='owner'
   if not hmac.compare_digest(u['csrf'],f.get('csrf','')):raise ValueError('Session or form token expired.')
   def val(k,required=True):
    x=f.get(k,'').strip()
    if (required and not x) or len(x)>2000:raise ValueError('Check field: '+k)
    return x
   def number(k):
    x=int(val(k));
    if x<0 or x>1000000:raise ValueError('Quantity must be 0–1,000,000.')
    return x
   def get(sql,args):
    x=d.execute(sql,args).fetchone()
    if not x:raise ValueError('Record not found.')
    return x
   def own():
    if not owner:raise ValueError('Owner permission required.')
   dest='/';detail=''
   if kind=='logout':
    d.execute('DELETE FROM sessions WHERE token=?',(hashkey(r.cookies.get('pp','')),));res=redirect('/login');res.delete_cookie('pp');return res
   elif kind=='invite':
    e=email(val('email'));t=int(time.time());
    if d.execute('SELECT 1 FROM users WHERE email=?',(e,)).fetchone() or d.execute("SELECT 1 FROM invites WHERE email=? AND state='Pending' AND expires>?",(e,t)).fetchone():raise ValueError('Email already registered or has an active invitation.')
    if d.execute("SELECT count(*) FROM invites WHERE referrer=? AND expires>? AND state='Pending'",(actor,t)).fetchone()[0]>=20:raise ValueError('Too many pending invitations.')
    token=secrets.token_urlsafe(32);d.execute('INSERT INTO invites VALUES(?,?,?,?,?,?)',(hashkey(token),e,actor,t+7*86400,'Pending',now()));log(d,actor,'invited',e);url=BASE+'/invite/'+token;mail='mailto:'+U.quote(e,safe='@')+'?subject='+U.quote('Play Pause private portal invitation')+'&body='+U.quote('You have been invited by '+actor+'. Open this private, single-use link within seven days:\n'+url+'\nDo not forward it.');return page('Private invitation created',card('Send privately',f'<p>Invitee: {E(e)} · Referrer: {E(actor)}</p><p>One-time link (copy now; only its hash is stored):</p><code>{E(url)}</code><p>{a(mail,"Open email draft")} · {a("/team","Return to team")}</p><p>No email has been sent automatically.</p>'),u)
   elif kind=='toggle':
    own();e=email(val('email'));x=get('SELECT * FROM users WHERE email=?',(e,));
    if x['role']=='owner':raise ValueError('Root owner cannot be disabled.')
    d.execute('UPDATE users SET active=? WHERE email=?',(1-x['active'],e));d.execute('DELETE FROM sessions WHERE email=?',(e,));
    if x['active']:d.execute("UPDATE invites SET state='Revoked' WHERE referrer=? AND state='Pending'",(e,))
    dest='/team';detail=e
   elif kind=='revoke':own();detail=val('token');d.execute("UPDATE invites SET state='Revoked' WHERE token=? AND state='Pending'",(detail,));dest='/team';detail='Pending invitation revoked'
   elif kind=='newstock':
    id=val('id');name=val('name');site=val('site');
    if site not in ['Office','Warehouse','TLS','Other']:raise ValueError('Invalid site.')
    d.execute('INSERT INTO stock(id,name,site,source) VALUES(?,?,?,?)',(id,name,site,j({'Item ID':id,'Prop / variant':name,'Source evidence':val('note')})));dest=stock_url(id);detail=id
   elif kind=='count':
    id=val('id');get('SELECT * FROM stock WHERE id=?',(id,));
    if reserved(d,id):raise ValueError('Open movement exists; complete reconciliation before changing baseline.')
    d.execute('UPDATE stock SET usable=?,held=?,home=?,dimensions=?,weight=?,case_id=?,evidence=?,counted=?,by_user=? WHERE id=?',(number('usable'),number('held'),val('home'),val('dimensions'),val('weight'),val('case_id',False),val('evidence'),now(),actor,id));dest=stock_url(id);detail=id
   elif kind=='show':
    id=val('id').upper();d.execute('INSERT INTO shows VALUES(?,?,?)',(id,val('name'),val('notes')));dest='/shows';detail=id
   elif kind=='event':
    id=val('id');start=val('loadout');end=val('return_due');
    if datetime.datetime.fromisoformat(end)<=datetime.datetime.fromisoformat(start):raise ValueError('Return due must be after load-out.')
    d.execute('INSERT INTO events(id,show_id,venue,loadout,return_due) VALUES(?,?,?,?,?)',(id,val('show'),val('venue'),start,end));dest='/events';detail=id
   elif kind=='closeevent':
    id=val('event');get("SELECT * FROM events WHERE id=? AND status='Open'",(id,));
    if d.execute("SELECT 1 FROM moves WHERE event=? AND state NOT IN ('Closed','Cancelled')",(id,)).fetchone() or d.execute("SELECT 1 FROM incidents WHERE event=? AND state='Open'",(id,)).fetchone():raise ValueError('Open movements or incidents remain.')
    d.execute("UPDATE events SET status='Closed' WHERE id=?",(id,));dest='/events';detail=id+' '+val('note')
   elif kind=='demand':
    ev=val('event');st=val('stock');get("SELECT * FROM events WHERE id=? AND status='Open'",(ev,));get('SELECT * FROM stock WHERE id=?',(st,));qty=number('qty')
    if qty<=0:raise ValueError('Approved quantity must be positive.')
    c=d.execute('INSERT INTO demand(event,source_id,description,stock_id,qty,approval,actor,ts) VALUES(?,?,?,?,?,?,?,?)',(ev,val('source_id'),val('description'),st,qty,val('approval'),actor,now()));dest='/requirements';detail='Demand '+str(c.lastrowid)
   elif kind=='reserve':
    ev=val('event');st=val('stock');qty=number('qty');get("SELECT * FROM events WHERE id=? AND status='Open'",(ev,));x=get('SELECT * FROM stock WHERE id=?',(st,));
    if qty<=0 or x['usable'] is None or qty>x['usable']-reserved(d,st):raise ValueError('Insufficient verified usable balance. Reservations remain blocked until physical count.')
    latest=d.execute("SELECT result FROM qc WHERE stock_id=? AND result IN ('Pass','Fail','Hold') ORDER BY id DESC LIMIT 1",(st,)).fetchone()
    if latest and latest['result'] in ['Fail','Hold']:raise ValueError('Latest QC is held/failed; retest before reserving.')
    dem=get('SELECT * FROM demand WHERE id=? AND event=? AND stock_id=?',(number('demand'),ev,st));demandused=d.execute("SELECT coalesce(sum(qty),0) FROM moves WHERE demand=? AND state!='Cancelled'",(str(dem['id']),)).fetchone()[0]
    if qty+demandused>dem['qty']:raise ValueError('Exceeds approved demand quantity.')
    c=d.execute("INSERT INTO moves(event,stock_id,demand,qty,case_id,vehicle,state,actor,ts) VALUES(?,?,?,?,?,?, 'Reserved',?,?)",(ev,st,val('demand'),qty,val('case'),val('vehicle'),actor,now()));dest='/movements';detail=f'Line {c.lastrowid}: {ev} / {st} / {qty}'
   elif kind=='move':
    id=number('id');x=get('SELECT * FROM moves WHERE id=?',(id,));n=val('next');note=val('note');allowed={'Reserved':['QC passed','Cancelled'],'QC passed':['Dispatched','Cancelled'],'Dispatched':['Received'],'Received':['Returned'],'Returned':['Closed']}
    if n not in allowed.get(x['state'],[]):raise ValueError('Invalid transition.')
    if n=='Dispatched':
     latest=d.execute("SELECT result FROM qc WHERE stock_id=? AND result IN ('Pass','Fail','Hold') ORDER BY id DESC LIMIT 1",(x['stock_id'],)).fetchone()
     if latest and latest['result'] in ['Fail','Hold']:raise ValueError('Latest QC failed or held. Do not dispatch.')
    if n=='QC passed':d.execute('INSERT INTO qc(stock_id,stage,result,note,actor,ts) VALUES(?,?,?,?,?,?)',(x['stock_id'],'Pre-dispatch','Pass',note,actor,now()))
    if n=='Returned':
     i,h,m=number('intact'),number('held'),number('missing')
     if i+h+m!=x['qty']:raise ValueError('Return quantities must sum to dispatched quantity.')
     d.execute('UPDATE moves SET intact=?,held=?,missing=? WHERE id=?',(i,h,m,id))
     # keep reserved until closure; deduct non-usable pieces only at close to avoid double subtraction
     if h or m:d.execute("INSERT INTO incidents(stock_id,event,severity,note,actor,ts) VALUES(?,?,?,?,?,?)",(x['stock_id'],x['event'],'High',f'Line {id} return variance: held {h}, missing {m}. '+note,actor,now()))
    if n=='Closed':
     d.execute('UPDATE stock SET usable=usable-?,held=held+? WHERE id=?',(x['held']+x['missing'],x['held'],x['stock_id']))
    d.execute('UPDATE moves SET state=?,actor=?,ts=? WHERE id=?',(n,actor,now(),id));dest='/movements';detail=f'Line {id}: {x["state"]} → {n}; {note}'
   elif kind=='qc':
    st=val('stock');get('SELECT * FROM stock WHERE id=?',(st,));result=val('result');
    if result not in ['Pass','Fail','Hold','Work recorded']:raise ValueError('Invalid QC result.')
    d.execute('INSERT INTO qc(stock_id,stage,result,note,actor,ts) VALUES(?,?,?,?,?,?)',(st,val('stage'),result,val('note'),actor,now()));
    if result in ['Fail','Hold']:d.execute('INSERT INTO incidents(stock_id,event,severity,note,actor,ts) VALUES(?,?,?,?,?,?)',(st,'','High','QC '+result+': '+val('note'),actor,now()))
    dest='/qc';detail=st+' '+result
   elif kind=='incident':
    st=val('stock',False);ev=val('event',False);sev=val('severity');
    if st:get('SELECT * FROM stock WHERE id=?',(st,))
    if ev:get('SELECT * FROM events WHERE id=?',(ev,))
    if sev not in ['Urgent','High','Normal']:raise ValueError('Invalid severity.')
    c=d.execute('INSERT INTO incidents(stock_id,event,severity,note,actor,ts) VALUES(?,?,?,?,?,?)',(st,ev,sev,val('note'),actor,now()));dest='/incidents';detail=f'Incident {c.lastrowid}'
   elif kind=='closeincident':own();id=number('id');get("SELECT * FROM incidents WHERE id=? AND state='Open'",(id,));d.execute("UPDATE incidents SET state='Closed' WHERE id=?",(id,));dest='/incidents';detail=str(id)+' '+val('note')
   elif kind=='decision':
    id=val('id');keys={x['Question ID'] for x in SEED['Clarifications']}|{x['Task or issue ID'] for x in SEED['Tasks']};status=val('status')
    if id not in keys or status not in ['Open','In progress','Resolved']:raise ValueError('Invalid decision.')
    d.execute('INSERT OR REPLACE INTO decisions VALUES(?,?,?,?,?,?)',(id,val('owner'),status,val('note'),actor,now()));dest='/decisions';detail=id
   elif kind=='resource':
    own();url=val('url');parsed=U.urlsplit(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:raise ValueError('Use an authorised HTTPS link.')
    d.execute('INSERT INTO resources(title,url,actor) VALUES(?,?,?)',(val('title'),url,actor));dest='/resources';detail=val('title')
   else:raise ValueError('Unknown action.')
   log(d,actor,kind,detail);return redirect(dest)
 except (ValueError,sqlite3.IntegrityError,OverflowError) as exc:return page('Action not saved',E(exc)+'<p>'+a('/','Return to dashboard')+'</p>',status=400)
