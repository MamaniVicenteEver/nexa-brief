import {atlasURL,LOOKS,readJSON,sharedModules} from './paths.js';
import {createView,multiply,shutterView} from './view.js';
import {createTiles} from './tiles.js';
import {createTerritories} from './territories.js';
import {blurSettings,sampleTimes,createBlur} from './blur.js';
import {applyComponentDefaults} from '../tactico/episode-data.js';
import {createCineLook,drawCineLight} from './cine.js';
import {createCineDirection} from './cine-direccion.js';
import {createCineLabels} from '../tactico/cine-layout.js';

async function readTileInventory(manifest) {
  if (!manifest) return null;
  const url = new URL(manifest, location.href);
  const response = await fetch(url);
  if (response.status === 404) return null;
  if (!response.ok) throw Error(response.status + ': ' + url);
  return response.json();
}

let resolveReady,rejectReady,context;
const ready=new Promise((resolve,reject)=>{resolveReady=resolve;rejectReady=reject;});
const timings=[];
window.__atlas={
  ready,
  missingTiles:()=>context?[...context.tiles.missingTiles(),...context.missing]:[],
  sweep:async(...args)=>(await ready).sweep(...args),
  stats:()=>context?{...context.tiles.stats(),paths:context.territories.count,blurSamples:context.lastSamples,blurMode:context.lastMode,phases:{...context.phases},renderMs:context.renderMs,preloadMs:context.preloadMs,cachedFrames:context.cachedFrames||0}: {},
  fps:()=>{const sorted=[...timings].sort((a,b)=>a-b);return {frames:sorted.length,meanMs:sorted.reduce((a,b)=>a+b,0)/(sorted.length||1),p95Ms:sorted[Math.ceil(sorted.length*.95)-1]||0};},
  view:time=>context?createView(context.camera.at(time),context.st.W,context.st.H):null,
};
function finishLook(g,c){
  const {W,H}=c.st;
  if(!c.vignette||c.vignette.width!==W||c.vignette.height!==H){
    c.vignette=new OffscreenCanvas(W,H);const vg=c.vignette.getContext('2d',{willReadFrequently:true}),v=c.look.vignette||{};
    const r=Math.hypot(W,H)/2,gradient=vg.createRadialGradient(W/2,H/2,r*(v.inner??.2),W/2,H/2,r);
    gradient.addColorStop(0,'rgba(0,0,0,0)');gradient.addColorStop(1,`rgba(0,0,0,${v.opacity??0})`);
    vg.fillStyle=gradient;vg.fillRect(0,0,W,H);
  }
  g.drawImage(c.vignette,0,0);
  // El crédito técnico del mapa se conserva en la documentación, fuera del video.

}
function drawMap(g,c,view,t){
  let mark=performance.now();c.tiles.draw(g,view);c.phases.tiles+=performance.now()-mark;
  mark=performance.now();c.territories.draw(g,view,c.highlights,t,c.look);c.phases.territories+=performance.now()-mark;
}
function stableHighlights(c,times){
  return c.highlights.every(layer=>times.every(t=>
    t<=layer.t||t>=layer.t+Math.max(.001,layer.dur??.35)) &&
    (layer.out==null||times.every(t=>t<=layer.out||t>=layer.out+Math.max(.001,layer.dur??.35))) &&
    times.every(t=>(t>layer.t)===(times[0]>layer.t) && (layer.out==null||(t>layer.out)===(times[0]>layer.out))));
}
function prepareMap(c,times,W,H){
  c.sampleMap=null;c.lastMode=times.length===1?'single':'exact';
  if(c.blurConfig.mode!=='affine'||times.length===1||!stableHighlights(c,times))return;
  const view=shutterView(times.map(t=>createView(c.camera.at(t),W,H)));
  // Un corte de cámara extremo conserva el camino exacto sin reservar un lienzo gigante.
  if(view.W*view.H>W*H*2||view.W>8192||view.H>8192)return;
  if(!c.mapBitmap||c.mapBitmap.width!==view.W||c.mapBitmap.height!==view.H)c.mapBitmap=new OffscreenCanvas(view.W,view.H);
  const g=c.mapBitmap.getContext('2d',{willReadFrequently:true});
  g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';
  g.fillStyle=c.look.background;g.fillRect(0,0,view.W,view.H);drawMap(g,c,view,times.at(-1));
  c.sampleMap={view,bitmap:c.mapBitmap};c.lastMode='affine';
}
function drawSample(g,c,t,cineOpacity){
  const {W,H}=c.st,view=createView(c.camera.at(t),W,H);
  g.save();g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';
  g.fillStyle=c.look.background;g.fillRect(0,0,W,H);
  if(c.sampleMap){
    g.save();g.setTransform(...multiply(view.mercatorToScreen,c.sampleMap.view.screenToMercator));
    g.imageSmoothingEnabled=true;g.imageSmoothingQuality='high';g.drawImage(c.sampleMap.bitmap,0,0);g.restore();
  }else drawMap(g,c,view,t);
  const cue=c.cineDirection?.lightAt(t);
  const target=cue?.strength>0&&view.project(...cue.center);
  const light=target?.visible&&target.x>=0&&target.x<=W&&target.y>=0&&target.y<=H
    ?{x:target.x,y:target.y,radius:cue.radius*Math.min(W,H),strength:cue.strength}:null;
  if(c.cine)c.cine.drawVeil(g,W,H,cineOpacity,light);
  else if(light)drawCineLight(g,W,H,cineOpacity,light);
  else if(cineOpacity>0){
    g.fillStyle=`rgba(4,6,7,${cineOpacity})`;
    g.fillRect(0,0,W,H);
  }
  // GANCHO tactico: items de la biblioteca (../tactico/core.js) se dibujan por muestra, asi se desenfocan con el mapa.
  if(c.tactico){
    const plan=c.cineDirection?.labelsAt(t);
    const cineLabels=plan?createCineLabels(plan,c.scene.formato,W,H):undefined;
    c.tactico.draw(g,view,t,{sample:true,cineLayer:c.cine?'imagen':undefined,cineLabels});
    cineLabels?.draw(g);
  }
  g.restore();
}
function stillKey(c,t,W,H,cineOpacity){
  const alphas=c.highlights.map(layer=>{
    const dur=Math.max(.001,layer.dur??.35);
    return Math.max(0,Math.min(1,(t-layer.t)/dur))*(layer.out==null?1:Math.max(0,Math.min(1,1-(t-layer.out)/dur)));
  });
  // Solo el bitmap del mapa se reutiliza; intro/captions/media siguen en Proto.
  // El key incluye el contenido visible y la cobertura, nunca el orden del seek.
  const key=[W,H,c.camera.at(t),alphas,c.look,c.tiles.stats().loaded,c.tactico?c.tactico.key(t):null];
  if(c.cine||c.cineDirection)key.push(cineOpacity);
  const light=c.cineDirection?.lightAt(t);
  if(light)key.push(light);
  const labels=c.cineDirection?.labelsAt(t);
  if(labels)key.push(labels);
  return JSON.stringify(key);
}
Proto.run({
  name:'atlas-plano',sceneOptIn:true,allowSceneQuery:true,theme:{captions:{"enabled":true,"maxWords":3,"size":45,"reductionPercent":35.6,"y":0.9,"yLandscape":0.915,"yOffsetLandscape":10,"font":"AtlasDisplay, sans-serif","color":"#ffffff","stroke":true,"strokeColor":"#000000","background":""}},fonts:[],
  audioSource(config,scene,query){
    const audio=config.audio;
    const selected=query.get('estilo')||scene.estilo||config.estilo||'v4-atlas';
    return audio?.cinematicStyle&&audio.cinematicStyle!==selected ? audio.originalSrc : audio?.src;
  },
  missingTiles:()=>window.__atlas.missingTiles(),
  async setup(c){
    context=c;const started=performance.now(),{scene,T}=c;
    c.mediaBase=new URL('.',location.href);
    if(scene.duration!=null&&scene.end==null)scene.end=scene.duration;
    const [shared,providers,collection,look,inventory]=await Promise.all([
      sharedModules(),readJSON(atlasURL('providers.json')),readJSON(atlasURL('data/geo/admin0.geojson')),
      readJSON(new URL(`${scene.planoLook||'tactico'}.json`,LOOKS)),
      readTileInventory(scene.tiles?.manifest),
    ]);
    c.look={...look,...scene.planoLookOverrides};c.shared=shared;c.missing=[];
    const provider=providers.find(p=>p.id===(scene.tiles?.provider||'gibs-bluemarble'));
    if(!provider||provider.kind!=='raster')throw Error('Atlas plano: proveedor raster desconocido');
    // GANCHO tactico: expande camera macros (follow, zoomThrough, reframe) a keys explicitas antes de crear la camara.
    if(scene.items){
      const [tm,{deepMerge}]=await Promise.all([import("../tactico/core.js"),import("../tactico/util.js")]);
      // La escena tiene precedencia sobre el config del episodio.
      for(const key of ['estilo','formato']) if(scene[key]==null && c.C?.[key]!=null) scene[key]=c.C[key];
      // ?estilo= y ?formato= (selector del reproductor); sin formato explícito se deduce de la proporción de la ventana.
      {const q=new URLSearchParams(location.search);if(q.get('estilo'))scene.estilo=q.get('estilo');scene.formatoFijo=!!(q.get('formato')||scene.formato);scene.formato=q.get('formato')||scene.formato||(innerWidth>innerHeight?'escritorio':'movil');}
      if(c.C?.estiloOverrides || scene.estiloOverrides) scene.estiloOverrides=deepMerge(c.C?.estiloOverrides||{},scene.estiloOverrides||{});
      {try{ // el estilo fija el grado del mapa y la cámara; las opciones de la URL (cuadros, velos, mapa, subtítulo) los ajustan
        const E=await readJSON(new URL(`../tactico/estilos/${scene.estilo||'v4-atlas'}.json`,import.meta.url)),q=new URLSearchParams(location.search),num=(k,d)=>q.has(k)&&Number.isFinite(+q.get(k))?+q.get(k):d,lerp=(a,b,u)=>a+(b-a)*u;
        if(scene.estilo==='v3-cine'&&scene.formato==='escritorio'){
          c.cine=createCineLook(deepMerge(E,scene.estiloOverrides||{}));
        }
        const mapDarkening=num('mapa',0)/100;
        if(E.mapa?.look){const k=c.cine?1:mapDarkening,L=E.mapa.look,B=c.look;c.look={...B};for(const key of Object.keys(L))if(typeof L[key]==='number'&&typeof B[key]==='number')c.look[key]=lerp(B[key],L[key],k);else c.look[key]=L[key];}
        if(c.cine){
          // El control compartido empieza en 0. En Cine añade sombra a su propia base.
          c.look.brightness*=1-0.12*Math.max(0,Math.min(1,mapDarkening));
          c.look.ocean={...c.look.ocean,...c.cine.ocean};
        }
        if(c.look.vignette)c.look={...c.look,vignette:{...c.look.vignette,opacity:c.look.vignette.opacity*num('velos',0)/100}};
        const ov={},cu=num('cuadros',15);if(cu>0)ov.paneles={visible:true,opacidad:cu/100,por:{titular:{visible:false},callout:{visible:false},leyenda:{visible:false},ficha:{visible:true},documento:{visible:true}}};
        const tr={};
        if(q.get('subtitulo'))tr.posicion=q.get('subtitulo');
        if(q.has('subAncho'))tr.ancho=num('subAncho',60);
        if(q.has('subPalabras')){
          tr.palabras=num('subPalabras',3);
          if(scene.estilo==='v3-cine'&&tr.palabras!==3)tr.frases=false;
        }
        if(Object.keys(tr).length)ov.estilos={transcripcion:tr};
        if(Object.keys(ov).length){const {deepMerge}=await import('../tactico/util.js');scene.estiloOverrides=deepMerge(scene.estiloOverrides||{},ov);}
        c.camZoom=(E.camara?.zoom||{})[(innerWidth>innerHeight?'escritorio':'movil')]||0;
      }catch(e){console.warn('[atlas-plano] opciones de estilo',e);}}
      scene.items=applyComponentDefaults(scene.items,c.C?.componentDefaults,scene.componentDefaults);
      c.cineDirection=createCineDirection(scene);
      c.wrapCam=cam=>{
        const zoom=c.camZoom||0;
        if((!zoom&&!c.cineDirection)||cam.__z)return cam;
        const at=cam.at.bind(cam);
        cam.at=t=>{
          const pose=at(t);
          const scaled=zoom?{...pose,zoom:pose.zoom+zoom}:pose;
          return c.cineDirection?.cameraAt(scaled,t,c.st.W,c.st.H)??scaled;
        };
        cam.__z=1;
        return cam;
      };
      tm.expandScene(scene,{T});c.tacticoModule=tm;
    }
    c.geo=shared.createGeo(scene,{},[collection]);c.camera=shared.createCamera(shared.cameraKeys(scene,c.geo,T,c.st.W));if(c.wrapCam)c.camera=c.wrapCam(c.camera);
    c.territories=createTerritories(collection);c.blur=createBlur();c.blurConfig=blurSettings(scene.motionBlur);
    c.tiles=createTiles(provider,c.look,c.territories,inventory);c.highlights=[];
    for(const layer of scene.layers||[]){
      if(!['highlight','territory.fill','fill'].includes(layer.type))continue;
      const parts=c.territories.country(layer.region);
      if(!parts){c.missing.push(`región no encontrada: ${layer.region}`);continue;}
      c.highlights.push({...layer,parts,t:T(layer.t,0),out:layer.out==null?null:T(layer.out)});
    }
    // GANCHO tactico: crea los items (sprites, flags, sonido) despues de territorios y antes del barrido.
    if(c.tacticoModule){c.tactico=await c.tacticoModule.create(c,scene);window.__tactico=c.tactico;c.missing.push(...(c.tactico.missing?c.tactico.missing():[]));}
    c.sweep=async(step=1/30,progress=()=>{})=>{
      if(!(step>0&&Number.isFinite(step)))throw Error('step debe ser positivo y finito');
      // Nunca barrer menos de 30 fps; incluye las N poses del shutter y todos los padres.
      step=Math.min(step,1/c.blurConfig.fps||1/30,1/30);
      const end=T(scene.end,25),count=Math.ceil(end/step);
      for(let i=0;i<=count;i++){
        const t=Math.min(end,i*step),{times}=sampleTimes(c.camera,t,c.st.W,c.st.H,c.blurConfig);
        for(const time of times)c.tiles.plan(createView(c.camera.at(time),c.st.W,c.st.H));
        if(c.blurConfig.mode==='affine'&&times.length>1){
          const view=shutterView(times.map(time=>createView(c.camera.at(time),c.st.W,c.st.H)));
          if(view.W*view.H<=c.st.W*c.st.H*2&&view.W<=8192&&view.H<=8192)c.tiles.plan(view);
        }
      }
      await c.tiles.preload(progress);return window.__atlas.missingTiles();
    };
    await c.sweep();c.preloadMs=performance.now()-started;
  },
  onReady(c){resolveReady({sweep:c.sweep});},
  async prepare(c,t){if(c.resizeReady)await c.resizeReady;return true;},
  render(c,t){
    const start=performance.now(),{W,H}=c.st;
    c.phases={tiles:0,territories:0,blur:0,look:0,present:0};
    const {times}=sampleTimes(c.camera,t,W,H,c.blurConfig);c.lastSamples=times.length;
    // Skia raster evita la teselación WebGL de miles de costas en SwiftShader.
    // Se conserva resolución completa y se copia un único bitmap al canvas de Proto.
    if(!c.frame||c.frame.width!==W||c.frame.height!==H)c.frame=new OffscreenCanvas(W,H);
    const cineOpacity=(c.cine||c.cineDirection)
      ?Math.max(0,Math.min(1,(c.cine?.veilAt(t)??0)+(c.cineDirection?.veilAt(t)??0))):undefined;
    const key=times.length===1?stillKey(c,t,W,H,cineOpacity):null;
    if(key&&key===c.frameKey)c.cachedFrames=(c.cachedFrames||0)+1;
    else{
      const g=c.frame.getContext('2d',{willReadFrequently:true});g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';
      let mark=performance.now();prepareMap(c,times,W,H);c.blur.draw(g,times,W,H,(target,time)=>drawSample(target,c,time,cineOpacity));
      c.phases.blur=performance.now()-mark-c.phases.tiles-c.phases.territories;
      mark=performance.now();finishLook(g,c);c.phases.look=performance.now()-mark;
    }
    c.frameKey=key;const present=performance.now();c.g.drawImage(c.frame,0,0);
    if(c.cine){
      const cineBandHeight=c.cine.drawBands(c.g,W,H);
      const view=createView(c.camera.at(t),W,H);
      c.tactico.draw(c.g,view,t,{cineLayer:'bandas',cineBandHeight});
    }
    c.phases.present=performance.now()-present;
    c.renderMs=performance.now()-start;timings.push(c.renderMs);if(timings.length>120)timings.shift();
  },
  resize(c){
    c.camera=c.shared.createCamera(c.shared.cameraKeys(c.scene,c.geo,c.T,c.st.W));
    if(c.wrapCam)c.camera=c.wrapCam(c.camera);
    c.resizeReady=c.sweep();
  },
  shots:c=>c.camera.keys.map(k=>k.t),
}).catch(error=>{console.error('[atlas-plano]',error);rejectReady(error);});
