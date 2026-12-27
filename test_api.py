import api, unittest, tempfile, os, io, json, time
from contextlib import redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,DB_PATH=tmp.name+'/test.db')
        env.start()
        self.addCleanup(env.stop)
        buf=io.StringIO()
        with redirect_stdout(buf): api.init()
        self.keys=dict(line.split() for line in buf.getvalue().splitlines())

    def call(self,user,path,method='GET',code=200,**body):
        payload=json.dumps(body).encode()
        status=[]
        env=dict(HTTP_AUTHORIZATION='Bearer '+self.keys.get(user,'bad'),PATH_INFO=path,
                 REQUEST_METHOD=method,CONTENT_LENGTH=str(len(payload)))
        env['wsgi.input']=io.BytesIO(payload)
        result=json.loads(api.app(env,lambda s,h:status.append(int(s[:3])))[0])
        self.assertEqual(status,[code],result)
        return result

    def test_invalid_token(self):
        self.call('unknown','/mine',code=401)
    def event(self):
        self.call('club','/events','POST',title='Lab',venue='SJT',starts=int(time.time())+500,capacity=1)
        self.assertEqual(self.call('sana','/events'),[])
        self.call('chapter','/events/1/publish','POST',403)
        self.call('club','/events/1/publish','POST')

    def test_roles(self):
        self.event()
        self.call('dev','/events','POST',403)
        self.call('chapter','/events/1/roster',code=403)
        self.call('club','/events','POST',400,title='X',venue='Y',starts=1,capacity=1)
        self.call('dev','/events/1/save','POST')
        self.assertEqual(self.call('dev','/mine')[0]['saved'],1)
        self.call('club','/events/1/cancel','POST')
        self.call('dev','/events/1/register','POST',409)
        self.assertEqual(self.call('dev','/mine')[0]['state'],'cancelled')

    def test_queue(self):
        self.event()
        path='/events/1/register'
        for u in ['dev','dev','sana']: self.call(u,path,'POST')
        self.assertEqual(len(self.call('club','/events/1/roster')),2)
        self.assertEqual(self.call('sana','/mine')[0]['status'],'waiting')
        self.call('dev',path,'DELETE')
        self.assertEqual(self.call('sana','/mine')[0]['status'],'confirmed')

    def test_race(self):
        self.event()
        with ThreadPoolExecutor(2) as pool:
            statuses=pool.map(lambda u:self.call(u,'/events/1/register','POST')['status'],['dev','sana'])
            self.assertEqual(sorted(statuses),['confirmed','waiting'])
