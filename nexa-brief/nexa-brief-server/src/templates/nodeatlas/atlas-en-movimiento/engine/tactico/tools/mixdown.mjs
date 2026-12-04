#!/usr/bin/env node
import {readFile,writeFile,mkdir,mkdtemp,rm} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {tmpdir} from 'node:os';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {createHash} from 'node:crypto';
import {makePlan,dbGain,cinematicScene,balanceCinematicCues} from '../audio-plan.js';
import {createCineDirection} from '../../plano/cine-direccion.js';
const exec=promisify(execFile);
const run=async args=>(await exec('ffmpeg',['-hide_banner','-nostdin','-y','-threads','1','-filter_complex_threads','1',...args],{maxBuffer:16*1024*1024}));
const readJSON=async p=>JSON.parse(await readFile(p,'utf8'));
async function facts(path){const {stdout}=await exec('ffprobe',['-v','error','-select_streams','a:0','-show_entries','stream=duration,sample_rate,channels:format=duration','-of','json',path]);const p=JSON.parse(stdout);return {duration:Number(p.streams[0].duration??p.format.duration),sample_rate:Number(p.streams[0].sample_rate),channels:p.streams[0].channels};}
const normFilter='loudnorm=I=-16:TP=-1.5:LRA=11';
function parseMeasure(stderr){const blocks=stderr.match(/\{\s*"input_i"[\s\S]*?\}/g);if(!blocks?.length)throw Error('ffmpeg no devolvió medición LUFS');return JSON.parse(blocks.at(-1));}
async function measure(path){return parseMeasure((await run(['-i',path,'-af',normFilter+':print_format=json','-f','null','-'])).stderr);}
function duckExpression(ranges, db=-9){const low=dbGain(db),parts=ranges.map(([s,e])=>`if(lt(t,${s-.02}),1,if(lt(t,${s}),1+(${low}-1)*(t-${s}+.02)/.02,if(lte(t,${e}),${low},if(lt(t,${e+.08}),${low}+(1-${low})*(t-${e})/.08,1))))`);return parts.length?parts.join('*'):'1';}
function backgroundExpression(windows) {
  return windows.map(({at,end,gain_db,fade}) => {
    const blend = `max(0,min(1,min((t-${at})/${fade},(${end}-t)/${fade})))`;
    return `(1+(${gain_db == null ? 0 : dbGain(gain_db)}-1)*${blend})`;
  }).join('*') || '1';
}

const CINE_FX_BOOST = {
  'explosion-near':18, 'explosion-far':14, 'water-impact':16, 'water-impact-far':16,
  'missile-pass':9, 'bomb-whistle':9, 'naval-engine-low':12, helicopter:12,
  'jet-pass':10, 'bomber-prop':10, 'bomber-jet':10, torpedo:10,
  'troops-battle-cries':19, 'troops-war-drums':18, 'troops-march':18,
  'troops-gunfire':14, 'battlefield-firefight':15,
};
// Gritos de grupo e impactos conservan presencia al sumarse a la narración.
const CINE_FEATURED = new Set(['troops-battle-cries','troops-war-drums','troops-march',
  'troops-gunfire','battlefield-firefight']);

export async function mixdown({root=resolve(process.cwd()),sceneFile=join(root,'assets/scene.json'),narration=join(root,'assets/song.mp3'),lyricsFile=join(root,'assets/lyrics.json'),output=join(root,'assets/mix.mp3'),planFile=join(dirname(output),'mix.plan.json'),duration,style,libraryRoot}={}){
  root=resolve(root);
  const temp=await mkdtemp(join(tmpdir(),'atlas-mix-'));
  try{
    let scene=await readJSON(sceneFile);
    const catalog=await readJSON(fileURLToPath(new URL('../sfx.json',import.meta.url))),lyrics=await readJSON(lyricsFile);
    const cinematic=style&&scene.sound?.cinematic;
    if(style&&cinematic?.style!==style)throw Error('Audio: falta un plan de sonido para el estilo seleccionado');
    const voice=join(temp,'voice.wav');
    const cut=duration==null?[]:['-t',String(duration)];
    await run(['-v','error','-i',narration,...cut,'-ar','48000','-ac','2','-c:a','pcm_s16le',voice]);
    const voiceFacts=await facts(voice);duration=voiceFacts.duration;
    if(cinematic) {
      scene.estilo=style;
      createCineDirection(scene);
      scene=cinematicScene(scene,cinematic);
    }
    const cine=cinematic && style==='v3-cine';
    const plan=await makePlan(scene,catalog,{lyrics,duration,completeImpacts:!!cine});
    if(cinematic) {
      plan.cues=balanceCinematicCues(plan.cues,{preserveImpacts:!!cine});
      plan.duck_db=cine?-2.5:cinematic.components?-5:-9;
    }
    if(cine) plan.cues=plan.cues.map(cue=>{
      const lift=CINE_FX_BOOST[cue.sfx] ?? 4;
      const coincident=cue.impact ? plan.cues.filter(other=>other.impact && other.sfx===cue.sfx
        && Math.abs(other.at-cue.at)<.02).length : 1;
      const featured=cue.impact||CINE_FEATURED.has(cue.sfx);
      const gain=Math.min(featured?1:-2,cue.gain_db+lift)-20*Math.log10(coincident);
      return {...cue, authored_gain_db:cue.gain_db, gain_db:gain};
    });
    const inputs=['-i',voice],filters=[],labels=[];
    const buses=['[voice]'];
    filters.push('[0:a]asetpts=PTS-STARTPTS[voice]');
    const sourceRoot=resolve(libraryRoot || fileURLToPath(new URL('../../../',import.meta.url)));
    const resources=new Map();
    async function verifiedSound(id) {
      if(resources.has(id))return resources.get(id);
      const asset=catalog.sounds.find(sound=>sound.id===id);
      if(!asset?.sha256||!asset.license)throw Error(`Audio: falta licencia o hash para ${id}`);
      const path=resolve(sourceRoot,asset.file);
      if(!path.startsWith(sourceRoot+'/'))throw Error(`Audio: recurso fuera de la biblioteca: ${id}`);
      const hash=createHash('sha256').update(await readFile(path)).digest('hex');
      if(hash!==asset.sha256)throw Error(`Audio: el archivo de ${id} no coincide con el catálogo`);
      const resource={asset,path};
      resources.set(id,resource);
      return resource;
    }
    for(const [i,c] of plan.cues.entries()){
      const file=cinematic?(await verifiedSound(c.sfx)).path:resolve(root,c.file);
      if(!cinematic&&!file.startsWith(root+'/'))throw Error(`Asset fuera de plantilla: ${c.file}`);
      inputs.push('-i',file);
      const span=c.duration-c.source_in;
      const loop=c.loop?`,aloop=loop=-1:size=${Math.round(span*48000)}`:'';
      const punch=cine&&(c.impact||c.sfx==='troops-battle-cries')
        ?',acompressor=threshold=0.16:ratio=3:attack=6:release=100:makeup=1.7':'';
      filters.push(`[${i+1}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=start=${c.source_in},asetpts=PTS-STARTPTS${loop},atrim=duration=${c.dur}${punch},volume=${c.gain_db}dB,afade=t=in:st=0:d=${c.fade_in},afade=t=out:st=${c.dur-c.fade_out}:d=${c.fade_out},adelay=${Math.round(c.at*48000)}S:all=1[s${i}]`);
      labels.push(`[s${i}]`);
    }
    if(labels.length){
      filters.push(`${labels.join('')}amix=inputs=${labels.length}:normalize=0:dropout_transition=0,volume='${duckExpression(plan.speech_ranges,plan.duck_db)}':eval=frame[fx]`);
      buses.push('[fx]');
    }
    if(cinematic?.bed){
      const {sfx,gain_db,fade_in,fade_out,windows=[],duck_db=-9}=cinematic.bed;
      const id=catalog.aliases?.[sfx]||sfx;
      const {asset,path}=await verifiedSound(id);
      const size=Math.floor(asset.duration*48000);
      const attack=Math.min(fade_in,duration/2),release=Math.min(fade_out,duration/2);
      const gain=backgroundExpression(windows);
      const bedMultiplier=cine ? .48 : 1;
      const mixGain=(cine?Math.min(-4,gain_db+12):gain_db)+20*Math.log10(bedMultiplier);
      const voiceDuck=cine?Math.max(duck_db,-3):duck_db;
      const lowpass=cine?950:440;
      const stream=inputs.length/2;
      inputs.push('-i',path);
      filters.push(`[${stream}:a]aresample=48000,aformat=channel_layouts=stereo,aloop=loop=-1:size=${size},atrim=duration=${duration},lowpass=f=${lowpass},volume=${mixGain}dB,volume='${gain}':eval=frame,volume='${duckExpression(plan.speech_ranges,voiceDuck)}':eval=frame,afade=t=in:d=${attack},afade=t=out:st=${duration-release}:d=${release}[bed]`);
      buses.push('[bed]');
      plan.background={...cinematic.bed,level_multiplier:bedMultiplier,gain_applied_db:mixGain,duck_applied_db:voiceDuck,lowpass_hz:lowpass,resolved_id:id,source:asset.url,license:asset.license,sha256:asset.sha256};
    }
    filters.push(buses.length>1
      ?`${buses.join('')}amix=inputs=${buses.length}:normalize=0:dropout_transition=0,apad,atrim=duration=${duration}[out]`
      :'[voice]anull[out]');
    const graph=join(temp,'graph.txt'),raw=join(temp,'raw.wav');await writeFile(graph,filters.join(';\n'));
    await run(['-v','error',...inputs,'-filter_complex_script',graph,'-map','[out]','-ar','48000','-c:a','pcm_f32le',raw]);
    const measured=await measure(raw);
    const pass2=`${normFilter}:measured_I=${measured.input_i}:measured_TP=${measured.input_tp}:measured_LRA=${measured.input_lra}:measured_thresh=${measured.input_thresh}:offset=${measured.target_offset}:linear=true`;
    await mkdir(dirname(output),{recursive:true});
    await run(['-v','error','-i',raw,'-af',pass2,'-ar','48000','-ac','2','-c:a','libmp3lame','-b:a','192k',output]);
    const measuredFinal=await measure(output);
    // Verificar la duración decodificada (MP3 contiene delay/padding fuera del audio útil).
    const check=join(temp,'decoded.wav');await run(['-v','error','-i',output,'-ar','48000','-ac','2','-c:a','pcm_s16le',check]);
    const finalFacts=await facts(check),encodedFacts=await facts(output);
    const integrated=Number(measuredFinal.input_i),peak=Number(measuredFinal.input_tp);
    const verified={integrated_lufs:integrated,true_peak_dbtp:peak,decoded_duration:finalFacts.duration,container_duration:encodedFacts.duration,narration_duration:duration,duration_delta:finalFacts.duration-duration,pass:Math.abs(integrated+16)<=.5&&peak<=-1&&Math.abs(finalFacts.duration-duration)<=1/48000};
    const hash=createHash('sha256').update(await readFile(narration)).digest('hex');
    const credits=Object.fromEntries([...resources].map(([id,{asset}])=>[id,
      {url:asset.url,license:asset.license,license_url:asset.license_url,sha256:asset.sha256}]));
    const result={...plan,credits,narration:{file:narration,sha256:hash,source_unchanged:true,...voiceFacts},scene:sceneFile,output,normalization:{target_lufs:-16,target_true_peak:-1.5,method:'loudnorm two-pass whole mix; original song file unchanged',before:measured,after:measuredFinal},verification:verified,filter_graph:filters,notes:[`Reducción de ${plan.duck_db} dB sobre el bus de efectos durante la voz.`,'Duración de narración decodificada; --duration solo para recortar la prueba.','Para grabar: muxear este MP3; el audio WebAudio de preview no se captura en frames.']};
    await mkdir(dirname(planFile),{recursive:true});await writeFile(planFile,JSON.stringify(result,null,2)+'\n');
    if(!verified.pass)throw Error(`Mezcla fuera de objetivo: ${JSON.stringify(verified)}`);
    return result;
  }finally{await rm(temp,{recursive:true,force:true});}
}
export async function runCLI(defaults={}){
  try{const args=process.argv.slice(2),opts={...defaults},names={'--root':'root','--scene':'sceneFile','--narration':'narration','--lyrics':'lyricsFile','--output':'output','--plan':'planFile','--duration':'duration','--style':'style','--library-root':'libraryRoot'};
    for(let i=0;i<args.length;i++){const key=names[args[i]];if(!key||args[i+1]==null)throw Error('Uso: node tools/mixdown.mjs [--root DIR] [--scene JSON] [--narration MP3] [--lyrics JSON] [--output MP3] [--plan JSON] [--duration segundos] [--style ID] [--library-root DIR]');const value=args[++i];opts[key]=key==='duration'?Number(value):key==='style'?value:resolve(value);}
    if(opts.duration!=null&&(!Number.isFinite(opts.duration)||opts.duration<=0))throw Error('--duration debe ser positivo');
    const plan=await mixdown(opts);console.log(JSON.stringify({output:plan.output,cues:plan.cues.length,...plan.verification},null,2));
  }catch(e){console.error(e.message);process.exitCode=1;}
}

if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url)await runCLI();
