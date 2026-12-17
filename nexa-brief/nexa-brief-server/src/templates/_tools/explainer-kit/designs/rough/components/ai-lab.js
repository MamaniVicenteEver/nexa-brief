/* PROTOTIPO · demostraciones a cuadro completo. Sin reloj propio: el mismo tiempo
   de voz reconstruye el mismo trazo al avanzar, pausar o volver hacia atrás. */
(function () {
  "use strict";
  const K = window.Kit;
  const spring = (q, a, b) => {
    const v = K.clamp((q-a)/(b-a));
    return v*v*(3-2*v);
  };
  const field = (doc, value, size = 32) => ({ type:"string", required:true, default:value, doc:doc+" · máx. "+size });
  const value = (doc, n) => ({type:"number", required:true, default:n, min:0, max:1e9, doc});
  const choice = (doc, options) => ({type:"enum", doc, options, default:options[0]});
  const family = "'JetBrains Mono', monospace";
  const pen = "Caveat, cursive";
  const font = "Inter, sans-serif";
  const fmt = new Intl.NumberFormat("es-419", {maximumFractionDigits:3});
  const TAU = Math.PI*2;

  function studio(ctx, p, draw) {
    const { W, H, portrait:v } = ctx.stage, c = ctx.g.main;
    const {ink:I, accent:A, bg:B, bg2:D, muted:M} = ctx.C.palette;
    const w = v ? 1000 : 1600, h = v ? 1778 : 900;
    const scale = Math.min(W/w, H/h);
    const paint = (x,y,op,fn,angle=0) => {
      if (op<=0) return;
      c.save(); c.globalAlpha *= op; c.translate(x,y); c.rotate(angle);
      fn(); c.restore();
    };
    function text(t,x,y,sz,max,color=I,align="center",face=font,weight=850) {
      c.fillStyle=color; c.textBaseline="middle"; c.textAlign=align;
      c.font=weight+" "+sz+"px "+face;
      c.fillText(String(t),x,y,max);
    }
    function rect(x,y,width,height,fill,stroke=null,r=0,lw=2) {
      c.beginPath(); c.roundRect(x,y,width,height,r);
      if (fill) {c.fillStyle=fill;c.fill();}
      if (stroke) {c.strokeStyle=stroke;c.lineWidth=lw;c.stroke();}
    }
    function line(points,color=I,lw=3,progress=1) {
      if (progress<=0) return;
      c.strokeStyle=color;c.lineWidth=lw;c.beginPath();c.moveTo(...points[0]);
      const target=(points.length-1)*K.clamp(progress);
      for(let j=1;j<=target;j++) c.lineTo(...points[j]);
      const k=Math.floor(target), part=target-k;
      if(part>0) c.lineTo(...points[k].map((a,i)=>a+(points[k+1][i]-a)*part));
      c.stroke();
    }
    function ring(x,y,r,color,lw=3,progress=1,start=-Math.PI/2) {
      c.strokeStyle=color;c.lineWidth=lw;c.beginPath();c.arc(x,y,r,start,start+TAU*progress);c.stroke();
    }
    function dot(x,y,r,color=A) {
      c.beginPath();c.arc(x,y,r,0,TAU);c.fillStyle=color;c.fill();
    }
    function underline(x,y,width,progress) {
      line([[x,y],[x+width*.42,y-7],[x+width,y-3],[x+width*.2,y+3]],A,5,progress);
    }
    function header(title, note, q) {
      const x = v?55:74, y=v?148:84;
      paint(x,y-25*(1-spring(q,0,.08)),spring(q,0,.06),()=>{
        text(title,0,0,v?72:75,w-2*x,I,"left",font,950);
        line([[0,66],[58,62],[86,65]],A,6);
        text(note,110,65,v?34:30,w-2*x-110,A,"left",family,700);
      });
    }
    function chip(x,y,r,progress,tag) {
      const a=r*.8;
      paint(x,y,1,()=>{
        for (let j=-3;j<=3;j++) {
          for (let i=0;i<4;i++) paint(0,0,1,()=>{
            line([[j*r/5,-a],[j*r/5,-r]],Math.abs(j)<=3*progress?A:M,5);
          },i*Math.PI/2);
        }
        rect(-a,-a,2*a,2*a,D,A,r*.12,4);
        rect(-a*.8,-a*.8,1.6*a,1.6*a,B,M,r*.06);
        for(let i=0;i<6;i++) for(let j=0;j<6;j++)
          rect((i-3)*r*.18,(j-3)*r*.18,r*.14,r*.14,i+j<11*progress?A:D);
        if(tag) {rect(-a,-22,2*a,44,B);text(tag,0,0,31,1.5*a);}
      });
    }
    const tools = {v,w,h,c,I,A,B,D,M,paint,text,rect,line,ring,dot,underline,header,chip};
    return { render(lt,beat) {
      const raw=K.clamp(lt/Math.max(.01,beat.dur));
      // Dos puntos de giro ajustables al ritmo de la explicación.
      const first=p.turn??.33, second=p.resolve??.70;
      const q=raw<first ? raw/first/3 : raw<second ? (1+(raw-first)/(second-first))/3 : (2+(raw-second)/(1-second))/3;
      c.save();
      try {
        c.translate((W-w*scale)/2,(H-h*scale)/2);c.scale(scale,scale);
        c.lineJoin="round";c.lineCap="round";
        c.globalAlpha=1-spring(lt,beat.dur-.15,beat.dur+.28);
        draw(tools,p,q);
      } finally { c.restore(); }
    }};
  }
  function register(name, summary, tags, specs, draw) {
    const params={...specs,
      turn:{type:"number",min:.18,max:.45,default:.33,doc:"Fracción al segundo paso."},
      resolve:{type:"number",min:.55,max:.86,default:.7,doc:"Fracción a la resolución."}};
    const example=Object.fromEntries(Object.entries(specs).map(([k,s])=>[k,s.default]));
    K.register({name:"rough."+name,layer:"main",summary,tags:["tecnología","ia",...tags],
      params,example,create:(ctx,p)=>studio(ctx,p,draw)});
  }
  const heading = title=>field("Titular", title, 46);
  const source = field("Prueba, fuente o simulación", "SIMULACIÓN · MISMA TAREA",44);
  const left = field("Nombre izquierdo","GPT",22), right=field("Nombre derecho","Claude",22);
  register("modelDuel","Dos soluciones a una misma tarea. Expón el criterio, los resultados y el límite, sin inventar un ganador.",
    ["comparación","GPT","Claude","rivalidad"], {
      title:heading("¿Quién resuelve el doble cobro?"), source,left,right,
      test:field("Caso compartido","PULSAR DOS VECES",27),
      first:field("Resultado izquierdo","Revisa el pedido"), second:field("Resultado derecho","Verifica el pago"),
      takeaway:field("Conclusión comprobada","Hay que probar las dos rutas",46),
      focus:choice("Resultado que se destaca",["both","left","right"])
    },({v,w,I,A,B,D,M,paint,text,rect,line,dot,header,underline},p,q)=>{
      header(p.title,p.source,q);
      const bw=v?882:680,bh=v?358:325, top=v?410:285;
      paint(w/2,v?319:217,spring(q,.035,.14),()=>{
        line([[-w*.42,0],[w*.42,0]],M,2);
        rect(-254,-37,508,74,A,null,6);
        text(p.test,0,1,33,474,B,"center",family);
      },-.017);
      for (const i of [0,1]) {
        const x=v?w/2:i?1174:426, y=top+(v?i*401:0);
        const show=spring(q,.09+i*.055,.23+i*.055), active=p.focus==="both"||p.focus===(i?"right":"left");
        const progress=spring(q,.25+i*.14,.56+i*.14);
        paint(x,y+40*(1-show),show,()=>{
          rect(-bw/2,0,bw,bh,D,active&&q>.65?A:M,17,3);
          for(let j=0;j<3;j++) dot(-bw/2+30+j*22,27,6,j===0?A:M);
          text(i?"02":"01",bw/2-26,31,25,90,M,"right",family);
          text(i?p.right:p.left,0,bh*.34,v?75:68,bw-48,I);
          const label=i?p.second:p.first;
          text(label.slice(0,Math.ceil(progress*label.length)),0,bh*.64,v?42:39,bw-52,A,"center",family,650);
          for(let j=0;j<32;j++)
            rect(-bw*.44+j*bw*.0277,bh*.86,bw*.021,12,j<progress*32?A:B);
        });
      }
      const y=v?1260:700;
      paint(w/2,y,spring(q,.64,.76),()=>{
        text(p.takeaway,0,0,v?51:53,w*.87,I,"center",pen,700);
        underline(-220,46,440,spring(q,.72,.94));
      },-.014);
    });

  register("agentRun","Una instrucción atraviesa cuatro herramientas. Muestra dónde se detiene para pedir permiso.",
    ["agentes","automatización","app"],{
      title:heading("Del pedido a la tienda"), source,
      request:field("Instrucción","Arma mi tienda de café",40),
      plan:field("Plan","Lee el catálogo",22), build:field("Trabajo","Arma la tienda",22),
      test:field("Prueba","Prueba el pago",22), result:field("Salida","Pide permiso",22),
      status:choice("Final",["review","done","blocked"])
    },({v,w,I,A,B,D,M,paint,text,rect,line,dot,ring,header},p,q)=>{
      header(p.title,p.source,q);
      const pos=v?[[244,534],[750,534],[750,983],[244,983]]:[[230,461],[610,461],[990,461],[1370,461]];
      const y=v?330:251;
      paint(w/2,y,spring(q,.02,.11),()=>{
        rect(-w*.43,-45,w*.86,90,D,M,15);
        text("›",-w*.395,0,63,65,A);
        text(p.request,0,0,42,w*.71,I,"center",family,600);
      });
      pos.forEach(([x,y],i)=>{
        const u=spring(q,.07+.213*i,.225+.213*i), a=pos[i-1];
        if(a){
          const path=[[a[0],a[1]],[x,y]];
          line(path,M,2);line(path,A,5,u);
          dot(a[0]+(x-a[0])*u,a[1]+(y-a[1])*u,10);
        }
      });
      pos.forEach(([x,y],i)=>{
        const u=spring(q,.07+.213*i,.225+.213*i),color=u>.8?A:I;
        paint(x,y,.4+.6*spring(q,.04+.208*i,.14+.208*i),()=>{
          dot(0,0,102,B);ring(0,0,94,M,2);ring(0,0,94,A,6,u);
          if(i===0){
            rect(-39,-49,78,99,D,color,6,4);
            for(let j=0;j<4;j++) line([[-24,-27+j*18],[j===3?6:22,-27+j*18]],color,5);
          } else if(i===1){
            text("{ }",0,0,71,132,color,"center",family);
            line([[-10,40],[11,-40]],color,5,u);
          } else if(i===2){
            ring(-9,-9,35,color,6);
            line([[17,17],[48,48]],color,10);
            line([[-25,-10],[-13,2],[9,-22]],color,4,u);
          } else if(p.status==="done") line([[-46,1],[-10,35],[49,-36]],A,11,u);
          else if(p.status==="blocked") {ring(0,0,46,A,6);line([[-33,-33],[33,33]],A,6);}
          else {rect(-38,-12,76,61,D,color,8,6); ring(0,-12,28,color,6,.5,Math.PI);dot(0,13,7);}
          rect(-164,133,328,81,B);
          text([p.plan,p.build,p.test,p.result][i],0,174,v?39:34,v?385:325,I);
        });
      });
      const yy=v?1286:737;
      line([[w*.06,yy],[w*.94,yy]],M,2);line([[w*.06,yy],[w*.94,yy]],A,6,q);
    });

  register("evalLoop","Un cambio vuelve a pruebas independientes. Distingue una nueva respuesta de actualizar los pesos.",
    ["mejora","evaluación","entrenamiento"],{
      title:heading("¿Qué está mejorando de verdad?"), source,
      change:field("Qué cambia","Nuevo código",26), test:field("Prueba independiente","Pedido repetido",26),
      gate:field("Responsable de aprobar","Revisión humana",26), outcome:field("Qué se conserva","Se conserva el original",36),
      decision:choice("Resultado",["reject","accept"])
    },({v,w,c,I,A,B,D,M,paint,text,rect,line,ring,dot,header,chip},p,q)=>{
      header(p.title,p.source,q);
      const cx=w/2,cy=v?761:454,rx=v?362:548,ry=v?370:213;
      const pt=a=>[cx+rx*Math.cos(a),cy+ry*Math.sin(a)];
      const track=Array.from({length:121},(_,i)=>pt(Math.PI+TAU*i/120));
      line(track,M,3);line(track,A,7,spring(q,.06,.86));
      for(let i=0;i<60;i++)dot(...pt(Math.PI+TAU*i/60),i%5===0?6:3,I);
      const t=Math.PI+TAU*spring(q,.06,.86);
      dot(...pt(t),16); ring(...pt(t),24,A,3);
      chip(cx,cy,v?150:126,spring(q,.08,.64));
      [[Math.PI,p.change],[Math.PI*1.5,p.test],[TAU,p.gate]].forEach(([a,label],i)=>{
        let [x,y]=pt(a);
        if(v&&i!==1)y-=188;
        if(v)x=Math.min(745,Math.max(255,x));
        paint(x,y,1,()=>{
          const size=v?405:410;
          rect(-size/2,-44,size,88,D,i===2&&q>.59?A:I,13,3);
          text(label,0,0,v?41:38,size-25,q>.04+i*.22?I:M);
        },(i-1)*.035);
      });
      const u=spring(q,.59,.745);
      paint(cx,cy+ry,u,()=>{
        const width=v?844:804;
        rect(-width/2,-53,width,106,A,null,8);
        const x=-width/2+53;
        if(p.decision==="accept") {
          line([[x-17,0],[x-4,14],[x+20,-16]],B,9);
        } else {
          line([[x-14,-14],[x+14,14]],B,9);
          line([[x-14,14],[x+14,-14]],B,9);
        }
        text(p.outcome,36,0,45,width-124,B);
      },-.021);
    });

  register("contextLens","La lupa recorre documentos y selecciona la evidencia que condiciona una respuesta.",
    ["contexto","datos","evidencia"],{
      title:heading("¿Dónde quedó el segundo pago?"), source,
      query:field("Pregunta de búsqueda","Buscar duplicados",30), file:field("Documento","Pedidos de ayer",26),
      excerpt:field("Dato que se recupera","ID 041 · dos cargos",36), answer:field("Conclusión","Un pedido, dos cobros",38)
    },({v,w,c,I,A,B,D,M,paint,text,rect,line,ring,dot,header},p,q)=>{
      header(p.title,p.source,q);
      const x=v?500:404,y=v?565:466,ww=v?730:600,hh=v?512:459;
      paint(x,y,spring(q,0,.09),()=>{
        for(const i of [2,1,0]) paint(0,0,1,()=>{
          rect(-ww/2,-hh/2,ww,hh,i?D:I,M,12);
        },i*-.045);
        text(p.file,-ww*.42,-hh*.36,41,ww*.84,B,"left");
        for(let j=0;j<7;j++)rect(-ww*.42,-hh*.22+j*hh*.09,ww*(j%3===2?.53:.8),12,M);
        rect(-ww*.44,hh*.085,ww*.88,hh*.15,A);
        text(p.excerpt,0,hh*.16,v?37:32,ww*.84,B,"center",family);
        const scan=spring(q,.05,.51);
        paint(ww*(-.32+.58*scan),hh*(-.23+.39*scan),1-spring(q,.5,.67),()=>{
          line([[69,68],[141,142]],B,34);line([[69,68],[141,142]],A,18);
          ring(0,0,95,B,17);ring(0,0,95,A,7);
        });
      });
      const cx=v?500:1150,cy=v?1062:414;
      text(p.query,cx,cy-81,43,v?880:690,A,"center",family);
      line([[cx-292,cy-21],[cx+292,cy-21]],M);
      const progress=spring(q,.45,.78);
      text(p.answer.slice(0,Math.ceil(progress*p.answer.length)),cx,cy+70,64,v?879:734);
      const r=spring(q,.7,.97);
      line([[cx-213,cy+144],[cx+88,cy+127],[cx+236,cy+137]],A,6,r);
    });

  register("computeBudget","Dos mediciones comparables en la misma escala desde cero. Fuente, unidades y conclusión visibles.",
    ["coste","benchmark","comparación","GPT","Claude"],{
      title:heading("¿Cuánto cuesta cada intento?"),source,left,right,
      a:value("Medición izquierda",3), b:value("Medición derecha",12),
      unit:field("Unidad común","USD",12),note:field("Interpretación","El costo depende de la tarea",47)
    },({v,w,I,A,B,D,M,paint,text,rect,line,dot,header,underline},p,q)=>{
      header(p.title,p.source,q);
      const start=v?68:422, width=v?862:1088;
      for(let j=0;j<=10;j++) {
        const x=start+width*j/10;
        paint(x,0,.28,()=>line([[0,v?380:229],[0,v?1065:600]],M,2));
      }
      [p.a,p.b].forEach((n,i)=>{
        const y=v?481+416*i:312+189*i, col=i?I:A;
        const u=spring(q,.06+.2*i,.48+.2*i);
        const extent=width*n/Math.max(1e-9,p.a,p.b)*u;
        text(i?p.right:p.left,v?start:74,v?y-114:y,49,v?812:308,col,"left");
        rect(start,y-42,width,84,D,M,8);
        if(extent>0){
          rect(start,y-42,extent,84,col,null,6);
          for(let j=13;j<extent-40;j+=29)line([[start+j,y+37],[start+j+33,y-37]],B+"50",3);
        }
        text(fmt.format(n)+" "+p.unit,start+width,y+83,41,755,col,"right",family);
      });
      paint(w/2,v?1186:695,spring(q,.6,.72),()=>{
        text(p.note,0,0,56,w*.87,I,"center",pen,700);
        underline(-250,50,500,spring(q,.72,.93));
      },-.013);
    });

  register("decision","Dos opciones nacen de la última demostración. Deja espacio superior para common.question en y=0.24.",
    ["pregunta","decisión","cierre"],{
      first:field("Alternativa A","Publicar ahora",25),second:field("Alternativa B","Revisar el cobro",25),
      subject:field("Objeto de la elección","Tienda en línea",35)
    },({v,w,I,A,B,D,M,text,paint,rect,line,dot,ring,underline},p,q)=>{
      const y=v?657:360;
      text(p.subject,w/2,y,44,w*.85,I,"center",pen,700);
      const pos=v?[[500,889],[500,1172]]:[[423,585],[1177,585]];
      for(const [i,[x,cy]] of pos.entries()) {
        const progress=spring(q,.035+i*.12,.265+i*.12),bw=v?800:662;
        const a=v?55:w/2;
        line(v ? [[w/2,y+42],[a,y+87],[a,cy],[104,cy]] : [[w/2,y+42],[a,y+87],[x,y+87],[x,cy-86]],M,3,progress);
        paint(x,cy+34*(1-progress),progress,()=>{
          rect(-bw/2,-88,bw,176,D,I,18,3);
          dot(-bw/2+84,0,51,A);
          text(i?"B":"A",-bw/2+84,0,57,84,B);
          text(i?p.second:p.first,59,0,46,bw-195);
          underline(-bw/2+169,51,(bw-200)*.7,spring(q,.38+.14*i,.67+.14*i));
        },i?.018:-.018);
      }
    });
})();
