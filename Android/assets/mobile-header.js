(function(){
 if(window.__oncueViewport36)return;
 window.__oncueViewport36=true;
 var meta=document.querySelector('meta[name=viewport]');
 if(!meta){meta=document.createElement('meta');meta.name='viewport';document.head.append(meta)}
 meta.content='width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover';
 var style=document.createElement('style');style.textContent="\nhtml,body{margin:0!important;max-width:100%;width:100%;overflow-x:hidden;overscroll-behavior-x:none}\nbody .shell{box-sizing:border-box;width:100%;max-width:560px;margin:0 auto;padding-inline:clamp(12px,4vw,18px);min-width:0}\n.shell *, .shell *::before,.shell *::after{box-sizing:border-box}\n.shell section,.shell #remote,.shell .card,.shell .monitor,.shell .row,.shell .spread,.shell .grid,.shell .stack{min-width:0;max-width:100%}\n.shell .row>*,.shell .spread>*,.shell .grid>*{min-width:0}\n.shell button{white-space:normal;overflow-wrap:anywhere}\n.shell img,.shell input,.shell select,.shell textarea,.shell video{max-width:100%}\n.shell .stats{flex-wrap:wrap;gap:5px}\n.shell .stats>span{min-width:0}\n.shell .tabs{left:0;right:0;transform:none;width:100%;max-width:560px;margin:0 auto}\n.shell .tabs button{flex:1 1 0;min-width:0;overflow-wrap:normal;padding-inline:2px}\n.shell .quick-actions button{flex:1 1 0;min-width:0;padding-inline:4px}\n.shell .compact-header{display:flex!important;min-height:48px;gap:8px;align-items:center;justify-content:space-between;margin-bottom:8px}\n.shell .compact-header .brand{font-size:20px;white-space:nowrap;flex-shrink:0}\n.shell .compact-header .brand img{width:28px;height:28px;object-fit:contain;flex-shrink:0}\n.shell .header-status{min-width:0;white-space:nowrap}\n@media(max-width:360px){.shell .tabs button{font-size:9px}.shell #topMic{min-width:38px}.shell .primary{padding-inline:6px}.shell .card{padding:12px}}\n";document.head.append(style);
 var header=document.querySelector('.shell > header'), status=document.getElementById('status');
 if(header && status && !header.classList.contains('compact-header')){
   var brand=document.createElement('div');brand.className='brand';
   var logo=document.createElement('img');logo.src='/symbol.png';logo.alt='';brand.append(logo,document.createTextNode('OnCue'));
   var group=document.createElement('div');group.className='row header-status';
   var label=document.createElement('span');label.className='status-label';label.textContent='Status';
   group.append(label,status);header.replaceChildren(brand,group);header.classList.add('compact-header');
 }
 window.scrollTo(0,window.scrollY);document.documentElement.scrollLeft=0;document.body.scrollLeft=0;
})();