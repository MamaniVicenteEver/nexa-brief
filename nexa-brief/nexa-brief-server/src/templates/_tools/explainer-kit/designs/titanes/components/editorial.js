(function () {
  "use strict";

  const K = window.Kit;
  const T = K.titanes;
  const D = T.data;
  const root = new URL("../samples/editorial/", document.currentScript.src).href;
  const layerRoot = new URL("../../../capas/assets/", document.currentScript.src).href;
  const locales = ["es-419", "en-US", "pt-BR"];
  const words = {
    "es-419": { yes:"A FAVOR", no:"EN CONTRA", abstain:"ABSTENCIONES", majority:"UMBRAL", passed:"APROBADA",
      rejected:"RECHAZADA", counting:"EN RECUENTO", ownership:"CAPITAL", votes:"VOTOS", total:"DISPONIBLE",
      remains:"SALDO", unpaid:"SIN CUBRIR", opening:"APERTURA", end:"RESULTADO", issue:"PUNTO DE QUIEBRE",
      said:"DECLARACIÓN", observed:"RESULTADO", event:"HECHO", evidence:"EVIDENCIA", focus:"EN FOCO",
      invalid:"DATOS INCOMPLETOS", photo:"FOTO", minutes:"ACTA", record:"REGISTRO", route:"FLUJO" },
    "en-US": { yes:"FOR", no:"AGAINST", abstain:"ABSTENTIONS", majority:"THRESHOLD", passed:"PASSED",
      rejected:"FAILED", counting:"COUNTING", ownership:"EQUITY", votes:"VOTES", total:"AVAILABLE",
      remains:"BALANCE", unpaid:"UNCOVERED", opening:"OPENING", end:"OUTCOME", issue:"BREAKING POINT",
      said:"STATEMENT", observed:"OUTCOME", event:"EVENT", evidence:"EVIDENCE", focus:"IN FOCUS",
      invalid:"INCOMPLETE DATA", photo:"PHOTO", minutes:"MINUTES", record:"RECORD", route:"FLOW" },
    "pt-BR": { yes:"A FAVOR", no:"CONTRA", abstain:"ABSTENÇÕES", majority:"LIMIAR", passed:"APROVADA",
      rejected:"REJEITADA", counting:"EM CONTAGEM", ownership:"CAPITAL", votes:"VOTOS", total:"DISPONÍVEL",
      remains:"SALDO", unpaid:"SEM COBERTURA", opening:"ABERTURA", end:"RESULTADO", issue:"PONTO DE RUPTURA",
      said:"DECLARAÇÃO", observed:"RESULTADO", event:"FATO", evidence:"EVIDÊNCIA", focus:"EM FOCO",
      invalid:"DADOS INCOMPLETOS", photo:"FOTO", minutes:"ATA", record:"REGISTRO", route:"FLUXO" },
  };
  const fonts = { title:"Anton, Inter, sans-serif", body:"Inter, sans-serif" };
  const press = {
    room: root + "pressroom.webp", podium: root + "lectern.webp",
    microphones: root + "microphones.webp", camera: root + "camera.webp",
    governor: layerRoot + "titanes-central-bank-governor/announces-rates.webp",
    reporter: layerRoot + "titanes-investigative-reporter/raises-microphone.webp",
    witness: layerRoot + "titanes-internal-whistleblower/reveals-envelope.webp",
  };
  const finite = Number.isFinite;
  const validText = value => typeof value === "string" && !!value.trim();
  const nonnegative = value => finite(value) && value >= 0;
  const coordinate = value => nonnegative(value) && value <= 1;
  const bounded = (values, min, max, check) => Array.isArray(values) &&
    values.length >= min && values.length <= max && values.every(check);
  const smooth = value => { const x = K.clamp(value); return x * x * (3 - 2 * x); };
  const reveal = (time, index, count) => smooth((time - .11 - index * .56 / Math.max(count,1)) / .17);
  const ink = "#F0ECE2", muted = "#ACB8C9", faint = "#72839A";
  const panel = "#151E2C", edge = "#35465E", dark = "#0B121D", red = "#E48978", teal = "#8FC7CF";

  function box(g, x, y, w, h, color, border = "", radius = 6) {
    g.beginPath();
    g.roundRect(x, y, Math.max(w, .01), Math.max(h, .01), radius);
    g.fillStyle = color;
    g.fill();
    if (border) {
      g.strokeStyle = border;
      g.lineWidth = 1.25;
      g.stroke();
    }
  }

  function label(g, value, x, y, w, h, color = ink, options = {}) {
    if (value === undefined || value === "") return;
    D.label(g, String(value), x, y, w, h, color,
      { font: options.font || fonts.body, weight: options.weight || 700, align: options.align || "left" });
  }

  function paragraph(g, value, x, y, width, size, color = muted, lines = 3) {
    if (!value) return;
    g.save();
    g.font = `600 ${size}px ${fonts.body}`;
    const rows = [];
    let row = "";
    for (const word of String(value).split(/\s+/)) {
      const next = row ? row + " " + word : word;
      if (row && g.measureText(next).width > width) {
        rows.push(row);
        row = word;
      } else row = next;
    }
    if (row) rows.push(row);
    const visible = rows.slice(0, lines);
    if (rows.length > lines) visible[lines - 1] += "…";
    visible.forEach((line, i) => label(g,line,x,y+i*size*1.36,width,size,color,{weight:600}));
    g.restore();
  }

  function circle(g, x, y, r, color, border) {
    g.beginPath();
    g.arc(x,y,r,0,Math.PI*2);
    g.fillStyle = color;
    g.fill();
    if (border) {
      g.strokeStyle = border;
      g.lineWidth = 1.6;
      g.stroke();
    }
  }

  function line(g, points, color = edge, thickness = 1.5) {
    if (points.length > 1) D.line(g, points, color, thickness);
  }

  function fade(g, fraction, draw) {
    if (fraction <= 0) return;
    g.save();
    g.globalAlpha *= K.clamp(fraction);
    draw();
    g.restore();
  }

  function format(locale, amount, unit = "") {
    const display = new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }).format(amount);
    return unit === "%" ? display + "%" : [display,unit].filter(Boolean).join(" ");
  }

  function view(ctx, params, progress, draw) {
    const g = ctx.g.main;
    const { W, H, portrait } = ctx.stage;
    const colors = T.palette(ctx, params);
    const accent = colors.rim || colors.accent || "#D9B36B";
    const vw = portrait ? 580 : 1120;
    const vh = portrait ? 1031 : 630;
    const scale = Math.min(W / vw, H / vh);
    const lx = portrait ? 38 : 68;
    const rx = vw - lx;
    const headers = portrait ? 146 : 118;
    const base = portrait ? 822 : 522;
    const locale = locales.includes(params.locale) ? params.locale : locales[0];

    g.save();
    g.fillStyle = dark;
    g.fillRect(0,0,W,H);
    g.translate((W - vw * scale)/2, (H - vh * scale)/2);
    g.scale(scale, scale);

    if (params.press) {
      const background = ctx.img(press.room);
      if (background) K.hook.cover(g,background,0,0,vw,vh,[.5,.5],1.012+progress*.026);
    } else {
      const glow = g.createRadialGradient(vw*.68,vh*.32,0,vw*.68,vh*.32,vw*.82);
      glow.addColorStop(0,"#263750");
      glow.addColorStop(.60,"#121D2E");
      glow.addColorStop(1,dark);
      g.fillStyle = glow;
      g.fillRect(0,0,vw,vh);
      for (let x=lx;x<rx;x+=54) line(g,[[x,headers],[x,base]],"#202C3C",.65);
      for (let y=headers;y<base;y+=54) line(g,[[lx,y],[rx,y]],"#202C3C",.65);
    }
    if (params.press) {
      const shade = g.createLinearGradient(0,0,0,vh);
      shade.addColorStop(0,"#06090FD9");
      shade.addColorStop(.29,"#070C1466");
      shade.addColorStop(.66,"#070C1415");
      shade.addColorStop(1,"#070C14D9");
      g.fillStyle = shade;
      g.fillRect(0,0,vw,vh);
    }
    const headingY = portrait ? 96 : 77;
    label(g,params.kicker || "",lx, portrait ? 40 : 30, rx-lx, 14, accent);
    label(g,String(params.title || "").toUpperCase(),lx,headingY+5,rx-lx,portrait?48:54,ink,
      { font:fonts.title, weight:400 });
    line(g,[[lx,headers-10],[rx,headers-10]],edge);
    draw({g, portrait, vw, vh, x:lx, y:headers+16, w:rx-lx, h:base-headers-16,
      end:base, accent, locale, L:words[locale], progress, ctx});
    if (params.source) label(g,params.source,lx,base+29,rx-lx,portrait?18:15,muted,{weight:500});
    g.restore();
  }

  function invalid(v) {
    box(v.g,v.x,v.y,v.w,95,panel,edge);
    label(v.g,v.L.invalid,v.x+24,v.y+48,v.w-48,26,v.accent);
  }

  function decisiveVote(v,p) {
    const {g,x,y,w,h,portrait,progress,L,accent,locale} = v;
    const votes = [p.yes,p.no,p.abstain];
    const total = votes.reduce((sum,n)=>sum+n,0);
    if (!votes.every(n=>Number.isInteger(n)&&n>=0)||total<1||total>300||
        !Number.isInteger(p.threshold)||p.threshold<1||p.threshold>total) return invalid(v);
    const count = Math.round(total * smooth((progress-.12)/.64));
    const counted = Math.min(p.yes,count);
    const finished = count === total;
    const won = p.yes >= p.threshold;
    const arcW = portrait ? w : w*.62;
    const cx = x + arcW/2;
    const cy = y + h * (portrait?.51:.79);
    const darkSeat = "#243249";
    const rings = Math.ceil(Math.sqrt(total/3));
    const radius = Math.min(arcW*.46,h*(portrait?.45:.74));
    const spacing = radius/(rings+1);
    let seat = 0;
    for (let ring=0;ring<rings&&seat<total;ring++) {
      const distance = radius - (rings-ring-1)*spacing*.76;
      const capacity = Math.ceil(total*(ring+2)/(rings*(rings+3)/2));
      for (let slot=0;slot<capacity&&seat<total;slot++,seat++) {
        const angle = Math.PI + (slot+.5)/capacity*Math.PI;
        const color = seat>=count?darkSeat:seat<p.yes?accent:seat<p.yes+p.no?red:faint;
        circle(g,cx+Math.cos(angle)*distance,cy+Math.sin(angle)*distance,
          Math.max(3,Math.min(12,spacing*.24,distance/capacity)),color);
      }
    }
    const sx = portrait?x:x+w*.67;
    const sy = portrait?y+h*.57:y+h*.085;
    const sw = portrait?w:w*.33;
    box(g,sx,sy,sw,portrait?h*.38:h*.77,panel,edge);
    label(g,finished?(won?L.passed:L.rejected):L.counting,sx+20,sy+35,sw-40,27,finished?(won?accent:red):muted);
    label(g,`${counted} / ${p.threshold}`,sx+20,sy+82,sw-40,43,ink);
    label(g,L.yes+" / "+L.majority,sx+20,sy+110,sw-40,13,muted);
    const starts = [0,p.yes,p.yes+p.no];
    [L.yes,L.no,L.abstain].forEach((name,i)=>{
      const row=sy+143+i*23;
      circle(g,sx+26,row,4,[accent,red,faint][i]);
      label(g,name,sx+39,row,sw*.62,13,muted);
      label(g,format(locale,Math.min(votes[i],Math.max(0,count-starts[i]))),sx+sw-43,row,27,14,ink);
    });
  }

  function controlNetwork(v,p) {
    if (!validText(p.entity)||!bounded(p.owners,1,4,a=>a&&validText(a.label)&&
        nonnegative(a.equity)&&a.equity<=100&&nonnegative(a.votes)&&a.votes<=100)) return invalid(v);
    const {g,x,y,w,h,accent,L,locale,portrait,progress}=v;
    const targetW=portrait?w:w*.34;
    const targetX=x+(w-targetW)/2;
    box(g,targetX,y,targetW,78,panel,accent);
    label(g,p.entity,targetX+20,y+39,targetW-40,30,ink,{font:fonts.title,weight:400});
    const listY=y+(portrait?151:161);
    const cellW=portrait?w:(w-17*(p.owners.length-1))/p.owners.length;
    const cellH=portrait?Math.min(118,(h-151)/p.owners.length-12):155;
    p.owners.forEach((owner,i)=>{
      const cx=portrait?x:x+i*(cellW+17);
      const cy=portrait?listY+i*(cellH+12):listY;
      const f=reveal(progress,i,p.owners.length);
      fade(g,f,()=>{
        const joint=portrait?cx-12:cx+cellW/2;
        line(g,[[targetX+targetW/2,y+78],[targetX+targetW/2,y+110],
          [joint,y+110],[joint,portrait?cy+18:cy]],edge,2);
        if (portrait) line(g,[[joint,cy+18],[cx,cy+18]],edge,2);
        box(g,cx,cy,cellW,cellH,panel,edge);
        label(g,owner.label,cx+16,cy+24,cellW-32,22);
        [[L.ownership,owner.equity,muted],[L.votes,owner.votes,accent]].forEach(([title,value,color],lane)=>{
          const row=cy+54+lane*27;
          label(g,title,cx+16,row,cellW*.3,13,muted);
          box(g,cx+cellW*.34,row-3,cellW*.42,6,"#29374D", "", 2);
          box(g,cx+cellW*.34,row-3,cellW*.42*value/100,6,color,"",2);
          label(g,format(locale,value,"%"),cx+cellW*.81,row,cellW*.16,13,color);
        });
      });
    });
  }

  function recoveryWaterfall(v,p) {
    if (!nonnegative(p.funds)||!bounded(p.claims,1,5,a=>a&&validText(a.label)&&finite(a.amount)&&a.amount>0))
      return invalid(v);
    const {g,x,y,w,h,portrait,L,accent,progress,locale}=v;
    let left=p.funds;
    const rows=p.claims.map(row=>{
      const paid=Math.min(left,row.amount);
      left-=paid;
      return {...row,paid,balance:left};
    });
    const active=Math.max(0,Math.min(rows.length,Math.floor((progress-.13)*rows.length/.67)+1));
    const balance=active?rows[active-1].balance:p.funds;
    const header=portrait?95:65;
    label(g,L.total,x,y+16,w*.43,15,muted);
    label(g,format(locale,p.funds,p.unit),x,y+47,w*.45,35,ink);
    label(g,L.remains,x+w*.55,y+16,w*.45,15,muted);
    label(g,format(locale,balance,p.unit),x+w*.55,y+47,w*.45,35,accent);
    const rowH=Math.min(portrait?112:78,(h-header-9)/rows.length);
    rows.forEach((row,i)=>{
      const yy=y+header+i*rowH;
      box(g,x,yy,w,rowH-8,panel,edge);
      label(g,String(i+1).padStart(2,"0"),x+15,yy+20,w*.07,15,faint);
      label(g,row.label,x+w*.10,yy+20,w*.54,portrait?21:20);
      if (i>=active) return;
      const tone=row.paid>=row.amount?accent:row.paid>0?teal:red;
      const amounts=`${format(locale,row.paid)} / ${format(locale,row.amount,p.unit)}`;
      label(g,amounts,x+w*.66,yy+20,w*.31,portrait?17:19,tone);
      box(g,x+w*.10,yy+rowH*.65,w*.86,8,"#2C3A4D");
      if(row.paid>0) box(g,x+w*.10,yy+rowH*.65,w*.86*row.paid/row.amount,8,tone);
    });
  }

  function cashPressure(v,p) {
    if (!finite(p.opening)||!bounded(p.flows,2,5,a=>a&&validText(a.label)&&finite(a.amount))) return invalid(v);
    const {g,x,y,w,h,L,accent,progress,portrait,locale}=v;
    const balances=[p.opening];
    for (const row of p.flows) balances.push(balances.at(-1)+row.amount);
    if(!balances.every(finite)) return invalid(v);
    let low=Math.min(0,...balances),high=Math.max(0,...balances);
    if(high===low) high=low+1;
    const span=high-low;
    low-=span*.12;
    high+=span*.15;
    const plotX=x+31, plotY=y+61, plotW=w-62, plotH=h*.55;
    const mapY = value => plotY+(high-value)/(high-low)*plotH;
    const zero=mapY(0);
    let current = Math.min(p.flows.length,Math.max(0,Math.floor((progress-.16)*p.flows.length/.61)+1));
    const points=balances.map((balance,i)=>[plotX+plotW*i/(balances.length-1),mapY(balance)]);
    box(g,x,y+47,w,plotH+25,panel,edge);
    g.save();
    g.setLineDash([7,6]);
    line(g,[[plotX,zero],[plotX+plotW,zero]],faint,1.5);
    g.restore();
    label(g,"0",plotX+2,zero-11,29,12,muted);
    line(g,points,edge,2);
    line(g,points.slice(0,current+1),accent,3);
    points.forEach(([px,py],i)=>{
      if(i>current)return;
      const tone=balances[i]<0?red:accent;
      circle(g,px,py,i===current?7:4,tone);
      const align=i===points.length-1?"right":"left";
      label(g,format(locale,balances[i],p.unit),px+(align==="right"?-9:9),py-20,w*.21,17,tone,{align});
    });
    label(g,L.remains,x,y+22,w*.24,17,muted);
    label(g,format(locale,balances[current],p.unit),x+w*.31,y+21,w*.60,34,balances[current]<0?red:accent);
    if(current>0){
      const last=p.flows[current-1], warning=balances[current]<0?L.issue:L.event;
      const yy=plotY+plotH+47;
      box(g,x,yy,w,portrait?100:68,panel,edge);
      label(g,warning,x+16,yy+19,w-32,14,balances[current]<0?red:muted);
      label(g,last.label,x+16,yy+(portrait?61:45),w*.68,25,ink);
      const amount=(last.amount>0?"+":"")+format(locale,last.amount,p.unit);
      label(g,amount,x+w*.68,yy+(portrait?61:45),w*.28,22,last.amount<0?red:teal);
    }
  }

  function contain(g,image,center,y,width,height) {
    if(!image) return;
    const ratio=Math.min(width/image.naturalWidth,height/image.naturalHeight);
    const w=image.naturalWidth*ratio, h=image.naturalHeight*ratio;
    const top=y+height-h;
    g.drawImage(image,center-w/2,top,w,h);
    return top;
  }

  function pressRoom(v,p) {
    const {g,ctx,x,y,w,h,vw,vh,portrait,progress,accent} = v;
    const speaker=ctx.img(press[p.speaker]);
    if(!speaker||![press.podium,press.microphones,press.room,press.camera].every(url=>ctx.img(url))) return invalid(v);
    const live=smooth((progress-.24)/.55);
    const base=portrait?vh*.788:vh*.875;
    const figureH=(portrait?h*.83:h*.94)*(1+live*.05);
    const podiumWidth=w*(portrait?.59:.29)*(1+live*.05);
    contain(g,speaker,vw*.5,base-figureH*1.07,figureH*.94,figureH);
    const podiumTop=contain(g,ctx.img(press.podium),vw*.5,base-figureH*.60,podiumWidth,figureH*.64);
    const microphoneHeight=figureH*.114;
    contain(g,ctx.img(press.microphones),vw*.5,podiumTop-microphoneHeight+3,podiumWidth*.42,microphoneHeight);
    const cameraSize=portrait?w*.46:w*.26;
    contain(g,ctx.img(press.camera),vw*.80+9*live,base-cameraSize*.88,cameraSize,cameraSize);
    const captionH=portrait?88:61;
    if(p.speakerName) {
      const bandY=base-captionH-13;
      box(g,x,bandY,w*(portrait?.78:.49),captionH,"#0B121DEF",edge);
      box(g,x,bandY,4,captionH,accent);
      label(g,p.speakerName,x+16,bandY+captionH*.37,w*(portrait?.68:.44),portrait?22:23);
      label(g,p.role,x+16,bandY+captionH*.74,w*(portrait?.68:.44),15,muted);
    }
  }

  function decisionTimeline(v,p) {
    if (!bounded(p.events,2,4,a=>a&&validText(a.date)&&validText(a.label))) return invalid(v);
    const {g,x,y,w,h,portrait,accent,progress}=v;
    const size=p.events.length;
    if(portrait) {
      line(g,[[x+16,y+17],[x+16,y+h-24]],edge,3);
      const step=h/size;
      p.events.forEach((row,i)=>fade(g,reveal(progress,i,size),()=>{
        const yy=y+step*i+12;
        circle(g,x+16,yy+13,7,accent);
        line(g,[[x+23,yy+13],[x+43,yy+13]],accent,2);
        box(g,x+43,yy,w-43,step-23,panel,edge);
        label(g,row.date,x+60,yy+21,w-77,18,accent);
        label(g,row.label,x+60,yy+56,w-77,25);
        paragraph(g,row.actor,x+60,yy+85,w-84,17,muted,1);
      }));
      return;
    }
    const step=w/size, axis=y+h*.48;
    line(g,[[x,axis],[x+w,axis]],edge,3);
    p.events.forEach((row,i)=>fade(g,reveal(progress,i,size),()=>{
      const cx=x+step*(i+.5), cardX=x+step*i+7, cardW=step-14;
      const top=i%2===0, cy=top?axis-137:axis+27;
      line(g,[[cx,axis],[cx,top?cy+110:cy]],accent,2);
      circle(g,cx,axis,7,accent);
      box(g,cardX,cy,cardW,110,panel,edge);
      label(g,row.date,cardX+14,cy+23,cardW-28,17,accent);
      label(g,row.label,cardX+14,cy+54,cardW-28,23);
      label(g,row.actor,cardX+14,cy+85,cardW-28,14,muted,{weight:500});
    }));
  }

  function statementOutcome(v,p) {
    if(![p.statement,p.outcome,p.attribution,p.evidence].every(validText)) return invalid(v);
    const {g,x,y,w,h,portrait,L,accent,progress}=v;
    const gap=portrait?22:24;
    const width=portrait?w:(w-gap)/2;
    const height=portrait?(h-gap)/2:h;
    const cards=[
      {heading:L.said,text:p.statement,by:p.attribution,color:muted},
      {heading:L.observed,text:p.outcome,by:p.evidence,color:accent},
    ];
    cards.forEach((card,i)=>{
      const xx=portrait?x:x+i*(width+gap);
      const yy=portrait?y+i*(height+gap):y;
      const alpha=i?smooth((progress-.40)/.35):smooth(progress/.18);
      box(g,xx,yy,width,height,panel,edge);
      fade(g,alpha,()=>{
        line(g,[[xx+24,yy+21],[xx+width-24,yy+21]],card.color,2);
        label(g,card.heading,xx+24,yy+51,width-48,18,card.color);
        paragraph(g,card.text,xx+24,yy+111,width-48,portrait?33:36,ink,3);
        label(g,card.by,xx+24,yy+height-27,width-48,18,muted,{weight:500});
      });
    });
  }

  function influenceMap(v,p) {
    const point=value=>Array.isArray(value)&&value.length===2&&value.every(coordinate);
    if(!bounded(p.regions,1,8,a=>a&&bounded(a.outline,3,48,point))||
        !bounded(p.locations,1,8,a=>a&&validText(a.label)&&coordinate(a.x)&&coordinate(a.y))||
        !bounded(p.routes,0,10,a=>a&&Number.isInteger(a.from)&&Number.isInteger(a.to)&&
          a.from!==a.to&&p.locations[a.from]&&p.locations[a.to])) return invalid(v);
    const {g,x,y,w,h,portrait,progress,accent}=v;
    const height=h*(portrait?.77:.87);
    const project=([a,b])=>[x+20+a*(w-40),y+17+b*(height-34)];
    box(g,x,y,w,height,"#0E1724",edge);
    for(let i=1;i<8;i++) line(g,[[x+i*w/8,y],[x+i*w/8,y+height]],"#253448",.8);
    for(let i=1;i<5;i++) line(g,[[x,y+i*height/5],[x+w,y+i*height/5]],"#253448",.8);
    p.regions.forEach((region,i)=>{
      g.beginPath();
      region.outline.map(project).forEach(([xx,yy],j)=>j?g.lineTo(xx,yy):g.moveTo(xx,yy));
      g.closePath();
      g.fillStyle=i%2?"#29384A":"#34465B";
      g.strokeStyle="#6C839D"; g.lineWidth=1.15;
      g.fill();g.stroke();
    });
    p.routes.forEach((route,i)=>{
      const start=p.locations[route.from], end=p.locations[route.to];
      const from=project([start.x,start.y]), to=project([end.x,end.y]);
      const f=reveal(progress,i,p.routes.length);
      const tip=[from[0]+(to[0]-from[0])*f,from[1]+(to[1]-from[1])*f];
      line(g,[from,tip],accent,2.5);
      if(f>.05)circle(g,tip[0],tip[1],3,accent);
    });
    p.locations.forEach((location,i)=>{
      const f=reveal(progress,i,p.locations.length);
      fade(g,f,()=>{
        const [xx,yy]=project([location.x,location.y]);
        const side=location.x>.68?-1:1;
        circle(g,xx,yy,8,dark,accent);circle(g,xx,yy,3.7,accent);
        label(g,location.label,xx+side*13,yy-14,portrait?112:175,portrait?16:22,ink,
          {align:side<0?"right":"left"});
      });
    });
    paragraph(g,p.note,x,y+height+29,w,portrait?21:18,muted,2);
  }

  function evidenceDesk(v,p) {
    if(!bounded(p.items,2,4,a=>a&&validText(a.label)&&["photo","minutes","record"].includes(a.kind)))
      return invalid(v);
    const {g,x,y,w,h,ctx,portrait,L,accent,progress}=v;
    const size=p.items.length, gap=13, focus=Number.isInteger(p.focus)&&p.focus>=0&&p.focus<size?p.focus:size-1;
    const ready=smooth((progress-.65)/.28);
    const cardWidth=portrait?(w-2*gap)/Math.min(3,size):(w-(size-1)*gap)/size;
    const cardHeight=portrait?190:177;
    const visualHeight=cardHeight-70;
    const evidenceImage=p.photo?ctx.img(p.photo):null;
    p.items.forEach((item,i)=>{
      const f=reveal(progress,i,size);
      const columns=portrait?Math.min(3,size):size;
      const xx=x+(i%columns)*(cardWidth+gap), yy=y+Math.floor(i/columns)*(cardHeight+gap);
      fade(g,f,()=>{
        box(g,xx,yy,cardWidth,cardHeight,panel,i===focus&&ready>.4?accent:edge);
        label(g,L[item.kind],xx+11,yy+20,cardWidth-22,13,accent);
        if(item.kind==="photo"&&evidenceImage) {
          g.save();
          g.beginPath();g.rect(xx+10,yy+35,cardWidth-20,visualHeight-12);g.clip();
          K.hook.cover(g,evidenceImage,xx+10,yy+35,cardWidth-20,visualHeight-12,[.5,.5],1);
          g.restore();
        } else {
          box(g,xx+11,yy+37,cardWidth-22,visualHeight-10,"#26364A");
          for(let row=0;row<4;row++){
            const ww=(cardWidth-44)*[.82,.63,.91,.47][row];
            box(g,xx+22,yy+52+row*13,ww,4,row===2&&i===focus&&ready>.4?accent:faint);
          }
        }
        label(g,item.label,xx+11,yy+cardHeight-22,cardWidth-22,portrait?16:22);
      });
    });
    const stacked=portrait?Math.ceil(size/Math.min(3,size)):1;
    const by=y+stacked*(cardHeight+gap)+22;
    fade(g,ready,()=>{
      const height=Math.max(142,Math.min(208,h-(by-y)));
      box(g,x,by,w,height,"#202D40",accent);
      label(g,L.focus,x+23,by+29,w-46,15,accent);
      label(g,p.items[focus].label,x+23,by+62,w-46,portrait?26:27);
      paragraph(g,p.items[focus].detail,x+23,by+104,w-46,portrait?22:23,ink,2);
    });
  }

  function impactDistribution(v,p) {
    if(!bounded(p.groups,2,4,a=>a&&validText(a.label)&&validText(a.value)&&validText(a.detail)))return invalid(v);
    const {g,x,y,w,h,portrait,accent,progress}=v;
    const gap=18, width=(w-gap)/2, height=(h-gap)/2;
    p.groups.forEach((group,i)=>{
      const xx=x+(i%2)*(width+gap), yy=y+Math.floor(i/2)*(height+gap);
      const f=reveal(progress,i,p.groups.length);
      fade(g,f,()=>{
        box(g,xx,yy,width,height,panel,edge);
        line(g,[[xx+16,yy+14],[xx+width-16,yy+14]],accent,2);
        label(g,group.label,xx+17,yy+39,width-34,portrait?19:21,muted);
        label(g,group.value,xx+17,yy+height*.43,width-34,portrait?34:42,accent,
          {font:fonts.title,weight:400});
        paragraph(g,group.detail,xx+17,yy+height*.67,width-34,portrait?17:18,ink,3);
      });
    });
  }

  const required = (type, doc, limits = {}) => ({ type, required:true, doc, ...limits });
  const base = {
    title:required("string","Titular de la escena; de dos a siete palabras."),
    kicker:{type:"string",default:"",doc:"Contexto breve sobre el titular."},
    source:{type:"string",default:"",doc:"Referencia breve visible o identificación de ejemplo ficticio."},
    locale:{type:"enum",options:locales,default:"es-419",doc:"Idioma de etiquetas internas y formato numérico. Escribe los textos en este mismo idioma."},
  };
  const unit = {type:"string",default:"",doc:"Unidad de las cantidades. Ejemplos: M USD, %, millones."};
  const demo = data => ({...data,source:"EJEMPLO FICTICIO"});
  const definitions = [
    {
      name:"decisiveVote", label:"Votación decisiva", tags:["votación","poder"],
      summary:"Revela el recuento frente al umbral y señala el resultado. Para consejos, parlamentos y comités.",
      params:{yes:required("number","Votos a favor, enteros.",{min:0,max:300}),
        no:required("number","Votos en contra, enteros.",{min:0,max:300}),
        abstain:{type:"number",default:0,min:0,max:300,doc:"Abstenciones, enteras."},
        threshold:required("number","Umbral de aprobación, entero.",{min:1,max:300})},
      example:demo({title:"Una mayoría mínima",kicker:"VOTACIÓN DECISIVA",yes:9,no:6,abstain:2,threshold:9}),
      draw:decisiveVote,
    },
    {
      name:"controlNetwork",label:"Red de control empresarial",tags:["propiedad","poder"],
      summary:"Compara participación de capital y derechos de voto en la misma entidad.",
      params:{entity:required("string","Nombre de la entidad controlada."),
        owners:required("array","Entre 1 y 4 objetos {label,equity,votes}. equity y votes son porcentajes de 0 a 100.")},
      example:demo({title:"El voto pesa más",kicker:"RED DE CONTROL",entity:"GRUPO VÉRTICE",owners:[
        {label:"Fondo estratégico",equity:25,votes:55},{label:"Familia fundadora",equity:35,votes:30},
        {label:"Capital disperso",equity:40,votes:15}]}),draw:controlNetwork,
    },
    {
      name:"recoveryWaterfall",label:"Cascada de cobro",tags:["reparto","deuda"],
      summary:"Distribuye el efectivo disponible por prioridad de cobro y muestra los reclamos sin cubrir.",
      params:{funds:required("number","Monto total a repartir en la unidad indicada.",{min:0}),
        claims:required("array","Entre 1 y 5 objetos {label,amount}, en estricto orden de prioridad. amount debe ser mayor que cero."),unit},
      example:demo({title:"El dinero se agota",kicker:"CASCADA DE COBRO",funds:72,unit:"M USD",claims:[
        {label:"Deuda garantizada",amount:48},{label:"Sueldos pendientes",amount:12},
        {label:"Proveedores",amount:26},{label:"Accionistas",amount:20}]}),draw:recoveryWaterfall,
    },
    {
      name:"cashPressure",label:"Caja bajo presión",tags:["liquidez","dinero"],
      summary:"Acumula entradas y salidas en orden para señalar el pago que lleva la caja por debajo de cero.",
      params:{opening:required("number","Saldo de apertura."),
        flows:required("array","Entre 2 y 5 objetos {label,amount}. Cobros positivos y pagos negativos, en orden cronológico."),unit},
      example:demo({title:"La caja se rompe",kicker:"LIQUIDEZ",opening:35,unit:"M USD",flows:[
        {label:"Cobranza del mes",amount:14},{label:"Nómina",amount:-20},{label:"Vencimiento de deuda",amount:-42}]}),
      draw:cashPressure,
    },
    {
      name:"pressRoom",label:"Sala de prensa",tags:["poder","escenario"],
      summary:"Declaración institucional con atril, micrófonos y cámara en capas. Para el anuncio público de una decisión.",
      params:{speaker:required("enum","Figura simbólica que ocupa el atril.",{options:["governor","reporter","witness"]}),
        speakerName:{type:"string",default:"",doc:"Nombre del rol o identificación visible de un personaje simbólico."},
        role:{type:"string",default:"",doc:"Contexto breve de la intervención."}},
      example:demo({title:"La decisión se anuncia",kicker:"SALA DE PRENSA",speaker:"governor",speakerName:"Portavoz del consejo",role:"Comunicado extraordinario"}),
      draw:pressRoom,
      prepare:async () => { await D.prepareImages(Object.values(press)); },
    },
    {
      name:"decisionTimeline",label:"Cronología de decisiones",tags:["fechas","decisiones"],
      summary:"Vincula fecha, acción y responsable en una secuencia corta de decisiones verificables.",
      params:{events:required("array","Entre 2 y 4 objetos {date,label,actor}, en orden temporal.")},
      example:demo({title:"Cuatro días decisivos",kicker:"CRONOLOGÍA",events:[
        {date:"02 MAY",label:"Llega el aviso",actor:"Auditoría interna"},
        {date:"03 MAY",label:"Se suspende el pago",actor:"Tesorería"},
        {date:"05 MAY",label:"Votación reservada",actor:"Directorio"},
        {date:"06 MAY",label:"Sale el comunicado",actor:"Portavocía"}]}),
      draw:decisionTimeline,
    },
    {
      name:"statementOutcome",label:"Declaración frente al resultado",tags:["cita","evidencia"],
      summary:"Mantiene una declaración atribuida y revela después el resultado que permite contrastarla.",
      params:{statement:required("string","Cita breve o declaración resumida."),attribution:required("string","Autor y fecha de la declaración."),
        outcome:required("string","Hecho verificable presentado después."),evidence:required("string","Referencia breve del dato o documento posterior.")},
      example:demo({title:"La promesa y el cierre",kicker:"DECLARACIÓN FRENTE AL RESULTADO",
        statement:"«La línea seguirá abierta».",attribution:"Dirección · 3 de mayo",
        outcome:"La producción se detuvo seis semanas después.",evidence:"Acta de operaciones · 14 de junio"}),
      draw:statementOutcome,
    },
    {
      name:"influenceMap",label:"Mapa de influencia",tags:["mapa","infraestructura"],
      summary:"Ubica activos y rutas verificadas con geometría y posiciones aportadas por el episodio.",
      params:{regions:required("array","De 1 a 8 objetos con outline: lista de 3 a 48 puntos [x,y] normalizados. Geometría aportada, sin geocodificación automática."),
        locations:required("array","De 1 a 8 objetos {label,x,y} con coordenadas de 0 a 1."),
        routes:required("array","De 0 a 10 objetos {from,to} con índices dentro de locations, desde cero."),
        note:{type:"string",default:"",doc:"Leyenda, alcance cartográfico o aclaración de un esquema."}},
      example:demo({title:"Cuatro puntos de control",kicker:"MAPA DE INFLUENCIA",
        regions:[{outline:[[.03,.20],[.19,.08],[.36,.18],[.51,.35],[.49,.57],[.38,.74],[.21,.81],[.08,.61]]},
          {outline:[[.54,.13],[.66,.07],[.92,.18],[.99,.36],[.91,.56],[.83,.65],[.62,.57],[.57,.36]]},
          {outline:[[.53,.68],[.68,.61],[.88,.71],[.94,.85],[.74,.93],[.58,.87]]}],
        locations:[{label:"Puerto",x:.18,y:.36},{label:"Planta",x:.42,y:.56},{label:"Terminal",x:.76,y:.34},{label:"Centro de distribución",x:.73,y:.77}],
        routes:[{from:0,to:1},{from:1,to:2},{from:2,to:3}],note:"Esquema de una red logística ficticia"}),
      draw:influenceMap,
    },
    {
      name:"evidenceDesk",label:"Mesa de pruebas",tags:["investigación","archivo"],
      summary:"Incorpora documentos en secuencia y resalta la pieza que conecta la investigación.",
      params:{items:required("array","De 2 a 4 objetos {kind,label,detail}. kind admite photo, minutes o record."),
        focus:{type:"number",min:0,max:3,doc:"Índice desde cero del documento que recibe el foco. Por defecto, el último."},
        photo:{type:"image",doc:"ID opcional de una foto entregada con el episodio; se usa en los espacios photo."}},
      example:demo({title:"El acta cambia el caso",kicker:"MESA DE PRUEBAS",focus:1,
        photo:"/api/v1/explainer/files/_tools/explainer-kit/designs/titanes/samples/editorial/sample-entry.webp",items:[
        {kind:"photo",label:"Acceso al complejo",detail:"Imagen ilustrativa de la entrada."},
        {kind:"minutes",label:"Acta del directorio",detail:"La instrucción de cierre figura antes del anuncio."},
        {kind:"record",label:"Registro de pagos",detail:"La fecha permite cotejar ambos documentos."}]}),
      draw:evidenceDesk,
      prepare:async beats => { await D.prepareImages(beats.map(beat => beat.params?.photo)); },
    },
    {
      name:"impactDistribution",label:"Reparto del costo",tags:["impacto","consecuencias"],
      summary:"Revela el efecto de una misma decisión sobre cada grupo con su métrica y consecuencia.",
      params:{groups:required("array","De 2 a 4 objetos {label,value,detail}. value contiene una métrica breve con su unidad.")},
      example:demo({title:"Quién absorbió el costo",kicker:"REPARTO DEL COSTO",groups:[
        {label:"Trabajadores",value:"120 empleos",detail:"Puestos que desaparecen con el cierre."},
        {label:"Proveedores",value:"26 M USD",detail:"Reclamos comerciales pendientes."},
        {label:"Clientes",value:"6 semanas",detail:"Tiempo de espera por el traslado."},
        {label:"Contribuyentes",value:"18 M USD",detail:"Fondos públicos comprometidos."}]}),
      draw:impactDistribution,
    },
  ];

  for (const entry of definitions) {
    K.register({
      name:"titanes."+entry.name, label:entry.label, layer:"main", opaque:true, post:0,
      tags:["editorial","titanes",...entry.tags], summary:entry.summary,
      params:{...base,...entry.params}, example:entry.example, prepare:entry.prepare,
      create(ctx,params) {
        const p = entry.name==="pressRoom" ? {...params,press:true} : params;
        return { render(t,beat) {
          view(ctx,p,K.clamp(t/Math.max(.1,beat.dur)),value=>entry.draw(value,p));
        } };
      },
    });
  }
})();
