const fs=require('fs'),vm=require('vm'),assert=require('assert');
const path=require('path').join(__dirname, fs.existsSync(require('path').join(__dirname,'assets/mobile/app.js'))?'assets/mobile/app.js':'app/android-source/assets/mobile/app.js');
const source=fs.readFileSync(path,'utf8');
const chunk=source.slice(source.indexOf('function showPair('),source.indexOf('async function run('));
const nodes=new Map();
const node=(id)=>{if(!nodes.has(id))nodes.set(id,{hidden:true,disabled:false,style:{},dataset:{},classList:{remove(){},add(){}},removeAttribute(){},querySelector(){return node('submit')},close(){},value:''});return nodes.get(id)};
let calls=[],responses=[];
const sandbox={console:{warn(){}},setTimeout,clearTimeout,AbortController,queueMicrotask,Date,Error,$:node,fetch:async (url,o)=>{calls.push(url);let item=responses.shift();if(item instanceof Error)throw item;if(typeof item==='function')return item();if(!item)throw Error('Unexpected request '+url);return {status:item.status,ok:item.status===200,json:async()=>item.body}},document:{hidden:false,body:{classList:{remove(){},add(){}}}},openTab(){},renderYT(){},renderLive(){},renderMixer(){},renderSources(){},renderTools(){}};
vm.createContext(sandbox);
vm.runInContext("let demo=false,authRequired=false,authGeneration=0,pairingBusy=false,paired=false,retryConnecting=false,lastOnline=false,state={},version=0,nativeActive=false,nativeEpoch=0,nativePending={},nativeFailed={},nativePoll=0,nativeTimer=0,events=[],ytInited=false,polling=false,pendingRefresh=false,lock=false,dragging=false,tab='live',welcomed=true;"+chunk,sandbox);
const run=(code)=>vm.runInContext(code,sandbox);
(async()=>{
 responses.push({status:401,body:{error:'Pair this device.'}});await run('sync(true)');
 assert.equal(node('pairing').hidden,false);assert.equal(run('authRequired'),true);
 responses.push({status:200,body:{ok:true}},Error('network interrupted'));await run("pair('123456')");
 assert.equal(node('pairing').hidden,true);assert.equal(node('reconnectPanel').hidden,false);assert.equal(run('retryConnecting'),true);assert.equal(run('authRequired'),false);
 responses.push({status:200,body:{online:false,errorMessage:'OBS offline'}});await run('sync(true)');
 assert.equal(node('remote').hidden,false);assert.equal(node('reconnectPanel').hidden,true);assert.equal(run('paired'),true);
 responses.push(Error('network interrupted'));await run('sync(true)');assert.equal(node('pairing').hidden,true);assert.equal(run('paired'),true);
 responses.push({status:401,body:{error:'Session revoked'}});await run('sync(true)');assert.equal(node('pairing').hidden,false);assert.equal(run('authRequired'),true);
 let before=calls.length;let release;responses.push(()=>new Promise(r=>{release=r}),{status:200,body:{online:false}});let a=run("pair('123456')");let b=run("pair('123456')");await b;assert.equal(calls.length,before+1);release({status:200,ok:true,json:async()=>({ok:true})});await a;assert.equal(run('paired'),true);
 console.log('PASS: actual mobile JS 401, pairing, transient failure, reconnect, revocation, duplicate-submit regression');
})().catch(e=>{console.error(e);process.exit(1)});

