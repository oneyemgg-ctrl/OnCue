if (!Element.prototype.replaceChildren) Element.prototype.replaceChildren=function(...nodes){this.textContent='';this.append(...nodes)};
if(!window.CSS || !CSS.supports('aspect-ratio: 16 / 9'))document.documentElement.classList.add('legacy');
'use strict';
const $=id=>document.getElementById(id);
const paths={
 live:'M8 8a6 6 0 0 0 0 8m8-8a6 6 0 0 1 0 8M5 5a10 10 0 0 0 0 14M19 5a10 10 0 0 1 0 14 M12 10a2 2 0 1 0 0 4a2 2 0 1 0 0-4',
 audio:'M5 4v9m0 4v3m7-16v3m0 4v9m7-16v7m0 4v5M3 13h4v4H3zM10 7h4v4h-4zM17 11h4v4h-4z',
 sources:'M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
 youtube:'M8 4h8q6 0 6 5v6q0 5-6 5H8q-6 0-6-5V9q0-5 6-5 M10 9l5 3-5 3z',
 tools:'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
 record:'M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0-16M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6',
 stop:'M5 5h14v14H5z',eye:'M2 12Q12-3 22 12Q12 27 2 12M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6',
 hidden:'M3 3l18 18M9 6Q16 3 22 12l-3 4M5 8l-3 4q6 8 13 6',
 mic:'M9 6a3 3 0 1 1 6 0v6a3 3 0 1 1-6 0zM5 11v1a7 7 0 0 0 14 0v-1M12 19v3',
 muted:'M3 3l18 18M9 5a3 3 0 0 1 6 1v6M9 9v3a3 3 0 0 0 5 2m-9-3v1a7 7 0 0 0 11 6M19 11v2M12 19v3',
 speaker:'M3 9h4l5-5v16l-5-5H3zM16 9q3 3 0 6M19 6q6 6 0 12',
 signal:'M4 19v-3m5 3v-7m5 7V8m5 11V4',fps:'M3 5h18v14H3zM8 5v14M16 5v14',pulse:'M2 12h5l3-8 4 16 3-8h5',
 refresh:'M20 5v6h-6m6 0a8 8 0 1 0-2 7',check:'M4 12l5 5L20 6',
 camera:'M3 6h13v12H3zM16 10l5-3v10l-5-3',
 lock:'M6 10h12v11H6zM8 10V7a4 4 0 0 1 8 0v3',unlock:'M6 10h12v11H6zM8 10V7a4 4 0 0 1 8 0',
 edit:'M3 21l5-1L21 7l-4-4L4 16zM14 6l4 4',click:'M4 12h16m-6-6 6 6-6 6'
};
function icon(name){return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>'}
function tag(t,c='',s=''){let el=document.createElement(t);el.className=c;el.textContent=s;return el}
function btn(label,fn,c='',ic=''){let b=tag('button',c,label);b.type='button';b.onclick=fn;if(ic)b.insertAdjacentHTML('afterbegin',icon(ic));return b}
function tile(...children){let t=tag('div','card stack');t.append(...children);return t}
function row(...nodes){let t=tag('div','row');t.append(...nodes);return t}
function iconButton(ic,title,fn,c=''){let b=btn('',fn,'square '+c,ic);b.setAttribute('aria-label',title);b.title=title;return b}
function stamp(id,value,draw){let el=$(id),signature=JSON.stringify(value);if(el.dataset.mark!==signature){el.dataset.mark=signature;el.replaceChildren();draw(el)}}
const demo=typeof window.offlineDemo==='function';
const tabs={live:'Live',audio:'Mixer',sources:'Sources',youtube:'Broadcasts',tools:'Controls'};
let pairingBusy=false,authRequired=false,authGeneration=0;
let state={},tab='live',paired=false,polling=false,version=0,showPreview=false,loadingFrame=false,frameTime=0,lock=false,pendingRefresh=false,lastOnline=false,retryConnecting=false;
let toastClock,dragging=false;
$('currentDestination').onclick=()=>control('StartStream');

if(demo){$('connectionManager').hidden=true;$('logout').hidden=true;$('network').textContent='Interactive demo. Changes only affect this page.'}
else if(!/; wv\)/.test(navigator.userAgent))$('connectionManager').hidden=true;
if(!demo)$('network').textContent=location.host+' · Keep OnCue running on your PC.';
for(let key in tabs){let b=btn(tabs[key],()=>openTab(key),'',key);b.dataset.key=key;$('tabs').append(b)}
function openTab(t){
 let changed=tab!==t;tab=t;for(let key in tabs)$(key).hidden=key!==t;
 for(let b of $('tabs').children){b.classList.toggle('selected',b.dataset.key===t);b.setAttribute('aria-current',b.dataset.key===t?'page':'false')}
 if(changed&&$(t))$(t).scrollTop=0;if(changed&&paired)sync(true);if(t==='youtube'&&nativeActive)nativeRefresh();else clearTimeout(nativePoll)
}
$('manageBroadcast').onclick=()=>{openTab('youtube');$('nativeBroadcast').click();};
$('quickMixer').onclick=()=>openTab('audio');$('quickStudio').onclick=()=>action('studio',{on:!state.studio});
const nativeControls=[...document.querySelectorAll('[data-native]')];
let nativeActive=false,nativeBusy=false,nativePending={},nativeFailed={},nativeTimer=0,nativePoll=0,nativeMode='new',nativeEpoch=0;
function nativeStatus(label,kind){$('nativeSync').textContent=label;$('nativeSync').className='pill '+kind}
function nativeRender(r){
 if(!nativeActive)return;
 if(!r.open){nativeStatus('Closed','warn');$('nativeFeedback').textContent='The native OBS dialog is closed. Open it again to continue.';nativeControls.forEach(c=>c.disabled=true);$('nativeCreate').disabled=$('nativeStart').disabled=true;return}
 const fields=r.fields||{},edit=r.editable||{},errors=r.errors||{};
 const unavailable=[];
 for(const c of nativeControls){
  const k=c.dataset.native,v=fields[k];
  c.disabled=!edit[k]||nativeMode!=='new';
  if(c.disabled)unavailable.push(k);
  if(k in nativePending||document.activeElement===c||v===undefined||v===null)continue;
  if(c.type==='checkbox'||c.type==='radio')c.checked=v===true;
  else {
   if(c.tagName==='SELECT'&&![...c.options].some(o=>o.value===String(v)))c.append(new Option(String(v),String(v)));
   c.value=String(v);
  }
 }
 $('nativeThumbnail').textContent=fields.thumbnail?'Current: '+String(fields.thumbnail).split(/[\\/]/).pop():'Select in OBS on PC';
 for(const k of Object.keys(errors))nativeFailed[k]=errors[k];
 const failures=Object.keys(nativeFailed);
 const pending=Object.keys(nativePending).length>0;
 const partial=unavailable.length>0;nativeStatus(failures.length?'Check fields':pending?'Syncing':partial?'Partial sync':'Synced',failures.length||pending||partial?'warn':'good');
 $('nativeFeedback').textContent=failures.length?'Not confirmed in OBS: '+failures.join(', ')+'. Adjust these fields on the PC, then refresh.':unavailable.length&&nativeMode==='new'?'Some OBS controls are unavailable remotely. Set disabled options on your PC.':'Changes are verified in the native OBS dialog.';
 $('nativeCreate').disabled=$('nativeStart').disabled=nativeMode!=='new'||pending||failures.length>0||!String(fields.title||'').trim()||!(fields.kidsNo===true||fields.kidsYes===true);
}
function nativeSchedule(){clearTimeout(nativePoll);if(nativeActive&&tab==='youtube'&&!document.hidden)nativePoll=setTimeout(()=>nativeRefresh(),4500)}
async function nativeRefresh(){
 if(!nativeActive||nativeBusy||Object.keys(nativePending).length){nativeSchedule();return}
 const epoch=nativeEpoch;nativeBusy=true;
 try{const r=await api('nativeForm');if(epoch===nativeEpoch){nativeRender(r)}}
 catch(e){if(epoch===nativeEpoch){nativeStatus('Unavailable','warn');$('nativeFeedback').textContent=e.message;$('nativeCreate').disabled=$('nativeStart').disabled=true}}
 finally{nativeBusy=false;if(Object.keys(nativePending).length)nativeTimer=setTimeout(nativeFlush,50);else nativeSchedule()}
}
async function nativeFlush(){
 clearTimeout(nativeTimer);
 if(!nativeActive)return false;
 if(nativeBusy){nativeTimer=setTimeout(nativeFlush,200);return false}
 const changes=nativePending;if(!Object.keys(changes).length)return !Object.keys(nativeFailed).length;
 nativePending={};nativeBusy=true;const epoch=nativeEpoch;
 try{const r=await api('nativeApply',changes);if(epoch!==nativeEpoch)return false;
  for(const k of Object.keys(changes))delete nativeFailed[k];
  if(!r.open)for(const k of Object.keys(changes))nativeFailed[k]='Dialog closed.';
  nativeRender(r);return r.open&&!Object.keys(nativeFailed).length;
 }catch(e){if(epoch===nativeEpoch){for(const k of Object.keys(changes))nativeFailed[k]=e.message;nativeStatus('Not confirmed','warn');$('nativeFeedback').textContent=e.message;$('nativeCreate').disabled=$('nativeStart').disabled=true}return false}
 finally{nativeBusy=false;if(Object.keys(nativePending).length)nativeTimer=setTimeout(nativeFlush,100);else nativeSchedule()}
}
for(const c of nativeControls){
 const change=()=>{const k=c.dataset.native;if(c.disabled||!nativeActive)return;if(c.type==='radio'&&!c.checked)return;nativePending[k]=c.type==='checkbox'||c.type==='radio'?c.checked:c.value;nativeStatus('Syncing','warn');$('nativeCreate').disabled=$('nativeStart').disabled=true;clearTimeout(nativeTimer);nativeTimer=setTimeout(nativeFlush,650)};
 c.addEventListener(c.type==='checkbox'||c.type==='radio'||c.tagName==='SELECT'?'change':'input',change);
}
async function nativeSwitch(mode){
 if(nativeBusy)return;if(!await nativeFlush())return;
 nativeBusy=true;try{await api('nativeTab',{tab:mode});nativeMode=mode;$('nativeFields').hidden=mode!=='new';$('nativeExistingNote').hidden=mode!=='existing';$('nativeNew').className=mode==='new'?'toggle':'ghost';$('nativeExisting').className=mode==='existing'?'toggle':'ghost';$('nativeCreate').disabled=$('nativeStart').disabled=true}
 catch(e){toast(e.message,true)}finally{nativeBusy=false;nativeRefresh()}
}
$('nativeNew').onclick=()=>nativeSwitch('new');$('nativeExisting').onclick=()=>nativeSwitch('existing');
$('nativeRefresh').onclick=()=>{nativeFailed={};nativeRefresh()};
async function nativeCommit(action){
 if(nativeBusy)return;
 if(action!=='cancel'&&!await nativeFlush())return;
 clearTimeout(nativePoll);
 if(!await ask(action==='cancel'?'Close OBS broadcast setup?':action==='create'?'Create broadcast?':'Create broadcast and go live?',action==='cancel'?'Closes the native OBS dialog; unsaved settings may be discarded.':action==='create'?'OBS will create a real YouTube broadcast using the current native dialog settings.':'OBS will create a real broadcast and start streaming. Check the channel, fields and privacy first.',action==='cancel'?'Close':action==='create'?'Create broadcast':'Create & start')){nativeSchedule();return;}
 if(nativeBusy||Object.keys(nativePending).length&&action!=='cancel'){nativeSchedule();toast('Wait for synchronization and try again.',true);return;}
 clearTimeout(nativeTimer);clearTimeout(nativePoll);nativeBusy=true;
 try{const r=await api('nativeCommit',{action,confirm:action});if(!r.requested)throw Error('OBS did not confirm the button request.');toast(r.message);nativeActive=false;nativeEpoch++;nativePending={};nativeFailed={};$('nativeForm').hidden=true;$('nativeBroadcastNote').textContent=r.message}
 catch(e){toast(e.message,true);$('nativeFeedback').textContent=e.message}finally{nativeBusy=false;nativeSchedule()}
}
$('nativeCancel').onclick=()=>nativeCommit('cancel');$('nativeCreate').onclick=()=>nativeCommit('create');$('nativeStart').onclick=()=>nativeCommit('start');
async function openNative(){
 const b=$('nativeBroadcast');b.disabled=true;
 try{const r=await api('nativeBroadcast');$('nativeBroadcastNote').textContent=r.message;nativeActive=true;nativeEpoch++;nativePending={};nativeFailed={};nativeMode='new';$('nativeNew').className='toggle';$('nativeExisting').className='ghost';$('nativeForm').hidden=false;$('nativeFields').hidden=false;$('nativeExistingNote').hidden=true;nativeStatus('Connecting','warn');$('nativeCreate').disabled=$('nativeStart').disabled=true;await nativeRefresh()}
 catch(e){$('nativeBroadcastNote').textContent=e.message;toast(e.message,true)}finally{b.disabled=false}
}
$('nativeBroadcast').onclick=openNative;

function toast(s,bad=false){let t=$('toast');t.hidden=false;t.className=bad?'bad':'';t.textContent=s;clearTimeout(toastClock);toastClock=setTimeout(()=>t.hidden=true,bad?5700:2800)}
function ask(title,text,ok='Confirm',edit){
 return new Promise(resolve=>{
  $('askTitle').textContent=title;$('askText').textContent=text;$('yes').textContent=ok;
  $('edit').hidden=edit===undefined;$('edit').value=edit||'';
  let m=$('modal');m.onclose=()=>resolve(m.returnValue==='yes'?(edit===undefined?true:$('edit').value):false);
  $('ask').onsubmit=e=>{e.preventDefault();m.close('yes')};$('no').onclick=()=>m.close('no');m.returnValue='';m.showModal();$('no').focus()
 })
}
function showPair(msg=''){
 authRequired=true;authGeneration++;$('reconnectPanel').hidden=true;
 nativeActive=false;nativeEpoch++;nativePending={};nativeFailed={};clearTimeout(nativePoll);clearTimeout(nativeTimer);$('nativeForm').hidden=true;
 retryConnecting=false;lastOnline=false;paired=false;state={};version++;document.body.classList.remove('paired');$('remote').hidden=true;$('pairing').hidden=false;$('pairErr').textContent=msg;
 $('status').textContent='Not paired';$('status').className='pill warn';$('pin').value='';
 $('modal').open&&$('modal').close('no');$('frame').removeAttribute('src');$('frame').hidden=true;
}
async function api(path,payload={}){
 if(demo)return window.offlineDemo(path,payload);
 const authAt=authGeneration;let ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),(path==='load'||path==='startBroadcast')?65000:path==='state'?6500:25000);
 try{
 let r=await fetch('/api/'+path,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-OnCue':'1'},body:JSON.stringify(payload),signal:ctrl.signal});
 let d=await r.json();if(r.status===401){if(path!=='state'&&!pairingBusy&&authAt===authGeneration)showPair(d.error||'Pair this device.');const e=Error('Pair this device.');e.auth=true;throw e}if(!r.ok)throw Error(d.error||'Request failed.');return d
 }catch(e){if(e.name==='AbortError')throw Error('Timed out. Refresh before retrying.');throw e}finally{clearTimeout(timer)}
}
async function pair(code){
 if(pairingBusy)return;pairingBusy=true;retryConnecting=false;authRequired=false;authGeneration++;version++;polling=false;pendingRefresh=false;
 const button=$('pinForm').querySelector('button');button.disabled=true;$('pairErr').textContent='Checking pairing code...';
 try{await api('pair',{code});paired=false;$('pairing').hidden=true;$('reconnectPanel').hidden=false;$('status').textContent='Connecting';$('status').className='pill warn';retryConnecting=true;}
 catch(e){showPair(e.message);return}
 finally{pairingBusy=false;button.disabled=false}
 openTab('live');await sync(true);
}
$('pinForm').onsubmit=e=>{e.preventDefault();pair($('pin').value.trim())};
function connection(ok,msg){
 lastOnline=!!ok;
 const indicator=$('status'), stream=ok&&state.stream;
 const [label,kind]=demo?['Demo','good']:!ok?['Offline','warn']:stream?.outputReconnecting?['Reconnecting','warn']:stream?.outputActive?['Live','status-live']:['Online','good'];
 indicator.textContent=label;indicator.className='pill '+kind;
 $('connectionStatus').textContent=ok?'OBS connected':'OBS offline';$('connectionStatus').className='pill '+(ok?'good':'warn');$('offline').hidden=ok;$('offline').textContent=msg||'PC unreachable. Check Wi-Fi or the Internet QR. Reconnecting…';
 for(let id of ['live','audio','sources','extra']){$(id).inert=!ok;$(id).style.opacity=ok?'1':'.45'}
 if(!ok){$('frame').hidden=true;$('mask').hidden=false;$('hideFrame').hidden=true}
}
async function sync(force=false){
 if(document.hidden||dragging||lock||pairingBusy||authRequired)return;
 if(polling){if(force)pendingRefresh=true;return}
 let n=++version,which=tab;polling=true;
 try{
 let s=await api('state',which==='sources'?{tab:which,sourceScene:selectedSourceScene}:{tab:which});if(n!==version||tab!==which)return;
 state=s;paired=true;authRequired=false;retryConnecting=false;$('reconnectPanel').hidden=true;document.body.classList.add('paired');$('pairing').hidden=true;$('remote').hidden=false;connection(s.online,s.errorMessage);
 if(which==='youtube')renderYT(s.youtube,s);
 else if(s.online){if(which==='live')renderLive(s);if(which==='audio')renderMixer(s);if(which==='sources')renderSources(s);if(which==='tools')renderTools(s)}
 else if(which==='live'){delete $('stream').dataset.mode;delete $('record').dataset.mode;$('stream').textContent='Go live';$('record').textContent='Record';$('sceneName').textContent='Waiting for OBS';$('stateLive').textContent='Offline';$('time').textContent='--:--:--'}
 }catch(e){console.warn(e.message);if(n===version){if(e.auth){showPair('Pair this device using the latest PC QR or Local code.');}else if(!paired){$('status').textContent='Reconnecting';$('status').className='pill warn';$('pairing').hidden=true;$('remote').hidden=true;$('reconnectPanel').hidden=false;retryConnecting=true;}else connection(false)}}finally{if(n===version||authRequired){polling=false;if(pendingRefresh&&!lock){pendingRefresh=false;queueMicrotask(()=>sync(true))}}}
}
async function run(job){
 if(lock)return;lock=true;version++;polling=false;
 try{await job()}catch(e){toast(e.message,true)}finally{lock=false;if(paired)sync(true)}
}
function action(op,data={},msg=''){if(!state.online)return toast('Reconnect OBS first.',true);return run(async()=>{await api('action',{op,...data});if(msg)toast(msg)})}
async function control(op){
 const questions={StartStream:['Start streaming?',(state.loaded?'Last loaded · '+state.loaded+'. ':'')+'OBS will send video to its current destination. Check the channel and privacy first.','Start stream'],
 StopStream:['Stop streaming?','This cuts the OBS video feed. YouTube events with Auto-stop enabled can end.','Stop stream'],
 StopRecord:['Stop recording?','The current recording will be finalized in OBS.','Stop recording']};
 if(questions[op]&&!await ask(...questions[op]))return;
 return action(op,{confirm:op})
}
function transitionSelect(s,id){
 let t=$(id);if(!t)return;
 if(t.dataset.values!==JSON.stringify(s.transitions)){t.replaceChildren(...(s.transitions||[]).map(n=>new Option(n,n)));t.dataset.values=JSON.stringify(s.transitions)}
 if(document.activeElement!==t)t.value=s.transition||'';
 t.onchange=()=>action('transition',{name:t.value});t.disabled=!s.transitions?.length
}
function fmt(ms){let v=Math.floor((ms||0)/1000);return [Math.floor(v/3600),Math.floor(v/60)%60,v%60].map(n=>String(n).padStart(2,'0')).join(':')}
async function updateFrame(){
 if(!showPreview||tab!=='live'||loadingFrame||document.hidden||!state.online||Date.now()-frameTime<4900)return;
 loadingFrame=true;frameTime=Date.now();
 try{let r=await api('frame');if(showPreview&&paired&&state.online&&r.scene===state.current){
 $('frame').src=r.image;$('frame').hidden=false;$('hideFrame').hidden=false;$('mask').hidden=true;
 }}catch(e){showPreview=false;$('mask').hidden=false;$('frame').hidden=true;$('hideFrame').hidden=true;$('frameInfo').textContent='Preview unavailable. Tap to retry.'}finally{loadingFrame=false}
}
$('hideFrame').innerHTML=icon('hidden');$('showFrame').innerHTML=icon('eye')+'Show preview';
$('showFrame').onclick=()=>{showPreview=true;frameTime=0;updateFrame()};$('hideFrame').onclick=()=>{showPreview=false;$('frame').hidden=true;$('hideFrame').hidden=true;$('mask').hidden=false};
$('studio').onclick=()=>action('studio',{on:!state.studio});
$('take').onclick=()=>action('TriggerStudioModeTransition');
function renderLive(s){
 let on=s.stream.outputActive,rec=s.rec.outputActive,paused=s.rec.outputPaused;
 let label=$('stateLive');label.textContent=s.stream.outputReconnecting?'Reconnecting':on?'● Live':'Standby';label.className='pill '+(on?'on':'');
 $('recDot').hidden=!rec;$('recDot').textContent=paused?'Paused':'● REC';$('time').textContent=fmt(on?s.stream.outputDuration:s.rec.outputDuration);
 if($('sceneName').textContent!==s.current){$('frame').hidden=true;frameTime=0}
 $('sceneName').textContent=s.current;updateFrame();
 stamp('stats',[s.kbps||0,s.fps,s.stream.outputSkippedFrames||0],el=>{el.innerHTML='<span>'+icon('signal')+(s.kbps||0)+' <small>kbps</small></span><span>'+icon('fps')+s.fps+' <small>fps</small></span><span>'+icon('pulse')+(s.stream.outputSkippedFrames||0)+' <small>skipped</small></span>'});
 if($('stream').dataset.mode!==String(on)){$('stream').dataset.mode=String(on);$('stream').innerHTML=icon(on?'stop':'live')+(on?'Stop live':'Go live');}$('stream').className=(on?'solid':'hot')+' primary';$('stream').onclick=()=>on?control('StopStream'):(s.youtube?.signed&&!s.loaded?openTab('youtube'):control('StartStream'));
 if($('record').dataset.mode!==String(rec)){$('record').dataset.mode=String(rec);$('record').innerHTML=icon(rec?'stop':'record')+(rec?'Stop rec':'Record');}$('record').className=rec?'danger primary':'primary';$('record').onclick=()=>control(rec?'StopRecord':'StartRecord');
 $('recordAux').hidden=!rec;stamp('recordAux',[rec,paused],el=>{if(rec)el.append(btn(paused?'Resume recording':'Pause recording',()=>control(paused?'ResumeRecord':'PauseRecord'),'small ghost'))});
 $('destination').hidden=!s.loaded;$('destination').textContent='Last loaded · '+s.loaded;
 $('quickStudio').textContent=s.studio?'Studio on':'Studio mode';$('quickStudio').classList.toggle('toggle',s.studio);$('studio').textContent=s.studio?'Studio mode on':'Studio mode';$('studio').className='small '+(s.studio?'toggle':'ghost');
 $('studioRow').hidden=!s.studio;if(s.studio)transitionSelect(s,'trans');
 stamp('sceneGrid',[s.scenes,s.current,s.preview,s.studio],el=>s.scenes.forEach((name,i)=>{
 let a=s.current===name,q=s.studio&&s.preview===name,b=btn('',()=>action('scene',{name,preview:s.studio}),'scene '+(a?'active':q?'queued':''));
 let h=tag('span','spread',String(i+1).padStart(2,'0'));h.insertAdjacentHTML('beforeend',a?'<span>PROGRAM</span>':q?'<span>PREVIEW</span>':icon('sources'));b.append(h,tag('span','break',name));el.append(b)
 }));
 let mic=s.audio?.find(x=>/mic|voice|vocal/i.test(x.name))||s.audio?.[0];
 $('topMic').hidden=!mic;
 if(mic){let m=$('topMic');m.className='square micbtn '+(mic.muted?'off':'');m.innerHTML=icon(mic.muted?'muted':'mic');m.title=(mic.muted?'Unmute ':'Mute ')+mic.name;m.setAttribute('aria-label',m.title);m.onclick=()=>action('mute',{name:mic.name,on:!mic.muted},mic.name+(mic.muted?' unmuted':' muted'))}
 stamp('quick',mic||null,el=>{if(mic){let t=tag('div','spread sectionhead');t.append(tag('h2','','Quick audio'),btn('Mixer →',()=>openTab('audio'),'small ghost'));el.append(t,mixer(mic))}})
}
function mixer(a){
 let b=iconButton(a.muted?'muted':/mic|voice/i.test(a.name)?'mic':'speaker',(a.muted?'Unmute ':'Mute ')+a.name,()=>action('mute',{name:a.name,on:!a.muted}),'micbtn '+(a.muted?'off':''));
 let text=tag('div','grow');text.append(tag('h3','break',a.name),tag('small',a.muted?'error':'good',a.muted?'Muted':'On'));
 let level=tag('span','mono readout',a.level+'%'),bar=tag('input',a.muted?'muted':'');bar.type='range';bar.min=0;bar.max=100;bar.value=Math.min(a.level,100);bar.setAttribute('aria-label',a.name+' volume');
 bar.oninput=()=>{dragging=true;level.textContent=bar.value+'%'};
 bar.onchange=()=>{dragging=false;action('volume',{name:a.name,level:+bar.value})};
 bar.onblur=bar.onpointercancel=()=>dragging=false;
 let card=tile(row(b,text,level),bar);card.className='card mixer';return card
}
function renderMixer(s){$('audioCount').textContent=s.audio.length+' inputs';stamp('mix',s.audio,el=>{if(!s.audio.length)el.append(tag('p','fine','No audio inputs found. Add a mic or audio source in OBS.'));for(let a of s.audio)el.append(mixer(a))})}
let selectedSourceScene=null;
const expandedGroups=new Set();
function renderSources(s){
 const scenes=Array.isArray(s.scenes)?s.scenes:[];
 if(selectedSourceScene&&!scenes.includes(selectedSourceScene)){selectedSourceScene=null;expandedGroups.clear()}
 $('sourceTitle').textContent=scenes.length?`${scenes.length} scene${scenes.length===1?'':'s'} · Tap a scene to view its sources`:'No scenes found in OBS.';
 const choice=selectedSourceScene, legacy=!Object.hasOwnProperty.call(s,'sourceScene')&&Array.isArray(s.sources), matches=choice!==null&&(s.sourceScene===choice||(legacy&&choice===(s.preview||s.current))), list=matches?(s.sources||[]):null;
 stamp('items',[scenes,s.current,s.preview,s.studio,choice,list,matches?s.sourceError:null],el=>{
 if(!scenes.length){el.append(tag('p','fine','Add a scene in OBS to get started.'));return}
 function fill(list,parent,container){
 for(let pos=0;pos<list.length;pos++){
 let item=list[pos],name=item.name,id=item.id,actual=item.container||container,index=item.index??(list.length-1-pos);
 let grip=btn('⠿',()=>{},'grip');grip.setAttribute('aria-label','Drag '+name+' to reorder');
 let label=tag('div','grow source-identity');label.append(tag('h3','break',name),tag('small','dim',item.isGroup?'Group':item.media?'Media':item.text?'Text':item.muted!==undefined?'Audio input':'Source'));
 let tools=tag('div','row source-actions');
 if(typeof item.muted==='boolean')tools.append(iconButton(item.muted?'muted':'speaker',(item.muted?'Unmute ':'Mute ')+name,()=>action('mute',{name,on:!item.muted}),item.muted?'micbtn off':'micbtn'));
 tools.append(iconButton(item.enabled?'eye':'hidden',(item.enabled?'Hide ':'Show ')+name,()=>action('source',{scene:actual,id,on:!item.enabled}),item.enabled?'toggle':'ghost'),iconButton(item.locked?'lock':'unlock',(item.locked?'Unlock ':'Lock ')+name,()=>action('lock',{scene:actual,id,on:!item.locked}),'ghost'));
 let box=tile(row(grip,label,tools));
 box.classList.add('source-card');box.dataset.sourceIndex=String(index);box.dataset.sourceId=String(id);box.dataset.container=actual;
 const move=target=>{if(target===index)return;action('reorder',{scene:actual,id,index:target},'Source order updated')};
 let controls=tag('div','row source-order');if(pos>0)controls.append(btn('Move up',()=>move(list[pos-1].index??(index+1)),'small ghost'));if(pos<list.length-1)controls.append(btn('Move down',()=>move(list[pos+1].index??(index-1)),'small ghost'));if(controls.children.length)box.append(controls);
 let active=false,startY=0,target=null;function cleanup(){active=false;dragging=false;box.classList.remove('drag-source');for(let q of parent.children)q.classList.remove('drop-source')}
 grip.onpointerdown=e=>{if(e.button!==0)return;active=true;dragging=true;startY=e.clientY;target=null;grip.setPointerCapture(e.pointerId);box.classList.add('drag-source');e.preventDefault()};
 grip.onpointermove=e=>{if(!active)return;for(let q of parent.children)q.classList.remove('drop-source');target=[...parent.children].find(q=>q!==box&&q.dataset.container===actual&&e.clientY>=q.getBoundingClientRect().top&&e.clientY<=q.getBoundingClientRect().bottom)||null;if(target)target.classList.add('drop-source');const scroll=$('sources'),bounds=scroll.getBoundingClientRect();if(e.clientY<bounds.top+42)scroll.scrollBy(0,-18);if(e.clientY>bounds.bottom-42)scroll.scrollBy(0,18)};
 grip.onpointerup=e=>{if(!active)return;let dest=target&&Math.abs(e.clientY-startY)>10?Number(target.dataset.sourceIndex):null;cleanup();if(dest!==null)move(dest)};grip.onpointercancel=cleanup;
 if(item.text||item.media||item.filters?.length){
 let more=document.createElement('details');more.className='source-more';let key=JSON.stringify([actual,id,'options']);more.open=expandedGroups.has(key);more.append(tag('summary','','Source options'));let extras=tag('div','stack source-extra');more.append(extras);more.ontoggle=()=>more.open?expandedGroups.add(key):expandedGroups.delete(key);
 if(item.text)extras.append(btn('Edit text',async()=>{try{let r=await api('action',{op:'readText',name});let val=await ask('Edit '+name,'Changes appear on every scene using this text.','Update',r.text);if(val!==false)action('text',{name,text:val})}catch(e){toast(e.message,true)}},'small','edit'));
 if(item.media){let c=tag('div','cluster');for(let cmd of ['Play','Pause','Stop','Restart'])c.append(btn(cmd,()=>action('media',{name,cmd:cmd.toUpperCase()}),'small'));extras.append(c)}
 if(item.filters?.length){extras.append(tag('div','meta','Filters'));for(let f of item.filters)extras.append(row(tag('span','grow break',f.name),btn(f.enabled?'On':'Off',()=>action('filter',{name,filter:f.name,on:!f.enabled}),'small '+(f.enabled?'toggle':'ghost'))))}
 box.append(more)}
 if(item.isGroup){let key=JSON.stringify([actual,id,'group']),details=document.createElement('details');details.className='source-group';details.open=expandedGroups.has(key);let title=tag('summary','', (item.children||[]).length+' grouped sources');details.append(title);let children=tag('div','stack group-items');details.append(children);details.ontoggle=()=>details.open?expandedGroups.add(key):expandedGroups.delete(key);fill(item.children||[],children,name);box.append(details)}
 parent.append(box)
 }}
 for(const name of scenes){
  const isOpen=name===choice;let sceneCard=tag('article','scene-folder'+(isOpen?' open':''));
  let trigger=btn('',()=>{selectedSourceScene=isOpen?null:name;renderSources(s);sync(true)},'scene-toggle');trigger.setAttribute('aria-expanded',String(isOpen));trigger.setAttribute('aria-label',(isOpen?'Collapse ':'Expand ')+name);
  let mark=tag('span','scene-folder-icon');mark.innerHTML=icon('sources');let text=tag('div','grow scene-folder-label');text.append(tag('h3','break',name));
  let badges=tag('div','row scene-badges');if(s.current===name)badges.append(tag('span','pill good','Program'));if(s.studio&&s.preview===name)badges.append(tag('span','pill preview-tag','Preview'));if(badges.children.length)text.append(badges);
  let chevron=tag('span','scene-chevron',isOpen?'⌃':'⌄');chevron.setAttribute('aria-hidden','true');trigger.append(mark,text,chevron);sceneCard.append(trigger);
  if(isOpen){let panel=tag('div','stack scene-source-list');
   if(!matches){panel.append(tag('p','fine source-loading',legacy?'Update OnCue on your PC to open other scenes.':'Loading sources from OBS…'));}
   else if(s.sourceError){panel.append(tag('p','fine error',s.sourceError));panel.append(btn('Retry',()=>sync(true),'small ghost'));}
   else {panel.append(tag('p','fine source-count',`${list.length} source${list.length===1?'':'s'} · Mute applies across scenes`));if(!list.length)panel.append(tag('p','fine','This scene has no sources.'));else fill(list,panel,name);}
   sceneCard.append(panel);
  }
  el.append(sceneCard);
 }
 })
}
function renderTools(s){
 stamp('extra',[s.replay,s.cam,s.profile,s.collection,s.version,s.studio,s.transitions],el=>{
 let info=tile(tag('div','meta','OBS Studio '+s.version),tag('h2','break',s.profile),tag('p','fine break','Scene collection · '+s.collection),tag('div','mono good'));info.lastChild.id='health';
 let controls=tile(tag('h2','','Output controls'));
 if(s.replay!=null){controls.append(btn(s.replay?'Stop replay buffer':'Start replay buffer',()=>control(s.replay?'StopReplayBuffer':'StartReplayBuffer'),s.replay?'danger':''));
 if(s.replay)controls.append(btn('Save replay',()=>action('SaveReplayBuffer',{},'Replay requested'),'hot'))}
 if(s.cam!=null)controls.append(btn(s.cam?'Stop virtual camera':'Start virtual camera',()=>control(s.cam?'StopVirtualCam':'StartVirtualCam'),'','camera'));
 let select=tag('select');select.id='transitionMore';select.setAttribute('aria-label','Transition');
 let studio=tile(tag('h2','','Scene transition'),select,btn(s.studio?'Disable Studio mode':'Enable Studio mode',()=>action('studio',{on:!s.studio})));
 el.append(info,studio,controls)
 });$('health').textContent=s.cpu+'% CPU  ·  '+s.fps+' fps  ·  '+s.disk+' GB free';transitionSelect(s,'transitionMore')
}
function renderYT(y,s){
 const opts=s.bannerSources||[];
 if($('bannerSource').dataset.items!==JSON.stringify(opts)){
  $('bannerSource').dataset.items=JSON.stringify(opts);
  $('bannerSource').replaceChildren(new Option('Choose OBS Image source',''),...opts.map(n=>new Option(n,n)));
 }
 $('uploadBanner').disabled=!s.online||!opts.length;
 $('bannerNote').textContent=opts.length?'This can change the banner in every scene using the selected source.':'Add an Image source in OBS, then refresh this page.';

}
function readThumbnail(file){
 return new Promise((resolve,reject)=>{
  if(!file||file.size>2*1024*1024||!['image/jpeg','image/png'].includes(file.type))return reject(Error('Choose a JPG or PNG up to 2 MB.'));
  let reader=new FileReader();reader.onerror=()=>reject(Error('Could not read thumbnail.'));
  reader.onload=()=>resolve(reader.result);reader.readAsDataURL(file)
 });
}
$('uploadBanner').onclick=async()=>{
 const source=$('bannerSource').value,file=$('bannerImage').files[0];
 if(!source||!file)return toast('Choose an OBS Image source and an image.',true);
 let uri;try{uri=await readThumbnail(file)}catch(e){return toast(e.message,true)}
 if(!await ask('Replace OBS banner?',source+' · '+file.name+'. This image source may be shared by other scenes.','Apply banner'))return;
 run(async()=>{await api('banner',{name:source,image:uri.split(',')[1],confirm:'banner'});toast('Banner updated in OBS');$('bannerImage').value=''})
};
$('logout').onclick=async()=>{if(await ask('Unpair this phone?','Use a new QR or code to reconnect.','Unpair')){try{await api('logout');showPair()}catch(e){toast(e.message,true)}}};
openTab('live');
function acceptQR(){
 const token=new URLSearchParams(location.hash.slice(1)).get('pair');
 if(token&&!demo){history.replaceState(null,'','/');pair(token);return true}return false;
}
window.addEventListener('hashchange',acceptQR);
$('retryConnection').onclick=()=>{authRequired=false;retryConnecting=true;sync(true)};
if(!acceptQR()){$('reconnectPanel').hidden=false;retryConnecting=true;sync(true);}
function schedulePoll(){setTimeout(()=>{if((paired||retryConnecting)&&!document.hidden&&!pairingBusy&&!authRequired)sync();schedulePoll()},lastOnline?(tab==='live'&&state.stream?.outputActive?2500:tab==='audio'||tab==='sources'?3000:tab==='youtube'?5000:4000):6000)}
schedulePoll();
document.addEventListener('visibilitychange',()=>{if(!document.hidden)sync(true)});