"""Local JSON service. Run with python3 api.py init, then python3 api.py."""
import hashlib, json, os, secrets, sqlite3, sys, time
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

def connect():
    db = sqlite3.connect(os.environ.get('DB_PATH','local.sqlite'), isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def init():
    with closing(connect()) as db:
        db.executescript(Path(__file__).with_name('schema.sql').read_text())
        for name,role in accounts:
            token = secrets.token_urlsafe(32)
            db.execute('INSERT INTO users VALUES (?,?,?)',(name,role,digest(token)))
            print(name,token)

class Problem(Exception): pass

def require(ok,code=400,message='invalid input'):
    if not ok: raise Problem(code,message)

def title(data,key='title'):
    value = data.get(key)
    require(isinstance(value,str) and 0<len(value.strip())<=140)
    return value.strip()

def number(data,key,limit=100000):
    n = data.get(key)
    require(type(n) is int and 0<n<=limit)
    return n

def service(token,method,path,data=None,query=''):
    with closing(connect()) as db:
        db.execute('BEGIN IMMEDIATE' if method!='GET' else 'BEGIN')
        user = db.execute('SELECT name,role FROM users WHERE token=?',(digest(token),)).fetchone()
        require(user,401,'invalid bearer token')
        parts=path.strip('/').split('/')
        require(isinstance(data,dict) or data is None)
        result=route(db,*user,method,parts,data or {},query,int(time.time()))
        db.commit()
        return result

def app(env,start):
    from http import HTTPStatus
    try:
        auth=env.get('HTTP_AUTHORIZATION','')
        require(auth.startswith('Bearer '),401,'missing bearer token')
        length=int(env.get('CONTENT_LENGTH') or 0)
        require(0<=length<=16384,413,'body too large')
        body=json.loads(env['wsgi.input'].read(length)) if length else {}
        require(isinstance(body,dict))
        result=service(auth[7:],env['REQUEST_METHOD'],env['PATH_INFO'],body,
                       parse_qs(env.get('QUERY_STRING','')).get('q',[''])[0])
        code=200
    except Problem as e:
        code,msg=e.args
        result={'error':msg}
    except (ValueError,RecursionError):
        code,result=400,{'error':'invalid request'}
    except sqlite3.OperationalError:
        code,result=503,{'error':'database unavailable'}
    start(f'{code} {HTTPStatus(code).phrase}',[('Content-Type','application/json'),('Cache-Control','no-store')])
    return [json.dumps(result).encode()]

def rows(db,sql,*args):
    return [dict(r) for r in db.execute(sql,args)]

def identifier(parts):
    require(len(parts)>=2 and parts[1].isascii() and parts[1].isdigit() and len(parts[1])<16,404,'route not found')
    return int(parts[1])

accounts=[('club','organizer'),('chapter','organizer'),('sana','student'),('dev','student')]
def route(db,name,role,method,p,data,q,now):
    org=role=='organizer'
    if method=='GET' and p==['events']:
        return rows(db,"""SELECT e.*,capacity-(SELECT count(*) FROM entries
            WHERE event=e.id AND status='confirmed') AS seats
            FROM events e WHERE state='published' AND starts>?
            AND instr(lower(title||' '||venue),lower(?))>0 ORDER BY starts,id""",now,q)
    if method=='GET' and p==['mine']:
        if org: return rows(db,'SELECT * FROM events WHERE owner=? ORDER BY starts',name)
        return rows(db,"""SELECT e.*,s.event IS NOT NULL AS saved,r.status
              FROM events e LEFT JOIN saved s ON e.id=s.event AND s.student=?
              LEFT JOIN entries r ON e.id=r.event AND r.student=?
              WHERE s.event IS NOT NULL OR r.id IS NOT NULL ORDER BY starts""",name,name)
    if method=='POST' and p==['events']:
        require(org,403,'organizer only')
        start=number(data,'starts',253402300799)
        require(start>now,400,'must start in future')
        return {'id':db.execute('INSERT INTO events(title,venue,starts,capacity,owner) VALUES(?,?,?,?,?)',
            (title(data),title(data,'venue'),start,number(data,'capacity'),name)).lastrowid}
    require(p[0]=='events',404,'route not found')
    k=identifier(p)
    e=db.execute('SELECT * FROM events WHERE id=?',(k,)).fetchone()
    require(e,404,'unknown event')
    if p[2:] in (['publish'],['cancel'],['roster']):
        require(e['owner']==name,403,'owner only')
        if method=='GET' and p[2]=='roster':
            return rows(db,'SELECT student,status FROM entries WHERE event=? ORDER BY id',k)
        require(method=='POST' and p[2]!='roster',405,'invalid method')
        require(e['starts']>now and e['state']!='cancelled',409,'event closed')
        state='published' if p[2]=='publish' else 'cancelled'
        db.execute('UPDATE events SET state=? WHERE id=?',(state,k))
        return {'state':state}
    require(not org,403,'student only')
    require(method in ('POST','DELETE') and p[2:] in (['save'],['register']),404,'unknown action')
    if p[2]=='save' and method=='DELETE':
        db.execute('DELETE FROM saved WHERE event=? AND student=?',(k,name))
        return {'saved':False}
    require(e['state']=='published' and e['starts']>now,409,'registration closed')
    if p[2]=='save':
        db.execute('INSERT OR IGNORE INTO saved VALUES(?,?)',(k,name))
        return {'saved':True}
    entry=db.execute('SELECT * FROM entries WHERE event=? AND student=?',(k,name)).fetchone()
    if method=='DELETE':
        if entry:
            db.execute('DELETE FROM entries WHERE id=?',(entry['id'],))
            if entry['status']=='confirmed':
                db.execute("""UPDATE entries SET status='confirmed' WHERE id=(
                   SELECT min(id) FROM entries WHERE event=? AND status='waiting')""",(k,))
        return {'registered':False}
    if entry: return {'status':entry['status']}
    used=db.execute("SELECT count(*) FROM entries WHERE event=? AND status='confirmed'",(k,)).fetchone()[0]
    status='confirmed' if used<e['capacity'] else 'waiting'
    db.execute('INSERT INTO entries(event,student,status) VALUES(?,?,?)',(k,name,status))
    return {'status':status}

if __name__=='__main__':
    if sys.argv[1:]==['init']: init()
    else:
        with make_server('127.0.0.1',int(os.getenv('PORT','8080')),app) as server:
            server.serve_forever()
