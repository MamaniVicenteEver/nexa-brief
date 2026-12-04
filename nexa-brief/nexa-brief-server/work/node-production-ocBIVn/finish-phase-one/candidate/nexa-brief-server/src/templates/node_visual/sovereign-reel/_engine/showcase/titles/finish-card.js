import {mount,engineBase} from '../../player.js';
const q=new URLSearchParams(location.search),which=q.get('kind');
async function boot(){
 if(!['intro','outro'].includes(which))throw Error('Tarjeta desconocida');
 const url=new URL(`showcase/demos/title-${which}.json`,engineBase),r=await fetch(url);if(!r.ok)throw Error('Escena no disponible');const raw=await r.json();
 const {render}=await mount(document.querySelector('canvas'),raw,{aspect:q.get('aspect')==='9x16'?'9x16':'16x9',maxLong:1920,base:url});
 const total=raw.duration;if(!Number.isFinite(total)||total<=0)throw Error('Duración inválida');
 const seek=t=>render(Math.min(total-0.0001,Math.max(0,Number(t)||0)));
 window.__promo={total,seek,scenes:()=>[{t0:0,t1:total,type:'title',seg:{text:''}}]};seek(q.get('t')||0);document.documentElement.dataset.ready='true';
}
boot().catch(e=>{document.querySelector('#status').textContent=e.message;document.querySelector('#status').hidden=false;document.documentElement.dataset.ready='error';console.error(e);});
