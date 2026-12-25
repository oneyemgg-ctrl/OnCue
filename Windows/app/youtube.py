"""Optional YouTube account. No tokens, client secrets or stream keys go to the remote."""
import base64, datetime as dt, hashlib, json, re, secrets, threading, time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from obs import Problem

def request(url, data=None, headers=None, method=None):
    try:
        with urlopen(Request(url, data, headers or {}, method=method),timeout=14) as r:
            return json.load(r)
    except HTTPError as e:
        try:
            err=json.load(e)['error']
            msg=err['errors'][0]['reason'] if isinstance(err,dict) else str(err)
            if not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}',msg): raise ValueError()
        except Exception: msg='HTTP '+str(e.code)
        raise Problem('YouTube · '+msg+'. Check your channel, permissions and live access.') from e
    except Exception as e: raise Problem('Google connection failed. Check Internet and refresh events before retrying.') from e

class YouTube:
    def __init__(self,vault,port):
        self.vault=vault
        self.lock=threading.RLock()
        self.redirect=f'http://127.0.0.1:{port}/oauth'
        self.client=vault.data.get('client',{})
        self.refresh=vault.data.get('refresh','')
        self.channel=vault.data.get('channel','')
        self.access=''
        self.expires=0
        self.pending=None
        self.allow_load=False
        self.creates=vault.data.get('create_requests',{})

    def info(self):
        return dict(configured=bool(self.client),signed=bool(self.refresh or self.access),
                    channel=self.channel,allow=self.allow_load)

    def login(self,app):
        with self.lock:
            if app:
                config=app.get('installed',{})
                cid=config.get('client_id','')
                if not cid.endswith('.apps.googleusercontent.com') or not config.get('client_secret'):
                    raise Problem('Select a Google OAuth Desktop app JSON file.')
                self.logout()
                self.client={'client_id':cid,'client_secret':config['client_secret']}
                self.vault.save(client=self.client)
            if not self.client: raise Problem('Choose the Desktop app JSON on this PC first.')
            state=secrets.token_urlsafe(32)
            verifier=secrets.token_urlsafe(48)
            self.pending=state,verifier,time.time()+600
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
            return {'url':'https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(dict(client_id=self.client['client_id'],
                redirect_uri=self.redirect,response_type='code',scope='https://www.googleapis.com/auth/youtube.force-ssl',
                access_type='offline',prompt='consent',state=state,code_challenge=challenge,code_challenge_method='S256'))}

    def logout(self):
        with self.lock:
            self.pending=None
            self.access=self.refresh=self.channel=''
            self.allow_load=False
            self.client={}
            self.vault.save(refresh='',channel='',client={})

    def token(self,**fields):
        res=request('https://oauth2.googleapis.com/token',urlencode(dict(self.client,**fields)).encode(),{'Content-Type':'application/x-www-form-urlencoded'})
        self.access=res['access_token']
        self.expires=time.time()+int(res.get('expires_in',3600))-80
        if 'refresh_token' in res:
            self.refresh=res['refresh_token']
            self.vault.save(refresh=self.refresh)

    def callback(self,code,state):
        with self.lock:
            if not self.pending or not secrets.compare_digest(state,self.pending[0]) or self.pending[2]<time.time():
                raise Problem('Sign-in expired. Try again from the PC.')
            v=self.pending[1]
            self.pending=None
            if not code: raise Problem('YouTube connection cancelled.')
            self.token(code=code,redirect_uri=self.redirect,code_verifier=v,grant_type='authorization_code')
            channels=self.api('channels',part='snippet',mine='true').get('items',[])
            if not channels:
                self.logout()
                raise Problem('No YouTube channel found on that account.')
            self.channel=channels[0]['snippet']['title']
            self.vault.save(channel=self.channel)

    def api(self,endpoint,body=None,method=None,**params):
        if not self.access or time.time()>=self.expires:
            if not self.refresh: raise Problem('Connect YouTube on the PC first.')
            self.token(refresh_token=self.refresh,grant_type='refresh_token')
        headers={'Authorization':'Bearer '+self.access}
        url='https://www.googleapis.com/youtube/v3/'+endpoint
        if isinstance(body,bytes):
            headers['Content-Type']='image/jpeg' if body.startswith(b'\xff\xd8') else 'image/png'
            url='https://www.googleapis.com/upload/youtube/v3/'+endpoint
        elif body is not None:
            headers['Content-Type']='application/json'
            body=json.dumps(body).encode()
        return request(url+'?'+urlencode(params),body,headers,method)

    @staticmethod
    def event(x):
        s=x['snippet']; st=x['status']; c=x.get('contentDetails',{})
        return dict(id=x['id'],title=s['title'],description=s.get('description',''),time=s.get('scheduledStartTime',''),
                    visibility=st['privacyStatus'],phase=st['lifeCycleStatus'],auto=c.get('enableAutoStart',False),
                    stop=c.get('enableAutoStop',False),bound=bool(c.get('boundStreamId')),category=s.get('categoryId','22'),kids=st.get('selfDeclaredMadeForKids',st.get('madeForKids')),latency=c.get('latencyPreference','normal'),dvr=c.get('enableDvr',True),projection=c.get('projection','rectangular'),embed=c.get('enableEmbed',True))

    def events(self):
        with self.lock:
            result=[]
            for status in ('active','upcoming'):
                result.extend(self.event(x) for x in self.api('liveBroadcasts',part='snippet,status,contentDetails',
                              broadcastStatus=status,broadcastType='all',maxResults=50).get('items',[]))
            return {'events':list({e['id']:e for e in result}.values())}

    def create(self,d,edit=False):
        if not d.get('confirmed'): raise Problem('Confirm the new event.')
        title=d['title'].strip()
        desc=d.get('description','')
        vis=d['visibility']
        if not 1<=len(title)<=100 or len(desc.encode())>5000 or any(c in title+desc for c in '<>'): raise Problem('Check title and description lengths. Avoid angle brackets.')
        if vis not in ('public','unlisted','private') or (not edit and not isinstance(d.get('kids'),bool)): raise Problem('Choose privacy and audience.')
        category=str(d.get('category','22'))
        if category not in ('1','2','10','15','17','19','20','22','23','24','25','26','27','28','29'): raise Problem('Choose a valid category.')
        latency=d.get('latency','normal')
        projection=d.get('projection','rectangular')
        if latency not in ('normal','low','ultraLow') or projection not in ('rectangular','360'): raise Problem('Choose valid video settings.')
        for flag in ('dvr','auto','stop','embed'):
            if flag in d and not isinstance(d[flag],bool): raise Problem('Check broadcast settings.')
        details={'latencyPreference':latency,'projection':projection,'enableDvr':d.get('dvr',True),'enableAutoStart':d.get('auto',True),'enableAutoStop':d.get('stop',True),'enableEmbed':d.get('embed',True),'monitorStream':{'enableMonitorStream':False}}
        now=dt.datetime.now(dt.timezone.utc)
        when=dt.datetime.fromisoformat(d['time'].replace('Z','+00:00')) if d.get('time') else now+dt.timedelta(minutes=1)
        if when.tzinfo is None or (when<now and not edit): raise Problem('Choose a future time or leave it blank.')
        with self.lock:
            if edit:
                old=self.one(d['id'])
                phase=old['status']['lifeCycleStatus']
                if phase in ('live','testing','liveStarting'):
                    items=self.api('videos',part='snippet',id=d['id']).get('items',[])
                    if not items: raise Problem('YouTube video not available.')
                    current=items[0]['snippet']
                    # Preserve writable metadata not edited in this form; do not touch privacy or schedule during a live stream.
                    snippet={k:current[k] for k in ('categoryId','tags','defaultLanguage','defaultAudioLanguage') if k in current}
                    if 'categoryId' not in snippet: raise Problem('Video category unavailable. Edit in YouTube Studio.')
                    snippet.update(title=title,description=desc)
                    self.api('videos',{'id':d['id'],'snippet':snippet},method='PUT',part='snippet')
                    old['snippet'].update(title=title,description=desc)
                    return {'event':self.event(old)}
                if phase not in ('created','ready'):
                    raise Problem('This broadcast cannot be edited here.')
                if d.get('time') and when<now: raise Problem('Choose a future time.')
                if not d.get('time') and old['snippet'].get('scheduledStartTime'):
                    when=dt.datetime.fromisoformat(old['snippet']['scheduledStartTime'].replace('Z','+00:00'))
                snippet={'title':title,'description':desc,'scheduledStartTime':when.isoformat()}
                if 'category' in d: snippet['categoryId']=category
                elif 'categoryId' in old['snippet']: snippet['categoryId']=old['snippet']['categoryId']
                end=old['snippet'].get('scheduledEndTime')
                if end:
                    if dt.datetime.fromisoformat(end.replace('Z','+00:00'))<=when:
                        raise Problem('This would be after the end time. Adjust the end time in Studio first.')
                    snippet['scheduledEndTime']=end
                body={'id':d['id'],'snippet':snippet,'status':{'privacyStatus':vis}}
                if isinstance(d.get('kids'),bool): body['status']['selfDeclaredMadeForKids']=d['kids']
                elif isinstance(old['status'].get('selfDeclaredMadeForKids'),bool): body['status']['selfDeclaredMadeForKids']=old['status']['selfDeclaredMadeForKids']
                # Preserve details when editing; advanced options are set when creating to avoid resetting unrelated live settings.
                updated=self.api('liveBroadcasts',body,method='PUT',part='snippet,status')
                updated.setdefault('contentDetails',old.get('contentDetails',{}))
                return {'event':self.event(updated)}
            request_id=d.get('requestId')
            if request_id:
                if not re.fullmatch('[a-zA-Z0-9_-]{16,80}',request_id): raise Problem('Invalid create request.')
                key=self.channel+'|'+request_id
                previous=self.creates.get(key)
                if previous:
                    if previous.get('event'): return {'event':previous['event']}
                    raise Problem('Creation result uncertain. Refresh broadcasts and edit the existing event. Do not create again until checked.')
                self.creates[key]={'at':time.time()}
                self.creates={k:v for k,v in self.creates.items() if v.get('at',0)>time.time()-7*86400}
                self.vault.save(create_requests=self.creates)
            event=self.api('liveBroadcasts',{'snippet':{'title':title,'description':desc,'scheduledStartTime':when.isoformat(),'categoryId':category},
                    'status':{'privacyStatus':vis,'selfDeclaredMadeForKids':d['kids']},
                    'contentDetails':details},
                    part='snippet,status,contentDetails')
            result=self.event(event)
            if request_id:
                self.creates[key]={'at':time.time(),'event':result}
                self.vault.save(create_requests=self.creates)
            return {'event':result}

    def one(self,id):
        if not re.fullmatch('[A-Za-z0-9_-]{6,64}',id): raise Problem('Invalid event ID.')
        items=self.api('liveBroadcasts',part='snippet,status,contentDetails',id=id).get('items',[])
        if not items: raise Problem('Event unavailable. Refresh the list.')
        return items[0]

    def load(self,d,obs):
        with self.lock:
            if not self.allow_load or d.get('confirm')!='load': raise Problem('Enable OBS destination changes on the PC first.')
            b=self.one(d['id'])
            if b['status']['lifeCycleStatus'] not in ('created','ready'): raise Problem('Choose an upcoming event.')
            if obs.call('GetStreamStatus')['outputActive']: raise Problem('Stop streaming before changing the destination.')
            stream=b.get('contentDetails',{}).get('boundStreamId')
            if stream:
                items=self.api('liveStreams',id=stream,part='cdn,status').get('items',[])
                if not items: raise Problem('Bound stream is unavailable. Check YouTube Studio.')
                s=items[0]
            else:
                s=self.api('liveStreams',{'snippet':{'title':'OnCue · '+b['snippet']['title'][:80]},
                        'cdn':{'resolution':'variable','frameRate':'variable','ingestionType':'rtmp'},
                        'contentDetails':{'isReusable':False}},part='snippet,cdn,contentDetails')
                self.api('liveBroadcasts/bind',{},part='id,contentDetails',id=d['id'],streamId=s['id'])
            if s.get('status',{}).get('streamStatus')=='active': raise Problem('This broadcast already receives video.')
            info=s.get('cdn',{}).get('ingestionInfo',{})
            url=info.get('rtmpsIngestionAddress','')
            domain=urlsplit(url).hostname or ''
            if not url.startswith('rtmps://') or not domain.endswith('.youtube.com') or not info.get('streamName'):
                raise Problem('Choose an RTMPS-compatible YouTube stream.')
            if not self.allow_load: raise Problem('Destination changes are disabled.')
            title=b['snippet']['title']+' · '+b['status']['privacyStatus']
            obs.set_youtube(url,info['streamName'],title)
            return {'ok':True,'auto':b['contentDetails'].get('enableAutoStart',False)}

    def start(self,d,obs):
        if d.get('confirm')!='start': raise Problem('Confirm starting this broadcast first.')
        with self.lock,obs.lock:
            result=self.load({'id':d['id'],'confirm':'load'},obs)
            obs.action({'op':'StartStream','confirm':'StartStream'})
            return result

    def thumbnail(self,d):
        with self.lock:
            self.one(d['id'])
            data=base64.b64decode(d['image'],validate=True)
            if len(data)>2*1024*1024 or not data.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')): raise Problem('Use a JPG or PNG up to 2 MB.')
            self.api('thumbnails/set',data,videoId=d['id'],uploadType='media')
            return {'ok':True}

    def transition(self,d):
        with self.lock:
            action=d['to']
            if action not in ('complete','live') or d.get('confirm')!=action: raise Problem('Confirm the event change first.')
            b=self.one(d['id'])
            if action=='live' and b['status']['lifeCycleStatus'] not in ('ready','testing'): raise Problem('This event is not ready.')
            if action=='complete' and b['status']['lifeCycleStatus']!='live': raise Problem('This event is not live.')
            self.api('liveBroadcasts/transition',{},id=d['id'],broadcastStatus=action,part='id,status')
            return {'ok':True}
