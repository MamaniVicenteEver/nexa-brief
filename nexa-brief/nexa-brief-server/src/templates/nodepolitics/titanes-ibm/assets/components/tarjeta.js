(function () {
  const K = Kit, NS = 'http://www.w3.org/2000/svg';
  const svg = (tag, attrs, parent) => {
    const el = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([key, value]) => el.setAttribute(key, value));
    if (parent) parent.appendChild(el);
    return el;
  };
  K.register({
    name: 'titanes.tarjeta',
    tags: ['IBM', 'Hollerith', 'tarjeta', 'perforación', 'datos'],
    layer: 'main',
    summary: 'Tarjeta perforada esquemática: los agujeros se abren y una línea de luz los lee. La variante rejilla multiplica los registros sin presentar cantidades estadísticas.',
    example: {modo: 'perforar', titulo: 'PERSONAS EN TARJETAS', etiqueta: 'PERFORAR · LEER', perforarEn: 0.25, leerEn: 1.4},
    params: {
      modo: {type: 'enum', default: 'perforar', options: ['perforar', 'leer', 'rejilla'], doc: 'Perforación seguida de lectura, lectura inmediata o multiplicación de registros.'},
      titulo: {type: 'string', default: '', doc: 'Título breve; vacío para usar la tarjeta como fondo de otro componente.'},
      etiqueta: {type: 'string', default: '', doc: 'Pie editorial opcional; no se añaden datos fijos.'},
      perforarEn: {type: 'number', default: 0.25, min: 0, max: 5, doc: 'Inicio local de la perforación; dura 0,95 segundos.'},
      leerEn: {type: 'number', default: 1.4, min: 0, max: 5, doc: 'Inicio local de la lectura luminosa.'},
      sobrio: {type: 'bool', default: false, doc: 'Quita la luz de acento para los pasajes históricos graves.'},
      acento: {type: 'color', default: '', doc: 'Color de la lectura; vacío hereda la paleta del episodio.'}
    },
    create(ctx, p) {
      const {u, portrait} = ctx.stage, c = ctx.stage.content, P = ctx.C.palette;
      const ink = P.ink, night = P.bg, muted = P.muted, accent = p.sobrio ? muted : (p.acento || P.rim || P.accent);
      const g = svg('g', {}, ctx.layers.svg);
      const defs = svg('defs', {}, g), lightId = 'tarjeta-halo-' + K.hash(String(c.w) + String(c.h) + (p.titulo || ''));
      const halo = svg('radialGradient', {id: lightId}, defs);
      svg('stop', {offset: 0, 'stop-color': accent, 'stop-opacity': .2}, halo);
      svg('stop', {offset: .72, 'stop-color': accent, 'stop-opacity': .035}, halo);
      svg('stop', {offset: 1, 'stop-color': night, 'stop-opacity': 0}, halo);
      svg('ellipse', {cx:c.x+c.w*.5, cy:c.y+c.h*.49, rx:c.w*.68, ry:c.h*.65, fill:`url(#${lightId})`}, g);
      const artwork = svg('g', {}, g);
      const cx = c.x + c.w / 2, cy = c.y + c.h / 2;
      // Header: content y..y+.15h. Footer: y+.86h..y+.98h.
      // Moving artwork occupies y+.19h..y+.81h, independently of the text boxes.
      const title = svg('text', {x: cx, y: c.y + c.h * .105, fill: ink, 'font-family': 'Anton, sans-serif', 'font-size': u * (portrait ? 5.2 : 4.8), 'text-anchor': 'middle'}, g);
      title.textContent = p.titulo || '';
      if (title.textContent.length > (portrait ? 22 : 35)) {
        title.setAttribute('textLength', c.w * .9);
        title.setAttribute('lengthAdjust', 'spacingAndGlyphs');
      }
      const footer = svg('text', {x: cx, y: c.y + c.h * .935, fill: ink, 'font-family': 'Inter, sans-serif', 'font-size': u * 2.25, 'font-weight': 600, 'letter-spacing': u * .13, 'text-anchor': 'middle'}, g);
      footer.textContent = p.etiqueta || '';
      if (footer.textContent.length > 32) {
        footer.setAttribute('textLength', c.w * .88);
        footer.setAttribute('lengthAdjust', 'spacingAndGlyphs');
      }
      const card = (parent, x, y, w, h, opacity, punched) => {
        const group = svg('g', {opacity}, parent), edge = w * .07;
        const path = `M${x + edge},${y}H${x + w}V${y + h}H${x}V${y + edge}Z`;
        svg('path', {d: path, fill: ink, stroke: accent, 'stroke-width': u * .16}, group);
        const holes = [];
        const cols = 28, rows = 6, dx = w * .87 / cols, dy = h * .67 / rows;
        for (let col = 0; col < cols; col++) {
          for (let row = 0; row < rows; row++) {
            const hx = x + w * .07 + col * dx, hy = y + h * .2 + row * dy;
            // Fixed schematic pattern; no claim to encode a historical person or census record.
            const active = ((col * 7 + row * 11 + 3) % 13 < 3);
            const hole = svg('rect', {x: hx, y: hy, width: dx * .48, height: dy * .62, fill: active ? night : muted, opacity: active && punched ? 1 : .13}, group);
            if (active) holes.push({el: hole, order: col / cols});
          }
        }
        return {group, holes, x, y, w, h};
      };
      const width = c.w * (portrait ? .88 : .77), height = width / 2.24;
      const top = portrait ? c.y + c.h * .22 : cy - height * .5;
      const primary = card(artwork, cx - width / 2, top, width, height, 1, p.modo !== 'perforar');
      const extras = [];
      if (portrait) {
        const smallW = width * .46, smallH = smallW / 2.24, y0 = c.y + c.h * .61;
        extras.push(card(artwork, cx - width * .49, y0, smallW, smallH, .2, true));
        extras.push(card(artwork, cx + width * .03, y0 + smallH * .3, smallW, smallH, .2, true));
        const linkY = top + height + u * 2;
        if(p.modo !== 'rejilla') svg('path', {d: `M${cx},${linkY}V${y0-u*2}M${cx-width*.25},${y0-u*2}H${cx+width*.25}`, fill: 'none', stroke: accent, 'stroke-width': u * .2, opacity: .45}, artwork);
      } else {
        extras.push(card(artwork, cx-width*.43, top+height*.14, width*.86, height*.86, .12, true));
        artwork.insertBefore(extras[0].group, primary.group);
      }
      const light = svg('rect', {x: primary.x, y: primary.y - u*.7, width: u*.8, height: primary.h+u*1.4, fill: accent, opacity: 0}, artwork);
      const readout = svg('g', {opacity:p.modo === 'rejilla' ? 0 : 1}, artwork);
      const cells = Array.from({length: 14}, (_, i) => svg('rect', {
        x: cx - width*.43 + i*width*.062, y: portrait ? c.y+c.h*.8 : top+height+u*3,
        width: width*.038, height: u*1.25, fill: accent, opacity: .12
      }, readout));
      const grid = [];
      if (p.modo === 'rejilla') {
        primary.group.setAttribute('opacity', 0);
        extras.forEach(q => q.group.setAttribute('opacity', 0));
        const cols = portrait ? 2 : 3, rows = 3;
        const cellW = c.w*.84/cols, cardW = cellW*.91, cardH = cardW/2.24;
        const gridTop = c.y+c.h*.22, stepY = c.h*.57/rows;
        for (let r=0;r<rows;r++) for(let col=0;col<cols;col++) {
          grid.push(card(artwork, cx-c.w*.42+col*cellW, gridTop+r*stepY, cardW, cardH, 0, true));
        }
      }
      return {
        render(lt, b) {
          const enter = K.prog(lt, 0, .24, 'out'), out = 1 - K.prog(lt, b.dur, .36, 'in');
          g.setAttribute('opacity', enter*out);
          const drift = Math.min(lt, b.dur) * .005;
          artwork.setAttribute('transform', `translate(${cx} ${cy}) scale(${1+drift}) translate(${-cx} ${-cy})`);
          const perforation = K.prog(lt, p.perforarEn ?? .25, .95, 'linear');
          primary.holes.forEach(h => h.el.setAttribute('opacity', p.modo !== 'perforar' || perforation >= h.order ? 1 : .13));
          const readStart = p.modo === 'leer' ? .15 : (p.leerEn ?? 1.4);
          const read = K.prog(lt, readStart, 1.75, 'linear');
          const visible = lt >= readStart && read < 1 && p.modo !== 'rejilla';
          light.setAttribute('x', primary.x+read*primary.w);
          light.setAttribute('opacity', visible ? .7 : 0);
          cells.forEach((el,i) => el.setAttribute('opacity', p.modo !== 'rejilla' && read >= (i+1)/14 ? .9 : .12));
          if(p.modo !== 'rejilla') extras.forEach((q,i) => q.group.setAttribute('opacity', .15+.6*K.prog(lt,readStart+.65+i*.2,.45,'out')));
          grid.forEach((q,i) => q.group.setAttribute('opacity', .2+.8*K.prog(lt,.1+i*.12,.3,'out')));
        },
        dispose() { g.remove(); }
      };
    }
  });
})();
