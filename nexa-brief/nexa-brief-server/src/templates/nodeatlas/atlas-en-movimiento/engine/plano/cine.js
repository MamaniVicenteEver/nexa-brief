import {clamp, lerp} from '../tactico/util.js';

export function createCineLook(style) {
  const {bandas, velos} = style.formatos.escritorio;
  if (!bandas?.visible || !velos?.aclarado) return null;
  const {desde, hasta, opacidadInicial, opacidadFinal} = velos.aclarado;
  let mask;

  function veilAt(time) {
    const u = clamp((time - desde) / (hasta - desde));
    return lerp(opacidadInicial, opacidadFinal, u * u * (3 - 2 * u));
  }

  return {
    ocean: velos.oceano,
    veilAt,
    drawVeil(g, width, height, opacity, light) {
      if (!mask || mask.width !== width || mask.height !== height) {
        mask = new OffscreenCanvas(width, height);
        const m = mask.getContext('2d');
        for (const layer of velos.capas) {
          m.save();
          let gradient;
          if (layer.tipo === 'radial') {
            const [cx, cy] = layer.centro.map(x => x / 100);
            const [rx, ry] = layer.elipse.map(x => x / 100);
            m.setTransform(width * rx, 0, 0, height * ry, width * cx, height * cy);
            gradient = m.createRadialGradient(0, 0, 0, 0, 0, 1);
            for (const [at, alpha] of layer.paradas) {
              gradient.addColorStop(at / 100, `${layer.color}${hexAlpha(alpha)}`);
            }
            m.fillStyle = gradient;
            m.fillRect(-cx / rx, -cy / ry, 1 / rx, 1 / ry);
          } else if (layer.tipo === 'lineal' && layer.desde === 'izquierda') {
            const end = layer.paradas.at(-1)[0];
            gradient = m.createLinearGradient(0, 0, end * width / 1920, 0);
            const color = style.colores[layer.color] ?? layer.color;
            for (const [at, alpha] of layer.paradas) {
              gradient.addColorStop(at / end, `${color}${hexAlpha(alpha)}`);
            }
            m.fillStyle = gradient;
            m.fillRect(0, 0, width, height);
          }
          m.restore();
        }
      }
      g.save();
      if (light) drawCineLight(g, width, height, opacity, light);
      else {
        g.fillStyle = '#040607';
        g.globalAlpha = opacity;
        g.fillRect(0, 0, width, height);
      }
      g.globalAlpha = 1;
      g.drawImage(mask, 0, 0);
      g.restore();
    },
    drawBands(g, width, height) {
      const bandHeight = Math.round(bandas.altura * Math.min(width, height) / 1080);
      g.save();
      g.globalAlpha = bandas.opacidad;
      g.fillStyle = bandas.color;
      g.fillRect(0, 0, width, bandHeight);
      g.fillRect(0, height - bandHeight, width, bandHeight);
      g.restore();
      return bandHeight;
    },
  };
}

export function drawCineLight(g, width, height, opacity, light) {
  const {x, y, radius, strength} = light;
  const gradient = g.createRadialGradient(x, y, radius * .12, x, y, radius);
  gradient.addColorStop(0, `rgba(60,68,66,${opacity})`);
  gradient.addColorStop(.43, `rgba(4,6,7,${Math.max(0,opacity - strength * .10)})`);
  gradient.addColorStop(1, `rgba(4,6,7,${clamp(opacity + strength * .25)})`);
  const glow = g.createRadialGradient(x, y, radius * .10, x, y, radius * .72);
  glow.addColorStop(0, `rgba(200,212,203,${strength * .23})`);
  glow.addColorStop(1, 'rgba(200,212,203,0)');
  g.save();
  const blend = Math.min(1, strength * 12);
  if (blend < 1 && opacity > 0) {
    g.fillStyle = '#040607';
    g.globalAlpha = opacity * (1 - blend);
    g.fillRect(0, 0, width, height);
  }
  g.globalAlpha = blend;
  g.fillStyle = gradient;
  g.fillRect(0, 0, width, height);
  g.fillStyle = glow;
  g.fillRect(0, 0, width, height);
  g.restore();
}

function hexAlpha(alpha) {
  return Math.round(alpha * 255).toString(16).padStart(2, '0');
}
