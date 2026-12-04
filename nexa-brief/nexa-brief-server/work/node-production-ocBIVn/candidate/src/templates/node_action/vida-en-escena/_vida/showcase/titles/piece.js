// Preview-only standalone pieces. Engine path is explicit, same-origin and adjustable
// at integration time; no episode data, rendering or timings are modified.
const root='/api/v1/explainer/files/bundled/node_action/vida-en-escena/_vida/';
const params=new URLSearchParams(location.search), portrait=params.get('aspect')==='9x16';
const canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d'), status=document.querySelector('#status');
canvas.width=portrait?1080:1920;canvas.height=portrait?1920:1080;
const W=canvas.width,H=canvas.height,total=3, intro=document.documentElement.dataset.piece==='intro';
function rounded(x,y,w,h,r){ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fill();}
async function boot(){
 const {drawCharacter,posePreset}=await import(root+'engine/index.js');
 const response=await fetch(root+'characters/tomas.json');if(!response.ok)throw Error('Personaje Vida no disponible');const character=await response.json();
 const font=new FontFace('VidaAnton',`url(${root}assets/fonts/Anton-Regular.ttf)`);await font.load();document.fonts.add(font);
 const render=time=>{
  const t=Math.max(0,Math.min(total,Number(time)||0)),u=Math.min(1,t/.6),ease=1-(1-u)**3;
  ctx.clearRect(0,0,W,H);ctx.fillStyle='#f8f1e4';ctx.fillRect(0,0,W,H);
  ctx.fillStyle='#e5eee6';rounded(W*.05,H*.05,W*.9,H*.9,Math.min(W,H)*.04);
  ctx.fillStyle='#f8d1bd';rounded(W*.08,H*.08,W*.84,H*.84,Math.min(W,H)*.035);
  ctx.fillStyle='#f9eee1';rounded(W*.105,H*.105,W*.79,H*.79,Math.min(W,H)*.03);
  const scale=portrait?H*.34:H*.59,x=portrait?W*.5:W*.71,y=portrait?H*.76:H*.82;
  const pose=posePreset('idle',{x,y,scale,view:0});drawCharacter(ctx,character,pose,{expression:'smile',intensity:1,viseme:'X',open:0},t);
  ctx.save();ctx.globalAlpha=ease;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle='#203b3c';
  const tx=portrait?W*.5:W*.34, ty=portrait?H*.25:H*.35;
  ctx.font=`${portrait?108:110}px VidaAnton`;ctx.fillText(intro?'VIDA EN ESCENA':'FIN',tx,ty,portrait?W*.78:W*.5);
  ctx.font=`${portrait?54:52}px VidaAnton`;ctx.fillStyle='#a24f43';ctx.fillText(intro?'HISTORIAS COTIDIANAS':'VIDA EN ESCENA',tx,ty+(portrait?100:95),portrait?W*.75:W*.5);ctx.restore();
 };
 let at=0,playing=false,start=0,request=0;
 const tick=now=>{if(!playing)return;at=Math.min(total,(now-start)/1000);render(at);if(at<total)request=requestAnimationFrame(tick);else playing=false;};
 const pause=()=>{playing=false;cancelAnimationFrame(request);};
 const seek=t=>{pause();at=Math.max(0,Math.min(total,Number(t)||0));render(at);};
 const play=()=>{if(at>=total)at=0;playing=true;start=performance.now()-at*1000;request=requestAnimationFrame(tick);};
 window.__promo={total,seek,play,pause,prepare:async()=>true,scenes:()=>[{t0:0,t1:total,type:'title',seg:{text:''}}],missingAnchors:()=>[]};
 seek(params.has('t')?params.get('t'):0);status.hidden=true;document.documentElement.dataset.ready='true';parent.postMessage({type:'nexa-animation-ready'},location.origin);
 if(params.get('autoplay')==='1'&&!params.has('still')&&!params.has('t'))play();
}
boot().catch(error=>{status.textContent=error.message;document.documentElement.dataset.ready='error';parent.postMessage({type:'nexa-animation-error'},location.origin);console.error(error);});
