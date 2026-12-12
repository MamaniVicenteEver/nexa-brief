/* proto.js · núcleo COMPARTIDO de los motores prototipo de la casa de pruebas
 * (nodehistory/_mapas = mapas satelitales · nodeaction/_pizarra = pizarra con personaje).
 *
 * Lo que es igual en todos los videos vive acá UNA vez:
 *   - carga: config.json → assets/config.json, escena, letra (Whisper), fuentes, imágenes
 *   - tiempos: número o "@palabra" ("@dos palabras", "#2", ":end", "+0.3")
 *   - reproductor: el tiempo SIEMPRE sale del audio; ▶ si el navegador bloquea el autoplay
 *   - contrato de grabación window.__promo (seek(t) puro → render cuadro a cuadro)
 *   - ventanas de medio sincronizadas con la voz, incluso en capturas congeladas
 *   - subtítulos (grupos de N palabras, estilo y altura por motor/escena)
 *   - INTRO (v1 golpe · v2 pregunta + revelación) y CIERRE de canal con el orden de producción:
 *     gracias → canal → LIKE → flecha → SUSCRÍBETE + campana → apoyo → dirección (sin recuadro).
 *
 * Un motor registra: Proto.run({ name, fonts, theme, async setup(ctx), render(ctx, t), shots?(ctx) }).
 * La escena puede traer: intro {style:"v1"|"v2", …}, outro {…}, captions {…}, end.
 * Determinismo: nada de Math.random/Date/timers; todo sale de t.
 */
// Resolucion de componentes, compartida con las pruebas de Node.
function validateDeclared(components) {
  if (!Array.isArray(components)) { console.warn("[proto] components debe ser un arreglo"); return []; }
  const valid = [], names = new Set();
  const object = v => v !== null && typeof v === "object" && !Array.isArray(v);
  for (const c of components) {
    const paramsValid = c && (c.params === undefined || (object(c.params) && Object.values(c.params).every(p =>
      object(p) && ["string", "number", "boolean"].includes(p.type) &&
      (p.default === undefined || typeof p.default === p.type) &&
      (p.doc === undefined || typeof p.doc === "string") && (p.required === undefined || typeof p.required === "boolean") &&
      (p.options === undefined || (Array.isArray(p.options) && p.options.every(v => typeof v === p.type))) &&
      (p.min === undefined || typeof p.min === "number") && (p.max === undefined || typeof p.max === "number") &&
      (p.min === undefined || p.max === undefined || p.min <= p.max) &&
      (p.default === undefined || ((p.options === undefined || p.options.includes(p.default)) &&
        (p.min === undefined || p.default >= p.min) && (p.max === undefined || p.default <= p.max))))));
    if (!object(c) || typeof c.name !== "string" || !/^[a-z][a-z0-9_-]*\.[A-Za-z0-9]+$/.test(c.name) || names.has(c.name) ||
        typeof c.label !== "string" || c.label.length > 60 || typeof c.summary !== "string" || c.summary.length > 200 ||
        (c.group !== undefined && (typeof c.group !== "string" || !/^[a-z][a-z0-9-]*$/.test(c.group))) ||
        (c.default !== undefined && typeof c.default !== "boolean") || !paramsValid || valid.length >= 16) {
      console.warn("[proto] componente invalido", c); continue;
    }
    names.add(c.name); valid.push(c);
  }
  const groups = new Map();
  for (const c of valid) if (c.group) groups.set(c.group, (groups.get(c.group) || 0) + (c.default === true ? 1 : 0));
  for (const [group, count] of groups) if (count !== 1) console.warn("[proto] grupo sin un unico default", group);
  return valid.filter(c => !c.group || groups.get(c.group) === 1);
}

function parseComponentQuery(search) {
  const qs = search instanceof URLSearchParams ? search : new URLSearchParams(search || "");
  let params = {};
  const raw = qs.get("p");
  if (raw !== null) {
    try {
      if (new TextEncoder().encode(raw).length > 8192) throw new Error("p supera 8 KB");
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("p debe ser un objeto");
      params = parsed;
    } catch (e) { console.warn("[proto] parametros invalidos", e.message); }
  }
  return { components: qs.getAll("c"), explicit: qs.get("cx") === "1", params };
}

function buildSelection(declared, query) {
  query = query || {};
  const active = new Set(), chosen = new Set(), byName = new Map(declared.map(c => [c.name, c]));
  for (const c of declared) if (c.default === true && (c.group || !query.explicit)) active.add(c.name);
  for (const name of query.components || []) {
    const c = byName.get(name);
    if (!c) { console.warn("[proto] componente desconocido", name); continue; }
    if (c.group) {
      if (chosen.has(c.group)) { console.warn("[proto] grupo repetido", c.group); continue; }
      chosen.add(c.group);
      for (const other of declared) if (other.group === c.group) active.delete(other.name);
      active.add(c.name);
    } else if (query.explicit) active.add(c.name);
  }
  const params = {};
  for (const c of declared) {
    const values = {}, supplied = query.params && query.params[c.name];
    for (const [key, spec] of Object.entries(c.params || {})) {
      if (spec.default !== undefined) values[key] = spec.default;
      if (supplied && Object.prototype.hasOwnProperty.call(supplied, key)) values[key] = supplied[key];
    }
    params[c.name] = values;
  }
  return { active: [...active], params };
}

function resolveComponents(scene, declared, selection) {
  if (!Array.isArray(declared) || !declared.length) return scene;
  const active = new Set(selection.active), groups = new Map(), switches = new Map();
  for (const c of declared) {
    const id = c.name.split(".")[1];
    if (c.group) { if (!groups.has(c.group)) groups.set(c.group, null); if (active.has(c.name)) groups.set(c.group, id); }
    else switches.set(id, active.has(c.name));
  }
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  function resolve(value) {
    if (Array.isArray(value)) return value.flatMap(item => {
      if (item && typeof item === "object" && !Array.isArray(item) && own(item, "when")) {
        let matches = true, unknown = false;
        for (const [key, expected] of Object.entries(item.when || {})) {
          if (!groups.has(key) && !switches.has(key)) { console.error("[proto] condicion no declarada", key); unknown = true; continue; }
          const actual = groups.has(key) ? groups.get(key) : switches.get(key);
          if (!(Array.isArray(expected) ? expected.includes(actual) : expected === actual)) matches = false;
        }
        if (!matches && !unknown) return [];
        const { when, ...rest } = item;
        return [resolve(rest)];
      }
      return [resolve(item)];
    });
    if (!value || typeof value !== "object") return value;
    if (own(value, "$by")) {
      const key = value.$by;
      let branch;
      if (groups.has(key)) branch = groups.get(key);
      else if (switches.has(key)) branch = switches.get(key) ? "on" : "off";
      else console.error("[proto] selector no declarado", key);
      if (!own(value, branch)) branch = "default";
      if (!own(value, branch)) { console.error("[proto] falta rama para", key); branch = Object.keys(value).find(k => k !== "$by"); }
      return resolve(value[branch]);
    }
    if (own(value, "$param")) {
      const ref = typeof value.$param === "string" ? value.$param.split(".") : [];
      const name = ref.slice(0, 2).join("."), param = ref.slice(2).join(".");
      const component = declared.find(c => c.name === name && own(c.params || {}, param));
      if (!component) { console.error("[proto] parametro no declarado", value.$param); return undefined; }
      const values = selection.params?.[name];
      return resolve(values && own(values, param) ? values[param] : component.params[param].default);
    }
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, resolve(v)]));
  }
  return resolve(scene);
}

if (typeof window !== "undefined") (() => {
  "use strict";
  const QS = new URLSearchParams(location.search);
  const CONTROLLED = QS.get("controls") === "1";
  const SCRIPT_SRC = document.currentScript && document.currentScript.src;
  const bridgeReady = CONTROLLED && SCRIPT_SRC ? new Promise(resolve => {
    if (window.NexaPlayerBridge) return resolve(true);
    const script = document.createElement("script");
    script.src = new URL("../../_tools/player/bridge.js", SCRIPT_SRC).href;
    script.onload = () => resolve(true);
    script.onerror = () => { console.warn("[proto] no se pudo cargar el puente de controles"); resolve(false); };
    document.head.appendChild(script);
  }) : Promise.resolve(false);

  /* ---------- utilidades ---------- */
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, k) => a + (b - a) * k;
  const ease = k => (k = clamp(k), k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
  const easeOut = k => 1 - Math.pow(1 - clamp(k), 3);
  const back = (k, c = 1.7) => { k = clamp(k); return 1 + (c + 1) * Math.pow(k - 1, 3) + c * Math.pow(k - 1, 2); };
  const norm = s => String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9ñ ]/g, "").trim();
  const hex = c => { c = String(c).replace("#", ""); if (c.length === 3) c = [...c].map(x => x + x).join(""); return [0, 2, 4].map(i => parseInt(c.slice(i, i + 2), 16)); };
  const rgba = (c, a) => { const [r, g, b] = hex(c); return `rgba(${r},${g},${b},${a})`; };
  const mixW = (c, k) => { const [r, g, b] = hex(c); return `rgb(${[r, g, b].map(v => Math.round(lerp(v, 255, k))).join(",")})`; };
  const U = { clamp, lerp, ease, easeOut, back, norm, hex, rgba, mixW };

  /* ---------- anclas a la voz ---------- */
  function makeTimer(words, tag = "proto") {
    const W = words.map(w => ({ w: norm(w.word), s: w.start, e: w.end }));
    const missing = new Set();
    function T(v, fb = 0) {
      if (v == null) return fb;
      if (typeof v === "number") return v;
      let s = String(v).trim();
      if (!s.startsWith("@")) return isFinite(parseFloat(s)) ? parseFloat(s) : fb;
      s = s.slice(1);
      let off = 0, m = s.match(/([+-]\d+(?:\.\d+)?)$/);
      if (m) { off = parseFloat(m[1]); s = s.slice(0, -m[1].length); }
      let atEnd = false; if (s.endsWith(":end")) { atEnd = true; s = s.slice(0, -4); }
      let nth = 1; m = s.match(/#(\d+)$/); if (m) { nth = +m[1]; s = s.slice(0, -m[0].length); }
      const toks = norm(s).split(/\s+/).filter(Boolean); let hit = 0;
      for (let i = 0; i + toks.length <= W.length; i++)
        if (toks.every((tk, j) => W[i + j].w === tk) && ++hit === nth) return (atEnd ? W[i + toks.length - 1].e : W[i].s) + off;
      if (!missing.has(v)) { missing.add(v); console.warn(`[${tag}] ancla no encontrada:`, v); }
      return fb;
    }
    T.missing = missing;
    return T;
  }

  /* ---------- subtítulos ---------- */
  function buildCaptions(words, end, cfg) {
    const max = cfg.maxWords || 4, gap = cfg.gap ?? 0.45, caps = [];
    let cur = [];
    const flush = () => { if (cur.length) caps.push({ t0: cur[0].start, t1: cur[cur.length - 1].end, text: cur.map(w => w.word.trim()).join(" ").replace(/[.,;:¿?¡!]+$/g, "") }); cur = []; };
    for (const w of words) {
      if (w.start > end) break;
      if (cur.length && (cur.length >= max || w.start - cur[cur.length - 1].end > gap)) flush();
      cur.push(w); if (/[.,;:?!]$/.test(w.word.trim())) flush();
    }
    flush();
    caps.forEach((c, i) => { c.t1 = Math.min(i + 1 < caps.length ? caps[i + 1].t0 : c.t1 + 0.6, c.t1 + 0.6); });
    return caps;
  }
  function drawCaption(g, st, caps, t, cfg) {
    if (cfg.enabled === false) return;
    const c = caps.find(c => t >= c.t0 && t < c.t1); if (!c) return;
    const land = st.W > st.H;
    const reduction = clamp(cfg.reductionPercent ?? 0, 0, 95);
    let size = (cfg.size || 34) * (1 - reduction / 100) * st.U * (land ? 1.1 : 1);
    const y = st.H * (land ? cfg.yLandscape ?? 0.915 : cfg.y ?? 0.885) + (land ? cfg.yOffsetLandscape ?? 0 : 0) * st.U;
    const text = cfg.upper === false ? c.text : c.text.toUpperCase(), k = back((t - c.t0) / 0.18);
    g.save(); g.font = `${cfg.weight || 800} ${size}px ${cfg.font || "Montserrat, sans-serif"}`; g.textAlign = "center"; g.textBaseline = "middle";
    // Opt-in only: keep long phrases inside the safe area, including the small
    // overshoot of the entrance animation. Other Proto themes are unchanged.
    if (Number.isFinite(cfg.fitWidth) && cfg.fitWidth > 0) {
      const width = g.measureText(text).width;
      const available = st.W * clamp(cfg.fitWidth, 0.1, 1) / 1.03;
      if (width > available) {
        size *= available / width;
        g.font = `${cfg.weight || 800} ${size}px ${cfg.font || "Montserrat, sans-serif"}`;
      }
    }
    g.translate(st.W / 2, y); g.scale(lerp(0.85, 1, k), lerp(0.85, 1, k));
    if (cfg.stroke !== false) { g.lineJoin = "round"; g.lineWidth = size * 0.22; g.strokeStyle = cfg.strokeColor || "#000"; g.strokeText(text, 0, 0); }
    g.fillStyle = cfg.color || "#ffd21a"; g.fillText(text, 0, 0); g.restore();
  }

  /* ---------- INTRO y CIERRE (estándar de producción, dibujado por tema) ---------- */
  // palabras con acento '^x^' por renglón
  function hookWords(text) {
    return String(text || "").split("\n").map(line => {
      const out = []; line.split("^").forEach((seg, k) => seg.split(/\s+/).filter(Boolean).forEach(w => out.push({ w, acc: k % 2 === 1 }))); return out;
    });
  }
  function fitFont(g, lines, font, maxW, maxH) {
    let s = maxH;
    for (const L of lines) { g.font = `${font.replace("$", 100)}`; const w = g.measureText(L.map(x => x.w).join(" ")).width; s = Math.min(s, (maxW / w) * 100); }
    return s;
  }
  function drawIntro(g, st, I, t, th) {
    const dur = I.dur ?? 5, lt = t; if (lt > dur + 0.4) return;
    const word = (s, x, y, sz, c, ce) => th.word(g, s, x === -1 ? st.W / 2 : x, y, sz, c, ce);
    const out = 1 - clamp((lt - dur) / 0.4), W = st.W, H = st.H, port = H > W;
    g.save(); g.globalAlpha = out;
    if (I.dim ?? th.introDim) { g.fillStyle = `rgba(0,0,0,${(I.dim ?? th.introDim) * clamp(lt / 0.5)})`; g.fillRect(0, 0, W, H); }
    const heavy = th.heavy || "900 $px Montserrat", ink = th.introInk || "#fff", acc = th.accent || "#ffd21a";
    if (I.kicker) { // rótulo chico arriba
      const ks = 26 * st.U, k = easeOut((lt - 0.15) / 0.4);
      g.globalAlpha = out * k; g.font = (th.kickerFont || "800 $px Montserrat").replace("$", ks); g.textAlign = "center"; g.textBaseline = "middle";
      const tw = g.measureText(I.kicker.toUpperCase()).width + ks * 1.2;
      g.fillStyle = th.kickerBg || "rgba(0,0,0,.85)"; g.fillRect(W / 2 - tw / 2, H * (port ? 0.3 : 0.24) - ks * 0.8, tw, ks * 1.6);
      g.fillStyle = th.kickerInk || "#fff"; g.fillText(I.kicker.toUpperCase(), W / 2, H * (port ? 0.3 : 0.24));
      g.globalAlpha = out;
    }
    if ((I.style || "v1") === "v1") { // GOLPE: el titular entra palabra por palabra con sacudida
      const lines = hookWords(String(I.text || "").toUpperCase()), at0 = I.wordAt ?? 0.45, stg = I.stagger ?? 0.28;
      const fs = fitFont(g, lines, heavy, W * (port ? 0.88 : 0.76), H * (port ? 0.11 : 0.17));
      let n = 0, sx = 0, sy = 0; const hits = [];
      lines.forEach(L => L.forEach(w => { w.at = at0 + n++ * stg; hits.push(w.at); }));
      for (const h of hits) { const d = lt - h; if (d >= 0 && d < 0.3) { const a = (1 - d / 0.3) * 9 * st.U; sx += Math.sin(d * 71) * a; sy += Math.cos(d * 53) * a * 0.7; } }
      g.translate(sx, sy); g.font = heavy.replace("$", fs); g.textBaseline = "middle"; g.textAlign = "left";
      const y0 = H * (port ? 0.45 : 0.47) - ((lines.length - 1) * fs * 1.02) / 2;
      lines.forEach((L, li) => {
        const sp = g.measureText(" ").width, ws = L.map(w => g.measureText(w.w).width), tot = ws.reduce((a, b) => a + b, 0) + sp * (L.length - 1);
        let x = W / 2 - tot / 2;
        L.forEach((w, i) => {
          const k = (lt - w.at) / 0.22;
          if (k >= 0) {
            const sc = lerp(1.7, 1, back(k, 2.2)); g.save(); g.translate(x + ws[i] / 2, y0 + li * fs * 1.02); g.scale(sc, sc);
            g.globalAlpha = out * clamp(k * 3); word(w.w, -ws[i] / 2, 0, fs, w.acc ? acc : ink); g.restore();
          }
          x += ws[i] + sp;
        });
      });
      if (I.sub) { const ss = 30 * st.U, k = easeOut((lt - (at0 + n * stg + 0.2)) / 0.5); g.globalAlpha = out * k; g.font = (th.subFont || "800 $px Montserrat").replace("$", ss); g.textAlign = "center"; word(I.sub, -1, y0 + lines.length * fs * 1.02 + ss * 0.6, ss, th.subInk || ink, true); }
    } else { // v2 PREGUNTA + REVELACIÓN
      const q = String(I.question || I.text || ""), rev = I.revealAt ?? dur * 0.55, qs = (port ? 54 : 62) * st.U;
      g.font = heavy.replace("$", qs); g.textAlign = "center"; g.textBaseline = "middle";
      const nCh = Math.floor(clamp((lt - 0.3) / Math.max(0.6, rev - 0.6)) * q.length);
      const qa = rev < lt ? 1 - clamp((lt - rev) / 0.35) * 0.55 : 1;
      g.globalAlpha = out * qa; wrapCenter(g, q.slice(0, nCh), W / 2, H * (port ? 0.38 : 0.36), W * (port ? 0.86 : 0.7), qs * 1.12, (s, x, y) => word(s, x, y, qs, ink, true));
      if (lt >= rev && I.answer) {
        const as = (port ? 104 : 130) * st.U, k = (lt - rev) / 0.3, sc = lerp(1.6, 1, back(k, 2.2));
        g.save(); g.globalAlpha = out * clamp(k * 3); g.translate(W / 2, H * (port ? 0.56 : 0.6)); g.scale(sc, sc);
        g.font = heavy.replace("$", as); g.textAlign = "center"; word(String(I.answer).toUpperCase(), 0, 0, as, acc, true); g.restore();
      }
    }
    g.restore();
  }
  function wrapCenter(g, text, cx, cy, maxW, lh, draw) {
    const words = text.split(" "), lines = [""];
    for (const w of words) { const tr = lines[lines.length - 1] ? lines[lines.length - 1] + " " + w : w; if (g.measureText(tr).width > maxW && lines[lines.length - 1]) lines.push(w); else lines[lines.length - 1] = tr; }
    lines.forEach((l, i) => draw(l, cx, cy + (i - (lines.length - 1) / 2) * lh));
  }
  function outroTimes(O, dur) { // mismo contrato que designs/common/hook.js (se comprime si dura poco)
    const sc = Math.min(1, Math.max(0.3, (dur - 0.35) / 4.65));
    const likeAt = (O.likeAt ?? 1) * sc, subAt = Math.max((O.subscribeAt ?? 2.5) * sc, likeAt + 0.25);
    const bellAt = Math.max((O.bellAt ?? 3.25) * sc, subAt + 0.3), supAt = Math.max((O.supportAt ?? 3.65) * sc, bellAt + 0.25);
    return { likeAt, subAt, bellAt, supAt };
  }
  function thumb(g, x, y, s, col) { // pulgar arriba de línea
    g.save(); g.translate(x, y); g.lineJoin = "round"; g.lineWidth = s * 0.08; g.strokeStyle = col; g.fillStyle = "transparent";
    g.beginPath(); g.rect(-s * 0.5, -s * 0.05, s * 0.22, s * 0.5); g.stroke();
    g.beginPath(); g.moveTo(-s * 0.22, -s * 0.02); g.lineTo(-s * 0.05, -s * 0.42); g.quadraticCurveTo(s * 0.08, -s * 0.55, s * 0.06, -s * 0.2);
    g.lineTo(s * 0.42, -s * 0.2); g.quadraticCurveTo(s * 0.55, -s * 0.15, s * 0.45, s * 0.02); g.lineTo(s * 0.36, s * 0.42); g.lineTo(-s * 0.22, s * 0.45); g.closePath(); g.stroke();
    g.restore();
  }
  function bell(g, x, y, s, col, t) {
    g.save(); g.translate(x, y); g.rotate(Math.sin(t * 18) * 0.25 * Math.max(0, 1 - t)); g.fillStyle = col;
    g.beginPath(); g.moveTo(-s * 0.4, s * 0.3); g.quadraticCurveTo(-s * 0.35, -s * 0.45, 0, -s * 0.45); g.quadraticCurveTo(s * 0.35, -s * 0.45, s * 0.4, s * 0.3); g.closePath(); g.fill();
    g.fillRect(-s * 0.48, s * 0.28, s * 0.96, s * 0.1); g.beginPath(); g.arc(0, s * 0.48, s * 0.1, 0, Math.PI * 2); g.fill(); g.restore();
  }
  function drawOutro(g, st, O, t0, dur, t, th) {
    const lt = t - t0; if (lt < 0) return;
    const word = (s, x, y, sz, c, ce) => th.word(g, s, x === -1 ? st.W / 2 : x, y, sz, c, ce);
    const W = st.W, H = st.H, port = H > W, u = st.U * (port ? 1.3 : 1), k0 = clamp(lt / 0.5);
    const T = outroTimes(O, dur), ink = th.outroInk || "#fff", acc = th.accent || "#ffd21a";
    g.save();
    if (th.outroBg) th.outroBg(g, st, k0); else { g.fillStyle = `rgba(0,0,0,${0.86 * k0})`; g.fillRect(0, 0, W, H); }
    const cy = H * (port ? 0.42 : 0.4), heavy = th.heavy || "900 $px Montserrat";
    g.textAlign = "center"; g.textBaseline = "middle";
    // gracias
    g.globalAlpha = easeOut(lt / 0.4); g.font = (th.kickerFont || "800 $px " + (th.ui || "Montserrat")).replace("$", 28 * u); word((O.thanks || "GRACIAS POR VER"), -1, cy - 120 * u, 28 * u, ink, true);
    // canal (grande)
    const cs = (port ? 92 : 110) * u, kc = (lt - 0.25) / 0.35;
    if (kc > 0) { g.save(); g.globalAlpha = clamp(kc * 3); g.translate(W / 2, cy - 30 * u); const sc = lerp(1.4, 1, back(kc, 2)); g.scale(sc, sc); g.font = heavy.replace("$", cs); word(O.channel || "NODEHISTORY", 0, 0, cs, ink, true); g.restore(); }
    // LIKE → flecha → SUSCRÍBETE + campana
    const rowY = cy + 90 * u, likeX = W / 2 - (port ? 190 : 230) * u, subX = W / 2 + (port ? 60 : 80) * u;
    if (lt > T.likeAt) { const k = back((lt - T.likeAt) / 0.3, 2.4); g.save(); g.translate(likeX, rowY); g.scale(k, k); thumb(g, 0, 0, 64 * u, ink); g.font = `800 ${22 * u}px ${th.ui || "Montserrat"}`; g.fillStyle = ink; g.fillText("LIKE", 0, 52 * u); g.restore(); }
    if (O.arrow !== false && lt > T.likeAt + 0.2) {
      const k = easeOut((lt - T.likeAt - 0.2) / Math.max(0.2, T.subAt - T.likeAt - 0.2)), x0 = likeX + 50 * u, x1 = subX - 120 * u;
      g.strokeStyle = acc; g.lineWidth = 5 * u; g.lineCap = "round"; g.beginPath(); g.moveTo(x0, rowY); g.lineTo(lerp(x0, x1, k), rowY); g.stroke();
      if (k > 0.95) { g.beginPath(); g.moveTo(x1 - 14 * u, rowY - 12 * u); g.lineTo(x1, rowY); g.lineTo(x1 - 14 * u, rowY + 12 * u); g.stroke(); }
    }
    if (lt > T.subAt) {
      const k = back((lt - T.subAt) / 0.3, 2.2), bw = 220 * u, bh = 64 * u;
      g.save(); g.translate(subX, rowY); g.scale(k, k);
      g.fillStyle = th.ctaBg || "#e01b24"; g.beginPath(); g.roundRect(-bw / 2 + 30 * u, -bh / 2, bw, bh, 12 * u); g.fill();
      g.fillStyle = "#fff"; g.font = `900 ${26 * u}px ${th.ui || "Montserrat"}`; g.fillText(O.cta || "SUSCRÍBETE", 30 * u, 2 * u); g.restore();
    }
    if (lt > T.bellAt) bell(g, subX + 190 * u, rowY, 46 * u, ink, lt - T.bellAt);
    // apoyo + dirección
    if (lt > T.supAt) {
      const k = easeOut((lt - T.supAt) / 0.4); g.globalAlpha = k;
      g.font = `700 ${24 * u}px ${th.ui || "Montserrat"}`; word(O.support || "Apoya el canal y comparte el video.", -1, rowY + 110 * u, 24 * u, ink, true);
      g.font = `800 ${22 * u}px ${th.ui || "Montserrat"}`; word(O.handle || "", -1, rowY + 150 * u, 22 * u, acc, true);
    }
    g.restore();
  }

  /* ---------- arranque ---------- */
  async function getJSON(urls) {
    for (const u of urls) { try { const r = await fetch(u); if (r.ok) return await r.json(); } catch (e) { /* siguiente */ } }
    return null;
  }
  const imgCache = new Map();
  function loadImg(src) {
    if (imgCache.has(src)) return imgCache.get(src);
    const p = new Promise(r => { const im = new Image(); im.onload = () => im.decode().then(() => r(im), () => r(im)); im.onerror = () => { console.warn("[proto] falta imagen", src); r(null); }; im.src = src; });
    imgCache.set(src, p); return p;
  }

  function parseAspect(value) {
    const m = String(value || "4:5").match(/^(\d+(?:\.\d+)?):(\d+(?:\.\d+)?)$/);
    return m ? +m[1] / +m[2] : 4 / 5;
  }
  function waitForMediaEvent(el, event, timeout = 1500) {
    return new Promise(resolve => {
      let done = false;
      const finish = () => { if (done) return; done = true; clearTimeout(timer); el.removeEventListener(event, finish); resolve(); };
      const timer = setTimeout(finish, timeout);
      el.addEventListener(event, finish, { once: true });
    });
  }
  function waitForVideoFrame(video) {
    if (!video.requestVideoFrameCallback) return Promise.resolve();
    return new Promise(resolve => {
      let done = false;
      const finish = () => { if (!done) { done = true; clearTimeout(timer); resolve(); } };
      const timer = setTimeout(finish, 1500);
      video.requestVideoFrameCallback(finish);
    });
  }
  function loadOverlayVideo(item) {
    const video = document.createElement("video");
    video.muted = true; video.playsInline = true; video.preload = "auto"; video.autoplay = false;
    video.style.cssText = "position:fixed;left:-99999px;top:-99999px;width:1px;height:1px;opacity:0;pointer-events:none";
    document.body.appendChild(video);
    const ready = (async () => {
      try {
        const response = await fetch(new URL(item.src, location.href));
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const blobUrl = URL.createObjectURL(await response.blob());
        const metadata = waitForMediaEvent(video, "loadedmetadata", 10000);
        video.src = blobUrl; video.load();
        await Promise.race([metadata, waitForMediaEvent(video, "error", 10000)]);
        if (!Number.isFinite(video.duration)) throw new Error("metadatos de video no disponibles");
        const start = Math.max(0, Number(item.start) || 0);
        if (start > 0) {
          const seeked = waitForMediaEvent(video, "seeked");
          video.currentTime = Math.min(start, video.duration); await seeked;
          await waitForVideoFrame(video);
        }
        return blobUrl;
      } catch (error) {
        console.warn("[proto] video de ventana no disponible", item.src, error);
        return null;
      }
    })();
    return { video, ready, readyDone: false };
  }
  function wrapLines(g, text, maxWidth, maxLines = 2) {
    const words = String(text || "").split(/\s+/).filter(Boolean), lines = [];
    let line = "";
    for (const word of words) {
      const next = line ? `${line} ${word}` : word;
      if (line && g.measureText(next).width > maxWidth) { lines.push(line); line = word; }
      else line = next;
    }
    if (line) lines.push(line);
    if (lines.length > maxLines) {
      lines.length = maxLines;
      let last = lines[maxLines - 1];
      while (last && g.measureText(`${last}…`).width > maxWidth) last = last.slice(0, -1);
      lines[maxLines - 1] = `${last.trimEnd()}…`;
    }
    return lines;
  }
  function drawCover(g, source, x, y, w, h, focus, scale = 1) {
    const sw = source.videoWidth || source.naturalWidth, sh = source.videoHeight || source.naturalHeight;
    if (!sw || !sh) return false;
    const targetAspect = w / h;
    let cropW = sw, cropH = sh;
    if (sw / sh > targetAspect) cropW = sh * targetAspect; else cropH = sw / targetAspect;
    cropW /= scale; cropH /= scale;
    const fx = clamp(Number(focus?.[0] ?? 0.5)), fy = clamp(Number(focus?.[1] ?? 0.5));
    const sx = clamp(fx * sw - cropW / 2, 0, sw - cropW), sy = clamp(fy * sh - cropH / 2, 0, sh - cropH);
    g.drawImage(source, sx, sy, cropW, cropH, x, y, w, h);
    return true;
  }

  async function setupMediaWindows(C, T, ctx, avoid) {
    const url = QS.get("overlays") || C.overlaysUrl || "assets/overlays.json";
    const media = { items: [], videos: new Map(), cornerCache: new Map(), avoid, prepareGeneration: 0 };
    if (!url) return media;
    try {
      // Un motor puede preparar sus ventanas con la geometría de su composición.
      const data = ctx.mediaWindows || await getJSON([url]);
      const defaults = data?.defaults || {};
      media.items = (data?.items || []).map((raw, index) => {
        const item = {
          ...raw, _index: index, _at: T(raw.at, NaN), _dur: Number(raw.dur),
          _opacity: clamp(Number(raw.opacity ?? defaults.opacity ?? 0.88)),
          _width: clamp(Number(raw.w ?? defaults.w ?? 34), 1, 100),
          _margin: Math.max(0, Number(raw.margin ?? defaults.margin ?? 4)),
          _kind: raw.kind === "video" ? "video" : "photo", _aspect: parseAspect(raw.aspect),
        };
        if (item.src && item._kind === "photo") {
          item._src = new URL(item.src, location.href).href;
          loadImg(item._src);
        }
        return item;
      }).filter(item => Number.isFinite(item._at) && Number.isFinite(item._dur) && item._dur > 0);
      for (const item of media.items) if (item._kind === "video" && item.src) {
        const entry = loadOverlayVideo(item);
        entry.ready.then(url => { entry.readyDone = !!url; if (url) entry.blobUrl = url; });
        media.videos.set(item, entry);
      }
    } catch (error) {
      console.warn("[proto] no se pudieron cargar las ventanas de medio", error);
    }
    return media;
  }

  function mediaWindowRect(ctx, media, item) {
    const { W, H } = ctx.st, aspect = item._aspect, margin = item._margin / 100 * Math.min(W, H);
    let w = W * item._width / 100, h = w / aspect;
    if (h > H * 0.46) { h = H * 0.46; w = h * aspect; }
    if (item.h != null && Number.isFinite(Number(item.h))) {
      h = Math.min(H * 0.46, Math.max(1, H * Number(item.h) / 100));
    }
    const hasX = item.x != null && Number.isFinite(Number(item.x));
    const hasY = item.y != null && Number.isFinite(Number(item.y));
    const explicit = hasX || hasY;
    let corner = item.corner || "auto";
    if (corner === "auto") {
      if (!media.cornerCache.has(item)) {
        const sampleAt = item._at + 0.5;
        const points = typeof media.avoid === "function" ? media.avoid(ctx, sampleAt, W, H) || [] : [];
        const candidates = ["tr", "tl"];
        if (H - margin - h <= H * 0.80) candidates.push("bl", "br");
        const boxes = {
          tr: [W - margin - w - margin, margin - margin, W - margin + margin, margin + h + margin],
          tl: [margin - margin, margin - margin, margin + w + margin, margin + h + margin],
          bl: [margin - margin, H - margin - h - margin, margin + w + margin, H - margin + margin],
          br: [W - margin - w - margin, H - margin - h - margin, W - margin + margin, H - margin + margin],
        };
        let best = "tr", score = Infinity;
        for (const key of candidates) {
          const b = boxes[key], count = points.filter(p => p[0] >= b[0] && p[0] <= b[2] && p[1] >= b[1] && p[1] <= b[3]).length;
          if (count < score) { best = key; score = count; }
        }
        media.cornerCache.set(item, best);
      }
      corner = media.cornerCache.get(item);
    }
    const anchors = {
      tr: [W - margin - w, margin], tl: [margin, margin],
      bl: [margin, H - margin - h], br: [W - margin - w, H - margin - h],
    };
    const pos = anchors[corner] || anchors.tr;
    const x = hasX ? W * Number(item.x) / 100 : pos[0], y = hasY ? H * Number(item.y) / 100 : pos[1];
    return { x, y, w, h, margin };
  }

  function drawMediaWindows(ctx, media, t, frozen, audioPlaying) {
    const { g, st } = ctx, { W, H } = st;
    if (t >= ctx.outroAt) { for (const entry of media.videos.values()) entry.video.pause(); return; }
    for (const item of media.items) {
      const end = item._at + item._dur;
      if (t < item._at || t >= end) continue;
      const frame = mediaWindowRect(ctx, media, item);
      const enter = item.embedded ? 1 : easeOut((t - item._at) / 0.35), leave = item.embedded ? 1 : easeOut((end - t) / 0.3);
      const alpha = item._opacity * Math.min(enter, leave), scale = (0.94 + 0.06 * enter) * (0.94 + 0.06 * leave);
      const cx = frame.x + frame.w / 2, cy = frame.y + frame.h / 2;
      const x = cx - frame.w * scale / 2, y = cy - frame.h * scale / 2, w = frame.w * scale, h = frame.h * scale;
      const radius = Math.min(w, h) * 0.02, videoEntry = media.videos.get(item), video = videoEntry?.video;
      const live = !frozen && audioPlaying;
      if (video) {
        const clipStart = Math.max(0, Number(item.start) || 0);
        const expected = Math.min(clipStart + item._dur, clipStart + t - item._at);
        if (live && videoEntry.readyDone && !video.error) {
          if (Math.abs(video.currentTime - expected) > 0.25) video.currentTime = expected;
          if (video.paused) video.play().catch(() => {});
        } else video.pause();
      }
      g.save(); g.globalAlpha = alpha; g.shadowColor = "rgba(0,0,0,.48)"; g.shadowBlur = item.embedded ? 0 : Math.min(W, H) * 0.025; g.shadowOffsetY = item.embedded ? 0 : Math.min(W, H) * 0.008;
      g.beginPath(); g.roundRect(x, y, w, h, radius); g.fillStyle = "#10151d"; g.fill(); g.shadowBlur = 0; g.shadowOffsetY = 0; g.clip();
      const source = item._kind === "video" ? video : imgCache.get(item._src);
      const ready = item._kind === "video" ? !!(video && video.readyState >= 2 && !video.error) : !!source;
      const kb = item._kind === "photo" ? 1 + (Math.max(1, Number(item.kenburns ?? 1.06) || 1) - 1) * clamp((t - item._at) / item._dur) : 1;
      if (ready) drawCover(g, source, x, y, w, h, item.focus, kb);
      else { g.fillStyle = "#111923"; g.fillRect(x, y, w, h); }
      const bandH = item.caption ? Math.min(h * 0.28, Math.max(38 * st.U, h * 0.17)) : 0;
      if (bandH) {
        const grad = g.createLinearGradient(0, y + h - bandH * 1.6, 0, y + h);
        grad.addColorStop(0, "rgba(0,0,0,0)"); grad.addColorStop(1, "rgba(0,0,0,.88)");
        g.fillStyle = grad; g.fillRect(x, y + h - bandH * 1.6, w, bandH * 1.6);
        let fs = Math.max(12 * st.U, Math.min(28 * st.U, w * 0.055)), lines;
        do { g.font = `800 ${fs}px Montserrat, sans-serif`; lines = wrapLines(g, item.caption, w * 0.88, 2); fs -= st.U; }
        while (fs > 11 * st.U && lines.some(line => g.measureText(line).width > w * 0.88));
        fs += st.U; g.font = `800 ${fs}px Montserrat, sans-serif`; g.fillStyle = "#fff"; g.textAlign = "left"; g.textBaseline = "middle";
        lines.forEach((line, index) => g.fillText(line, x + w * 0.06, y + h - bandH * 0.56 + (index - (lines.length - 1) / 2) * fs * 1.12, w * 0.88));
      }
      if (item.context) {
        const fs = Math.max(10 * st.U, Math.min(15 * st.U, w * 0.035));
        g.font = `800 ${fs}px Montserrat, sans-serif`; g.textAlign = "left"; g.textBaseline = "middle";
        const label = "IMAGEN DE CONTEXTO", lw = g.measureText(label).width + fs;
        g.fillStyle = "rgba(0,0,0,.7)"; g.fillRect(x + w * 0.04, y + h * 0.04, lw, fs * 1.8);
        g.fillStyle = "#fff"; g.fillText(label, x + w * 0.04 + fs / 2, y + h * 0.04 + fs * 0.9);
      }
      g.restore();
      g.save(); g.globalAlpha = alpha; g.strokeStyle = "rgba(255,255,255,.15)"; g.lineWidth = Math.max(1, 1.5 * st.U);
      g.beginPath(); g.roundRect(x + g.lineWidth / 2, y + g.lineWidth / 2, w - g.lineWidth, h - g.lineWidth, radius); g.stroke(); g.restore();
      if (item.credit) {
        let fs = 14 * st.U; g.save(); g.globalAlpha = alpha / item._opacity; g.font = `600 ${fs}px Montserrat, sans-serif`;
        let lines = wrapLines(g, item.credit, frame.w, 2);
        while (fs > 9 * st.U && lines.some(line => g.measureText(line).width > frame.w)) { fs -= st.U; g.font = `600 ${fs}px Montserrat, sans-serif`; lines = wrapLines(g, item.credit, frame.w, 2); }
        const creditY = frame.y + frame.h + fs * 0.9, pad = fs * 0.45; g.textAlign = "left"; g.textBaseline = "top";
        const cw = Math.max(...lines.map(line => Math.min(frame.w, g.measureText(line).width)));
        g.fillStyle = "rgba(0,0,0,.62)"; g.beginPath(); g.roundRect(frame.x - pad, creditY - pad * 0.7, cw + pad * 2, lines.length * fs * 1.18 + pad * 1.1, fs * 0.4); g.fill();
        g.fillStyle = "rgba(255,255,255,.92)";
        lines.forEach((line, index) => g.fillText(line, frame.x, creditY + index * fs * 1.18, frame.w));
        g.restore();
      }
    }
    for (const [item, entry] of media.videos) {
      const active = t >= item._at && t < item._at + item._dur && t < ctx.outroAt;
      if (!active || !audioPlaying || frozen) entry.video.pause();
    }
  }

  async function prepareMediaWindows(ctx, media, t) {
    const generation = ++media.prepareGeneration;
    for (const entry of media.videos.values()) entry.video.pause();
    const active = media.items.filter(item => item._kind === "video" && t >= item._at && t < item._at + item._dur && t < ctx.outroAt);
    await Promise.all(active.map(async item => {
      const entry = media.videos.get(item), video = entry?.video;
      if (!entry || !video || !await entry.ready) return;
      entry.readyDone = true;
      const start = Math.max(0, Number(item.start) || 0), expected = clamp(start + (t - item._at), start, start + item._dur);
      if (Math.abs(video.currentTime - expected) > 0.015) {
        const seeked = waitForMediaEvent(video, "seeked");
        try { video.currentTime = expected; } catch (_) { return; }
        await seeked;
      }
      await waitForVideoFrame(video);
    }));
    return generation === media.prepareGeneration;
  }

  async function run(E) {
    const stage = document.getElementById("stage"), audio = document.getElementById("audio");
    const supplied = E.loadData ? await E.loadData() : null;
    const edition = QS.get("edition"), revision = QS.get("revision");
    const editionParams = edition ? new URLSearchParams({ edition, ...(revision ? { revision } : {}) }) : null;
    const configUrls = editionParams ? [`assets/config.json?${editionParams}`] : ["config.json", "assets/config.json"];
    const cfgAll = supplied?.config || await getJSON(configUrls);
    if (edition && !cfgAll) throw new Error("[proto] Edition configuration is unavailable");
    const C = cfgAll?.configs?.[0] || {};
    if (edition && C.locale) document.documentElement.lang = C.locale;
    const loadedScene = supplied?.scene || await getJSON([(E.allowSceneQuery && !edition && QS.get("scene")) || C.sceneUrl || "assets/scene.json"]);
    let info = supplied?.info || null;
    if (!supplied) try { const response = await fetch("info.json"); if (response.ok) info = await response.json(); } catch (_) { /* info es opcional */ }
    let scene = loadedScene, components = null;
    if (info && Object.prototype.hasOwnProperty.call(info, "components")) {
      const declared = validateDeclared(info.components);
      const selection = buildSelection(declared, parseComponentQuery(QS));
      scene = resolveComponents(loadedScene, declared, selection);
      components = { declared, ...selection };
    }
    const lyr = supplied?.lyrics || (C.lyricsUrl ? (await getJSON([C.lyricsUrl])) || { segments: [] } : { segments: [] });
    const words = (lyr.segments || []).flatMap(s => s.words || []).filter(w => w && isFinite(w.start));
    const T = makeTimer(words, E.name);
    await Promise.all((E.fonts || []).map(f => document.fonts.load(f).catch(() => 0)));
    const audioSource = E.audioSource ? E.audioSource(C, scene, QS) : C.audio?.src;
    if (audio && audioSource) audio.src = audioSource;

    const cv = document.createElement("canvas"); stage.appendChild(cv);
    const g = cv.getContext("2d");
    const st = { W: 0, H: 0, U: 1 };
    const size = () => { st.W = cv.width = innerWidth; st.H = cv.height = innerHeight; st.U = Math.min(st.W, st.H) / 1080; };
    size();
    const ctx = { g, st, T, words, scene, C, U, img: src => imgCache.get(src), loadImg, theme: E.theme };
    await E.setup(ctx);
    const media = await setupMediaWindows(C, T, ctx, E.avoid);
    await Promise.all([...imgCache.values()]);
    for (const [k, p] of imgCache) imgCache.set(k, await p);

    // duración: escena.end, o última palabra + cola del cierre
    const lastWord = words.length ? words[words.length - 1].end : 10;
    const O = { enabled: E.sceneOptIn ? !!scene.outro : true, dur: 6, ...(E.theme.outro || {}), ...(scene.outro || {}) };
    if (E.sceneOptIn && !scene.outro) O.enabled = false;
    const END = T(scene.end, lastWord + (O.enabled ? O.dur + 0.4 : 1.5));
    const O_T0 = O.enabled ? END - O.dur : Infinity;
    const I = scene.intro ? { dur: 5, ...scene.intro } : null;
    const capCfg = { ...(E.theme.captions || {}), ...(scene.captions || {}) };
    const caps = capCfg.enabled === false || (E.sceneOptIn && !scene.captions) ? [] : buildCaptions(words, END, capCfg);
    ctx.END = END; ctx.outroAt = O_T0; ctx.intro = I;

    function render(t) {
      g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; g.filter = "none";
      E.render(ctx, Math.min(t, END - 0.001));
      g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1;
      drawMediaWindows(ctx, media, t, forced != null, hasAudio && !audio.paused);
      const inIntro = I && t < I.dur + 0.4, inOutro = t >= O_T0;
      if (I) drawIntro(g, st, I, t, E.theme);
      if (O.enabled && inOutro) drawOutro(g, st, O, O_T0, O.dur, Math.min(t, END), E.theme);
      if (!(inIntro && I.hideCaptions !== false && t < I.dur) && !inOutro) drawCaption(g, st, caps, t, capCfg);
    }

    /* reproductor (el tiempo SIEMPRE sale del audio) */
    const FROZEN = QS.has("t") && !QS.has("headless") ? parseFloat(QS.get("t")) : null;
    let forced = FROZEN, t0wall = null, controlledTime = FROZEN == null ? 0 : FROZEN;
    const hasAudio = !!(audio && audioSource);
    const clock = now => forced != null ? forced : hasAudio ? audio.currentTime : CONTROLLED ? controlledTime : (t0wall == null ? ((t0wall = now), 0) : ((now - t0wall) / 1000) % END);
    function frame(now) { if (forced == null) render(clock(now)); requestAnimationFrame(frame); }
    addEventListener("resize", () => { size(); media.cornerCache.clear(); E.resize && E.resize(ctx); render(forced ?? clock(performance.now())); });
    const btn = document.createElement("div");
    btn.textContent = "▶";
    btn.style.cssText = "position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);width:110px;height:110px;border-radius:50%;background:rgba(0,0,0,.6);color:#fff;font:48px/110px sans-serif;text-align:center;cursor:pointer;display:none;z-index:9";
    document.body.appendChild(btn);
    const showBtn = v => { btn.style.display = v ? "block" : "none"; };
    function toggle() {
      if (CONTROLLED || !hasAudio || forced != null) return;
      if (audio.ended || audio.currentTime >= END - 0.05) audio.currentTime = 0;
      if (audio.paused) audio.play().then(() => showBtn(false), () => showBtn(true)); else { audio.pause(); showBtn(true); }
    }
    addEventListener("click", toggle);
    addEventListener("keydown", e => {
      if (e.code === "Space") { e.preventDefault(); toggle(); }
      if (hasAudio && (e.code === "ArrowRight" || e.code === "ArrowLeft")) audio.currentTime = clamp(audio.currentTime + (e.code === "ArrowRight" ? 5 : -5), 0, END);
    });
    if (hasAudio) audio.addEventListener("ended", () => showBtn(true));

    const cuts = (E.shots ? E.shots(ctx) : [0]).filter((v, i, A) => A.indexOf(v) === i && v < END).sort((a, b) => a - b);
    window.__promo = {
      ...(components ? { components } : {}),
      scenes: () => cuts.map((t0, i) => ({ t0, t1: cuts[i + 1] ?? END, type: "shot", seg: { text: "" } })).concat([{ t0: END, t1: END, type: "end", seg: { text: "" } }]),
      total: END,
      async prepare(t) { const ready = await prepareMediaWindows(ctx, media, t); return ready && (!E.prepare || await E.prepare(ctx, t)); },
      async seek(t) { forced = t; if (await window.__promo.prepare(t)) render(t); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); },
      release() { forced = null; if (!window.__loop) { window.__loop = 1; requestAnimationFrame(frame); } },
      missingAnchors: () => [...T.missing],
      ...(E.missingTiles ? { missingTiles: E.missingTiles } : {}),
    };
    if (E.onReady) E.onReady(ctx);
    window.__nexaProtoControl = {
      async setTime(t, freeze = true) {
        controlledTime = clamp(Number(t) || 0, 0, END);
        forced = freeze ? controlledTime : null;
        if (!freeze) return render(controlledTime);
        if (await window.__promo.prepare(controlledTime)) render(controlledTime);
      },
      release() {
        forced = null;
        if (!window.__loop) { window.__loop = 1; requestAnimationFrame(frame); }
      },
    };
    if (CONTROLLED && bridgeReady) bridgeReady.then(loaded => {
      if (!loaded || !window.NexaPlayerBridge) return;
      let playerPlaying = false, synthTime = Number.isFinite(FROZEN) ? FROZEN : 0, synthStamp = 0, endedHandler = null;
      const getTime = () => hasAudio ? audio.currentTime || 0 : synthTime;
      const getDuration = () => hasAudio && Number.isFinite(audio.duration) ? audio.duration : END;
      const notifyEnded = () => { playerPlaying = false; if (endedHandler) endedHandler(); };
      function syntheticFrame(now) {
        if (!playerPlaying || hasAudio) return;
        if (synthStamp) synthTime = Math.min(getDuration(), synthTime + (now - synthStamp) / 1000);
        synthStamp = now;
        window.__nexaProtoControl.setTime(synthTime, false);
        if (synthTime >= getDuration() - 0.02) { playerPlaying = false; window.__nexaProtoControl.setTime(getDuration(), true); notifyEnded(); }
        else requestAnimationFrame(syntheticFrame);
      }
      const waitMetadata = () => {
        if (!hasAudio || audio.readyState >= 1) return Promise.resolve();
        audio.preload = "auto";
        try { audio.load(); } catch (_) { /* carga ya iniciada */ }
        return new Promise(resolve => {
          let done = false;
          const finish = () => { if (done) return; done = true; clearTimeout(timer); resolve(); };
          const timer = setTimeout(finish, 4000);
          audio.addEventListener("loadedmetadata", finish, { once: true });
          audio.addEventListener("error", finish, { once: true });
        });
      };
      const waitSeek = () => new Promise(resolve => {
        let done = false;
        const finish = () => { if (done) return; done = true; clearTimeout(timer); resolve(); };
        const timer = setTimeout(finish, 1500);
        audio.addEventListener("seeked", finish, { once: true });
      });
      window.NexaPlayerBridge.attach({
        duration: getDuration,
        currentTime: getTime,
        play() {
          playerPlaying = true;
          if (hasAudio) { window.__nexaProtoControl.release(); return audio.play(); }
          synthStamp = 0;
          requestAnimationFrame(syntheticFrame);
        },
        pause() {
          playerPlaying = false;
          if (hasAudio) {
            audio.pause();
            return window.__promo.seek(getTime());
          }
          window.__nexaProtoControl.setTime(getTime(), true);
        },
        async seek(t) {
          const wasPlaying = playerPlaying;
          if (hasAudio) {
            await waitMetadata();
            const target = clamp(t, 0, Number.isFinite(audio.duration) ? Math.max(0, audio.duration - 0.02) : END);
            if (Math.abs(audio.currentTime - target) > 0.01) { audio.currentTime = target; await waitSeek(); }
            await window.__promo.seek(target);
            if (wasPlaying) window.__promo.release();
          } else {
            synthTime = clamp(t, 0, getDuration());
            window.__nexaProtoControl.setTime(synthTime, !wasPlaying);
            if (wasPlaying) synthStamp = performance.now();
          }
        },
        setVolume(volume, muted) {
          if (!hasAudio) return;
          audio.volume = clamp(volume, 0, 1);
          audio.muted = Boolean(muted);
        },
        onEnded(callback) {
          endedHandler = callback;
          if (hasAudio) audio.addEventListener("ended", notifyEnded);
        },
      });
    });
    if (QS.has("headless")) { forced = 0; await window.__promo.prepare(0); render(0); return; }
    if (FROZEN != null) { if (audio) audio.pause(); await window.__promo.prepare(FROZEN); render(FROZEN); return; }
    render(0); window.__loop = 1; requestAnimationFrame(frame);
    if (hasAudio && !QS.has("paused") && !CONTROLLED) audio.play().then(() => showBtn(false), () => showBtn(true)); else if (hasAudio) showBtn(!CONTROLLED);
  }

  window.Proto = { run, U, makeTimer, loadImg, outroTimes, validateDeclared, parseComponentQuery, buildSelection, resolveComponents };
})();

if (typeof module !== "undefined" && module.exports) module.exports = { resolveComponents, parseComponentQuery, buildSelection, validateDeclared };
