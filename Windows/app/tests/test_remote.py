"""Run python -B -S tests/test_remote.py. No real OBS, Google or account needed."""
import os,sys,threading,json,unittest,urllib.request,urllib.error,time,base64,socket,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['ONCUE_MEMORY_ONLY']='1'
import oncue as app
from obs import digest, Problem
from websockets.sync.server import serve

class MockOBS:
    def __init__(self):
        self.live=self.muted=self.record=self.studio=False
        self.current='Road'
        self.preview='BRB'
        self.volume=.7
        self.calls=[]
        self.source=True
        self.groups=False
        self.scene_folders=False
        self.filter=False
        self.server=serve(self.handle,'127.0.0.1',0,compression=None)
        self.port=self.server.socket.getsockname()[1]
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
    def handle(self,ws):
        def send(n,data):ws.send(json.dumps({'op':n,'d':data}))
        send(0,{'rpcVersion':1,'authentication':{'salt':'abc','challenge':'xyz'}})
        m=json.loads(ws.recv(timeout=3))
        if m['op']!=1 or m['d']['authentication']!=digest(digest('samplepassabc')+'xyz'):
            ws.close(4009,'Authentication failed');return
        send(2,{'negotiatedRpcVersion':1})
        for raw in ws:
            m=json.loads(raw);d=m['d'];p=d.get('requestData',{});k=d['requestType'];self.calls.append((k,p))
            if k=='SetInputMute': self.muted=p['inputMuted']
            if k=='SetInputVolume': self.volume=p['inputVolumeMul']
            if k=='SetSceneItemEnabled': self.source=p['sceneItemEnabled']
            if k=='SetSourceFilterEnabled': self.filter=p['filterEnabled']
            if k=='SetCurrentProgramScene': self.current=p['sceneName']
            if k=='SetCurrentPreviewScene': self.preview=p['sceneName']
            if k=='SetStudioModeEnabled': self.studio=p['studioModeEnabled']
            if k=='TriggerStudioModeTransition': self.preview,self.current=self.current,self.preview
            if k in ('StartStream','StopStream'): self.live=k=='StartStream'
            if k in ('StartRecord','StopRecord'): self.record=k=='StartRecord'
            r={
              'GetVersion':{'obsVersion':'31.0.0','availableRequests':[]},
              'GetSceneList':{'currentProgramSceneName':self.current,'currentPreviewSceneName':self.preview if self.studio else None,'scenes':[{'sceneIndex':1,'sceneName':'Road'},{'sceneIndex':0,'sceneName':'BRB'}]},
              'GetStreamStatus':{'outputActive':self.live,'outputBytes':120400,'outputDuration':35000 if self.live else 0},
              'GetRecordStatus':{'outputActive':self.record},'GetStudioModeEnabled':{'studioModeEnabled':self.studio},
              'GetStats':{'activeFps':60,'cpuUsage':4,'availableDiskSpace':71500},'GetSceneTransitionList':{'transitions':[{'transitionName':'Fade'}],'currentSceneTransitionName':'Fade'},
              'GetInputList':{'inputs':[{'inputName':'Mic/Aux'},{'inputName':'Banner','inputKind':'image_source'}]},'GetInputSettings':{'inputKind':'image_source' if p.get('inputName')=='Banner' else 'text_gdiplus','inputSettings':{}},'GetInputMute':{'inputMuted':self.muted},'GetInputVolume':{'inputVolumeMul':self.volume},
              'GetSceneItemList':{'sceneItems':[{'sourceName':'Lens','inputKind':'dshow_input','sceneItemId':4,'sceneItemEnabled':self.source,'sceneItemLocked':False}]},
              'GetSourceFilterList':{'filters':[{'filterName':'Color correction','filterEnabled':self.filter}]},
              'GetSourceScreenshot':{'imageData':'data:image/jpeg;base64,AA=='},'GetProfileList':{'currentProfileName':'Test profile'},
              'GetSceneCollectionList':{'currentSceneCollectionName':'IRL'},'GetVirtualCamStatus':{'outputActive':False},'GetReplayBufferStatus':{'outputActive':False}
            }.get(k,{})
            if self.scene_folders and k=='GetSceneItemList':
                name='Road camera' if p['sceneName']=='Road' else 'BRB microphone'
                r={'sceneItems':[{'sourceName':name,'inputKind':'dshow_input' if p['sceneName']=='Road' else 'wasapi_input_capture','sceneItemId':41 if p['sceneName']=='Road' else 52,'sceneItemEnabled':self.source,'sceneItemLocked':False,'sceneItemIndex':0}]}
            if self.scene_folders and k=='GetInputMute' and p.get('inputName')=='Road camera':
                send(7,dict(requestType=k,requestId=d['requestId'],requestStatus=dict(result=False,code=604),responseData={}));continue
            if self.groups and k=='GetSceneItemList':
                r={'sceneItems':[{'sourceName':'Lens','inputKind':'dshow_input','sceneItemId':4,'sceneItemEnabled':self.source,'sceneItemLocked':False,'sceneItemIndex':0},{'sourceName':'Overlays','isGroup':True,'sceneItemId':7,'sceneItemEnabled':True,'sceneItemLocked':False,'sceneItemIndex':1}]}
            if self.groups and k=='GetGroupSceneItemList':
                r={'sceneItems':[{'sourceName':'Browser','inputKind':'browser_source','sceneItemId':8,'sceneItemEnabled':True,'sceneItemLocked':False,'sceneItemIndex':0}]}
            send(7,dict(requestType=k,requestId=d['requestId'],requestStatus=dict(result=True,code=100),responseData=r))
class MockYT:
    def __init__(self):
        self.ev=None
        self.calls=[]
    def api(self,k,body=None,**params):
        self.calls.append((k,params))
        if k=='liveBroadcasts':
            if body:
                if params.get('method')=='PUT':
                    self.ev['snippet']=body['snippet']
                    self.ev['status']['privacyStatus']=body['status']['privacyStatus']
                    return self.ev.copy()
                self.ev=body
                self.ev['id']='event_12345'
                self.ev['status']['lifeCycleStatus']='created'
                return self.ev
            return dict(items=[self.ev] if self.ev and params.get('broadcastStatus')!='active' else [])
        if k=='videos':
            if body:
                assert body['snippet']['categoryId']=='22'
                assert body['snippet']['tags']==['IRL']
                assert 'status' not in body
                return {'id':body['id'],'snippet':body['snippet']}
            return {'items':[{'snippet':{'categoryId':'22','title':'Old title','description':'Old description','tags':['IRL'],'defaultAudioLanguage':'en'}}]}
        if k=='liveStreams':
            stream=dict(id='stream1',cdn=dict(ingestionInfo=dict(rtmpsIngestionAddress='rtmps://a.rtmps.youtube.com/live2',streamName='sample-secret')))
            if body is None: return dict(items=[stream])
            assert body['cdn']['resolution']=='variable'
            return stream
        if k=='liveBroadcasts/bind':
            self.ev['contentDetails']['boundStreamId']=params['streamId']
        return {}
def launch():
    app.links[:]=[dict(address='http://192.168.1.12:8787',tail=False)]
    server=app.Server(('127.0.0.1',0),app.Handler)
    app.PORT=server.server_port
    threading.Thread(target=server.serve_forever,daemon=True).start()
    mock=MockOBS()
    y=MockYT();app.yt.api=y.api;app.yt.channel='Mock channel';app.yt.refresh='mock'
    return server,mock,y

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server,cls.mock,cls.youtube=launch()
        cls.url='http://127.0.0.1:'+str(app.PORT)
    @classmethod
    def tearDownClass(cls):
        app.obs.close()
        cls.mock.server.shutdown()
        cls.server.shutdown();cls.server.server_close()
    def post(self,path,d=None,code=200,cookie='',pc=False,bad_origin=False):
        headers={'Origin':'http://not-my-origin' if bad_origin else self.url,'Content-Type':'application/json','X-OnCue':'1','Cookie':cookie}
        if pc:headers['X-Host']=app.HOST_TOKEN
        req=urllib.request.Request(self.url+path,json.dumps(d or {}).encode(),headers)
        try: r=urllib.request.urlopen(req,timeout=5)
        except urllib.error.HTTPError as e:r=e
        body=json.load(r);self.assertEqual(r.status,code,body)
        return body,r.headers.get('Set-Cookie','').split(';')[0]
    def test_1_auth(self):
        self.post('/pc/info',code=403)
        self.post('/api/state',code=401)
        self.post('/api/pair',{'code':app.pair.pin},code=403,bad_origin=True)
        old=app.pair.qr
        _,c=self.post('/api/pair',dict(code=old))
        self.post('/api/pair',dict(code=old),400)
        self.post('/api/state',cookie=c)
        self.post('/pc/reset',pc=True)
        self.post('/api/state',code=401,cookie=c)
        app.pair.expires=0
        self.post('/api/pair',dict(code=app.pair.pin),400)
        app.pair.new()
    def test_2_login(self):
        self.post('/pc/connect',dict(port=self.mock.port,password='bad'),400,pc=True)
        result,_=self.post('/pc/connect',dict(port=self.mock.port,password='samplepass'),pc=True)
        self.assertEqual(result['version'],'31.0.0')
        self.assertTrue(result['configured'])
        self.assertNotIn('password',result)
        self.assertNotIn('samplepass',json.dumps(result))
        reused,_=self.post('/pc/connect',dict(port=self.mock.port,password='',reuse=True),pc=True)
        self.assertEqual(reused['version'],'31.0.0')
        self.post('/pc/clear',pc=True)
        self.post('/pc/connect',dict(port=self.mock.port,password='',reuse=True),400,pc=True)
        self.post('/pc/connect',dict(port=self.mock.port,password='samplepass'),pc=True)
    def test_3_actions(self):
        app.obs.configure(self.mock.port,'samplepass')
        _,cookie=self.post('/api/pair',dict(code=app.pair.pin))
        def do(op,**p): return self.post('/api/action',dict(op=op,**p),cookie=cookie)[0]
        def state(tab):return self.post('/api/state',{'tab':tab},cookie=cookie)[0]
        self.post('/api/action',dict(op='StartStream'),400,cookie)
        self.post('/api/action',dict(op='GetStreamServiceSettings'),400,cookie)
        self.assertEqual(state('live')['current'],'Road')
        do('scene',name='BRB');do('mute',name='Mic/Aux',on=True);do('volume',name='Mic/Aux',level=51)
        result=state('audio')
        self.assertEqual(result['current'],'BRB')
        self.assertTrue(result['audio'][0]['muted'])
        self.assertEqual(result['audio'][0]['level'],51)
        do('studio',on=True);do('scene',preview=True,name='Road');do('TriggerStudioModeTransition')
        self.assertEqual(state('live')['current'],'Road')
        do('source',scene='BRB',id=4,on=False);do('filter',name='Lens',filter='Color correction',on=True)
        self.assertFalse(state('sources')['sources'][0]['enabled']);self.assertTrue(state('sources')['sources'][0]['filters'][0]['enabled'])
        do('StartStream',confirm='StartStream');do('StartRecord')
        self.assertTrue(state('live')['stream']['outputActive']);self.assertTrue(state('live')['rec']['outputActive'])
        do('StopStream',confirm='StopStream');do('StopRecord',confirm='StopRecord')
        self.assertEqual(state('tools')['profile'],'Test profile')
        self.assertTrue(self.post('/api/frame',cookie=cookie)[0]['image'].startswith('data:'))
        self.post('/api/logout',cookie=cookie)
        self.post('/api/state',code=401,cookie=cookie)
    def test_35_groups_reorder_discovery(self):
        app.obs.configure(self.mock.port,'samplepass')
        app.pair.new()
        _,c=self.post('/api/pair',dict(code=app.pair.qr))
        self.mock.groups=True
        try:
            state=self.post('/api/state',dict(tab='sources'),cookie=c)[0]
            group=state['sources'][0]
            self.assertEqual(group['name'],'Overlays')
            self.assertTrue(group['isGroup'])
            self.assertEqual(group['children'][0]['container'],'Overlays')
            self.assertEqual(group['children'][0]['name'],'Browser')
            self.post('/api/action',dict(op='reorder',scene=state['preview'] or state['current'],id=7,index=0),cookie=c)
            self.assertEqual(self.mock.calls[-1][0],'SetSceneItemIndex')
            self.assertEqual(self.mock.calls[-1][1]['sceneItemIndex'],0)
            self.post('/api/action',dict(op='reorder',scene='Road',id=7,index=100),400,c)
            with urllib.request.urlopen(self.url+'/discover') as r:
                meta=json.load(r)
            self.assertEqual(meta['app'],'OnCue')
            self.assertEqual(set(meta),{'app','port','obsOnline'})
        finally:
            self.mock.groups=False
    def test_36_scene_folders(self):
        app.obs.configure(self.mock.port,'samplepass')
        app.pair.new();_,c=self.post('/api/pair',dict(code=app.pair.qr))
        self.mock.scene_folders=True
        try:
            self.mock.current='Road';self.mock.studio=False;self.mock.source=True;self.mock.muted=False
            start=len(self.mock.calls)
            collapsed=self.post('/api/state',dict(tab='sources',sourceScene=None),cookie=c)[0]
            self.assertEqual(collapsed['scenes'],['Road','BRB']);self.assertEqual(collapsed['sources'],[]);self.assertIsNone(collapsed['sourceScene'])
            self.assertFalse(any(k=='GetSceneItemList' for k,p in self.mock.calls[start:]))
            inactive=self.post('/api/state',dict(tab='sources',sourceScene='BRB'),cookie=c)[0]
            self.assertEqual(inactive['sourceScene'],'BRB');self.assertEqual(inactive['current'],'Road');self.assertEqual(inactive['sources'][0]['name'],'BRB microphone');self.assertFalse(inactive['sources'][0]['muted'])
            self.post('/api/action',dict(op='mute',name='BRB microphone',on=True),cookie=c)
            self.post('/api/action',dict(op='source',scene='BRB',id=52,on=False),cookie=c)
            self.assertEqual(self.mock.calls[-1],('SetSceneItemEnabled',dict(sceneName='BRB',sceneItemId=52,sceneItemEnabled=False)))
            after=self.post('/api/state',dict(tab='sources',sourceScene='BRB'),cookie=c)[0]
            self.assertTrue(after['sources'][0]['muted']);self.assertFalse(after['sources'][0]['enabled']);self.assertEqual(after['current'],'Road')
            active=self.post('/api/state',dict(tab='sources',sourceScene='Road'),cookie=c)[0]
            self.assertEqual(active['sources'][0]['name'],'Road camera');self.assertNotIn('muted',active['sources'][0])
            invalid=self.post('/api/state',dict(tab='sources',sourceScene='missing scene'),cookie=c)[0]
            self.assertTrue(invalid['online']);self.assertIsNone(invalid['sourceScene']);self.assertIn('sourceError',invalid)
            self.assertFalse(any(k=='SetCurrentProgramScene' for k,p in self.mock.calls[start:]))
        finally:self.mock.scene_folders=False
    def test_4_yt(self):
        app.obs.configure(self.mock.port,'samplepass')
        _,c=self.post('/api/pair',dict(code=app.pair.qr))
        payload=dict(title='Private walk',kids=False,visibility='private',confirmed=True,requestId='request-unique-123456',category='20',latency='normal',projection='360',dvr=False,auto=True,stop=True,embed=False)
        first=self.post('/api/create',payload,cookie=c)[0]
        self.assertEqual(first['event']['category'],'20')
        self.assertEqual(first['event']['projection'],'360')
        self.assertFalse(first['event']['dvr'])
        self.assertFalse(first['event']['embed'])
        self.assertEqual(first['event']['latency'],'normal')
        inserts=len(self.youtube.calls)
        replay=self.post('/api/create',payload,cookie=c)[0]
        self.assertEqual(first,replay)
        self.assertEqual(inserts,len(self.youtube.calls))
        r=self.post('/api/events',cookie=c)[0]['events'][0]
        self.assertEqual(r['visibility'],'private')
        edit=self.post('/api/editEvent',dict(id=r['id'],title='Updated walk',visibility='unlisted',confirmed=True),cookie=c)[0]
        self.assertEqual(edit['event']['title'],'Updated walk')
        self.assertTrue(edit['event']['auto'])
        d=dict(id=r['id'],confirm='load')
        self.post('/api/load',d,400,c)
        self.post('/pc/allow',dict(on=True),pc=True)
        response=self.post('/api/load',d,cookie=c)[0]
        self.assertTrue(response['auto'])
        self.assertFalse(self.mock.live)
        self.assertEqual(self.mock.calls[-1][0],'SetStreamServiceSettings')
        self.assertNotIn('sample-secret',str(self.post('/api/state',cookie=c)))
        self.assertNotIn('sample-secret',str(response))
        self.assertIn('liveBroadcasts/bind',[k for k,i in self.youtube.calls])
        self.post('/api/startBroadcast',dict(id=r['id'],confirm='wrong'),400,c)
        response=self.post('/api/startBroadcast',dict(id=r['id'],confirm='start'),cookie=c)[0]
        self.assertTrue(response['auto'])
        self.assertTrue(self.mock.live)
        self.assertEqual(self.mock.calls[-1][0],'StartStream')
        self.post('/api/action',dict(op='StopStream',confirm='StopStream'),cookie=c)
        self.assertFalse(self.mock.live)
        self.youtube.ev['status']['lifeCycleStatus']='live'
        live=self.post('/api/editEvent',dict(id=r['id'],title='Renamed IRL',description='Live description',visibility='public',confirmed=True),cookie=c)[0]['event']
        self.assertEqual(live['title'],'Renamed IRL')
        self.assertEqual(live['visibility'],'unlisted')
        self.assertEqual(live['phase'],'live')
        self.youtube.ev['status']['lifeCycleStatus']='ready'
        photo='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jxksAAAAASUVORK5CYII='
        self.post('/api/thumbnail',dict(id=r['id'],image=photo),cookie=c)
        self.assertIn('thumbnails/set',[k for k,i in self.youtube.calls])
        state=self.post('/api/state',dict(tab='youtube'),cookie=c)[0]
        self.assertIn('Banner',state['bannerSources'])
        with tempfile.TemporaryDirectory() as tmp:
            old=os.environ.get('LOCALAPPDATA')
            os.environ['LOCALAPPDATA']=tmp
            try:
                img=photo
                self.post('/api/banner',dict(name='Banner',image=img,confirm='wrong'),400,c)
                self.post('/api/banner',dict(name='Mic/Aux',image=img,confirm='banner'),400,c)
                self.post('/api/banner',dict(name='Banner',image=img,confirm='banner'),cookie=c)
                self.assertEqual(self.mock.calls[-1][0],'SetInputSettings')
                self.assertTrue(Path(self.mock.calls[-1][1]['inputSettings']['file']).is_file())
            finally:
                if old is None: os.environ.pop('LOCALAPPDATA',None)
                else: os.environ['LOCALAPPDATA']=old

    def test_5_mobile_ui(self):
        with urllib.request.urlopen(self.url+'/') as r:
            html=r.read().decode()
        for label in ('Manage broadcast','Open OBS broadcast setup','Select existing','Stream banner / overlay','Create broadcast &amp; start stream','Enable DVR','360-degree video','Connections','Category','compact-header','header-status','Remember these settings'):
            self.assertIn(label,html)
        for removed in ('id="streamStatus"','id="welcome"','id="spotTour"','id="legacyYoutube"','Quick guide'):
            self.assertNotIn(removed,html)
        self.assertIn('id="status"',html)
        self.assertIn('/symbol.png?v=4.3.0',html)
        with urllib.request.urlopen(self.url+'/app.js') as r:
            js=r.read().decode()
        self.assertIn('nativeBroadcast',js)
        self.assertNotIn('function openGuide(',js)
        self.assertNotIn('function refreshEvents(',js)
    def test_5_limit(self):
        app.pair.fails=[]
        for i in range(6):self.post('/api/pair',{'code':'wrong'},400)
        result,_=self.post('/api/pair',dict(code=app.pair.pin),400)
        self.assertIn('Too many',result['error'])
    def test_6_google_callback(self):
        with self.assertRaises(Problem):app.yt.callback('fake','wrong-state')
        with self.assertRaises(Problem):app.yt.login({'web':{}})
if __name__=='__main__':unittest.main(verbosity=2)
