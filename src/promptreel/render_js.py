"""In-browser scene renderer for the Offline motion provider.

Builds an animated scene from the prompt's words, applies the chosen camera move and style,
draws it on a canvas at 30 fps and records the canvas to a video file with MediaRecorder.
"""

RENDER_JS = r"""
const Motion = (() => {
  // ---------- small helpers ----------
  function hash(s){ let h = 2166136261; for (const c of s){ h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(seed){ let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const hex = c => { const n = parseInt(c.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
  const mixv = (a, b, t) => { const A = hex(a), B = hex(b); return A.map((v, i) => Math.round(v + (B[i] - v) * t)); };
  const mix = (a, b, t) => "rgb(" + mixv(a, b, t).join(",") + ")";
  const rgba = (c, a) => { const A = hex(c); return `rgba(${A[0]},${A[1]},${A[2]},${a})`; };
  const ease = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  const PAL = {
    night: {sky:["#060a1c","#14214a","#2b3d6e"], sun:"#f4efdf", glow:"#9db3ff", land:"#070a16", haze:"#2b3d6e", water:"#0a1330", moon:true, sunY:.2},
    dusk:  {sky:["#221640","#9a3e67","#f8a45a"], sun:"#ffdc8e", glow:"#ff9a58", land:"#1b1025", haze:"#c26a6c", water:"#3a2142", sunY:.55},
    dawn:  {sky:["#2c3d73","#d797a6","#ffe3b6"], sun:"#fff4d2", glow:"#ffc69c", land:"#1e2135", haze:"#d6a7b4", water:"#565c86", sunY:.5},
    day:   {sky:["#2c6cc0","#84bdea","#e2f2fb"], sun:"#fffbea", glow:"#ffffff", land:"#24452f", haze:"#b8d7ea", water:"#3b76a8", sunY:.16},
  };
  const COLORS = {red:"#c8463d", blue:"#3f6fc4", green:"#4e9a62", black:"#24232a", white:"#f1eee8", ceramic:"#efe9df",
    gold:"#c9a24a", silver:"#b9bec7", pink:"#e59ab4", yellow:"#e8c24a", orange:"#e0823c", purple:"#7d5bb5", teal:"#3a9a9a",
    glass:"#cfe3ea", wooden:"#9a6b43", wood:"#9a6b43", leather:"#7a4a2e"};

  // ---------- scene description from the prompt ----------
  function build(prompt, style, camera, aspect, seed){
    const p = " " + (prompt || "").toLowerCase() + " ";
    const words = new Set(p.match(/[a-z]+/g) || []);
    // whole words, so "valleys" never matches "alley"; a trailing * allows any ending, a space means a phrase
    const has = (...w) => w.some(x => x.includes(" ") ? p.includes(" " + x.trim() + " ") || p.includes(" " + x.trim())
      : x.endsWith("*") ? [...words].some(v => v.startsWith(x.slice(0, -1))) : words.has(x) || words.has(x + "s") || words.has(x + "es"));
    const r = rng(hash(p) ^ (seed || 0) * 2654435761);
    const tod = has("night","midnight","starry","star","moon","moonlit","neon","nocturnal","aurora") ? "night"
      : has("sunset","dusk","evening","golden hour","twilight") ? "dusk"
      : has("sunrise","dawn","morning","daybreak") ? "dawn" : "day";
    const pal = {...PAL[tod]};
    const snowy = has("snow*","winter","frozen","icy","ice","blizzard","glacier");
    const desert = has("desert","dune","sahara","sand","sandy");
    if (snowy) pal.land = tod === "night" ? "#25304c" : tod === "day" ? "#e6edf5" : "#9a8aa8";
    else if (desert) pal.land = tod === "night" ? "#2a1f2a" : "#b5793f";
    else if (has("forest","jungle","rice","field","meadow","valley","garden","grass","tea") && tod !== "day") pal.land = tod === "night" ? "#0b140f" : "#24352a";
    else if (tod === "day" && has("forest","jungle","rice","field","meadow","valley","garden","grass","tea")) pal.land = "#2e5d36";
    const S = {p, tod, pal, style, camera, aspect, layers: [], parts: {}, r};
    S.water = has("sea","ocean","beach","wave","river","lake","water","harbor","harbour","coast","pond","reflection","bay","canal","waterfront","shore");
    S.city = has("city","skyline","street","neon","building","downtown","rooftop","alley","tower","metropolis");
    const mountains = has("mountain","peak","alps","valley","cliff","volcano","terraced","canyon","ridge","fjord");
    const forest = has("forest","tree","woods","jungle","pine","grove","orchard");
    S.product = style === "product" || has("product shot","studio shot","turntable");
    S.color = Object.keys(COLORS).find(k => words.has(k));
    S.shape = has("cup","mug","teacup") ? "mug" : has("bottle","perfume","flask") ? "bottle" : has("can","soda","tin") ? "can"
      : has("phone","box","book","tablet","card","watch") ? "box" : has("cup") ? "mug" : "sphere";
    S.steam = has("steam*","hot","coffee","tea");
    S.horizon = S.water ? .6 : .64;
    const A = aspect === "9:16" ? 9/16 : aspect === "1:1" ? 1 : 16/9;
    S.A = A;
    const ridge = (d, amp, base, sharp) => {
      const f = [1,2,3].map(() => ({k: 2 + r() * 5, ph: r() * 6.28})), pts = [];
      for (let x = -0.7 * A; x <= 1.7 * A + .01; x += 0.006){
        let v = 0, w = [.55,.3,.15];
        f.forEach((q, i) => { const s = Math.sin(x * q.k * (i + 1) + q.ph); v += w[i] * ((1 - sharp) * (s * .5 + .5) + sharp * (1 - Math.abs(s))); });
        pts.push([x, base - amp * v]);
      }
      S.layers.push({kind:"ridge", d, pts});
    };
    if (!S.product){
      if (mountains || (!S.city && !desert)) ridge(.05, mountains ? .34 : .12, S.horizon, mountains ? .9 : .15);
      if (mountains) ridge(.3, .22, S.horizon + .02, .7);
      if (desert){ ridge(.2, .07, S.horizon + .01, 0); ridge(.55, .09, S.horizon + .12, 0); }
      if (S.city){
        const b = [], base = S.horizon + (S.water ? 0 : .04);
        for (let x = -0.7 * A; x < 1.7 * A;){ const w = .025 + r() * .05, h = .07 + Math.pow(r(), 1.6) * .32;
          const wins = []; for (let wy = base - h + .012; wy < base - .01; wy += .018) for (let wx = x + .006; wx < x + w - .006; wx += .012) if (r() < .45) wins.push([wx, wy, r()]);
          b.push({x, w, h, wins, spire: r() < .12}); x += w + r() * .006; }
        S.layers.push({kind:"city", d: .4, base, b});
      }
      if (!S.water){
        if (forest){ const t = []; for (let x = -0.7 * A; x < 1.7 * A; x += .012 + r() * .02) t.push([x, .04 + r() * .05]); S.layers.push({kind:"trees", d:.6, base:S.horizon + .1, t}); }
        ridge(.85, .05, S.horizon + .2, 0);
        if (forest){ const t = []; for (let x = -0.7 * A; x < 1.7 * A; x += .05 + r() * .08) t.push([x, .12 + r() * .14]); S.layers.push({kind:"trees", d:.97, base:1.02, t}); }
      }
    }
    // particles and atmosphere
    const P = S.parts;
    if (tod === "night") P.stars = Array.from({length: 260}, () => [r() * 2.4 * A - .7 * A, r() * S.horizon, r() * 1.4 + .3, r() * 6.28]);
    if (has("aurora","northern lights")) P.aurora = true;
    if (!has("clear sky","cloudless") && (tod !== "night" || has("cloud"))) P.clouds = Array.from({length: has("cloud","overcast","storm") ? 12 : 6}, () =>
      ({x: r() * 2.4 * A - .7 * A, y: .06 + r() * (S.horizon - .25), w: .18 + r() * .3, v: .006 + r() * .012}));
    if (has("rain","raining","rainy","storm*","drizzle","downpour")) P.rain = Array.from({length: 420}, () => [r(), r(), .6 + r() * .4]);
    if (snowy && has("snowing","blizzard","snowfall","falling","snowflake")) P.snow = Array.from({length: 300}, () => [r(), r(), .4 + r() * .9, r() * 6.28]);
    if (has("lantern","firefl*","candle","light","ember","spark","glow*")) P.lights = Array.from({length: has("lantern") ? 34 : 70}, () =>
      [r() * 2.2 * A - .6 * A, .35 + r() * .7, .4 + r() * .9, r() * 6.28, has("lantern")]);
    if (has("bird","gull","seagull","flock","crane","eagle")) P.birds = Array.from({length: 9}, () => [r() * .5 - .3, .15 + r() * .2, .7 + r() * .6, r() * 6.28]);
    if (has("fog*","mist*","haze","hazy")) P.fog = true;
    S.sun = {x: .28 * A + r() * .44 * A, y: pal.sunY};
    return S;
  }

  // ---------- camera ----------
  function cam(S, t){
    let zoom = 1, pan = 0, sx = 0, sy = 0, rot = 0;
    const c = S.camera;
    if (c === "push") zoom = 1 + .2 * ease(t);
    else if (c === "pan") pan = -.22 + .44 * ease(t);
    else if (c === "orbit"){ pan = .2 * Math.sin((t - .5) * Math.PI); zoom = 1.08 - .04 * Math.cos(t * Math.PI * 2); rot = .012 * Math.sin(t * Math.PI * 2); }
    else if (c === "tracking") pan = -.34 + .68 * t;
    else if (c === "static") {}
    else if (S.style === "drone"){ pan = -.18 + .36 * t; zoom = 1.12 - .1 * t; }
    else { zoom = 1 + .07 * t; pan = -.04 + .08 * t; }
    if (c === "handheld" || S.style === "documentary"){ const k = t * 40; sx = (Math.sin(k * 1.3) + Math.sin(k * 2.9) * .5) * .004; sy = (Math.sin(k * 1.7 + 1) + Math.sin(k * 3.7) * .5) * .004; rot += Math.sin(k * .9) * .003; }
    return {zoom, pan, sx, sy, rot};
  }

  // ---------- drawing ----------
  function noiseTile(gray){
    const c = document.createElement("canvas"); c.width = c.height = 256; const x = c.getContext("2d"), d = x.createImageData(256, 256);
    for (let i = 0; i < d.data.length; i += 4){ const v = gray ? 200 + Math.random() * 55 : Math.random() * 255; d.data[i] = d.data[i+1] = d.data[i+2] = v; d.data[i+3] = 255; }
    x.putImageData(d, 0, 0); return c;
  }
  const NOISE = {}; const tile = g => NOISE[g] || (NOISE[g] = noiseTile(g));
  const mk = (w, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; };
  // Grain frames with the strength baked into alpha, so drawing them needs no blend mode.
  const GRAIN = {};
  function grainFrames(W, H){
    const key = W + "x" + H; if (GRAIN[key]) return GRAIN[key];
    const frames = [];
    for (let f = 0; f < 4; f++){ const c = mk(W, H), x = c.getContext("2d"), d = x.createImageData(c.width, c.height);
      for (let i = 0; i < d.data.length; i += 4){ const v = Math.random() < .5 ? 0 : 255; d.data[i] = d.data[i+1] = d.data[i+2] = v; d.data[i+3] = Math.random() * 60; }
      x.putImageData(d, 0, 0); frames.push(c); }
    return GRAIN[key] = frames;
  }
  // A soft cloud drawn once with blur, then reused every frame as a sprite.
  function cloudSprite(S, c, U, cel){
    S.sprites = S.sprites || {}; const key = c.w + ":" + U + ":" + cel; if (S.sprites[key]) return S.sprites[key];
    const col = S.tod === "dusk" ? "#f6b49a" : S.tod === "dawn" ? "#f9d9d4" : S.tod === "night" ? "#3a4870" : "#ffffff";
    const pad = U * .05, cv = mk(c.w * 1.25 * U + pad * 2, c.w * .4 * U + pad * 2), x = cv.getContext("2d");
    if (!cel) x.filter = "blur(" + Math.round(U * .012) + "px)";
    x.fillStyle = rgba(col, cel ? .95 : .8);
    for (let k = 0; k < 5; k++){ x.beginPath(); x.ellipse(pad + c.w * .22 * U + c.w * (k / 5) * U, pad + c.w * .2 * U - .012 * Math.sin(k * 2.1) * U, c.w * .22 * U, c.w * .09 * U * (1 + (k % 2) * .4), 0, 0, 7); x.fill(); }
    return S.sprites[key] = {cv, pad, ox: c.w * .22 * U, oy: c.w * .2 * U};
  }

  function frame(S, ctx, W, H, t, sec){
    const P = S.pal, cel = S.style === "anime" || S.style === "pixel", C = cam(S, t), U = H;   // 1 world unit = canvas height
    const layerT = d => { const p = .08 + .92 * d, z = 1 + (C.zoom - 1) * (.35 + .65 * d);
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.translate(W / 2 + C.sx * W, H / 2 + C.sy * H); ctx.rotate(C.rot); ctx.scale(z, z);
      ctx.translate(-W / 2 - C.pan * p * W, -H / 2); };
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (S.product) return product(S, ctx, W, H, t, sec, C);
    // sky
    const g = ctx.createLinearGradient(0, 0, 0, H * S.horizon);
    if (cel){ g.addColorStop(0, P.sky[0]); g.addColorStop(.33, P.sky[0]); g.addColorStop(.331, P.sky[1]); g.addColorStop(.7, P.sky[1]); g.addColorStop(.701, P.sky[2]); g.addColorStop(1, P.sky[2]); }
    else { g.addColorStop(0, P.sky[0]); g.addColorStop(.55, P.sky[1]); g.addColorStop(1, P.sky[2]); }
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    // stars
    if (S.parts.stars){ layerT(0); for (const [x, y, s, ph] of S.parts.stars){ ctx.fillStyle = `rgba(255,255,240,${.35 + .45 * Math.sin(sec * 2 + ph) ** 2})`; ctx.fillRect(x * U, y * U, s * U / 900, s * U / 900); } }
    if (S.parts.aurora){
      const q = 8, ac = S.auroraCanvas || (S.auroraCanvas = mk(W / q, H / q)), ax = ac.getContext("2d");
      ax.setTransform(1, 0, 0, 1, 0, 0); ax.clearRect(0, 0, ac.width, ac.height); ax.scale(1 / q, 1 / q);
      ax.translate(-C.pan * .1 * W, 0); ax.lineCap = "round";
      for (let k = 0; k < 3; k++){ ax.beginPath(); for (let x = -.6 * S.A; x < 1.6 * S.A; x += .02){ const y = .18 + k * .05 + .05 * Math.sin(x * 3 + sec * .5 + k) + .02 * Math.sin(x * 9 - sec); x === -.6 * S.A ? ax.moveTo(x * U, y * U) : ax.lineTo(x * U, y * U); }
        ax.strokeStyle = k === 1 ? "rgba(150,120,255,.35)" : "rgba(90,255,170,.4)"; ax.lineWidth = U * .07; ax.stroke(); }
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = "lighter"; ctx.imageSmoothingQuality = "high"; ctx.drawImage(ac, 0, 0, W, H);
      ctx.globalCompositeOperation = "source-over"; }
    // sun or moon with glow
    layerT(.03);
    const sx = S.sun.x * U, sy = (S.sun.y + (S.tod === "dusk" ? .04 * t : S.tod === "dawn" ? -.04 * t : 0)) * U, sr = U * (P.moon ? .045 : .06);
    const gl = ctx.createRadialGradient(sx, sy, sr * .5, sx, sy, sr * 7); gl.addColorStop(0, rgba(P.glow, .55)); gl.addColorStop(1, rgba(P.glow, 0));
    ctx.fillStyle = gl; ctx.fillRect(sx - sr * 7, sy - sr * 7, sr * 14, sr * 14);
    ctx.fillStyle = P.sun; ctx.beginPath(); ctx.arc(sx, sy, sr, 0, 7); ctx.fill();
    if (P.moon){ ctx.fillStyle = rgba(P.sky[1], .5); ctx.beginPath(); ctx.arc(sx + sr * .35, sy - sr * .2, sr * .85, 0, 7); ctx.fill(); }
    // clouds
    if (S.parts.clouds){ layerT(.12);
      for (const c of S.parts.clouds){ const x = ((c.x + c.v * sec + .7 * S.A) % (2.4 * S.A)) - .7 * S.A, sp = cloudSprite(S, c, U, cel);
        ctx.drawImage(sp.cv, x * U - sp.pad, c.y * U - sp.oy - sp.pad); } }
    // land layers
    const far = S.layers.filter(l => l.d <= .5), near = S.layers.filter(l => l.d > .5);
    for (const L of far) drawLayer(S, ctx, L, layerT, U, sec, cel);
    // water with mirrored, rippling reflection
    if (S.water){
      const zf = 1 + (C.zoom - 1) * .35, hy = Math.round(H / 2 + (S.horizon * H - H / 2) * zf + C.sy * H);
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      const strip = Math.max(2, Math.round(H / 360)), snap = S.snap || (S.snap = mk(W, H)), sx2 = snap.getContext("2d");
      sx2.clearRect(0, 0, W, hy); sx2.drawImage(ctx.canvas, 0, 0, W, hy, 0, 0, W, hy);  // one copy per frame
      for (let y = hy; y < H; y += strip){ const depth = (y - hy) / (H - hy), src = hy - (y - hy) * .9 - strip;
        if (src < 0) break; const off = Math.sin(y * .09 + sec * 3) * (2 + depth * 10) * (H / 720);
        ctx.globalAlpha = .55 - depth * .25; ctx.drawImage(snap, 0, src, W, strip, off, y, W, strip); }
      ctx.globalAlpha = 1;
      const wg = ctx.createLinearGradient(0, hy, 0, H); wg.addColorStop(0, rgba(P.water, .35)); wg.addColorStop(1, rgba(P.water, .9));
      ctx.fillStyle = wg; ctx.fillRect(0, hy, W, H - hy);
      // sun glitter
      layerT(.03); const sxx = S.sun.x * U;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      const sxs = (sxx - W / 2 - C.pan * .08 * W) * zf + W / 2;
      for (let k = 0; k < 60; k++){ const yy = hy + (k / 60) ** 1.6 * (H - hy), w = (8 + k * 2.2) * (H / 720) * (.6 + .4 * Math.sin(sec * 4 + k * 1.7));
        ctx.fillStyle = rgba(P.sun, .55 - k / 140); ctx.fillRect(sxs - w / 2 + Math.sin(k * 3.1 + sec * 2) * k * .6 * (H / 720), yy, w, Math.max(1, H / 600)); }
      for (let k = 0; k < 40; k++){ const yy = hy + ((k * 37) % 100) / 100 * (H - hy), xx = ((k * 61 + sec * 20) % 100) / 100 * W;
        ctx.fillStyle = "rgba(255,255,255,.07)"; ctx.fillRect(xx, yy, W * .08, Math.max(1, H / 700)); }
    }
    for (const L of near) drawLayer(S, ctx, L, layerT, U, sec, cel);
    // atmosphere and particles
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (S.parts.fog){ for (let k = 0; k < 3; k++){ const y = H * (S.horizon - .06 + k * .07), x = ((sec * 18 * (k + 1)) % W);
      const fg = ctx.createLinearGradient(0, y - H * .08, 0, y + H * .08); fg.addColorStop(0, rgba(P.haze, 0)); fg.addColorStop(.5, rgba(P.haze, .45)); fg.addColorStop(1, rgba(P.haze, 0));
      ctx.fillStyle = fg; ctx.fillRect(x - W, y - H * .08, W * 2.2, H * .16); } }
    if (S.parts.lights){ layerT(.7); ctx.globalCompositeOperation = "lighter";
      for (const [x0, y0, s, ph, lantern] of S.parts.lights){ const y = ((y0 - sec * .025 * s) % 1.1 + 1.1) % 1.1 - .05, x = x0 + .01 * Math.sin(sec * .8 + ph);
        const rr = (lantern ? .016 : .006) * s * U, a = lantern ? .9 : .5 + .5 * Math.sin(sec * 3 + ph) ** 2;
        const lg = ctx.createRadialGradient(x * U, y * U, 0, x * U, y * U, rr * 4); lg.addColorStop(0, `rgba(255,214,130,${a})`); lg.addColorStop(.25, `rgba(255,160,70,${a * .5})`); lg.addColorStop(1, "rgba(255,120,40,0)");
        ctx.fillStyle = lg; ctx.fillRect(x * U - rr * 4, y * U - rr * 4, rr * 8, rr * 8); }
      ctx.globalCompositeOperation = "source-over"; }
    if (S.parts.birds){ layerT(.5); ctx.strokeStyle = S.tod === "day" ? "rgba(30,35,45,.8)" : "rgba(20,15,25,.85)"; ctx.lineWidth = U * .0025; ctx.lineCap = "round";
      for (const [x0, y0, s, ph] of S.parts.birds){ const x = (x0 + sec * .03 * s) * S.A, y = y0 + .01 * Math.sin(sec + ph), f = Math.sin(sec * 7 * s + ph) * .006 * s, w = .012 * s;
        ctx.beginPath(); ctx.moveTo((x - w) * U, (y - f) * U); ctx.quadraticCurveTo((x - w / 2) * U, (y - .004) * U, x * U, y * U); ctx.quadraticCurveTo((x + w / 2) * U, (y - .004) * U, (x + w) * U, (y - f) * U); ctx.stroke(); } }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (S.parts.rain){ ctx.strokeStyle = "rgba(200,215,235,.35)"; ctx.lineWidth = Math.max(1, H / 900); ctx.beginPath();
      for (const [x0, y0, s] of S.parts.rain){ const y = ((y0 + sec * 1.6 * s) % 1) * H, x = ((x0 + y / H * .08) % 1) * W; ctx.moveTo(x, y); ctx.lineTo(x - H * .008 * s, y + H * .045 * s); } ctx.stroke();
      ctx.fillStyle = "rgba(40,50,70,.15)"; ctx.fillRect(0, 0, W, H); }
    if (S.parts.snow){ ctx.fillStyle = "rgba(255,255,255,.85)";
      for (const [x0, y0, s, ph] of S.parts.snow){ const y = ((y0 + sec * .07 * s) % 1) * H, x = ((x0 + .02 * Math.sin(sec + ph)) % 1 + 1) % 1 * W;
        ctx.beginPath(); ctx.arc(x, y, s * H / 400, 0, 7); ctx.fill(); } }
  }

  function drawLayer(S, ctx, L, layerT, U, sec, cel){
    const P = S.pal, col = mix(P.haze, P.land, .25 + .75 * L.d);
    layerT(L.d);
    ctx.fillStyle = col;
    if (L.kind === "ridge"){
      ctx.beginPath(); ctx.moveTo(L.pts[0][0] * U, 2 * U); for (const [x, y] of L.pts) ctx.lineTo(x * U, y * U); ctx.lineTo(L.pts[L.pts.length - 1][0] * U, 2 * U); ctx.closePath();
      if (!cel){ const lg = ctx.createLinearGradient(0, (L.pts[0][1] - .2) * U, 0, (L.pts[0][1] + .4) * U); lg.addColorStop(0, mix(P.haze, P.land, .1 + .7 * L.d)); lg.addColorStop(1, mix(P.haze, P.land, .45 + .55 * L.d)); ctx.fillStyle = lg; }
      ctx.fill();
      if (cel){ ctx.strokeStyle = "rgba(10,8,20,.45)"; ctx.lineWidth = U * .003; ctx.stroke(); }
    } else if (L.kind === "city"){
      for (const b of L.b){ ctx.fillStyle = col; ctx.fillRect(b.x * U, (L.base - b.h) * U, b.w * U, (b.h + 1) * U);
        if (b.spire){ ctx.fillRect((b.x + b.w / 2 - .002) * U, (L.base - b.h - .05) * U, .004 * U, .05 * U); }
        if (cel){ ctx.strokeStyle = "rgba(10,8,20,.5)"; ctx.lineWidth = U * .002; ctx.strokeRect(b.x * U, (L.base - b.h) * U, b.w * U, b.h * U); }
        const lit = S.tod === "night" || S.tod === "dusk";
        for (const [wx, wy, k] of b.wins){ if (!lit && k > .25) continue; const on = lit ? (Math.sin(sec * .3 + k * 40) > -.7) : true;
          if (!on) continue; ctx.fillStyle = lit ? (k > .8 ? "rgba(140,220,255,.9)" : "rgba(255,206,120,.85)") : "rgba(190,215,235,.35)"; ctx.fillRect(wx * U, wy * U, .005 * U, .007 * U); } }
    } else if (L.kind === "trees"){
      for (const [x, h] of L.t){ const by = L.base * U, w = h * .45 * U;
        ctx.beginPath(); for (let k = 0; k < 3; k++){ const ty = by - h * U * (.35 + k * .3), bw = w * (1 - k * .25);
          ctx.moveTo(x * U - bw / 2, ty + h * U * .35); ctx.lineTo(x * U, ty - h * U * .15); ctx.lineTo(x * U + bw / 2, ty + h * U * .35); }
        ctx.rect(x * U - w * .06, by - h * U * .2, w * .12, h * U * .3); ctx.fill();
        if (cel){ ctx.strokeStyle = "rgba(10,8,20,.4)"; ctx.lineWidth = U * .002; ctx.stroke(); } }
    }
  }

  function product(S, ctx, W, H, t, sec, C){
    const dark = S.tod === "night";
    const bg = ctx.createRadialGradient(W / 2, H * .38, 0, W / 2, H * .45, Math.max(W, H) * .8);
    bg.addColorStop(0, dark ? "#3a3542" : "#f3eee7"); bg.addColorStop(1, dark ? "#0c0b10" : "#a39c93");
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    const floorY = H * .7; const fg = ctx.createLinearGradient(0, floorY, 0, H); fg.addColorStop(0, dark ? "rgba(0,0,0,.2)" : "rgba(255,255,255,.25)"); fg.addColorStop(1, "rgba(0,0,0,.35)");
    ctx.fillStyle = fg; ctx.fillRect(0, floorY, W, H - floorY);
    const z = C.zoom, cx = W / 2 + C.sx * W - C.pan * W * .2, s = Math.min(W, H) * .22 * z, a = t * Math.PI * 1.2 + .4;
    const base = S.color ? COLORS[S.color] : (S.shape === "mug" ? COLORS.ceramic : "#c9b39b");
    // soft contact shadow
    const sh = ctx.createRadialGradient(cx, floorY, 0, cx, floorY, s * 1.3); sh.addColorStop(0, "rgba(0,0,0,.45)"); sh.addColorStop(1, "rgba(0,0,0,0)");
    ctx.save(); ctx.translate(cx, floorY); ctx.scale(1, .18); ctx.translate(-cx, -floorY); ctx.fillStyle = sh; ctx.fillRect(cx - s * 1.4, floorY - s * 1.4, s * 2.8, s * 2.8); ctx.restore();
    const body = (top, bot, rx) => { const hl = .5 + .38 * Math.sin(a), lg = ctx.createLinearGradient(cx - rx, 0, cx + rx, 0);
      lg.addColorStop(0, mix(base, "#000000", .55)); lg.addColorStop(clamp(hl - .25, .01, .98), base); lg.addColorStop(clamp(hl, .02, .99), mix(base, "#ffffff", .7));
      lg.addColorStop(clamp(hl + .08, .03, .995), base); lg.addColorStop(1, mix(base, "#000000", .6)); return lg; };
    const drawObj = () => {
      if (S.shape === "sphere"){ const r = s * .75, cy = floorY - r; const hx = cx + Math.sin(a) * r * .45;
        const g = ctx.createRadialGradient(hx - r * .2, cy - r * .35, r * .05, cx, cy, r); g.addColorStop(0, mix(base, "#ffffff", .8)); g.addColorStop(.35, base); g.addColorStop(1, mix(base, "#000000", .65));
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r, 0, 7); ctx.fill(); return; }
      if (S.shape === "box"){ const w = s * .7, h = s * 1.4, d = s * .12, c = Math.cos(a), sn = Math.sin(a);
        const fw = Math.abs(c) * w, sw = Math.abs(sn) * d * 3, x0 = cx - (fw + sw) / 2, top = floorY - h;
        ctx.fillStyle = body(0, 0, fw / 2); ctx.beginPath(); ctx.roundRect(c > 0 ? x0 : x0 + sw, top, fw, h, s * .06); ctx.fill();
        ctx.fillStyle = mix(base, "#000000", .45); ctx.fillRect(c > 0 ? x0 + fw : x0, top + s * .03, sw, h - s * .06);
        if (S.p.includes("phone") && c > 0){ ctx.fillStyle = "rgba(10,12,18,.92)"; ctx.beginPath(); ctx.roundRect(x0 + fw * .06, top + h * .03, fw * .88, h * .94, s * .05); ctx.fill();
          const sg = ctx.createLinearGradient(x0, top, x0 + fw, top + h); sg.addColorStop(0, "rgba(255,255,255,0)"); sg.addColorStop(clamp(.5 + .4 * sn, 0, 1), "rgba(255,255,255,.18)"); sg.addColorStop(1, "rgba(255,255,255,0)"); ctx.fillStyle = sg; ctx.fill(); }
        return; }
      const tall = S.shape === "bottle" ? 1.9 : S.shape === "can" ? 1.35 : 1.0, rx = s * (S.shape === "bottle" ? .42 : .55), h = s * tall, top = floorY - h, ry = rx * .22;
      const handle = side => { if (S.shape !== "mug") return; const hx = cx + Math.sin(a) * rx * 1.05; const vis = Math.cos(a);
        if ((side === "back" && vis < 0) || (side === "front" && vis >= 0)){ ctx.strokeStyle = mix(base, "#000000", vis < 0 ? .45 : .15); ctx.lineWidth = s * .09;
          ctx.beginPath(); ctx.ellipse(hx + Math.sign(Math.sin(a) || 1) * rx * .18 * Math.abs(Math.sin(a)), top + h * .5, rx * .32 * Math.abs(Math.sin(a)) + s * .02, h * .26, 0, 0, 7); ctx.stroke(); } };
      handle("back");
      ctx.fillStyle = body(0, 0, rx);
      ctx.beginPath(); ctx.moveTo(cx - rx, top); ctx.lineTo(cx - rx, floorY - ry); ctx.ellipse(cx, floorY - ry, rx, ry, 0, Math.PI, 0, true); ctx.lineTo(cx + rx, top); ctx.closePath(); ctx.fill();
      if (S.shape === "bottle"){ ctx.beginPath(); ctx.moveTo(cx - rx, top); ctx.quadraticCurveTo(cx - rx, top - s * .35, cx - rx * .35, top - s * .45); ctx.lineTo(cx - rx * .35, top - s * .7);
        ctx.lineTo(cx + rx * .35, top - s * .7); ctx.lineTo(cx + rx * .35, top - s * .45); ctx.quadraticCurveTo(cx + rx, top - s * .35, cx + rx, top); ctx.closePath(); ctx.fill();
        ctx.fillStyle = mix(base, "#000000", .5); ctx.fillRect(cx - rx * .38, top - s * .82, rx * .76, s * .14); }
      else { ctx.fillStyle = mix(base, S.shape === "mug" ? "#3b2416" : "#ffffff", S.shape === "mug" ? .75 : .25); ctx.beginPath(); ctx.ellipse(cx, top, rx, ry, 0, 0, 7); ctx.fill();
        ctx.strokeStyle = mix(base, "#ffffff", .5); ctx.lineWidth = s * .02; ctx.stroke(); }
      handle("front");
      if (S.steam){ ctx.strokeStyle = "rgba(255,255,255,.22)"; ctx.lineWidth = s * .05; ctx.lineCap = "round";
        for (let k = -1; k <= 1; k++){ ctx.beginPath(); for (let y = 0; y < 1; y += .05){ const yy = top - y * s * 1.4, xx = cx + k * rx * .35 + Math.sin(y * 7 - sec * 2.2 + k) * s * .08 * y;
          y === 0 ? ctx.moveTo(xx, yy) : ctx.lineTo(xx, yy); } ctx.globalAlpha = .5; ctx.lineWidth = s * .09; ctx.stroke(); ctx.globalAlpha = .6; ctx.lineWidth = s * .04; ctx.stroke(); }
        ctx.globalAlpha = 1; }
    };
    drawObj();
    // floor reflection
    const strip = Math.max(2, Math.round(H / 360)), snap = S.snap || (S.snap = mk(W, H)), sx2 = snap.getContext("2d");
    sx2.clearRect(0, 0, W, H); sx2.drawImage(ctx.canvas, 0, 0);
    for (let y = floorY; y < Math.min(H, floorY + s * .9); y += strip){ const d = (y - floorY) / (s * .9); ctx.globalAlpha = .22 * (1 - d);
      ctx.drawImage(snap, 0, floorY - (y - floorY) - strip, W, strip, 0, y, W, strip); }
    ctx.globalAlpha = 1;
    // rim light sweep
    const sweep = ctx.createLinearGradient(0, 0, W, 0), p = (t * 1.4) % 1.4 - .2;
    sweep.addColorStop(clamp(p - .1, 0, 1), "rgba(255,255,255,0)"); sweep.addColorStop(clamp(p, 0, 1), "rgba(255,255,255,.07)"); sweep.addColorStop(clamp(p + .1, 0, 1), "rgba(255,255,255,0)");
    ctx.fillStyle = sweep; ctx.fillRect(0, 0, W, H);
  }

  // ---------- style finishing pass ----------
  function finish(S, out, scene, W, H, sec){
    const o = out.getContext("2d"), st = S.style;
    o.setTransform(1, 0, 0, 1, 0, 0); o.globalAlpha = 1; o.globalCompositeOperation = "source-over";
    const filters = {cinematic:"contrast(1.07) saturate(1.06)", documentary:"saturate(.82) contrast(1.08)", watercolor:"saturate(.88) contrast(.94) brightness(1.04)",
      clay:"saturate(1.2) contrast(1.06)", "3d":"saturate(1.1)", anime:"saturate(1.25) contrast(1.05)", drone:"saturate(1.05) contrast(1.04)"};
    o.imageSmoothingEnabled = st !== "pixel"; o.imageSmoothingQuality = "high";
    let src = scene;
    if (st === "watercolor"){ const h = S.soft || (S.soft = mk(W / 2.5, H / 2.5)); h.getContext("2d").drawImage(scene, 0, 0, h.width, h.height); src = h; }
    o.filter = filters[st] || "none"; o.drawImage(src, 0, 0, W, H); o.filter = "none";
    if (st === "3d" || st === "anime" || st === "cinematic"){ const b = S.bloom || (S.bloom = mk(W / 16, H / 16)), bx = b.getContext("2d");
      bx.imageSmoothingQuality = "high"; bx.drawImage(scene, 0, 0, b.width, b.height);
      o.globalCompositeOperation = "lighter"; o.globalAlpha = st === "3d" ? .3 : .16; o.drawImage(b, 0, 0, W, H); o.globalAlpha = 1; o.globalCompositeOperation = "source-over"; }
    if (st === "cinematic"){ const g = S.grade || (S.grade = (() => { const c = mk(W, H), x = c.getContext("2d"), gg = x.createLinearGradient(0, 0, 0, H);
        gg.addColorStop(0, "rgba(0,90,110,.12)"); gg.addColorStop(1, "rgba(255,140,60,.1)"); x.fillStyle = gg; x.fillRect(0, 0, W, H); return c; })());
      o.drawImage(g, 0, 0); }
    if (st === "watercolor"){ const paper = grainFrames(W, H)[0]; o.globalAlpha = .28; o.drawImage(paper, 0, 0); o.globalAlpha = 1;
      const v = o.createRadialGradient(W / 2, H / 2, Math.min(W, H) * .3, W / 2, H / 2, Math.max(W, H) * .75);
      v.addColorStop(0, "rgba(255,252,245,0)"); v.addColorStop(1, "rgba(255,252,245,.55)"); o.fillStyle = v; o.fillRect(0, 0, W, H); }
    if (st !== "watercolor" && st !== "pixel" && st !== "anime"){ const vg = S.vig || (S.vig = (() => { const c = mk(W, H), x = c.getContext("2d"),
        v = x.createRadialGradient(W / 2, H / 2, Math.min(W, H) * .35, W / 2, H / 2, Math.max(W, H) * .75);
        v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, `rgba(0,0,0,${st === "product" ? .2 : .42})`); x.fillStyle = v; x.fillRect(0, 0, W, H); return c; })());
      o.drawImage(vg, 0, 0); }
    const grain = {cinematic:.8, documentary:1, clay:.6}[st];
    if (grain){ const fr = grainFrames(W, H); o.globalAlpha = grain; o.drawImage(fr[Math.floor(sec * 24) % fr.length], 0, 0); o.globalAlpha = 1; }
    if (st === "cinematic" && W > H){ const bar = Math.round((H - W / 2.39) / 2); o.fillStyle = "#000"; o.fillRect(0, 0, W, bar); o.fillRect(0, H - bar, W, bar); }
  }

  function dims(aspect, resolution){
    const long = resolution === "1080p" ? 1920 : 1280, short = resolution === "1080p" ? 1080 : 720;
    return aspect === "9:16" ? [short, long] : aspect === "1:1" ? [short, short] : [long, short];
  }

  function pickMime(){
    const opts = ["video/mp4;codecs=avc1.640028", "video/mp4;codecs=avc1", "video/mp4", "video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
    return opts.find(m => window.MediaRecorder && MediaRecorder.isTypeSupported(m)) || "";
  }

  // Renders one job. `onFrame(progress)` is called as it goes; resolves with a Blob.
  function render(job, canvas, onFrame){
    const pr = job.params || {}, [W, H] = dims(pr.aspect, pr.resolution), seconds = +pr.duration || 6;
    const S = build(job.prompt, job.style, job.camera, pr.aspect, pr.seed || 0);
    canvas.width = W; canvas.height = H;
    const pixel = job.style === "pixel", scene = document.createElement("canvas");
    scene.width = pixel ? Math.round(W / 8) : W; scene.height = pixel ? Math.round(H / 8) : H;
    const sctx = scene.getContext("2d");
    const draw = sec => {
      let t = clamp(sec / seconds, 0, 1), s = sec;
      if (job.style === "clay"){ s = Math.floor(sec * 12) / 12; t = s / seconds; }
      frame(S, sctx, scene.width, scene.height, t, s);
      finish(S, canvas, scene, W, H, s);
    };
    draw(0);
    const mime = pickMime();
    if (!mime || !canvas.captureStream) return Promise.reject(new Error("This browser can't record video. Open the studio in Chrome, Edge or Brave."));
    const stream = canvas.captureStream(30), rec = new MediaRecorder(stream, {mimeType: mime, videoBitsPerSecond: H >= 1080 ? 14e6 : 8e6}), chunks = [];
    rec.ondataavailable = e => e.data.size && chunks.push(e.data);
    return new Promise((resolve, reject) => {
      rec.onerror = e => reject(e.error || new Error("Recording failed."));
      rec.onstop = () => resolve(new Blob(chunks, {type: mime.split(";")[0]}));
      const start = performance.now(); rec.start(500);
      const tick = () => {
        const sec = (performance.now() - start) / 1000;
        draw(Math.min(sec, seconds)); onFrame && onFrame(Math.min(1, sec / seconds));
        if (sec >= seconds + .15){ rec.stop(); stream.getTracks().forEach(x => x.stop()); return; }
        setTimeout(tick, 1000 / 30 - 2);
      };
      tick();
    });
  }

  return {render, build, frame, finish, dims};
})();
"""
