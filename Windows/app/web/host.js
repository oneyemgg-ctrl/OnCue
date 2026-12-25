if (!Element.prototype.replaceChildren) Element.prototype.replaceChildren=function(...nodes){this.textContent='';this.append(...nodes)};
if(!window.CSS || !CSS.supports('aspect-ratio: 16 / 9'))document.documentElement.classList.add('legacy');
const $=id=>document.getElementById(id);
const admin=location.hash.slice(1)||sessionStorage.getItem('pc');
if(admin) sessionStorage.setItem('pc',admin);
history.replaceState(null,'','/host');
let last='',first=true,info,seq=0,drawn='';
function error(s){$('err').hidden=!s;$('err').textContent=s;if(s)scrollTo(0,0)}
async function api(path,d={}){
 let resp=await fetch('/pc/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-OnCue':'1','X-Host':admin||''},body:JSON.stringify(d)});
 let data=await resp.json();if(!resp.ok)throw Error(data.error||'Open the link from the OnCue window.');return data
}
function qr(){
 let address=$('ip').value, online=address.startsWith('https:');
 let seconds=online?info.internetTime:info.seconds, token=online?info.internetQR:info.qr;
 let show=!!address&&seconds>0;
 $('link').textContent=address||'Connect Wi-Fi and restart OnCue.';
 $('qrArea').hidden=!show;$('code').textContent=online?'QR only':seconds?info.code.slice(0,3)+' '+info.code.slice(3):'—';
 $('expiry').textContent=seconds?'One use · expires in '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0'):'Expired. Select New code.';
 if(show&&drawn!==address+token){drawQR($('qr'),address+'/#pair='+token);drawn=address+token}
}
function render(d){
 info=d;
 if(first){$('port').value=d.port;first=false}
 $('connection').textContent=d.version?'OBS '+d.version:'Offline';$('connection').className='pill '+(d.version?'good':'warn');
 $('obsInfo').textContent=d.err||(!d.persist?'Memory only. Pair again after restarting.':d.saved?'Saved for this Windows user.':d.version?'Connected for this session.':'');
 $('clear').hidden=!d.version&&!d.saved;$('obsForm').hidden=!!d.version;$('saveLabel').hidden=!d.persist;
 let list=JSON.stringify(d.links);if(last!==list){$('ip').replaceChildren(...d.links.map(x=>new Option((x.internet?'Internet / 4G / 5G':'Wi-Fi / LAN')+' · '+x.address,x.address)));last=list}
 $('devices').textContent=d.devices+' paired';qr();

}
async function act(path='info',d={}){let i=++seq;try{let data=await api(path,d);if(i===seq)render(data);if(path!=='info')error('')}catch(e){error(e.message)}}
$('obsForm').onsubmit=e=>{e.preventDefault();let port=Number($('port').value);if(!Number.isInteger(port)||port<1||port>65535){error('Enter a port from 1 to 65535.');$('port').focus();return}act('connect',{port,password:$('pass').value,remember:$('remember').checked});$('pass').value=''};
$('newCode').onclick=()=>act('code');$('ip').onchange=qr;
$('revoke').onclick=()=>{if(confirm('Disconnect all paired devices now?'))act('reset')};
$('clear').onclick=()=>act('clear');
act();setInterval(()=>act(),3500);
