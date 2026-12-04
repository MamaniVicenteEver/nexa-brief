const q=new URLSearchParams(location.search), prefix='/api/v1/explainer/files/';
const routes={
 vida:{intro:`${prefix}bundled/node_action/vida-en-escena/_vida/showcase/titles/intro.html`,outro:`${prefix}bundled/node_action/vida-en-escena/_vida/showcase/titles/outro.html`,duration:3},
 sovereign:{intro:`${prefix}bundled/node_visual/sovereign-reel/_engine/showcase/titles/finish-card.html?kind=intro`,outro:`${prefix}bundled/node_visual/sovereign-reel/_engine/showcase/titles/finish-card.html?kind=outro`,duration:4.5},
 silhouette:{intro:`${prefix}bundled/node_visual/promo-silhouette/index.html?timeline=showcase/title-intro.json`,outro:`${prefix}bundled/node_visual/promo-silhouette/index.html?timeline=showcase/title-outro.json`,duration:4.5}
};
const valid={vida:['bundled/node_action/vida-en-escena/index.html','productions/node_action/vida-en-escena-heladeria/index.html'],sovereign:['bundled/node_visual/sovereign-reel/index.html','productions/node_visual/sovereign-usa/index.html'],silhouette:['bundled/node_visual/promo-silhouette/index.html','node_visual/promo-silhouette/index.html','productions/node_visual/promo-silhouette-campana/index.html']};
const episodeDesigns={vida:['node_action','vida-en-escena'],sovereign:['node_visual','sovereign-reel'],silhouette:['node_visual','promo-silhouette']};
async function authorizedSource(source,kind){
 if(source.origin!==location.origin)return false;
 const key=source.pathname.startsWith(prefix)?source.pathname.slice(prefix.length):source.pathname.slice(1);
 if(valid[kind].includes(key))return true;
 const match=/^productions\/(node_action|node_visual)\/([a-zA-Z0-9][a-zA-Z0-9_-]{0,127})\/index\.html$/.exec(key);
 if(!match||match[1]!==episodeDesigns[kind][0])return false;
 const response=await fetch(`${prefix}productions/${match[1]}/${match[2]}/manifest.json`,{cache:'no-store'});
 return response.ok&&(await response.json()).design===episodeDesigns[kind][1];
}
const status=document.querySelector('#status'),button=document.querySelector('#play');
const pauseFrame=frame=>{try{frame?.contentWindow?.__promo?.pause?.();}catch{}};
async function frame(url,aspect,cardFormat){
 const u=new URL(url,location.origin);if(u.origin!==location.origin)throw Error('Origen no permitido');
 u.searchParams.set('headless','1');u.searchParams.set('t','0');u.searchParams.set('autoplay','0');u.searchParams.delete('controls');u.searchParams.delete('intro');u.searchParams.delete('outro');if(aspect)u.searchParams.set('aspect',aspect);if(cardFormat)u.searchParams.set('format',cardFormat);
 const f=document.createElement('iframe');f.title='Composición';f.src=u.href;document.body.append(f);
 await new Promise((resolve,reject)=>{
  const deadline=performance.now()+75000;
  function poll(){
   const documentInFrame=f.contentDocument, player=f.contentWindow?.__promo;
   if(documentInFrame?.documentElement?.dataset.ready==='error'){
    reject(Error(documentInFrame.querySelector('#status')?.textContent||'No cargó la pieza'));
   }else if(typeof player?.seek==='function'&&typeof player.scenes==='function'){
    resolve();
   }else if(performance.now()>deadline){
    reject(Error(`No respondió ${new URL(f.src).pathname.split('/').at(-1)}`));
   }else{
    setTimeout(poll,60);
   }
  }
  poll();
 });
 return f;
}
async function boot(){
 const kind=q.get('kind'),spec=routes[kind];if(!spec)throw Error('Diseño no permitido');
 const source=new URL(q.get('source')||'',location.origin);if(!await authorizedSource(source,kind))throw Error('Video no permitido');
 const i=q.get('intro')==='1'?spec.duration:0,o=q.get('outro')==='1'?spec.duration:0;if(!i&&!o)throw Error('No hay piezas seleccionadas');
 const aspect=(q.get('aspect')||((innerWidth<innerHeight)?'9x16':'16x9')).replace(':','x');
 const body=await frame(source.href,aspect);
 const cardFormat=kind==='silhouette'?aspect:null;
 const [intro,outro]=await Promise.all([i?frame(spec.intro,aspect,cardFormat):null,o?frame(spec.outro,aspect,cardFormat):null]);
 if(body.contentWindow.__promoInfo)window.__promoInfo=body.contentWindow.__promoInfo;
 const raw=body.contentWindow.__promo,rawCuts=raw.scenes(),duration=Number(raw.total??raw.duration?.()??rawCuts.at(-1)?.t1);if(!Number.isFinite(duration)||duration<=0)throw Error('Duración del corte inválida');
 const total=i+duration+o, audio=body.contentDocument.querySelector('audio'), clamps=(t,max)=>Math.min(max,Math.max(0,Number(t)||0));
 let position=0,playing=false,last=0,zone=null,raf=0,ended=()=>{},volume=1,muted=false;
 function section(t){return i&&t<i?'intro':o&&t>=i+duration?'outro':'body';}
 function display(name){for(const [n,f] of [['intro',intro],['body',body],['outro',outro]])f?.classList.toggle('active',n===name);}
 async function seek(t){playing=false;cancelAnimationFrame(raf);pauseFrame(body);position=clamps(t,total);zone=section(position);display(zone);const f=zone==='intro'?intro:zone==='outro'?outro:body;const local=zone==='intro'?position:zone==='outro'?position-i-duration:position-i;await f.contentWindow.__promo.seek(clamps(local,zone==='body'?duration:spec.duration));if(audio&&zone==='body')audio.currentTime=clamps(local,duration);return position;}
 async function loop(now){if(!playing)return;const elapsed=(now-last)/1000;last=now;const old=position;position=Math.min(total,position+elapsed);const next=section(position);
  if(next!==zone){pauseFrame(body);zone=next;display(zone);const f=next==='intro'?intro:next==='outro'?outro:body;await f.contentWindow.__promo.seek(next==='body'?Math.max(0,position-i):next==='outro'?Math.max(0,position-i-duration):position);if(next==='body'){if(audio){audio.currentTime=Math.max(0,position-i);audio.volume=volume;audio.muted=muted;}await raw.play();}}
  if(zone==='body'&&audio&&!audio.paused&&Number.isFinite(audio.currentTime))position=Math.min(i+duration,i+audio.currentTime);
  if(zone!=='body'){const f=zone==='intro'?intro:outro;await f.contentWindow.__promo.seek(zone==='intro'?position:position-i-duration);}
  if(position>=total){playing=false;pauseFrame(body);button.hidden=q.get('controls')==='1';ended();return;}if(playing)raf=requestAnimationFrame(now=>loop(now).catch(e=>{playing=false;pauseFrame(body);showError(e);}));
 }
 async function play(){if(playing)return;if(position>=total)await seek(0);zone=section(position);display(zone);if(zone==='intro'&&audio&&audio.src){const oldMute=audio.muted;audio.muted=true;try{await audio.play();audio.pause();audio.currentTime=0;}finally{audio.muted=oldMute;}}playing=true;button.hidden=true;last=performance.now();if(zone==='body'){if(audio){audio.currentTime=Math.max(0,position-i);audio.volume=volume;audio.muted=muted;}try{await raw.play();}catch(e){playing=false;throw e;}}raf=requestAnimationFrame(now=>loop(now).catch(e=>{playing=false;pauseFrame(body);showError(e);}));}
 async function pause(){const t=position;await seek(t);button.hidden=q.get('controls')==='1';}
 const scenes=()=>[...(i?[{t0:0,t1:i,type:'intro',seg:{text:''}}]:[]),...rawCuts.filter(x=>x.t1>x.t0).map(x=>({...x,t0:x.t0+i,t1:x.t1+i})),...(o?[{t0:i+duration,t1:total,type:'outro',seg:{text:''}}]:[]),{t0:total,t1:total,type:'end',seg:{text:''}}];
 window.__promo={total,introDuration:i,outroDuration:o,bodyDuration:duration,scenes,seek,play,pause,prepare:async()=>true,missingAnchors:()=>raw.missingAnchors?.()||[]};
 await seek(q.has('t')?q.get('t'):0);button.hidden=q.has('headless')||q.get('controls')==='1';button.addEventListener('click',()=>play().catch(showError));
 if(q.get('controls')==='1'){const script=document.createElement('script');script.src=prefix+'_tools/player/bridge.js';await new Promise((yes,no)=>{script.onload=yes;script.onerror=no;document.head.append(script)});window.NexaPlayerBridge.attach({duration:()=>total,currentTime:()=>position,play,pause,seek:async t=>{const was=playing;await seek(t);if(was)await play();},setVolume(v,m){volume=v;muted=m;if(audio){audio.volume=v;audio.muted=m;}},onEnded(cb){ended=cb;}});}
 document.documentElement.dataset.ready='true';parent.postMessage({type:'nexa-animation-ready'},location.origin);
}
function showError(e){status.textContent=e.message||String(e);status.hidden=false;document.documentElement.dataset.ready='error';console.error(e);}
boot().catch(showError);
