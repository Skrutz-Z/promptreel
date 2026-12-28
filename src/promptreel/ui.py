"""The studio page: one self-contained HTML document, no external fonts or scripts."""

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Promptreel</title>
<style>
:root{
  --bg:#16141b; --panel:#1f1c26; --panel2:#27232f; --line:#363140; --ink:#ede7df; --mute:#a39bab;
  --faint:#6f6878; --lamp:#f3b443; --lamp-ink:#1d1608; --ok:#6cc79a; --bad:#ef7a72; --run:#8fb7ff;
  --display:"Bahnschrift","DIN Alternate","Arial Narrow",system-ui,sans-serif;
  --body:"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif;
}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 var(--body)}
button,input,select,textarea{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--lamp);outline-offset:2px}
header{display:flex;align-items:center;gap:28px;padding:14px 28px;border-bottom:1px solid var(--line)}
.brand{font-family:var(--display);font-size:22px;letter-spacing:.02em;font-weight:600;display:flex;align-items:center;gap:10px}
.brand svg{display:block}
nav{display:flex;gap:4px}
nav button{background:none;border:0;padding:8px 14px;border-radius:8px;color:var(--mute);cursor:pointer}
nav button[aria-current="page"]{color:var(--ink);background:var(--panel2)}
header .spacer{flex:1}
.hint{color:var(--faint);font-size:13px}
main{display:grid;grid-template-columns:minmax(360px,440px) 1fr;height:calc(100vh - 61px)}
.compose,.reel{overflow-y:auto}
.compose{border-right:1px solid var(--line);padding:24px 28px 40px;display:flex;flex-direction:column;gap:18px}
.reel{padding:24px 28px 60px;min-width:0}
h2{font-family:var(--display);font-weight:600;font-size:15px;letter-spacing:.03em;margin:0 0 10px;color:var(--mute)}
label.f{display:block;font-size:13px;color:var(--mute);margin-bottom:6px}
textarea,input[type=text],input[type=password],input[type=number],select{
  width:100%;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:9px 11px}
textarea{resize:vertical}
#prompt{min-height:150px;font-size:17px;line-height:1.45;padding:14px}
select{appearance:none;background-image:linear-gradient(45deg,transparent 50%,var(--mute) 50%),linear-gradient(135deg,var(--mute) 50%,transparent 50%);
  background-position:calc(100% - 16px) 55%,calc(100% - 11px) 55%;background-size:5px 5px;background-repeat:no-repeat;padding-right:28px}
.row{display:grid;gap:10px}
.r2{grid-template-columns:1fr 1fr}.r3{grid-template-columns:1fr 1fr 1fr}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{border:1px solid var(--line);background:none;border-radius:999px;padding:5px 12px;cursor:pointer;font-size:13.5px;color:var(--mute)}
.chip[aria-pressed="true"]{border-color:var(--lamp);color:var(--ink);background:#2f2614}
.chipgroup{font-size:12px;color:var(--faint);width:100%;margin-top:4px}
.drop{border:1px dashed var(--line);border-radius:10px;padding:14px;text-align:center;color:var(--mute);cursor:pointer;font-size:13.5px}
.drop.over{border-color:var(--lamp);color:var(--ink)}
.drop img{max-height:120px;max-width:100%;border-radius:6px;display:block;margin:0 auto 8px}
details{border-top:1px solid var(--line);padding-top:12px}
summary{cursor:pointer;color:var(--mute);font-size:14px}
details .row{margin-top:12px}
.go{display:flex;gap:10px;align-items:stretch}
.btn{border:1px solid var(--line);background:var(--panel2);border-radius:8px;padding:8px 14px;cursor:pointer}
.btn:hover{border-color:var(--faint)}
.btn.primary{background:var(--lamp);color:var(--lamp-ink);border-color:var(--lamp);font-weight:600}
.btn.primary:disabled{opacity:.5;cursor:not-allowed}
#generate{flex:1;font-size:16px;padding:13px}
#count{width:108px}
.msg{font-size:13.5px;min-height:1.2em}
.msg.err{color:var(--bad)}.msg.good{color:var(--ok)}
.note{font-size:12.5px;color:var(--faint);line-height:1.5}
.preview{font-size:12.5px;color:var(--mute);background:var(--panel);border-radius:8px;padding:10px 12px;border-left:3px solid var(--lamp)}
.toolbar{display:flex;align-items:center;gap:12px;margin-bottom:18px}
.toolbar h1{font-family:var(--display);font-weight:600;font-size:26px;margin:0;letter-spacing:.01em}
.toolbar .spacer{flex:1}
.seg{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.seg button{background:none;border:0;padding:6px 12px;cursor:pointer;color:var(--mute)}
.seg button[aria-pressed="true"]{background:var(--panel2);color:var(--ink)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column}
.frame{position:relative;background:#0c0b0f;aspect-ratio:16/9;display:grid;place-items:center;overflow:hidden}
.frame video,.frame img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;display:block}
/* sprocket edges: the one decorative device, used only on the video frame */
.frame::before,.frame::after{content:"";position:absolute;left:0;right:0;height:9px;pointer-events:none;
  background:radial-gradient(circle at 7px 4.5px,var(--bg) 2.4px,transparent 2.8px) 0 0/16px 9px repeat-x;opacity:.9;z-index:1}
.frame::before{top:0}.frame::after{bottom:0}
.working{display:flex;flex-direction:column;align-items:center;gap:10px;color:var(--mute);font-size:13.5px;padding:20px;text-align:center}
.bar{width:70%;height:4px;background:var(--line);border-radius:4px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--run);border-radius:4px;transition:width .6s}
.live{position:absolute;inset:0}
.live canvas{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
.livelabel{position:absolute;left:10px;bottom:14px;z-index:2;font-size:12px;background:rgba(10,9,14,.7);padding:3px 8px;border-radius:6px;color:var(--ink)}
.failed{color:var(--bad);font-size:13.5px;padding:18px;text-align:center}
.meta{padding:12px 14px 6px;display:flex;flex-direction:column;gap:4px}
.meta p{margin:0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.meta .sub{font-size:12.5px;color:var(--faint)}
.acts{display:flex;gap:6px;padding:8px 14px 14px;flex-wrap:wrap}
.acts .btn{padding:5px 10px;font-size:13px}
.acts a.btn{text-decoration:none;color:var(--ink)}
.star[aria-pressed="true"]{color:var(--lamp);border-color:#5c4618}
.empty{border:1px dashed var(--line);border-radius:12px;padding:48px 24px;text-align:center;color:var(--mute)}
.empty strong{display:block;color:var(--ink);font-family:var(--display);font-size:20px;font-weight:600;margin-bottom:6px}
.keys{max-width:860px;padding:28px}
.keys h1{font-family:var(--display);font-weight:600;font-size:26px;margin:0 0 6px}
.keys > p{color:var(--mute);margin:0 0 22px}
.kcard{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:14px}
.khead{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
.khead h3{margin:0;font-size:17px}
.badge{font-size:12px;border-radius:999px;padding:2px 9px;border:1px solid var(--line);color:var(--mute)}
.badge.on{color:var(--ok);border-color:#2e5a45}
.kcard p{margin:6px 0 12px;color:var(--mute);font-size:13.5px}
.kform{display:flex;gap:8px;flex-wrap:wrap}
.kform input{flex:1;min-width:220px}
.kcard a{color:var(--run)}
.hidden{display:none!important}
@media (max-width:860px){main{grid-template-columns:1fr;height:auto}.compose,.reel{overflow:visible}.compose{border-right:0;border-bottom:1px solid var(--line)}header{flex-wrap:wrap;gap:12px}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
</head>
<body>
<header>
  <div class="brand" aria-label="Promptreel">
    <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true"><circle cx="13" cy="13" r="11.5" fill="none" stroke="#f3b443" stroke-width="2"/><circle cx="13" cy="7.5" r="2.4" fill="#f3b443"/><circle cx="13" cy="18.5" r="2.4" fill="#f3b443"/><circle cx="7.5" cy="13" r="2.4" fill="#f3b443"/><circle cx="18.5" cy="13" r="2.4" fill="#f3b443"/></svg>
    Promptreel
  </div>
  <nav>
    <button data-view="studio" aria-current="page">Studio</button>
    <button data-view="keys">API keys</button>
  </nav>
  <div class="spacer"></div>
  <span class="hint" id="queueHint"></span>
  <button class="btn" id="stopBtn" title="Stop the local server">Stop server</button>
</header>

<main id="studio">
  <section class="compose" aria-label="New video">
    <div>
      <label class="f" for="prompt">Describe the shot</label>
      <textarea id="prompt" placeholder="A lighthouse keeper climbs a spiral staircase at dusk, lantern swinging, rain on the windows"></textarea>
    </div>
    <div>
      <h2>Look</h2>
      <div class="chips" id="styles"></div>
    </div>
    <div class="row r2">
      <div><label class="f" for="camera">Camera</label><select id="camera"></select></div>
      <div><label class="f" for="provider">Provider</label><select id="provider"></select></div>
    </div>
    <div class="row">
      <div><label class="f" for="model">Model</label><select id="model"></select></div>
      <div id="customWrap" class="hidden"><label class="f" for="customModel">Model ID</label>
        <input type="text" id="customModel" placeholder="owner/model-name" autocomplete="off" spellcheck="false"></div>
      <div class="note" id="modelNote"></div>
    </div>
    <div class="row r3">
      <div><label class="f" for="duration">Length</label><select id="duration"></select></div>
      <div><label class="f" for="aspect">Frame</label><select id="aspect"></select></div>
      <div><label class="f" for="resolution">Quality</label><select id="resolution"></select></div>
    </div>
    <div id="imageWrap" class="hidden">
      <label class="f">Start image (optional)</label>
      <div class="drop" id="drop" tabindex="0" role="button" aria-label="Add a start image">Drop an image here or click to choose one. PNG, JPEG or WebP.</div>
      <input type="file" id="file" accept="image/png,image/jpeg,image/webp" class="hidden">
    </div>
    <details>
      <summary>More options</summary>
      <div class="row"><div><label class="f" for="negative">Leave out</label>
        <input type="text" id="negative" placeholder="text overlays, blurry faces, extra limbs"></div></div>
      <div class="row r2"><div><label class="f" for="seed">Seed</label><input type="number" id="seed" placeholder="Random"></div><div></div></div>
      <div class="row" id="extraWrap"><div><label class="f" for="extra">Advanced JSON, passed to the model as extra inputs</label>
        <textarea id="extra" rows="3" spellcheck="false" placeholder='{"fps": 24}'></textarea></div></div>
    </details>
    <div class="preview hidden" id="preview"></div>
    <div class="go">
      <button class="btn primary" id="generate">Generate video</button>
      <select id="count" aria-label="How many versions"><option value="1">1 take</option><option value="2">2 takes</option><option value="3">3 takes</option><option value="4">4 takes</option></select>
    </div>
    <div class="msg" id="msg" role="status"></div>
    <p class="note">Your keys stay on this computer and go only to the provider you pick. Providers bill your account for each video and apply their own content rules. Don't generate real people without their consent, or anything sexual involving minors.</p>
  </section>

  <section class="reel" aria-label="Your videos">
    <div class="toolbar">
      <h1>Your reel</h1>
      <div class="spacer"></div>
      <div class="seg" role="group" aria-label="Filter">
        <button data-filter="all" aria-pressed="true">All</button>
        <button data-filter="fav" aria-pressed="false">Starred</button>
        <button data-filter="failed" aria-pressed="false">Failed</button>
      </div>
    </div>
    <div class="grid" id="grid"></div>
  </section>
</main>

<section id="keysView" class="keys hidden" aria-label="API keys">
  <h1>API keys</h1>
  <p>Add a key for any provider you use. Keys are saved in this computer's Promptreel database and shown masked. You can also set them as environment variables, such as PROMPTREEL_RUNWAY_KEY.</p>
  <div id="keyList"></div>
</section>

<script>__RENDER__</script>
<script>
const TOKEN = "__TOKEN__";
const S = {state:null, style:"cinematic", filter:"all", image:"", lastJson:"", rendering:null, live:null, stale:null};
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

async function api(path, body){
  const opt = body === undefined ? {headers:{"x-token":TOKEN}} :
    {method:"POST", headers:{"x-token":TOKEN,"Content-Type":"application/json"}, body:JSON.stringify(body)};
  const r = await fetch(path, opt);
  if (r.status === 403) { location.replace("/index.html"); throw new Error("reload"); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || ("Request failed (" + r.status + ")"));
  return data;
}

function provider(){ return S.state.providers.find(p => p.id === $("provider").value); }
function model(){
  const p = provider(); if (!p) return null;
  return p.models.find(m => (m.id || "__custom") === $("model").value) || p.models[0];
}
function fill(sel, items, keep){
  const prev = keep ? sel.value : null;
  sel.innerHTML = items.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("");
  if (prev && items.some(([v]) => String(v) === prev)) sel.value = prev;
}

function renderStyles(){
  let html = "", group = "";
  for (const s of S.state.styles){
    if (s.group !== group && s.group !== "Any"){ group = s.group; html += `<span class="chipgroup">${esc(group)}</span>`; }
    html += `<button class="chip" data-style="${s.id}" aria-pressed="${s.id === S.style}">${esc(s.label)}</button>`;
  }
  $("styles").innerHTML = html;
}

function renderComposer(first){
  const st = S.state;
  if (first){
    renderStyles();
    fill($("camera"), st.cameras.map(c => [c.id, c.label]));
    const ready = st.providers.filter(p => p.key.set);
    fill($("provider"), st.providers.map(p => [p.id, p.name + (p.key.set ? "" : "  (needs key)")]));
    $("provider").value = (ready.find(p => !p.client_side) || ready[0] || st.providers[0]).id;
    onProvider();
  } else {
    fill($("provider"), st.providers.map(p => [p.id, p.name + (p.key.set ? "" : "  (needs key)")]), true);
  }
}

function onProvider(){
  const p = provider();
  fill($("model"), p.models.map(m => [m.id || "__custom", m.label]));
  onModel();
}

function onModel(){
  const p = provider(), m = model();
  $("customWrap").classList.toggle("hidden", !m.custom);
  fill($("duration"), m.durations.map(d => [d, d + " seconds"]), true);
  fill($("aspect"), m.aspects.map(a => [a, {"16:9":"Landscape 16:9","9:16":"Vertical 9:16","1:1":"Square 1:1"}[a] || a]), true);
  fill($("resolution"), m.resolutions.map(r => [r, r]), true);
  const takesImage = m.modes.includes("image");
  $("imageWrap").classList.toggle("hidden", !takesImage);
  if (!takesImage) clearImage();
  $("extraWrap").classList.toggle("hidden", !(p.id === "replicate" || p.id === "fal"));
  let note = m.note || "";
  if (!p.key.set) note = `Add your ${p.key_label} on the API keys page to use ${p.name}. ` + note;
  $("modelNote").textContent = note;
  updatePreview();
}

function builtPrompt(){
  const text = $("prompt").value.trim().replace(/\.$/, "");
  if (!text) return "";
  const cam = S.state.cameras.find(c => c.id === $("camera").value)?.text || "";
  const sty = S.state.styles.find(s => s.id === S.style)?.text || "";
  return [text, cam, sty].filter(Boolean).join(". ") + ".";
}
function updatePreview(){
  const full = builtPrompt(), raw = $("prompt").value.trim();
  const show = full && full.replace(/\.$/, "") !== raw.replace(/\.$/, "");
  $("preview").classList.toggle("hidden", !show);
  if (show) $("preview").textContent = "Sent as: " + full;
}

function setMsg(text, kind){ $("msg").textContent = text; $("msg").className = "msg " + (kind || ""); }

async function generate(){
  const p = provider(), m = model();
  const body = {
    provider: p.id, model: m.custom ? $("customModel").value.trim() : m.id,
    prompt: $("prompt").value, style: S.style, camera: $("camera").value,
    duration: +$("duration").value, aspect: $("aspect").value, resolution: $("resolution").value,
    negative_prompt: $("negative").value, seed: $("seed").value, image: S.image,
    extra: $("extraWrap").classList.contains("hidden") ? "" : $("extra").value, count: +$("count").value,
  };
  $("generate").disabled = true; setMsg("Sending to " + p.name + "…");
  try {
    const r = await api("/api/generate", body);
    setMsg(r.ids.length > 1 ? `Started ${r.ids.length} takes.` : "Started. It appears in your reel as it renders.", "good");
    await refresh();
  } catch (e) { setMsg(e.message, "err"); }
  finally { $("generate").disabled = false; }
}

function remix(id){
  const j = S.state.jobs.find(x => x.id === id); if (!j) return;
  $("prompt").value = j.user_prompt;
  S.style = j.style; renderStyles();
  $("camera").value = j.camera;
  if (S.state.providers.some(p => p.id === j.provider)) { $("provider").value = j.provider; onProvider(); }
  const p = provider();
  if (p.models.some(m => m.id === j.model)) $("model").value = j.model;
  else if (p.models.some(m => m.custom)) { $("model").value = "__custom"; $("customModel").value = j.model; }
  onModel();
  const pr = j.params || {};
  for (const [k, el] of [["duration","duration"],["aspect","aspect"],["resolution","resolution"]])
    if ([...$(el).options].some(o => o.value === String(pr[k]))) $(el).value = String(pr[k]);
  $("negative").value = pr.negative_prompt || "";
  $("seed").value = pr.seed ?? "";
  $("extra").value = pr.extra && Object.keys(pr.extra).length ? JSON.stringify(pr.extra) : "";
  updatePreview(); show("studio"); $("prompt").focus();
  setMsg("Loaded into the composer. Change anything and generate again.");
}

const PROVIDER_NAME = id => S.state.providers.find(p => p.id === id)?.name || id;
function ago(t){
  const s = Date.now()/1000 - t;
  if (s < 60) return "just now"; if (s < 3600) return Math.floor(s/60) + " min ago";
  if (s < 86400) return Math.floor(s/3600) + " h ago"; return new Date(t*1000).toLocaleDateString();
}

function renderGrid(){
  let jobs = S.state.jobs;
  if (S.filter === "fav") jobs = jobs.filter(j => j.favorite);
  if (S.filter === "failed") jobs = jobs.filter(j => j.status === "failed");
  const active = S.state.jobs.filter(j => ["queued","submitting","running"].includes(j.status)).length;
  $("queueHint").textContent = active ? `${active} rendering` : "";
  if (!jobs.length){
    $("grid").innerHTML = S.filter === "all"
      ? `<div class="empty"><strong>Nothing here yet</strong>Write a shot on the left and press Generate video. No key yet? Pick “Offline motion” to render an animated scene right here for free.</div>`
      : `<div class="empty">No videos match this filter.</div>`;
    return;
  }
  const json = JSON.stringify(jobs.map(j => [j.id, j.status, Math.round((j.progress||0)*20), j.favorite, j.error]));
  if (json === S.lastJson) { $("grid").querySelectorAll("[data-ago]").forEach(el => el.textContent = ago(+el.dataset.ago)); return; }
  S.lastJson = json;
  $("grid").innerHTML = jobs.map(j => {
    const src = `/media/${j.file}?t=${TOKEN}`;
    let frame;
    if (j.status === "succeeded"){
      frame = j.mime === "image/gif" ? `<img src="${src}" alt="${esc(j.user_prompt)}">`
        : `<video src="${src}" controls loop muted playsinline preload="metadata"></video>`;
    } else if (j.status === "failed"){
      frame = `<div class="failed">${esc(j.error || "Failed")}</div>`;
    } else {
      const pct = Math.round((j.progress || 0) * 100);
      const local = S.state.providers.find(p => p.id === j.provider)?.client_side;
      const label = j.status === "queued" ? (local ? "Waiting to render" : "Waiting to send") : j.status === "submitting" ? "Sending" : "Rendering";
      frame = `<div class="working">${label}<div class="bar"><i style="width:${Math.max(4,pct)}%"></i></div><span class="hint">${local ? "Renders in real time in this page. Keep it open." : "Most providers take one to five minutes."}</span></div>`;
    }
    const acts = [];
    if (j.status === "succeeded") acts.push(`<a class="btn" href="${src}&download=1">Download</a>`);
    if (j.status === "failed") acts.push(`<button class="btn" data-act="retry" data-id="${j.id}">Retry</button>`);
    acts.push(`<button class="btn" data-act="remix" data-id="${j.id}">Remix</button>`);
    acts.push(`<button class="btn star" data-act="fav" data-id="${j.id}" aria-pressed="${!!j.favorite}" aria-label="Star">${j.favorite ? "Starred" : "Star"}</button>`);
    acts.push(`<button class="btn" data-act="del" data-id="${j.id}">Delete</button>`);
    return `<article class="card" data-job="${j.id}"><div class="frame">${frame}</div>
      <div class="meta"><p>${esc(j.user_prompt)}</p>
      <span class="sub">${esc(PROVIDER_NAME(j.provider))}, ${esc(j.model)}. ${esc((j.params||{}).duration)}s ${esc((j.params||{}).aspect)}. <span data-ago="${j.created}">${ago(j.created)}</span></span></div>
      <div class="acts">${acts.join("")}</div></article>`;
  }).join("");
  attachLive();
}

function attachLive(){
  if (!S.rendering || !S.live) return;
  const fr = document.querySelector(`[data-job="${S.rendering}"] .frame`);
  if (fr && S.live.parentNode !== fr){ fr.innerHTML = ""; fr.appendChild(S.live); }
}

// Offline motion: render queued jobs in this page, one at a time, and upload the video.
async function renderNext(){
  if (S.rendering || !S.state) return;
  const local = new Set(S.state.providers.filter(p => p.client_side).map(p => p.id));
  if (S.stale === null) S.stale = new Set(S.state.jobs.filter(j => local.has(j.provider) && j.status === "running").map(j => j.id));
  const job = [...S.state.jobs].reverse().find(j => local.has(j.provider) && (j.status === "queued" || (j.status === "running" && S.stale.has(j.id))));
  if (!job) return;
  S.stale.delete(job.id);
  S.rendering = job.id;
  const wrap = document.createElement("div"); wrap.className = "live";
  const cv = document.createElement("canvas"); const label = document.createElement("span"); label.className = "livelabel";
  label.textContent = "Rendering on this computer"; wrap.append(cv, label); S.live = wrap;
  try {
    const spec = await api("/api/jobs/claim", {id: job.id});
    S.lastJson = ""; await refresh();
    let last = 0;
    const blob = await Motion.render(spec, cv, p => {
      label.textContent = `Rendering on this computer, ${Math.round(p * 100)}%`;
      if (p - last > .2){ last = p; api("/api/jobs/progress", {id: job.id, progress: p}).catch(() => {}); }
    });
    label.textContent = "Saving…";
    const r = await fetch("/api/jobs/upload?id=" + job.id, {method: "POST", headers: {"x-token": TOKEN}, body: blob});
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "Upload failed.");
  } catch (e) {
    await api("/api/jobs/render_failed", {id: job.id, error: e.message}).catch(() => {});
  } finally {
    S.rendering = null; S.live = null; S.lastJson = "";
    await refresh().catch(() => {});
  }
}

function renderKeys(){
  $("keyList").innerHTML = S.state.providers.map(p => {
    if (!p.needs_key) return `<div class="kcard"><div class="khead"><h3>${esc(p.name)}</h3><span class="badge on">Ready</span></div><p>${esc(p.key_help)}</p></div>`;
    const k = p.key;
    const badge = k.set ? `<span class="badge on">${k.source === "environment" ? "From environment" : "Saved"} ${esc(k.masked)}</span>` : `<span class="badge">No key</span>`;
    return `<div class="kcard" data-p="${p.id}"><div class="khead"><h3>${esc(p.name)}</h3>${badge}</div>
      <p>${esc(p.key_help)} ${p.docs_url ? `<a href="${esc(p.docs_url)}" target="_blank" rel="noopener noreferrer">API docs</a>` : ""}<br><span class="hint">${esc(p.verified_note)}</span></p>
      <div class="kform"><input type="password" placeholder="${esc(p.key_label)}" autocomplete="off" spellcheck="false" aria-label="${esc(p.key_label)}">
      <button class="btn primary" data-k="save">Save key</button>
      ${k.set ? `<button class="btn" data-k="test">Test</button>${k.source === "saved" ? `<button class="btn" data-k="del">Remove</button>` : ""}` : ""}</div>
      <div class="msg" role="status"></div></div>`;
  }).join("");
}

async function keyAction(card, act){
  const id = card.dataset.p, out = card.querySelector(".msg");
  try {
    if (act === "save"){
      const v = card.querySelector("input").value.trim();
      if (!v) { out.textContent = "Paste the key first."; out.className = "msg err"; return; }
      await api("/api/keys", {provider:id, key:v});
      await refresh(true); out.textContent = "";
      const again = document.querySelector(`.kcard[data-p="${id}"] .msg`); again.textContent = "Saved. Press Test to check it."; again.className = "msg good";
      return;
    }
    if (act === "del"){ await api("/api/keys/delete", {provider:id}); await refresh(true); return; }
    if (act === "test"){
      out.textContent = "Checking…"; out.className = "msg";
      const r = await api("/api/keys/test", {provider:id});
      out.textContent = r.message; out.className = "msg " + (r.ok ? "good" : "err");
    }
  } catch (e) { out.textContent = e.message; out.className = "msg err"; }
}

function clearImage(){ S.image = ""; $("drop").innerHTML = "Drop an image here or click to choose one. PNG, JPEG or WebP."; }
function takeFile(f){
  if (!f) return;
  if (!/^image\/(png|jpeg|webp)$/.test(f.type)) { setMsg("Use a PNG, JPEG or WebP image.", "err"); return; }
  if (f.size > 15*1024*1024) { setMsg("That image is over 15 MB.", "err"); return; }
  const rd = new FileReader();
  rd.onload = () => { S.image = rd.result; $("drop").innerHTML = `<img src="${rd.result}" alt="Start image">Click to replace, or <u data-clear>remove</u>`; };
  rd.readAsDataURL(f);
}

function show(view){
  document.querySelectorAll("nav button").forEach(b => b.setAttribute("aria-current", b.dataset.view === view ? "page" : "false"));
  $("studio").classList.toggle("hidden", view !== "studio");
  $("keysView").classList.toggle("hidden", view !== "keys");
  if (view === "keys") renderKeys();
}

let timer = null;
async function refresh(keys){
  const first = !S.state;
  S.state = await api("/api/state");
  if (first) renderComposer(true); else renderComposer(false);
  if (keys) { renderKeys(); onModel(); }
  renderGrid();
  renderNext();
  clearTimeout(timer);
  const busy = S.state.jobs.some(j => ["queued","submitting","running"].includes(j.status));
  timer = setTimeout(() => refresh().catch(()=>{}), busy ? 2500 : 10000);
}

document.addEventListener("click", e => {
  const t = e.target.closest("button, [data-clear]");
  if (!t) return;
  if (t.matches("nav button")) return show(t.dataset.view);
  if (t.dataset.style) { S.style = t.dataset.style; renderStyles(); updatePreview(); return; }
  if (t.dataset.filter) { S.filter = t.dataset.filter; S.lastJson = "";
    document.querySelectorAll("[data-filter]").forEach(b => b.setAttribute("aria-pressed", b === t)); renderGrid(); return; }
  if (t.hasAttribute("data-clear")) { e.stopPropagation(); clearImage(); return; }
  if (t.dataset.k) return keyAction(t.closest(".kcard"), t.dataset.k);
  const id = t.dataset.id;
  if (t.dataset.act === "remix") return remix(id);
  if (t.dataset.act === "fav") return api("/api/jobs/favorite", {id}).then(() => refresh());
  if (t.dataset.act === "retry") return api("/api/jobs/retry", {id}).then(() => refresh());
  if (t.dataset.act === "del") { if (confirm("Delete this video from your reel and this computer?")) api("/api/jobs/delete", {id}).then(() => refresh()); return; }
});
$("provider").addEventListener("change", onProvider);
$("model").addEventListener("change", onModel);
$("camera").addEventListener("change", updatePreview);
$("prompt").addEventListener("input", updatePreview);
$("prompt").addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) generate(); });
$("generate").addEventListener("click", generate);
$("drop").addEventListener("click", e => { if (!e.target.closest("[data-clear]")) $("file").click(); });
$("drop").addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("file").click(); } });
$("file").addEventListener("change", e => takeFile(e.target.files[0]));
$("drop").addEventListener("dragover", e => { e.preventDefault(); $("drop").classList.add("over"); });
$("drop").addEventListener("dragleave", () => $("drop").classList.remove("over"));
$("drop").addEventListener("drop", e => { e.preventDefault(); $("drop").classList.remove("over"); takeFile(e.dataTransfer.files[0]); });
$("stopBtn").addEventListener("click", async () => {
  if (!confirm("Stop the Promptreel server? Jobs still rendering resume next time you start it.")) return;
  await api("/api/shutdown", {}); document.body.innerHTML = '<p style="padding:40px;font:16px system-ui;color:#a39bab">Promptreel stopped. Start it again with start.bat.</p>';
});
refresh().catch(e => setMsg(e.message, "err"));
</script>
</body>
</html>
"""
