/* Stencil engine — core.
   One frame = pure function of time: frame(t) -> SVG string.
   Data comes only from JSON (config, shapes, components catalog, timeline).
   Clock: audio.currentTime when there is audio; otherwise an internal clock (performance.now).
   No frame counters, no remote fetch while rendering, no click needed. */
(function (root) {
  "use strict";
  const K = root.StencilKit;
  const REG = { components: {}, transitions: {} };
  const qs = new URLSearchParams(location.search);

  const Stencil = (root.Stencil = {
    version: "1.0.0",
    kit: K,
    register(type, def) {
      REG.components[type] = def;
    },
    transition(type, fn) {
      REG.transitions[type] = fn;
    },
    registry: REG,
  });

  // ---------- loading ----------
  const getJSON = async (url) => {
    const r = await fetch(url, { cache: "no-store" });
    if (!r.ok) throw new Error(`No se pudo leer ${url} (${r.status})`);
    return r.json();
  };
  const resolve = (base, rel) => new URL(rel, new URL(base, location.href)).href;
  const loadScript = (src) =>
    new Promise((ok, ko) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = ok;
      s.onerror = () => ko(new Error("No se pudo cargar " + src));
      document.head.appendChild(s);
    });

  const deepMerge = (a, b) => {
    if (Array.isArray(b) || typeof b !== "object" || b === null) return b === undefined ? a : b;
    const out = Object.assign({}, a || {});
    Object.keys(b).forEach((k) => (out[k] = deepMerge(out[k], b[k])));
    return out;
  };

  async function loadTimeline(url) {
    const tl = await getJSON(url);
    if (!tl.extends) return tl;
    const base = await loadTimeline(resolve(url, tl.extends));
    const out = Object.assign({}, base, tl);
    delete out.extends;
    const ov = tl.sceneOverrides || {};
    out.scenes = (tl.scenes || base.scenes).map((s) => (ov[s.id] ? deepMerge(s, ov[s.id]) : s));
    out.credits = tl.credits || base.credits;
    return out;
  }

  // ---------- state ----------
  const S = {
    cfg: null, shapes: null, tl: null, theme: null, fmt: null,
    W: 1920, H: 804, FW: 1920, FH: 1080, barTop: 138,
    duration: 0, t: 0, playing: false, base: 0, t0: 0, last: -1, range: null,
    audio: null, stage: null, ended: null, raf: null, lastMarkup: null,
    lib: null, libBase: "", imgs: [], libFailed: [], silN: 0,
  };

  /** Silueta PNG de la biblioteca; "" si no existe (el componente cae a su versión vectorial). */
  const silItem = (id) => (S.lib && id ? S.lib.items[id] : null);
  function silhouette(id, x, y, h, color, o = {}) {
    const it = silItem(id);
    if (!it) return "";
    return K.sil(it, S.libBase + it.file, x, y, h * (o.scale || 1), color, Object.assign({}, o, { uid: "sl" + S.silN++ }));
  }

  const col = (role) => {
    const th = S.theme;
    return th[role] || th.ink;
  };
  const fill = (role) => {
    if (role === "paper" || role === "accent") return `url(#bg-${role})`;
    return col(role);
  };
  /** Color of text drawn over a background role. */
  const toneOn = (bgRole) => S.theme.textOn[bgRole] || S.theme.ink;

  // ---------- backgrounds ----------
  function defs() {
    const th = S.theme, W = S.W, H = S.H;
    const rg = (id, c0, c1) =>
      `<radialGradient id="bg-${id}" gradientUnits="userSpaceOnUse" cx="${W / 2}" cy="${H * 0.46}" r="${W * 0.62}">` +
      `<stop offset="0" stop-color="${c0}"/><stop offset="0.38" stop-color="${c0}"/><stop offset="1" stop-color="${c1}"/></radialGradient>`;
    return `<defs>${rg("paper", th.paper, th.paperEdge)}${rg("accent", th.accent, th.accentEdge)}</defs>`;
  }

  // ---------- scenes ----------
  function sceneAt(t) {
    const sc = S.tl.scenes;
    for (let i = sc.length - 1; i >= 0; i--) if (t >= sc[i].start) return i;
    return 0;
  }

  function renderScene(sc, t, uid) {
    const comp = REG.components[sc.type];
    const d = sc.end - sc.start;
    const lt = t - sc.start;
    let body = "";
    if (sc.bg && sc.bg !== "none") body += K.rect(-2, -2, S.W + 4, S.H + 4, fill(sc.bg));
    if (!comp) {
      body += K.rect(0, 0, S.W, S.H, "#300") + `<text x="40" y="80" fill="#fff" font-size="40">componente desconocido: ${K.esc(sc.type)}</text>`;
      return body;
    }
    const P = deepMerge(comp.defaults || {}, sc.params || {});
    const ctx = {
      t: lt, d, p: K.clamp(lt / d), W: S.W, H: S.H, u: S.H / 804, P, K,
      S: S.shapes, col, fill, toneOn, id: uid, bg: sc.bg, scene: sc, theme: S.theme,
      ink: col("ink"), paper: col("paper"), accent: col("accent"), detail: col("detail"),
      /** color by role name, or literal color when it starts with "#" */
      c: (r) => (r && r[0] === "#" ? r : r === "paper" || r === "accent" ? col(r) : col(r || "ink")),
      sil: silhouette,
      silItem,
      silBox: (id, x, y, h, o) => (silItem(id) ? K.silBox(silItem(id), x, y, h, o || {}) : null),
      /** persona: silueta PNG si o.sil existe en la biblioteca; si no, figura vectorial por pose */
      fig: (pose, o) =>
        silItem(o.sil)
          ? silhouette(o.sil, o.x, o.y, o.h, o.fill, { flip: o.flip, rot: o.rot, opacity: o.opacity, scale: o.silScale, anchor: o.silAnchor })
          : K.figure(typeof pose === "string" ? S.shapes.poses[pose] || S.shapes.poses.stand : pose,
          Object.assign({}, o, { build: typeof o.build === "string" ? S.shapes.builds[o.build] : o.build })),
      /** contorno: silueta PNG si o.sil (o el propio nombre) está en la biblioteca; si no, el trazo de shapes.json */
      shape: (name, x, y, h, color, o) => {
        o = o || {};
        const id = silItem(o.sil) ? o.sil : silItem(name) ? name : null;
        return id
          ? silhouette(id, x, y, h, color, { flip: o.silFlip !== undefined ? o.silFlip : o.flip, rot: o.rot, opacity: o.opacity, anchor: o.silAnchor, w: o.w, scale: o.silScale })
          : K.shape(S.shapes, name, x, y, h, color, o);
      },
      /** camera: wraps svg in a zoom around (cx, cy) in px. */
      cam: (svg, z, cx, cy, dx = 0, dy = 0, rot = 0) =>
        K.g(svg, `translate(${K.f(cx + dx)} ${K.f(cy + dy)}) rotate(${K.f(rot)}) scale(${K.scalar(z)}) translate(${K.f(-cx)} ${K.f(-cy)})`),
    };
    try {
      body += comp.render(ctx);
    } catch (e) {
      console.error("[stencil]", sc.id, e);
    }
    return body;
  }

  // ---------- transitions ----------
  // A transition returns a clip path "d" (evenodd) for the incoming scene at progress p, or {opacity}.
  Stencil.transition("fade", () => null);
  Stencil.transition("wipe", (p, W, H, o) => {
    const a = K.rad(o.angle === undefined ? 0 : o.angle);
    const L = Math.abs(W * Math.cos(a)) + Math.abs(H * Math.sin(a));
    const off = -L / 2 + L * p;
    const cx = W / 2 + Math.cos(a) * off, cy = H / 2 + Math.sin(a) * off;
    const nx = -Math.sin(a), ny = Math.cos(a), big = W + H;
    const pts = [
      [cx + nx * big, cy + ny * big], [cx - nx * big, cy - ny * big],
      [cx - nx * big - Math.cos(a) * big * 2, cy - ny * big - Math.sin(a) * big * 2],
      [cx + nx * big - Math.cos(a) * big * 2, cy + ny * big - Math.sin(a) * big * 2],
    ];
    return "M" + pts.map((q) => K.f(q[0]) + " " + K.f(q[1])).join("L") + "Z";
  });
  Stencil.transition("iris", (p, W, H, o) => {
    // shape: star|circle. mode "close": the outgoing scene shrinks inside the shape.
    const R = Math.hypot(W, H) * (o.reach || 0.75);
    const close = o.mode !== "open";
    const r = close ? R * (1 - p) : R * p;
    const cx = W * (o.cx === undefined ? 0.5 : o.cx), cy = H * (o.cy === undefined ? 0.5 : o.cy);
    let shape;
    if (o.shape === "star") {
      const pts = K.starPts(cx, cy, r * 1.35, r * 1.35 * 0.5, -90 + (o.spin || 0) * p);
      shape = "M" + pts.map((q) => K.f(q[0]) + " " + K.f(q[1])).join("L") + "Z";
    } else {
      shape = `M${K.f(cx - r)} ${K.f(cy)}a${K.f(r)} ${K.f(r)} 0 1 0 ${K.f(2 * r)} 0a${K.f(r)} ${K.f(r)} 0 1 0 ${K.f(-2 * r)} 0Z`;
    }
    return close ? `M-10 -10H${W + 10}V${H + 10}H-10Z` + shape : shape;
  });
  Stencil.transition("bars", (p, W, H, o) => {
    const n = o.count || 5;
    let d = "";
    for (let i = 0; i < n; i++) {
      const q = K.ease.inOut(K.seg(p, (i / n) * 0.5, 0.5 + (i / n) * 0.5));
      const y = (H / n) * i;
      const w = W * q;
      const x = i % 2 ? W - w : 0;
      d += `M${K.f(x)} ${K.f(y - 1)}h${K.f(w)}v${K.f(H / n + 2)}h${K.f(-w)}Z`;
    }
    return d;
  });

  function transitionLayer(prevSvg, curSvg, tr, p, uid) {
    const e = K.ez(tr.ease || "inOut")(p);
    if (tr.type === "fade") return prevSvg + `<g opacity="${K.scalar(e)}">${curSvg}</g>`;
    const fn = REG.transitions[tr.type];
    if (!fn) return curSvg;
    const d = fn(e, S.W, S.H, tr);
    return prevSvg + `<clipPath id="${uid}"><path d="${d}" clip-rule="evenodd"/></clipPath><g clip-path="url(#${uid})">${curSvg}</g>`;
  }

  // ---------- credits ----------
  function creditBlock(cr, t, bgRole) {
    const ty = S.cfg.typography;
    const u = S.H / 804;
    const fade = cr.fade === undefined ? ty.fade : cr.fade;
    const op = Math.min(K.seg(t, cr.start, cr.start + fade), 1 - K.seg(t, cr.end - fade, cr.end));
    if (op <= 0) return "";
    const tone = cr.on ? toneOn(cr.on) : cr.tone ? col(cr.tone) : toneOn(bgRole);
    const sc = (cr.scale || 1) * u;
    const lines = cr.lines.map((l) => (typeof l === "string" ? { t: l, s: "name" } : l));
    const metrics = lines.map((l) => {
      const st = ty.styles[l.s || "name"];
      return { st, size: st.size * sc, lh: st.size * sc * st.lh };
    });
    const total = metrics.reduce((a, m) => a + m.lh, 0);
    const align = cr.align || "center";
    const anchor = align === "left" ? "start" : align === "right" ? "end" : "middle";
    const x = (cr.x === undefined ? 0.5 : cr.x) * S.W;
    let y = (cr.y === undefined ? 0.5 : cr.y) * S.H - total / 2;
    let out = "";
    lines.forEach((l, i) => {
      const m = metrics[i];
      y += m.lh;
      const base = y - (m.lh - m.size) / 2 - m.size * 0.12;
      const txt = m.st.case === "upper" ? l.t.toUpperCase() : m.st.case === "lower" ? l.t.toLowerCase() : l.t;
      // inline small segments: "NAME{, p.g.a.}" or "ANA {and} JOE"
      const parts = txt.split(/(\{[^}]*\})/).filter(Boolean);
      const spans = parts
        .map((pt) =>
          pt[0] === "{"
            ? `<tspan font-size="${K.f(m.size * ty.inlineScale)}" font-weight="${ty.styles.role.weight}" letter-spacing="0">${K.esc(pt.slice(1, -1))}</tspan>`
            : `<tspan>${K.esc(pt)}</tspan>`
        )
        .join("");
      const lt = l.on ? toneOn(l.on) : l.tone ? col(l.tone) : tone;
      out += `<text x="${K.f(x)}" y="${K.f(base)}" text-anchor="${anchor}" font-family="${ty.family}" font-weight="${m.st.weight}" font-size="${K.f(m.size)}" letter-spacing="${K.f((m.st.tracking || 0) * sc)}" fill="${lt}">${spans}</text>`;
    });
    const rise = (1 - K.ease.out(K.seg(t, cr.start, cr.start + fade * 2))) * (cr.rise || 0) * u;
    return `<g opacity="${K.scalar(op)}" transform="translate(0 ${K.f(rise)})">${out}</g>`;
  }

  // ---------- frame ----------
  function frame(t) {
    t = K.clamp(t, 0, S.duration - 1e-4);
    S.silN = 0; // ids de máscara deterministas por cuadro
    const i = sceneAt(t);
    const sc = S.tl.scenes[i];
    let body = renderScene(sc, t, "s" + i);
    const tr = sc.in;
    if (tr && i > 0 && tr.type !== "cut" && t < sc.start + tr.dur) {
      const prev = S.tl.scenes[i - 1];
      const prevSvg = renderScene(prev, t, "p" + i);
      body = transitionLayer(prevSvg, body, tr, K.seg(t, sc.start, sc.start + tr.dur), "tr" + i);
    }
    let credits = "";
    (S.tl.credits || []).forEach((cr) => {
      if (t >= cr.start && t <= cr.end) credits += creditBlock(cr, t, S.tl.scenes[sceneAt(t)].bg || "ink");
    });
    const content =
      `<svg x="0" y="${K.f(S.barTop)}" width="${S.W}" height="${S.H}" viewBox="0 0 ${S.W} ${S.H}" overflow="hidden">` +
      defs() + `<rect width="${S.W}" height="${S.H}" fill="${S.theme.ink}"/>` + body + credits + `</svg>`;
    return (
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${S.FW} ${S.FH}" preserveAspectRatio="xMidYMid meet" shape-rendering="geometricPrecision">` +
      `<rect width="${S.FW}" height="${S.FH}" fill="${S.cfg.letterbox.color}"/>` + content + `</svg>`
    );
  }

  function draw(t, force) {
    if (!force && Math.abs(t - S.last) < 1e-6) return;
    S.last = t;
    S.t = t;
    const markup = frame(t);
    if (markup === S.lastMarkup) return;
    S.stage.innerHTML = markup;
    S.lastMarkup = markup;
  }

  // ---------- clock ----------
  /** Sin audio usable (no carga o el navegador bloquea): sigue con el reloj interno desde el mismo instante. */
  function dropAudio() {
    if (!S.audio || !S.audio.src) return;
    const t = S.audio.currentTime || S.base;
    S.audio.removeAttribute("src");
    S.audio.load();
    S.base = t;
    S.t0 = performance.now();
    console.warn("[stencil] audio no disponible; reloj interno");
  }
  const now = () => {
    if (S.audio && S.audio.src) return S.audio.currentTime;
    return S.playing ? S.base + (performance.now() - S.t0) / 1000 : S.base;
  };
  function scheduleTick() {
    S.raf = requestAnimationFrame(tick);
  }
  function tick() {
    S.raf = null;
    if (!S.playing) return;
    const t = now();
    // ?scene=<id> or ?loop=1: repeat a range instead of stopping (preview and component review)
    if (S.range && t >= S.range[1]) {
      api.seek(S.range[0]);
      S.playing = true;
      if (S.audio && S.audio.src) S.audio.play().catch(dropAudio);
      scheduleTick();
      return;
    }
    if (t >= S.duration) {
      S.playing = false;
      S.base = S.duration;
      draw(S.duration - 1e-4, true);
      if (S.ended) S.ended();
      return;
    }
    draw(t);
    scheduleTick();
  }
  const api = {
    get total() { return S.duration; },
    duration: () => S.duration,
    scenes: () => S.tl.scenes.map((s) => ({ id: s.id, type: s.type, t0: s.start, t1: s.end })),
    currentTime: () => now(),
    play() {
      if (S.playing) return;
      if (S.base >= S.duration - 0.01) api.seek(0);
      S.playing = true;
      S.t0 = performance.now();
      if (S.audio && S.audio.src) S.audio.play().catch(dropAudio);
      scheduleTick();
    },
    pause() {
      S.base = now();
      S.playing = false;
      if (S.raf !== null) {
        cancelAnimationFrame(S.raf);
        S.raf = null;
      }
      if (S.audio && S.audio.src) S.audio.pause();
    },
    seek(t) {
      S.base = K.clamp(+t || 0, 0, S.duration);
      S.t0 = performance.now();
      if (S.audio && S.audio.src) S.audio.currentTime = S.base;
      draw(Math.min(S.base, S.duration - 1e-4), true);
    },
    setVolume(v) {
      if (S.audio) S.audio.volume = K.clamp(v);
    },
    onEnded(cb) {
      S.ended = cb;
    },
    render: (t) => frame(t),
  };

  // ---------- boot ----------
  async function boot() {
    S.stage = document.getElementById("stage");
    const base = document.currentScript ? document.currentScript.src : location.href;
    const here = (rel) => resolve(location.href, rel);
    S.cfg = await getJSON(here("data/config.json"));
    S.shapes = await getJSON(here("data/shapes.json"));
    const catalog = await getJSON(here("data/components.json"));
    const tlUrl = here(qs.get("timeline") || S.cfg.defaultTimeline);
    S.tl = await loadTimeline(tlUrl);

    const themeId = qs.get("theme") || S.tl.theme || S.cfg.defaultTheme;
    S.theme = S.cfg.themes[themeId] || S.cfg.themes[S.cfg.defaultTheme];
    const fmtId = qs.get("showcase") === "1" ? "16x9" : (qs.get("format") || S.tl.format || "16x9");
    S.fmt = S.cfg.formats[fmtId] || S.cfg.formats["16x9"];
    S.FW = S.fmt.frame[0];
    S.FH = S.fmt.frame[1];
    S.W = S.FW;
    S.H = Math.min(S.FH, Math.round(S.FW / (S.fmt.aspect || S.FW / S.FH)));
    S.barTop = Math.round((S.FH - S.H) / 2);
    S.duration = S.tl.duration || S.tl.scenes[S.tl.scenes.length - 1].end;

    // components (only the ones the timeline uses + transitions are built in)
    const used = new Set(S.tl.scenes.map((s) => s.type));
    for (const c of catalog.components) if (used.has(c.type)) await loadScript(here(c.file));

    // biblioteca de siluetas PNG (medios en el perfil, fuera de src/). ?lib=<url base> la cambia.
    const lib = S.cfg.library || {};
    const libBase = qs.get("lib") || lib.base;
    if (libBase) {
      try {
        S.libBase = resolve(location.href, libBase.endsWith("/") ? libBase : libBase + "/");
        S.lib = await getJSON(qs.get("lib") || !lib.catalog ? S.libBase + "catalogo.json" : resolve(location.href, lib.catalog));
        // todas las imágenes decodificadas antes del primer cuadro: ningún cuadro sale sin su silueta
        S.imgs = await Promise.all(Object.values(S.lib.items).map((it) => {
          const im = new Image();
          im.src = S.libBase + it.file;
          return im.decode().then(() => im, () => { S.libFailed.push(it.file); console.warn("[stencil] silueta no cargó", it.file); return im; });
        }));
      } catch (e) {
        console.warn("[stencil] biblioteca de siluetas no disponible; se usan las figuras vectoriales", e);
        S.lib = null;
      }
    }

    // fonts must be ready before the first frame (deterministic text metrics)
    const ty = S.cfg.typography;
    try {
      await Promise.all(ty.preload.map((f) => document.fonts.load(f)));
      await document.fonts.ready;
    } catch (e) {}

    // audio (optional)
    const audioOverride = qs.get("audio");
    const audioSrc = audioOverride === "0" ? null : audioOverride || S.tl.audio;
    S.audio = document.getElementById("audio");
    if (audioSrc && S.audio) {
      S.audio.src = here(audioSrc);
      S.audio.addEventListener("ended", () => S.ended && S.ended());
      S.audio.addEventListener("error", dropAudio);
    }

    root.__promoInfo = {
      engine: "stencil",
      template: S.cfg.id,
      name: S.tl.name,
      theme: themeId,
      format: fmtId,
      duration: S.duration,
      scenes: S.tl.scenes.map((s) => ({ id: s.id, type: s.type, start: s.start, end: s.end })),
      palette: S.theme,
      letterbox: S.cfg.letterbox.color,
      font: S.cfg.typography.family,
      library: S.lib ? S.libBase : null,
      libraryFailed: S.libFailed,
      setRange(a, b) {
        S.range = a === null ? null : [a, b];
      },
    };
    root.__promo = api;

    const only = qs.get("scene");
    if (only) {
      const sc = S.tl.scenes.find((s) => s.id === only || s.type === only);
      if (sc) S.range = [sc.start, sc.end];
    } else if (qs.get("loop") === "1") S.range = [0, S.duration];

    const position = qs.get("framePosition");
    const previewStill = qs.get("showcase") === "1" && (qs.has("still") || qs.get("autoplay") === "0");
    const still = qs.get("t") ?? (previewStill ? String(position === "first" ? 0 : position === "last" ? S.duration - 0.001 : S.duration / 2) : null);
    if (still !== null) {
      api.seek(parseFloat(still));
    } else {
      api.seek(S.range ? S.range[0] : 0);
      if (qs.get("controls") === "1" && root.NexaPlayerBridge) root.NexaPlayerBridge.attach(api);
      else if (qs.get("autoplay") !== "0") api.play();
    }
    document.documentElement.dataset.ready = "1";
    if (qs.get("showcase") === "1") parent.postMessage({type: "nexa-animation-ready"}, location.origin);
  }

  Stencil.boot = () =>
    boot().catch((e) => {
      console.error(e);
      document.documentElement.dataset.ready = "error";
      if (qs.get("showcase") === "1") parent.postMessage({type: "nexa-animation-error"}, location.origin);
      const st = document.getElementById("stage");
      if (st) st.innerHTML = `<pre style="color:#f55;font:16px monospace;padding:20px">${K.esc(e.message)}</pre>`;
    });
})(window);
