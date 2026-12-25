const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('docs/site.js','utf8');
function run(repo,host,path,donation={}){
 const asset={dataset:{asset:'OnCue-Setup.exe'},removeAttribute(k){this[k]=undefined}};
 const links={dataset:{repoPath:'/issues'},removeAttribute(k){this[k]=undefined}};
 const map={};
 const document={querySelector(s){return map[s]||(map[s]={hidden:true,appendChild(){}})},querySelectorAll(s){return s==='[data-asset]'?[asset]:s==='[data-repo-path]'?[links]:[]},createElement(){return{dataset:{},setAttribute(){}}}};
 vm.runInNewContext(src,{window:{ONCUE_CONFIG:{repository:repo,donation}},location:{hostname:host,pathname:path},document,URLSearchParams});
 return {asset,links,map};
}
let a=run('owner/oncue','localhost','/');
assert.equal(a.asset.href,'https://github.com/owner/oncue/releases/latest/download/OnCue-Setup.exe');
assert.equal(a.links.href,'https://github.com/owner/oncue/issues');
a=run('','owner.github.io','/oncue/');assert.equal(a.asset.href,'https://github.com/owner/oncue/releases/latest/download/OnCue-Setup.exe');
a=run('','localhost','/');assert.equal(a.asset.href,undefined);
a=run('https://evil.invalid/owner','localhost','/');assert.equal(a.asset.href,undefined);
a=run('owner/oncue','localhost','/',{enabled:true,upiId:'example@sample',recipient:'Test',amounts:[49,99,199]});assert(a.map['#donateAction'].href.startsWith('upi://pay?pa=example%40sample'));assert(a.map['#donationButtons'].hidden===false);
console.log('PASS: explicit GitHub release links, Pages detection, disabled unconfigured links, rejected invalid repository, opt-in UPI link');
