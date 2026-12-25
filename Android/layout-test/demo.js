// Offline simulation for exploring the interface. No OBS or Google requests.
(function(){
const s={online:true,scenes:['Street cam','Just chatting','Be right back','Starting soon','Desktop','Stream end'],current:'Street cam',preview:'',studio:false,stream:{outputActive:true,outputDuration:743000,outputSkippedFrames:0},rec:{outputActive:false,outputDuration:0},kbps:5820,fps:60,cpu:6.5,disk:112.4,version:'Demo',profile:'ONE YEM',collection:'IRL',cam:false,replay:false,transitions:['Fade','Cut','Swipe'],transition:'Fade',audio:[{name:'Wireless mic',muted:false,level:82},{name:'Desktop audio',muted:true,level:46},{name:'Camera audio',muted:true,level:65}],bannerSources:['Stream banner'],youtube:{signed:true,channel:'ONE YEM · Demo',allow:true}};
let events=[{id:'demo01',title:'Evening walk',time:new Date(Date.now()+86400000).toISOString(),phase:'ready',description:'IRL live',visibility:'private',auto:true,stop:true,bound:true}];
let sources={},copy=v=>JSON.parse(JSON.stringify(v));
function items(key=s.preview||s.current){
 let tree=sources[key]||(sources[key]=[{name:'Wireless mic',id:3,index:3,container:key,enabled:true,locked:false,filters:[]},{name:key+' camera',id:2,index:2,container:key,enabled:true,locked:false,filters:[{name:'Color correction',enabled:true}]},{name:'Intro video',id:1,index:1,container:key,enabled:false,locked:false,media:true,filters:[]},{name:'Overlays',id:0,index:0,container:key,isGroup:true,enabled:true,locked:false,filters:[],children:[{name:'Chat overlay',id:10,index:0,container:'Overlays',enabled:true,locked:false,filters:[]}]}]);
 tree[0].muted=s.audio.find(a=>a.name==='Wireless mic').muted;return tree
}
let tick=Date.now();
function art(){
 let i=s.scenes.indexOf(s.current),bg=['#fb9560','#dd6086','#8c85d7','#ffa052','#448baf','#8467a8'][i];
 let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360"><defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#383257"/><stop offset=".48" stop-color="'+bg+'"/><stop offset=".76" stop-color="#ffd48c"/><stop offset="1" stop-color="#f7bb91"/></linearGradient></defs><path fill="url(#sky)" d="M0 0H640V360H0z"/><circle cx="431" cy="170" r="51" fill="#ffebad"/><path fill="#8b5263" d="M0 174L52 181 122 157 194 186 252 204 302 174 332 183 360 166 438 216 546 147 640 186V290H0Z"/><path fill="#463653" d="M0 144L65 167 93 163 151 207 207 192 314 238 404 222 459 230 543 183 566 191 640 131V290H0Z"/><path fill="#e2977e" d="M0 245H640V360H0Z"/><path fill="#202039" d="M0 195L106 227 175 242 258 251 155 257 73 270 236 299 311 360H0ZM640 172L583 204 539 215 477 249 419 263 507 267 599 286 427 338 384 360H640Z"/><path stroke="#ffe2a3" stroke-width="3" d="M360 251H432M388 260H410M377 270H442M406 277H437M368 285H416M390 294H435M396 304H427M403 312H412"/>';
 for(let k=0;k<26;k++){let x=k*32-5,y=242+22*Math.sin(k*.8),h=40+38*Math.sin(k*4);if(x<165||x>495)svg+='<path fill="#202039" d="M'+x+' '+y+'l15 -'+h+' 15 '+h+'z"/>'}
 svg+='<g stroke="#332b44" stroke-width="3" fill="none"><path d="M245 124q10 -3 16 6q5 -10 15 -10 M280 90q9 -2 14 5q4 -8 14 -9M211 111q6 -2 11 4q4 -6 10 -6"/></g></svg>';
 return 'data:image/svg+xml,'+encodeURIComponent(svg)
}
let nativeOpen=false;const nativeDraft=window.__nativeDraft={title:'Existing title',description:'Existing description',privacy:'Unlisted',category:'Gaming',kidsNo:true,kidsYes:false,remember:true,dvr:true,video360:false,schedule:false,latency:'Normal',thumbnail:''};
window.offlineDemo=async (path,d)=>{
 if(path==='nativeBroadcast'){nativeOpen=true;return {message:'Demo native OBS dialog open'};}
 if(path==='nativeApply')Object.assign(nativeDraft,d);
 if(path==='nativeForm'||path==='nativeApply')return {open:nativeOpen,fields:copy(nativeDraft),editable:Object.fromEntries(Object.keys(nativeDraft).map(k=>[k,k!=='thumbnail']))};
 if(path==='nativeTab')return {requested:true};
 if(path==='nativeCommit'){nativeOpen=false;return {requested:true,message:'Demo only'}};
 let delta=Date.now()-tick;tick=Date.now();if(s.stream.outputActive)s.stream.outputDuration+=delta;if(s.rec.outputActive&&!s.rec.outputPaused)s.rec.outputDuration+=delta;
 if(path==='state')return copy({...s,sourceScene:d.tab==='sources'?d.sourceScene:null,sources:d.tab==='sources'&&d.sourceScene?items(d.sourceScene):[]});
 if(path==='frame')return {image:art(),scene:s.current};
 if(path==='events')return copy({events});
 if(path==='create'){let event={...d,id:'demo'+Date.now(),phase:'created',auto:true,stop:true};events.unshift(event);return {event:copy(event)}}
 if(path==='editEvent'){let event=events.find(e=>e.id===d.id);Object.assign(event,{title:d.title,description:d.description,time:d.time||event.time,visibility:d.visibility});return {event:copy(event)}}
 if(path==='startBroadcast'){if(s.stream.outputActive)throw Error('Stop the demo stream first.');s.loaded=events.find(e=>e.id===d.id).title;s.stream.outputActive=true;return {auto:true}}
 if(path==='banner')return {ok:true};
 if(path==='load'){if(s.stream.outputActive)throw Error('Stop the demo stream first.');s.loaded=events.find(e=>e.id===d.id).title;return {auto:true}}
 if(path==='transition')events.find(e=>e.id===d.id).phase=d.to;
 if(path==='action'){
 let a=s.audio.find(v=>v.name===d.name),item=items(d.scene&&s.scenes.includes(d.scene)?d.scene:undefined).find(v=>v.id===d.id||v.name===d.name);
 switch(d.op){
 case 'scene':s[d.preview?'preview':'current']=d.name;break;
 case 'studio':s.studio=d.on;s.preview=d.on?s.current:'';break;
 case 'transition':s.transition=d.name;break;
 case 'TriggerStudioModeTransition':[s.current,s.preview]=[s.preview,s.current];break;
 case 'mute':a.muted=d.on;break;case 'volume':a.level=d.level;break;
 case 'source':item.enabled=d.on;break;case 'lock':item.locked=d.on;break;
 case 'filter':item.filters.find(f=>f.name===d.filter).enabled=d.on;break;
 case 'readText':return {text:item.value};case 'text':item.value=d.text;break;
 case 'StartStream':case 'StopStream':s.stream.outputActive=d.op==='StartStream';s.stream.outputDuration=0;s.kbps=s.stream.outputActive?5820:0;break;
 case 'StartRecord':case 'StopRecord':s.rec={outputActive:d.op==='StartRecord',outputDuration:0};break;
 case 'PauseRecord':case 'ResumeRecord':s.rec.outputPaused=d.op==='PauseRecord';break;
 case 'StartReplayBuffer':case 'StopReplayBuffer':s.replay=d.op==='StartReplayBuffer';break;
 case 'StartVirtualCam':case 'StopVirtualCam':s.cam=d.op==='StartVirtualCam';break;
 }
 }
 return {ok:true}
}
})();
