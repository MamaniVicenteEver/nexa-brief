/* Dos recorridos de software. La escena se puede reproducir o reconstruir en cualquier instante. */
(function () {
  const K = window.Kit, R = K.rough;
  const { board, clean, opacity, step, title, group, reveal, sketch, route, signal } = R.editorial;
  const toggle = (value, doc) => ({ type: "bool", default: value, doc });
  const centered = { anchor: "middle" };

  function labelCard(b, parent, text, width, size) {
    const node = group(parent);
    b.panel(node, -width/2, -size * .83, width, size * 1.66, true);
    b.text(node, text, 0, 0, { ...centered, size, color:b.P.accent, max:width-21, weight:850 });
    return node;
  }

  function moveOn(node, wire, progress, visible) {
    const point = wire.point(progress);
    node.setAttribute("transform", `translate(${point.x} ${point.y})`);
    opacity(node, visible);
  }

  K.register({
    name: "rough.softwareDelivery", layer: "main",
    summary: "La nueva versión pasa por pruebas, llega a un grupo piloto y se amplía o vuelve a la versión anterior.",
    tags: ["software", "actualización", "pruebas", "despliegue"],
    params: {
      title: title("¿Cómo llega una actualización a tu app?"),
      rollback: toggle(true, "Simula una falla en el piloto y recupera la versión anterior. false amplía la actualización."),
    },
    example: { title: "¿Cómo llega una actualización a tu app?", rollback: true },
    create(ctx, p) {
      const failure = p.rollback !== false;
      const b = board(ctx, clean(p.title, "¿Cómo llega una actualización a tu app?", 49), "La nueva versión empieza con un grupo pequeño");
      const { wide, g, P, text } = b;
      const flow = group(g);
      const cx = wide ? 661 : 500, cy = wide ? 378 : 691, cw = wide ? 568 : 883, ch = wide ? 288 : 368;
      const left = cx-cw/2, top = cy-ch/2, pilotX = left+cw*.12, pilotY = top+ch*.43;
      const fromEditor = route(flow, wide?"M191 313 H231":"M391 314 H603", P, 6);
      const toPilot = route(flow, wide ?
        `M373 314 Q401 ${pilotY-45} ${pilotX} ${pilotY-40}` :
        `M722 383 Q727 449 ${pilotX} ${pilotY-55}`, P, 6);
      const cards = [[wide?117:267,wide?310:312,"Editor","code"],
        [wide?303:729,wide?310:312,"Pruebas","check"]].map(([x,y,label,icon]) => {
        const part=group(g), w=wide?147:253, h=wide?131:144;
        const frame=b.panel(part,x-w/2,y-h/2,w,h);
        const art=sketch(ctx,part,icon,x,y-12,wide?59:79,P.ink,3);
        text(part,label,x,y+40,{...centered,size:wide?25:38,max:w-15});
        return {part,frame,art};
      });
      const audience=group(g);
      b.panel(audience,left,top,cw,ch);
      text(audience,"USUARIOS",left+23,top+32,{size:wide?23:31,mono:true,color:P.muted});
      const slots=Array.from({length:10},(_,i)=>{
        const x=pilotX+(i%5)*cw*.19, y=pilotY+Math.floor(i/5)*ch*.315;
        const node=group(audience);
        const head=R.svg("circle",{cx:x,cy:y-12,r:wide?8:12,fill:P.muted},node);
        const body=R.svg("path",{d:`M${x-16} ${y+15} Q${x} ${y-6} ${x+16} ${y+15}`,stroke:P.muted,
          "stroke-width":wide?5:7,"stroke-linecap":"round",fill:"none"},node);
        const version=text(node,"v1",x,y+38,{...centered,mono:true,size:wide?23:33});
        return {head,body,version,ring:signal(audience,P,x,y-3,wide?25:38)};
      });
      text(audience,"PILOTO · 10 %",(wide?left+cw-22:left+cw-31),top+33,
        {anchor:"end",size:wide?20:27,mono:true,color:P.ink,max:cw*.55});
      const shuttle=labelCard(b,g,"v2",wide?72:100,wide?28:39);
      const rollback=labelCard(b,g,"v1",wide?72:100,wide?28:39);
      const scan = signal(g,P,pilotX,pilotY-3,wide?33:47);
      const error = group(g);
      const bug = text(error,"×",pilotX+31,pilotY-27,{...centered,size:wide?37:53,weight:900});
      bug.setAttribute("fill",P.ink);
      const summaryY=wide?558:961;
      const headlines=[
        "La actualización pasa por pruebas",
        "El piloto recibe v2. El resto sigue en v1",
        failure?"El piloto detecta un error":"El piloto funciona. La actualización se amplía",
        failure?"El piloto vuelve a v1. El resto sigue igual":"Todos reciben v2",
      ].map((value,i)=>text(g,value,500,summaryY,
        {...centered,size:wide?33:43,color:i===3?P.accent:P.ink,weight:850}));
      const returnLine=route(flow,wide?
        `M${pilotX+91} ${top+32} Q${pilotX+52} ${pilotY-88} ${pilotX} ${pilotY-18}`:
        `M${pilotX+170} ${top-9} Q${pilotX+65} ${pilotY-101} ${pilotX} ${pilotY-22}`,P,5);
      return b.finish((q,t)=>{
        cards.forEach(({part,frame,art},i)=>{
          reveal(part,step(q,.052+i*.035,.151+i*.035),0,15);
          R.draw(art,q,{start:.065+i*.032,dur:.14,stagger:.006,t});
          frame.setAttribute("stroke",i===1 && q>=.26 && q<.43?P.accent:P.muted);
        });
        const a = step(q,.15,.257), invite = step(q,.292,.445), restore = failure?step(q,.64,.779):0;
        opacity(flow,step(q,.10,.20));
        fromEditor.draw(a,.74);
        toPilot.draw(invite,.82);
        returnLine.draw(restore);
        reveal(audience,step(q,.12,.24),wide?18:0,wide?0:17);
        moveOn(shuttle,q<.275?fromEditor:toPilot,q<.275?a:invite,
          q<.275?step(q,.143,.18)*(1-step(q,.24,.274)):step(q,.288,.323)*(1-step(q,.417,.464)));
        moveOn(rollback,returnLine,restore,failure?step(q,.629,.665)*(1-step(q,.756,.806)):0);
        slots.forEach(({head,body,version,ring},i)=>{
          const updateAt=i===0?.446:.674+i*.012;
          const updated=q>=updateAt && (i===0?(failure?q<.779:true):!failure);
          head.setAttribute("fill",updated?P.accent:P.muted);
          body.setAttribute("stroke",updated?P.accent:P.muted);
          version.textContent=updated?"v2":"v1";
          version.setAttribute("fill",updated?P.accent:P.ink);
          ring(!failure || i===0?step(q,updateAt,updateAt+.106):0);
        });
        const faultProgress=step(q,.546,.626);
        opacity(error,failure?faultProgress*(1-step(q,.74,.796)):0);
        scan(failure?faultProgress:0);
        const active=q<.445?0:q<.546?1:q<.789?2:3;
        const at=[.155,.445,.546,.789][active];
        headlines.forEach((el,i)=>opacity(el,i===active?step(q,at,at+.066):0));
      });
    },
  });

  const paths = [
    [
      { options:["usa","permite","conecta"], select:0 },
      { options:["servidores","archivos","equipos"], select:0 },
      { options:["remotos","propios","locales"], select:0 },
    ], [
      { options:["usa","permite","conecta"], select:1 },
      { options:["guardar","usar","mover"], select:1 },
      { options:["equipos locales","servicios remotos","archivos grandes"], select:1 },
    ],
  ];
  K.register({
    name: "rough.aiInference", layer: "main",
    summary: "La IA agrega fragmentos a una respuesta. Al elegir otra continuación, cambian las siguientes opciones.",
    tags: ["inteligencia artificial", "texto", "predicción", "tecnología"],
    params: {
      title: title("¿Cómo escribe una respuesta una IA?"),
      alternate: toggle(false, "Demuestra otra continuación posible desde el mismo comienzo."),
    },
    example: { title: "¿Cómo escribe una respuesta una IA?", alternate: false },
    create(ctx, p) {
      const rounds = paths[p.alternate === true ? 1 : 0];
      const b = board(ctx, clean(p.title, "¿Cómo escribe una respuesta una IA?", 49), "Ejemplo ilustrativo · La respuesta crece por partes");
      const {wide,g,P,text} = b;
      const prompt = group(g), response=group(g), candidates=group(g);
      const qY=wide?202:235, aY=wide?267:350, aH=wide?126:182, choicesY=wide?477:755;
      b.panel(prompt,54,qY-28,892,57);
      text(prompt,"PREGUNTA",77,qY,{size:wide?21:29,mono:true,color:P.muted});
      text(prompt,"¿Qué es la nube?",wide?255:317,qY,{size:wide?29:42,weight:800,max:595});
      b.panel(response,54,aY,892,aH,true);
      text(response,"RESPUESTA EN CONSTRUCCIÓN",77,aY+(wide?26:38),
        {size:wide?22:29,mono:true,color:P.muted,max:845});
      const lineY=aY+(wide?80:112), answer = text(response,"La nube",78,lineY,{size:wide?45:52,weight:900,max:842});
      const cursor = R.svg("rect",{x:79,y:lineY-(wide?24:29),width:4,height:wide?47:58,fill:P.accent,rx:2},response);
      text(candidates,"POSIBLES CONTINUACIONES",54,choicesY-(wide?52:80),
        {size:wide?23:31,mono:true,color:P.muted,max:892});
      const choices=[203,500,797].map(x=>{
        const node=group(candidates), w=wide?275:274;
        const frame=b.panel(node,x-w/2,choicesY-(wide?27:42),w,wide?54:84);
        const label=text(node,"",x,choicesY,{...centered,size:wide?29:34,max:w-20,weight:800});
        return {x,node,frame,label};
      });
      const flying=rounds.map(round=>labelCard(b,g,round.options[round.select],wide?246:266,wide?31:37));
      const result = text(g,"Cada elección cambia lo que puede venir después",500,wide?557:951,
        {...centered,size:wide?29:43,color:P.accent,weight:850,max:892});
      const starts=[.16,.393,.626], durations=[.18,.18,.182];
      let lastSentence="", answerWidth=0, lastRound=-1;
      return b.finish(q=>{
        reveal(prompt,step(q,.042,.14),0,12);
        reveal(response,step(q,.095,.185),0,15);
        const count=starts.filter((at,i)=>q>=at+durations[i]).length;
        const roundIndex= q>=starts[2]?2:q>=starts[1]?1:0;
        const round=rounds[roundIndex], start=starts[roundIndex], end=start+durations[roundIndex];
        const finished=count===rounds.length;
        const sentence=["La nube",...rounds.slice(0,count).map(r=>r.options[r.select])].join(" ")+(finished?".":"");
        if(sentence!==lastSentence) {
          answer.textContent=sentence;
          answer.removeAttribute("textLength");
          if(answer.getComputedTextLength()>824) {
            answer.setAttribute("textLength","824");
            answer.setAttribute("lengthAdjust","spacingAndGlyphs");
          }
          answerWidth=answer.getComputedTextLength();
          lastSentence=sentence;
        }
        const pointX=78+answerWidth;
        cursor.setAttribute("x",pointX+9);
        opacity(cursor,finished?0:.36+.61*Math.sin(q*Math.PI*12)**2);
        opacity(candidates,step(q,start,start+.045)*(finished?.35:1));
        const picked=step(q,start+.071,start+.119);
        choices.forEach(({node,frame,label},i)=>{
          const selected=i===round.select;
          if(lastRound!==roundIndex){
            label.textContent=round.options[i];
            label.removeAttribute("textLength");
            if(label.getComputedTextLength()>251){
              label.setAttribute("textLength","251");
              label.setAttribute("lengthAdjust","spacingAndGlyphs");
            }
          }
          label.setAttribute("fill",selected && picked>.05?P.accent:P.ink);
          frame.setAttribute("stroke",selected && picked>.05?P.accent:P.muted);
          frame.setAttribute("stroke-opacity",selected?.44+.54*picked:.44);
          reveal(node,step(q,start+.013*i,start+.058+.011*i),0,15);
        });
        lastRound=roundIndex;
        flying.forEach((node,i)=>{
          const at=starts[i], fly=step(q,at+.10,at+durations[i]), selected=rounds[i].select;
          const visible=step(q,at+.092,at+.121)*(1-step(q,at+durations[i]-.021,at+durations[i]));
          const x=K.lerp(choices[selected].x,Math.min(810,pointX+95),fly);
          const y=K.lerp(choicesY,lineY,fly)- (wide?16:32)*Math.sin(Math.PI*fly);
          node.setAttribute("transform",`translate(${x} ${y}) scale(${1-.26*fly})`);
          opacity(node,visible);
        });
        opacity(result,step(q,.82,.92));
      });
    },
  });
})();
