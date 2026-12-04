import {line, media} from './ficha.js';
import {clamp} from '../util.js';

const layouts = {
  escritorio: {
    documento: {x:120,y:172,w:800,h:486},
    retrato: {x:120,y:164,w:418,h:666},
    textoRetrato: {x:584,y:340,w:604},
    cifra: {x:1260,y:388,w:525},
  },
  movil: {
    documento: {x:78,y:326,w:924,h:555},
    retrato: {x:227,y:302,w:626,h:639},
    textoRetrato: {x:135,y:981,w:810},
    cifra: {x:78,y:1065,w:924},
  },
};

function writeFields(g, style, fields, x, y, width) {
  for (const [name,text,maximum,gap] of fields) {
    if (!text) continue;
    y = line(g,style.txt(name),text,x,y,width,maximum) + gap;
  }
}

export function drawCineArchive(g, scene, env) {
  const {item,internal,t} = scene;
  const {cifra,retrato} = item.cineArchivo;
  const isPortrait = t >= retrato.t;
  const style = env.estilo;
  const layout = layouts[env.formato];
  const m = isPortrait ? layout.retrato : layout.documento;
  const unit = Math.min(env.W,env.H) / 1080;
  const filter = 'grayscale(1) contrast(1.08) brightness(.97)';
  g.save();
  g.scale(unit,unit);
  // A short dissolve separates the two sources without changing their original timing.
  g.globalAlpha *= isPortrait ? clamp((t - retrato.t) / .28) : clamp((retrato.t - t) / .2);
  g.fillStyle = '#080b0d';
  g.fillRect(m.x,m.y,m.w,m.h);
  media(g,isPortrait ? internal.src : internal.doc,m.x,m.y,m.w,m.h,filter,false,
    isPortrait ? [.5,.3] : [.52,.49]);
  g.strokeStyle = style.col('tinta@.18');
  g.lineWidth = 1;
  g.strokeRect(m.x,m.y,m.w,m.h);
  if (isPortrait) {
    const {x,y,w} = layout.textoRetrato;
    writeFields(g,style,[
      ['encabezado.lugar','RETRATO DE ARCHIVO',1,20],
      ['documento.titulo',item.name,2,9],
      ['ficha.cargo',item.role,2,10],
      ['ficha.pie',retrato.fecha,1,12],
      ['ficha.credito',item.credit,2,0],
    ],x,y,w);
  } else {
    writeFields(g,style,[
      ['documento.titulo',item.docText,2,10],
      ['ficha.credito',item.docCredit,2,0],
    ],m.x,m.y+m.h+19,m.w);
    if (cifra && cifra.t <= t && t < cifra.out) {
      const n = layout.cifra;
      const number = style.txt('anio.texto');
      g.globalAlpha *= Math.min(clamp((t-cifra.t)/.25),clamp((cifra.out-t)/.24));
      g.fillStyle = style.col('acento');
      g.fillRect(n.x,n.y,n.w*.17,2);
      if (env.formato === 'movil') {
        const token = style.txt('titular.principal');
        token.draw(g,cifra.valor,n.x,n.y+32,{baseline:'top',color:style.col('acento')});
        style.txt('documento.titulo').draw(g,cifra.detalle,n.x+117,n.y+57,
          {baseline:'middle',maxWidth:n.w-117});
      } else {
        number.draw(g,cifra.valor,n.x,n.y+26,{baseline:'top',color:style.col('acento')});
        style.txt('documento.titulo').draw(g,cifra.detalle,n.x,n.y+217,
          {baseline:'top',maxWidth:n.w});
      }
    }
  }
  g.restore();
}
