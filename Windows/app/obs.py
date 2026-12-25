"""Synchronous local OBS WebSocket v5 client. Only explicit actions reach OBS."""
import base64, hashlib, json, os, secrets, sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'lib'))
from websockets.sync.client import connect

class Problem(Exception): pass
class Refused(Problem): pass

def digest(s):
    return base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()

def names(result, key, field):
    return [x[field] for x in result.get(key, []) if x.get(field)]

class OBS:
    def __init__(self):
        self.lock=threading.RLock()
        self.sock=None
        self.port=4455
        self.password=None
        self.rate=None
        self.err=''
        self.available=set()
        self.retry=0
        self.loaded=None

    def close(self):
        if self.sock:
            try: self.sock.close()
            except Exception: pass
        self.sock=None
        self.retry=time.monotonic()+2
        self.rate=None

    def configure(self,port,password):
        with self.lock:
            self.close()
            if not 1<=port<=65535 or not password: raise Problem('Enter your OBS port and WebSocket password.')
            self.port,self.password,self.retry=port,password,0
            self.loaded=None
            self.call('GetVersion')

    def send(self,op,**data):
        self.sock.send(json.dumps({'op':op,'d':data}))

    def recv(self,op):
        until=time.monotonic()+5
        while True:
            packet=json.loads(self.sock.recv(timeout=max(0,until-time.monotonic())))
            if packet['op']==op: return packet['d']
            if packet['op']!=5: raise Problem('OBS WebSocket v5 required. Check the port.')

    def ready(self):
        if self.sock: return
        if self.password is None: raise Problem('Connect OBS on the PC first.')
        if self.retry>time.monotonic(): raise Problem(self.err or 'Reconnecting to OBS…')
        self.sock=connect(f'ws://127.0.0.1:{self.port}',proxy=None,open_timeout=3,close_timeout=.4,max_size=4000000,compression=None)
        hello=self.recv(0)
        auth=hello.get('authentication')
        if not auth: raise Problem('Enable WebSocket authentication in OBS and set a password.')
        self.send(1,rpcVersion=1,eventSubscriptions=0,authentication=digest(digest(self.password+auth['salt'])+auth['challenge']))
        try: self.recv(2)
        except Exception as exc:
            raise Problem('OBS login failed. Check your WebSocket password on the PC.') from exc
        self.available=set(self.request('GetVersion',{}).get('availableRequests',[]))
        self.err=''

    def request(self,method,params):
        uid=secrets.token_hex(8)
        self.send(6,requestType=method,requestId=uid,requestData=params)
        msg=self.recv(7)
        if msg.get('requestId')!=uid: raise Problem('OBS response mismatch. Refresh before trying again.')
        status=msg['requestStatus']
        if not status.get('result'):
            # Never forward settings or stream keys in upstream diagnostics.
            if method in ('SetStreamServiceSettings','GetStreamServiceSettings'):
                raise Refused('OBS rejected the stream configuration. Check the profile in OBS.')
            raise Refused(method+' · '+str(status.get('comment') or 'Unavailable in this OBS setup.')[:170])
        return msg.get('responseData') or {}

    def call(self,method,**params):
        with self.lock:
            if not self.sock and time.monotonic()<self.retry: raise Problem(self.err or 'OBS reconnecting…')
            try:
                self.ready()
                return self.request(method,params)
            except Refused: raise
            except Exception as e:
                self.err=str(e) if isinstance(e,Problem) else 'OBS unavailable. Open OBS and check WebSocket settings on the PC.'
                self.close()
                raise Problem(self.err) from e

    def optional(self,method,**params):
        if self.available and method not in self.available: return {}
        try: return self.call(method,**params)
        except Refused: return {}

    def audio(self):
        result=[]
        for i in self.call('GetInputList').get('inputs',[]):
            name=i['inputName']
            muted=self.optional('GetInputMute',inputName=name)
            if 'inputMuted' not in muted: continue
            volume=self.optional('GetInputVolume',inputName=name)
            if 'inputVolumeMul' not in volume: continue
            result.append(dict(name=name,muted=muted['inputMuted'],level=round(volume['inputVolumeMul']*100)))
        return result

    def snapshot(self,tab,source_scene=None,scene_selection_explicit=False):
        with self.lock:
            sc=self.call('GetSceneList')
            stream=self.call('GetStreamStatus')
            rec=self.call('GetRecordStatus')
            stats=self.optional('GetStats')
            studio=self.optional('GetStudioModeEnabled').get('studioModeEnabled',False)
            now=time.monotonic()
            b=stream.get('outputBytes',0)
            rate=0
            if self.rate and stream.get('outputActive') and b>=self.rate[1]:
                rate=round((b-self.rate[1])*8/max(.1,now-self.rate[0])/1000)
            if not self.rate or now-self.rate[0]>.55: self.rate=(now,b)
            else: rate=getattr(self,'last_rate',0)
            self.last_rate=rate
            current=sc.get('currentProgramSceneName','')
            prev=sc.get('currentPreviewSceneName') if studio else ''
            target=prev or current
            out=dict(online=True,scenes=[i['sceneName'] for i in sorted(sc.get('scenes',[]),key=lambda x:-x.get('sceneIndex',0))],
                     current=current,preview=prev or '',studio=studio,stream=stream,rec=rec,
                     kbps=rate,fps=round(stats.get('activeFps',0),1),cpu=round(stats.get('cpuUsage',0),1),
                     disk=round(stats.get('availableDiskSpace',0)/1024,1),loaded=self.loaded)
            if tab in ('live','audio'): out['audio']=self.audio()
            if tab=='youtube':
                out['bannerSources']=[x['inputName'] for x in self.call('GetInputList').get('inputs',[]) if x.get('inputKind')=='image_source']
            if tab=='sources':
                # A modern client asks only for the expanded scene. Legacy clients retain
                # the current Program/Preview behavior. Collapsed rows cost no source RPCs.
                selected=source_scene if scene_selection_explicit else target
                out['sourceScene']=selected if isinstance(selected,str) and selected in out['scenes'] else None
                out['sources']=[]
                if out['sourceScene']:
                    try: out['sources']=self.source_tree(out['sourceScene'])
                    except Refused: out['sourceError']='Scene changed in OBS. Refreshing its sources.'
                elif scene_selection_explicit and selected is not None:
                    out['sourceError']='This scene is no longer in the current OBS collection.'
            if tab in ('live','tools'):
                tr=self.optional('GetSceneTransitionList')
                out['transitions']=names(tr,'transitions','transitionName')
                out['transition']=tr.get('currentSceneTransitionName','')
            if tab=='tools':
                out['replay']=self.optional('GetReplayBufferStatus').get('outputActive')
                out['cam']=self.optional('GetVirtualCamStatus').get('outputActive')
                out['profile']=self.optional('GetProfileList').get('currentProfileName','')
                out['collection']=self.optional('GetSceneCollectionList').get('currentSceneCollectionName','')
                out['version']=self.call('GetVersion').get('obsVersion','')
            return out

    def source_tree(self,container,group=False,depth=0,shared=None):
        if shared is None: shared={}
        if depth>4: return []
        method='GetGroupSceneItemList' if group else 'GetSceneItemList'
        result=self.optional(method,sceneName=container) if group else self.call(method,sceneName=container)
        raw=result.get('sceneItems',[])
        ordered=sorted(enumerate(raw),key=lambda pair:-int(pair[1].get('sceneItemIndex',pair[0])))
        sources=[]
        for fallback,x in ordered:
            name=x['sourceName']
            kind=x.get('inputKind') or ''
            isgroup=x.get('isGroup') is True
            if name not in shared:
                filters=self.optional('GetSourceFilterList',sourceName=name).get('filters',[])
                # Mute belongs to the OBS input, not the individual scene item.
                audio=self.optional('GetInputMute',inputName=name) if kind and not isgroup else {}
                shared[name]=(filters,audio)
            filters,audio=shared[name]
            item=dict(name=name,id=x['sceneItemId'],index=int(x.get('sceneItemIndex',fallback)),container=container,
                enabled=x['sceneItemEnabled'],locked=x['sceneItemLocked'],isGroup=isgroup,
                media=kind in ('ffmpeg_source','vlc_source'),text=kind.startswith(('text_gdiplus','text_ft2_source')),
                filters=[{'name':f['filterName'],'enabled':f['filterEnabled']} for f in filters])
            if isinstance(audio.get('inputMuted'),bool): item['muted']=audio['inputMuted']
            if isgroup: item['children']=self.source_tree(name,True,depth+1,shared)
            sources.append(item)
        return sources

    def action(self,d):
        op=d['op']
        name=str(d.get('name',''))
        yes=d.get('on') is True
        with self.lock:
            if op in ('StartStream','StopStream','StartRecord','StopRecord','PauseRecord','ResumeRecord',
                      'TriggerStudioModeTransition','StartVirtualCam','StopVirtualCam','StartReplayBuffer','StopReplayBuffer','SaveReplayBuffer'):
                if op in ('StartStream','StopStream','StopRecord') and d.get('confirm')!=op: raise Problem('Confirm this action first.')
                self.call(op)
            elif op=='scene':
                if d.get('preview'): self.call('SetCurrentPreviewScene',sceneName=name)
                else: self.call('SetCurrentProgramScene',sceneName=name)
            elif op=='transition': self.call('SetCurrentSceneTransition',transitionName=name)
            elif op=='studio': self.call('SetStudioModeEnabled',studioModeEnabled=yes)
            elif op=='mute': self.call('SetInputMute',inputName=name,inputMuted=yes)
            elif op=='volume': self.call('SetInputVolume',inputName=name,inputVolumeMul=min(1,max(0,int(d['level'])/100)))
            elif op=='source': self.call('SetSceneItemEnabled',sceneName=d['scene'],sceneItemId=int(d['id']),sceneItemEnabled=yes)
            elif op=='lock': self.call('SetSceneItemLocked',sceneName=d['scene'],sceneItemId=int(d['id']),sceneItemLocked=yes)
            elif op=='reorder':
                container=str(d['scene']); index=int(d['index']); iid=int(d['id'])
                # Verify both source and requested destination index in its actual list.
                try: items=self.call('GetSceneItemList',sceneName=container).get('sceneItems',[])
                except Refused: items=self.call('GetGroupSceneItemList',sceneName=container).get('sceneItems',[])
                if not items: items=self.optional('GetGroupSceneItemList',sceneName=container).get('sceneItems',[])
                if not any(x['sceneItemId']==iid for x in items) or not 0<=index<len(items): raise Problem('Refresh sources before reordering.')
                self.call('SetSceneItemIndex',sceneName=container,sceneItemId=iid,sceneItemIndex=index)
            elif op=='filter': self.call('SetSourceFilterEnabled',sourceName=name,filterName=d['filter'],filterEnabled=yes)
            elif op=='media':
                cmd=d['cmd']
                if cmd not in ('PLAY','PAUSE','STOP','RESTART','NEXT','PREVIOUS'): raise Problem('Unsupported media control.')
                self.call('TriggerMediaInputAction',inputName=name,mediaAction='OBS_WEBSOCKET_MEDIA_INPUT_ACTION_'+cmd)
            elif op in ('text','readText'):
                s=self.call('GetInputSettings',inputName=name)
                if not s['inputKind'].startswith(('text_gdiplus','text_ft2_source')): raise Problem('Choose an OBS text source.')
                settings=s.get('inputSettings',{})
                if settings.get('read_from_file') or settings.get('from_file'): raise Problem('This text source is linked to a file.')
                if op=='readText': return {'text':settings.get('text','')}
                self.call('SetInputSettings',inputName=name,inputSettings={'text':str(d['text'])[:3500]},overlay=True)
            else: raise Problem('Unsupported control.')
            return {'ok':True}

    def banner(self,d):
        if d.get('confirm')!='banner': raise Problem('Confirm replacing the banner first.')
        name=str(d['name'])
        try: data=base64.b64decode(d['image'],validate=True)
        except Exception: raise Problem('Invalid image.')
        ext='.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if data.startswith(b'\xff\xd8\xff') else ''
        if not ext or len(data)>2*1024*1024 or len(data)<20: raise Problem('Use a JPG or PNG under 2 MB.')
        with self.lock:
            src=self.call('GetInputSettings',inputName=name)
            if src.get('inputKind')!='image_source': raise Problem('Choose an existing OBS Image source.')
            root=Path(os.environ.get('LOCALAPPDATA',str(Path.home()))) / 'OnCue' / 'Banners'
            root.mkdir(parents=True,exist_ok=True)
            path=root/(hashlib.sha256(data).hexdigest()+ext)
            if not path.exists():
                tmp=root/(secrets.token_hex(12)+'.tmp')
                tmp.write_bytes(data)
                tmp.replace(path)
            self.call('SetInputSettings',inputName=name,inputSettings={'file':str(path)},overlay=True)
            return {'ok':True}

    def set_youtube(self,server,key,title):
        with self.lock:
            if self.call('GetStreamStatus')['outputActive']: raise Problem('Stop the stream before loading another event.')
            self.call('SetStreamServiceSettings',streamServiceType='rtmp_custom',streamServiceSettings={'server':server,'key':key,'use_auth':False})
            self.loaded=title
