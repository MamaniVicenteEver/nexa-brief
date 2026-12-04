/* Escenas de sistemas: los estados comparables usan el mismo reloj del storyboard. */
(function () {
  const K = window.Kit, R = K.rough;
  const { board, clean, opacity, step, title, group, reveal, sketch, route, marker, signal } = R.editorial;
  const choice = (value, doc) => ({ type: "bool", default: value, doc });
  const status = (b, parent, line, y, accent = true) => b.text(parent, line, 500, y, {
    size: b.wide ? 34 : 46, anchor: "middle", color: accent ? b.P.accent : b.P.ink, weight: 900,
  });

  function tile(ctx, b, parent, x, y, w, h, label, icon) {
    const node = group(parent);
    const frame = b.panel(node, x - w / 2, y - h / 2, w, h);
    const art = sketch(ctx, node, icon, x, y - h * .11, Math.min(h * .47, w * .56), b.P.ink, 3);
    b.text(node, label, x, y + h * .30, {
      size: b.wide ? 24 : 33, anchor: "middle", max: w - 18,
    });
    return {
      node,
      draw(q, start, time, active = false) {
        reveal(node, step(q, start, start + .10), 0, 11);
        R.draw(art, q, { start, dur: .14, stagger: .004, t: time });
        frame.setAttribute("stroke", active ? b.P.accent : b.P.muted);
        frame.setAttribute("stroke-opacity", active ? .93 : .43);
      },
    };
  }

  function packet(b, parent, label, width = 54) {
    const node = group(parent);
    b.panel(node, -width / 2, -25, width, 50, true);
    b.text(node, label, 0, 0, { size: 32, anchor: "middle", color: b.P.accent, weight: 900, max: width - 12 });
    return {
      place(x, y, visibility) {
        opacity(node, visibility);
        node.setAttribute("transform", `translate(${x} ${y})`);
      },
      travel(track, fraction, visibility) {
        const { x, y } = track.point(fraction);
        this.place(x, y, visibility);
      },
    };
  }

  K.register({
    name: "rough.circuitSignal", layer: "main",
    summary: "Un interruptor abre o cierra el recorrido de un circuito. La lámpara muestra la consecuencia.",
    tags: ["electrónica", "circuito", "energía", "tecnología"],
    params: { title: title("¿Por qué se enciende la lámpara?"),
      closed: choice(true, "Cierra el interruptor durante la demostración. false lo deja abierto.") },
    example: { title: "¿Por qué se enciende la lámpara?", closed: true },
    create(ctx, p) {
      const b = board(ctx, clean(p.title, "¿Por qué se enciende la lámpara?"), "Batería, interruptor y lámpara");
      const { wide, g, P, text } = b;
      const y = wide ? 272 : 339, bottom = wide ? 476 : 774, cy = (y + bottom) / 2;
      const left = wide ? 166 : 176, right = wide ? 829 : 814, pivot = 433, terminal = 570;
      const scene = group(g);
      const wire = route(scene, `M${terminal} ${y} H${right} V${bottom} H${left} V${y} H${pivot}`, P, 7);
      const blade = R.svg("line", { x1: pivot, y1: y, x2: terminal, y2: y, stroke: P.ink,
        "stroke-width": 9, "stroke-linecap": "round" }, scene);
      for (const x of [pivot, terminal]) R.svg("circle", { cx: x, cy: y, r: 12, fill: P.bg2, stroke: P.ink, "stroke-width": 5 }, scene);
      const battery = tile(ctx, b, g, left, cy, wide ? 158 : 229, wide ? 123 : 171, "Batería", "battery");
      const lamp = tile(ctx, b, g, right, cy, wide ? 176 : 238, wide ? 136 : 177, "Lámpara", "bulb");
      const halo = R.svg("circle", { cx: right, cy: cy - (wide ? 15 : 20), r: wide ? 49 : 66,
        fill: P.accent, stroke: P.accent, "stroke-width": 4, "fill-opacity": .16 }, lamp.node);
      const lampHit = signal(g, P, right, cy, wide ? 77 : 108);
      const label = text(g, "Interruptor", 500, y - (wide ? 59 : 73), { size: wide ? 25 : 39, anchor: "middle" });
      const openText = status(b, g, "El camino está abierto · Lámpara apagada", wide ? 546 : 910, false);
      const switchingText = status(b,g,"Se cierra el interruptor",wide?546:910,false);
      const closedText = status(b, g, "El camino se completa · Lámpara encendida", wide ? 546 : 910);
      const pulses = Array.from({ length: 4 }, () => marker(b, ctx, scene, null, wide ? 15 : 22));
      return b.finish((q, t) => {
        const close = p.closed === false ? 0 : step(q, .26, .37), current = close === 1 ? step(q, .37, .50) : 0;
        const lit = close === 1 ? step(q, .436, .54) : 0;
        reveal(scene, step(q, .058, .16), 0, 12);
        opacity(label, step(q, .12, .22));
        blade.setAttribute("transform", `rotate(${-29 * (1 - close)} ${pivot} ${y})`);
        blade.setAttribute("stroke", lit > .1 ? P.accent : P.ink);
        wire.draw(current, .7);
        battery.draw(q, .08, t, current > .1);
        lamp.draw(q, .13, t, lit > .1);
        opacity(halo, lit * .67);
        lampHit(step(q, .444, .58) * Number(close === 1));
        const switching = p.closed === false ? 0 : step(q,.236,.275);
        opacity(openText, step(q, .14, .22) * (1 - switching));
        opacity(switchingText, switching * (1 - lit));
        opacity(closedText, lit);
        pulses.forEach((pulse, i) => {
          const phase = (Math.max(0, q - .37) * 2.6 + i / 4) % 1;
          pulse.move(wire.point(phase), current * Math.min(1, phase * 12, (1 - phase) * 12));
        });
      });
    },
  });

  K.register({
    name: "rough.chipCompute", layer: "main",
    summary: "Cuatro tareas independientes pasan por el chip. Cada núcleo procesa una tarea y la devuelve terminada.",
    tags: ["chip", "hardware", "procesador", "paralelismo"],
    params: { title: title("¿Qué hacen los núcleos de un chip?"),
      parallel: choice(true, "Usa cuatro núcleos a la vez. false procesa las cuatro tareas en un solo núcleo.") },
    example: { title: "¿Qué hacen los núcleos de un chip?", parallel: true },
    create(ctx, p) {
      const parallel = p.parallel !== false;
      const b = board(ctx, clean(p.title, "¿Qué hacen los núcleos de un chip?"), "Cuatro tareas independientes");
      const { wide, g, P, text } = b;
      const x = wide ? 301 : 260, y = wide ? 265 : 383, w = wide ? 396 : 480, h = wide ? 240 : 373;
      const shell = group(g);
      b.panel(shell, x, y, w, h);
      const titleY = y - (wide ? 24 : 40);
      text(shell, "VISTA DEL CHIP", x + w / 2, titleY, { size: wide ? 23 : 33, anchor: "middle", mono: true, color: P.muted });
      for (let i = 1; i < 7; i++) {
        const px = x + i * w / 7;
        b.line(shell, px, y - 13, px, y, P.muted, .75);
        b.line(shell, px, y + h, px, y + h + 13, P.muted, .75);
      }
      const places = [[.26, .27], [.74, .27], [.26, .73], [.74, .73]].map(([a,c]) => [x+w*a, y+h*c]);
      const core = places.map(([cx,cy], i) => {
        const side = wide ? 111 : 153;
        const frame = b.panel(shell, cx-side/2, cy-side/2, side, side);
        text(shell, `Núcleo ${i+1}`, cx, cy + (wide ? 26 : 39), { size: wide ? 20 : 27, anchor: "middle", max: side - 12 });
        return { frame, flash: signal(shell, P, cx, cy - 9, side * .25) };
      });
      const flow = group(g), info = group(g);
      const queueY = wide ? 378 : 299, doneY = wide ? 378 : 836;
      const heading = (s, cx, cy) => text(info, s, cx, cy, { size: wide ? 25 : 37, anchor: "middle", color: P.muted, mono: true });
      heading("POR HACER", wide ? 170 : 500, queueY - (wide ? 111 : 53));
      heading("TERMINADAS", wide ? 829 : 500, doneY + (wide ? 121 : 60));
      const jobs = places.map((_, i) => {
        const [cx, cy] = places[parallel ? i : 0];
        const initial = wide ? [169, queueY - 80 + i * 55] : [221 + 186 * i, queueY];
        const final = wide ? [831, doneY - 80 + i * 55] : [221 + 186 * i, doneY];
        const entry = group(flow), exit = group(flow);
        const inWire = route(entry, `M${initial.join(" ")} Q${wide ? x - 34 : initial[0]} ${wide ? cy-18 : y-19} ${cx} ${cy-15}`, P);
        const outWire = route(exit, `M${cx} ${cy-15} Q${wide ? x+w+24 : final[0]} ${wide ? cy : y+h+18} ${final.join(" ")}`, P);
        return { inWire, outWire, entry, exit, token: packet(b, g, String(i+1), wide ? 46 : 59) };
      });
      const result = status(b, g, parallel ? "Cuatro núcleos trabajan a la vez" : "Un núcleo toma una tarea por vez", wide ? 556 : 975);
      const times = jobs.map((_,i) => parallel ? [.16+i*.023,.32+i*.023,.53+i*.032,.65+i*.031] :
        [.132+i*.169,.184+i*.169,.23+i*.169,.279+i*.169]);
      return b.finish(q => {
        reveal(shell, step(q, .045, .16), 0, 16);
        opacity(info, step(q, .07, .17));
        opacity(flow, step(q, .08, .18));
        jobs.forEach(({inWire,outWire,entry,exit,token},i) => {
          const [a,c,d,e] = times[i], inbound = step(q,a,c), outbound = step(q,d,e);
          opacity(entry, step(q,a,a+.05)*(1-step(q,c,d)));
          opacity(exit, step(q,d,d+.05)*(1-step(q,e,e+.09)));
          inWire.draw(inbound,.69);
          outWire.draw(outbound,.79);
          token.travel(q < d ? inWire : outWire, q < d ? inbound : outbound, step(q,.07 + i*.021,.151 + i*.016));
        });
        core.forEach(({frame,flash}, i) => {
          const processing = times.findIndex(([,arrive,end]) => q >= arrive && q <= end);
          const [ , arrive, end] = times[parallel ? i : Math.max(processing,0)];
          const active = q >= arrive && q <= end && (parallel || i === 0);
          frame.setAttribute("stroke", active ? P.accent : P.muted);
          frame.setAttribute("stroke-opacity", active ? 1 : .42);
          flash(active ? step(q,arrive,end) : 0);
        });
        opacity(result, step(q, parallel ? .56 : .68, parallel ? .72 : .86));
      });
    },
  });

  K.register({
    name: "rough.packetRoute", layer: "main",
    summary: "Un mensaje se divide en paquetes, toma una ruta disponible y se vuelve a ordenar en el destino.",
    tags: ["internet", "redes", "paquetes", "tecnología"],
    params: { title: title("¿Cómo viaja un mensaje por Internet?"),
      reroute: choice(true, "Bloquea un tramo después del primer paquete y desvía los siguientes.") },
    example: { title: "¿Cómo viaja un mensaje por Internet?", reroute: true },
    create(ctx, p) {
      const detour = p.reroute !== false;
      const b = board(ctx, clean(p.title, "¿Cómo viaja un mensaje por Internet?"), "El mensaje HOLA viaja en cuatro paquetes");
      const { wide, g, P, text } = b;
      const network = group(g);
      const origin = wide ? [210,374] : [500,317], dst = wide ? [790,374] : [500,799];
      const direct = wide ? `M${origin.join(" ")} Q504 139 ${dst.join(" ")}` : `M${origin.join(" ")} Q160 566 ${dst.join(" ")}`;
      const alternate = wide ? `M${origin.join(" ")} Q504 598 ${dst.join(" ")}` : `M${origin.join(" ")} Q852 566 ${dst.join(" ")}`;
      const top = route(network, direct, P, 7), low = route(network, alternate, P, 7);
      for (const track of [top, low]) {
        for (const fraction of [.30,.70]) {
          const {x,y}=track.point(fraction);
          R.svg("circle",{cx:x,cy:y,r:wide?9:13,fill:P.bg2,stroke:P.muted,"stroke-width":3},network);
        }
      }
      const failed = group(network), mid = top.point(.51);
      R.svg("circle",{cx:mid.x,cy:mid.y,r:wide?22:30,fill:P.bg2,stroke:P.ink,"stroke-width":3},failed);
      text(failed,"×",mid.x,mid.y,{size:wide?34:48,anchor:"middle"});
      text(failed,"Ruta cortada",wide?mid.x:mid.x-38,wide?mid.y-44:mid.y+53,
        {size:wide?24:36,anchor:"middle",max:255});
      const box = (xy, label) => {
        const [x,y]=xy, node=group(g), w=wide?199:434, h=wide?112:122;
        b.panel(node,x-w/2,y-h/2,w,h);
        text(node,label,x,y-h/2+22,{size:wide?20:27,anchor:"middle",color:P.muted,mono:true,max:w-17});
        return node;
      };
      const input = box(wide?[126,374]:origin,"EMISOR"), output = box(wide?[874,374]:dst,"DESTINO");
      const letters = Array.from("HOLA");
      const split = letters.map((l,i) => {
        const a = text(input,l,(wide?63:369)+(wide?42:87)*i,origin[1]+14,{size:wide?40:59,anchor:"middle",weight:900});
        const z = text(output,l,(wide?811:369)+(wide?42:87)*i,dst[1]+14,{size:wide?40:59,anchor:"middle",color:P.accent,weight:900});
        return {a,z,token:packet(b,g,l,wide?46:62)};
      });
      const state = status(b,g,detour?"Otra ruta. El mismo mensaje.":"Los paquetes vuelven a formar HOLA",wide?556:950);
      return b.finish(q => {
        opacity(network,step(q,.07,.18));
        reveal(input,step(q,.04,.13),wide?-15:0,wide?0:-12);
        reveal(output,step(q,.11,.21),wide?15:0,wide?0:14);
        opacity(failed,detour?step(q,.328,.405):0);
        let first=0, second=0;
        split.forEach(({a,z,token},i) => {
          const diverted=detour && i>0, start=diverted?.35+(i-1)*.089:.164+i*.088, end=start+.166;
          const progress=step(q,start,end);
          if(diverted) second=Math.max(second,progress); else first=Math.max(first,progress);
          opacity(a,1-step(q,start,start+.06));
          opacity(z,step(q,end-.011,end+.065));
          token.travel(diverted?low:top,progress,step(q,start,start+.038)*(1-step(q,end-.037,end)));
        });
        top.draw(first,detour && q>.34?.31:.83);
        low.draw(second);
        opacity(state,step(q,.72,.87));
      });
    },
  });

  K.register({
    name: "rough.distributedNodes", layer: "main",
    summary: "Una solicitud intenta llegar al servidor principal y, si deja de responder, usa una réplica disponible.",
    tags: ["infraestructura", "nodos", "réplica", "servidor"],
    params: { title: title("¿Qué pasa si falla un servidor?"),
      fail: choice(true, "El principal deja de responder. false muestra el recorrido normal.") },
    example: { title: "¿Qué pasa si falla un servidor?", fail: true },
    create(ctx, p) {
      const fail = p.fail !== false;
      const b=board(ctx,clean(p.title,"¿Qué pasa si falla un servidor?"),"Dos servidores pueden atender la misma solicitud");
      const {wide,g,P,text}=b;
      const user=wide?[157,382]:[500,327], main=wide?[816,289]:[275,722], copy=wide?[816,484]:[725,722];
      const wiring=group(g);
      const primary=route(wiring,wide?"M260 381 Q526 376 713 290":"M472 395 Q279 482 276 660",P);
      const backup=route(wiring,wide?"M260 381 Q526 411 713 484":"M528 395 Q731 498 724 660",P);
      const primaryBack=route(wiring,wide?"M713 319 Q519 422 263 408":"M315 661 Q359 477 497 398",P);
      const backupBack=route(wiring,wide?"M714 511 Q473 483 263 408":"M692 660 Q607 488 498 398",P);
      const client=tile(ctx,b,g,...user,wide?199:352,wide?143:139,"Tu app","phone");
      const master=tile(ctx,b,g,...main,wide?205:336,wide?126:148,"Principal","server");
      const replica=tile(ctx,b,g,...copy,wide?205:336,wide?126:148,"Réplica","server");
      const token=packet(b,g,"Pide",wide?87:117), reply=packet(b,g,"OK",wide?66:88);
      const offline=text(g,"Sin respuesta",main[0],main[1]+(wide?80:104),
        {size:wide?25:39,anchor:"middle",weight:900,max:286});
      const result=status(b,g,fail?"La réplica responde. La app sigue funcionando.":"Respondió el servidor principal",wide?574:949);
      return b.finish((q,t) => {
        const off=fail && q>=.338;
        const tryFirst=step(q,.15,.325), retry=fail?step(q,.415,.62):0, done=fail?step(q,.63,.805):step(q,.365,.564);
        opacity(wiring,step(q,.09,.19));
        primary.draw(tryFirst,off?.24:.91);
        backup.draw(retry);
        (fail?backupBack:primaryBack).draw(done,.85);
        client.draw(q,.052,t,done>.84);
        master.draw(q,.102,t,!off && tryFirst>.72);
        replica.draw(q,.142,t,fail && retry>.51);
        opacity(master.node,step(q,.102,.202)*(off?.54:1));
        opacity(offline,fail?step(q,.328,.402):0);
        const switchPath=fail && q>=.40;
        token.travel(switchPath?backup:primary,switchPath?retry:tryFirst,
          switchPath?step(q,.40,.444)*(1-step(q,.61,.645)):step(q,.134,.173)*(1-step(q,.306,.36)));
        reply.travel(fail?backupBack:primaryBack,done,
          fail?step(q,.624,.671)*(1-step(q,.775,.829)):step(q,.348,.396)*(1-step(q,.539,.60)));
        opacity(result,step(q,fail?.788:.56,fail?.90:.71));
      });
    },
  });

  K.register({
    name: "rough.cloudScale", layer: "main",
    summary: "Entran nueve solicitudes. La cola baja cuando se agregan servidores y se reparte el trabajo.",
    tags: ["nube", "servidor", "demanda", "escalado"],
    params: { title: title("¿Qué pasa cuando llegan muchas solicitudes?"),
      scale: choice(true, "Agrega dos servidores para atender la cola en el mismo intervalo.") },
    example: { title: "¿Qué pasa cuando llegan muchas solicitudes?", scale: true },
    create(ctx,p) {
      const scale=p.scale !== false;
      const b=board(ctx,clean(p.title,"¿Qué pasa cuando llegan muchas solicitudes?",49),"Nueve solicitudes en el mismo intervalo");
      const {wide,g,P,text}=b;
      const queue=group(g), jobs=group(g), ax=wide?58:54, ay=wide?239:246, aw=wide?333:892, ah=wide?288:213;
      b.panel(queue,ax,ay,aw,ah);
      text(queue,"SOLICITUDES EN ESPERA",ax+20,ay+32,{size:wide?23:31,mono:true,color:P.muted,max:aw-40});
      const slots=Array.from({length:9},(_,i)=>wide?[ax+66+(i%3)*100,ay+124+Math.floor(i/3)*61]:
        [ax+58+i*97,ay+124]);
      const labels=Array.from({length:9},(_,i)=>String(i+1));
      const tickets=labels.map(label=>packet(b,jobs,label,wide?53:69));
      const cards=Array.from({length:3},(_,i)=>{
        const x=wide?756:500,y=wide?252+i*119:560+i*121;
        return {x,y,tile:tile(ctx,b,g,x,y,wide?339:614,wide?105:103,`Servidor ${i+1}`,"server")};
      });
      const result = status(b,g,"",wide?568:940);
      const resultCenter=wide?28:37;
      result.setAttribute("font-size", resultCenter);
      const flying=labels.map(label=>packet(b,g,label,wide?45:59));
      const paths=slots.map(([x,y],i)=>{
        const target=cards[scale?i%3:0];
        const wire=group(jobs);
        return {target, wire, path:route(wire,wide?`M${x} ${y} Q492 ${y} ${target.x-172} ${target.y}`:
          `M${x} ${y} Q${x} ${(y+target.y)/2} ${target.x-316} ${target.y}`,P,5)};
      });
      const timetable=labels.map((_,i)=>scale?(i===0?.29:.39+Math.floor(i/3)*.15+(i%3)*.027):(i<3?.30+i*.168:Infinity));
      return b.finish((q,t)=>{
        reveal(queue,step(q,.057,.17),0,14);
        opacity(jobs,step(q,.07,.17));
        let waiting=0, finished=0, working=0;
        const active=new Set();
        paths.forEach(({target,path,wire},i)=>{
          const arrival=.10+i*.015, start=timetable[i], end=start+.14;
          const queued=q>=arrival && q<start, done=q>=end;
          const go=Number.isFinite(start)?step(q,start,start+.078):0;
          waiting+=Number(queued); finished+=Number(done);
          if(q>=start && q<end) { working++; active.add(target); }
          opacity(wire,q>=start && q<end?1-step(q,start+.08,end):0);
          path.draw(go,.7);
          tickets[i].place(...slots[i],step(q,arrival,arrival+.05)*(q<start?1:0));
          flying[i].travel(path,go,q>=start && q<end?1-step(q,start+.076,end):0);
        });
        cards.forEach((server,i)=>server.tile.draw(q,i===0?.095:scale?.30+i*.036:2,t,active.has(server)));
        result.textContent=`En espera: ${waiting}   ·   En curso: ${working}   ·   Atendidas: ${finished}`;
        opacity(result,step(q,.14,.24));
      });
    },
  });
})();
