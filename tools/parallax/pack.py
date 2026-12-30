"""Build standalone zero-server WebGL2 3D parallax preview (preview/Nienie-3D.html)."""
from __future__ import annotations

import base64
import io
import json
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.nienie3d.actions import pose
from tools.nienie3d.clips import CLIPS, STATE_FRAMES

SPRITES = ROOT / "assets" / "sprites"
OUT = ROOT / "preview" / "Nienie-3D.html"

PREVIEW_ACTIONS = [
    ("calm", "待机追视", "待機追視"),
    ("butterfly", "逗猫蝴蝶", "逗貓蝴蝶"),
    ("wave", "挥手招呼", "揮手招呼"),
    ("happy", "捧脸微笑", "捧臉微笑"),
    ("walk", "散步", "散步"),
    ("drag", "拎起小猫", "拎起小貓"),
    ("fall", "空中落下", "空中落下"),
    ("lounge", "伸腿坐坐", "伸腿坐坐"),
    ("sing", "唱歌 ♪", "唱歌 ♪"),
    ("plushie", "抱抱玩偶", "抱抱玩偶"),
    ("crazy", "小猫发疯！", "小貓發瘋！"),
    ("heart", "双手比心 ♥", "雙手比心 ♥"),
    ("dance", "轻快跳舞", "輕快跳舞"),
    ("stretch", "伸个懒腰", "伸個懶腰"),
    ("shy", "害羞遮脸", "害羞遮臉"),
    ("peek", "歪头探看", "歪頭探看"),
    ("sit", "乖乖跪坐", "乖乖跪坐"),
    ("sleep", "晚安睡觉", "晚安睡覺"),
]


def _b64_png(path: Path, size: int = 256) -> str:
    with Image.open(path) as im:
        rgba = im.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgba.save(buf, format="PNG", optimize=True)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def _b64_relief(path: Path, size: int = 128) -> str:
    import numpy as np
    from tools.nienie3d.relief import build_relief_map, build_thickness_map

    with Image.open(path) as im:
        hmap = build_relief_map(im, size=size)
        tmap = build_thickness_map(im, size=size)
    rgb = np.stack([
        np.clip(hmap * 255.0, 0, 255),
        np.clip(tmap * 255.0, 0, 255),
        np.zeros_like(hmap),
    ], axis=-1).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(rgb, "RGB").save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build() -> Path:
    skins_data: dict[str, dict[str, dict[str, str]]] = {}
    state_map = {path: path for group in STATE_FRAMES.values() for path in group}
    for skin in ("pajama", "jk"):
        base = SPRITES if skin == "pajama" else (SPRITES / skin)
        tex_dict: dict[str, str] = {}
        dep_dict: dict[str, str] = {}
        for key, rel in state_map.items():
            p = base / rel
            master = SPRITES / "hd" / p.relative_to(SPRITES)
            tex_dict[key] = _b64_png(master, 448) if master.is_file() else _b64_png(p, 256)
            dep_dict[key] = _b64_relief(p, 128)
        skins_data[skin] = {"tex": tex_dict, "depth": dep_dict}

    timelines = {}
    for action, (duration, count, _) in CLIPS.items():
        frames = []
        for i in range(2 * count):
            p = pose(action, i * duration / (2 * count))
            frame = STATE_FRAMES[p.sprite_state][p.frame_idx]
            values = (p.bob_y, p.shift_x, p.head_tilt, p.lean,
                      p.squash_x, p.squash_y, p.breath, p.hair_sway,
                      p.ear_wiggle, p.tail_wag, p.shake_x, p.shake_y,
                      p.head_yaw, p.head_pitch, p.prop_kind, p.prop_x,
                      p.prop_y, p.prop_phase, p.prop_alpha)
            frames.append([frame, *(round(x, 5) for x in values)])
        timelines[action] = (duration, frames)
    payload = {
        "timelines": timelines,
        "skins": skins_data,
        "actions": PREVIEW_ACTIONS,
    }
    html = HTML_TEMPLATE.replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    for name in ("mesh.vert", "paint.frag", "prop.frag", "full.vert"):
        shader = (ROOT / "tools" / "nienie3d" / name).read_text("utf-8")
        shader = shader.replace("#version 330", "#version 300 es\nprecision highp float;\nprecision highp int;")
        html = html.replace("__" + name + "__", shader)
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote standalone preview: {OUT} ({OUT.stat().st_size} bytes)")
    return OUT


HTML_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>捏捏yoo · 裸视 3D 视差桌宠预览</title>
<style>
  :root {
    --bg1: #fff1f7; --bg2: #e7efff; --card: rgba(255,255,255,0.78);
    --line: rgba(226,184,212,0.75); --ink: #4c3156; --pink: #e25a90; --blue: #5298e0;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; min-height: 100vh; font-family: "Microsoft YaHei UI", "PingFang SC", system-ui, sans-serif;
    background: radial-gradient(circle at 18% 20%, #ffdbe9, transparent 42%),
                radial-gradient(circle at 82% 24%, #d3eaff, transparent 45%),
                linear-gradient(155deg, var(--bg1), var(--bg2));
    color: var(--ink); display: flex; flex-direction: column; align-items: center; padding: 18px;
  }
  .header {
    width: min(960px, 100%); display: flex; align-items: center; justify-content: space-between;
    gap: 12px; flex-wrap: wrap; margin-bottom: 14px;
  }
  .title h1 { margin: 0; font-size: 22px; }
  .title p { margin: 4px 0 0; font-size: 13px; opacity: 0.78; }
  .pills { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  button, .pill {
    border: 1px solid var(--line); background: var(--card); color: var(--ink);
    border-radius: 999px; padding: 7px 14px; font-size: 13px; cursor: pointer;
    backdrop-filter: blur(8px); transition: transform .12s, background .15s, border-color .15s;
  }
  button:hover { transform: translateY(-1px); background: #fff; }
  button.active { background: var(--pink); color: #fff; border-color: var(--pink); }
  .stage-wrap {
    width: min(960px, 100%); display: grid; grid-template-columns: 1fr 290px; gap: 16px;
  }
  @media (max-width: 780px) { .stage-wrap { grid-template-columns: 1fr; } }
  .stage {
    position: relative; align-self:center; width:100%; aspect-ratio: 1.14; border-radius: 26px;
    border: 1px solid var(--line); overflow: hidden;
    background: radial-gradient(circle at 50% 42%, rgba(255,255,255,0.92), rgba(242,235,255,0.55) 60%, rgba(255,222,236,0.45));
    box-shadow: 0 20px 48px rgba(130, 82, 130, 0.14);
    display: flex; align-items: center; justify-content: center;
  }
  canvas { position:absolute; inset:0; width: 100%; height: 100%; display: block; cursor: grab; }
  canvas:active { cursor: grabbing; }
  .badge {
    position: absolute; top: 14px; left: 16px; padding: 5px 12px; border-radius: 999px;
    background: rgba(255,255,255,0.82); border: 1px solid var(--line); font-size: 12px;
  }
  .panel {
    background: var(--card); border: 1px solid var(--line); border-radius: 24px; padding: 16px;
    backdrop-filter: blur(10px); display: flex; flex-direction: column; gap: 14px;
    box-shadow: 0 14px 36px rgba(130, 82, 130, 0.08);
  }
  .group h3 { margin: 0 0 8px; font-size: 13px; opacity: 0.78; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .grid button { padding: 7px 10px; font-size: 12px; border-radius: 12px; }
  input[type=range] { width: 100%; accent-color: var(--pink); }
  .row { display: flex; gap: 8px; align-items: center; justify-content: space-between; font-size: 12px; }
</style>
</head>
<body>
<div class="header">
  <div class="title">
    <h1 id="titleTxt">捏捏yoo · 裸视 3D 视差桌宠预览</h1>
    <p id="subTxt">移动鼠标或拖拽体验离轴 3D 视差 · 按 1/2 切换猪鼻睡衣与水手服 JK 造型</p>
  </div>
  <div class="pills">
    <button id="skinPajama" class="active">1 · 猪鼻睡衣</button>
    <button id="skinJk">2 · 水手服 JK</button>
    <button id="langBtn">繁體中文</button>
  </div>
</div>
<div class="stage-wrap">
  <div class="stage">
    <canvas id="gl"></canvas>
    <div class="badge" id="statusBadge">pajama · calm · WebGL2</div>
  </div>
  <div class="panel">
    <div class="group">
      <h3 id="viewHdr">3D 视角控制</h3>
      <div class="row"><span id="parLabel">视差强度</span><span id="parVal">80%</span></div>
      <input type="range" id="parRange" min="0" max="100" value="80">
      <div class="grid" style="margin-top:8px;">
        <button id="orbitBtn">自动环视</button>
        <button id="pauseBtn">暂停动作</button>
        <button id="resetBtn" style="grid-column:span 2;">回正视角 (Esc)</button>
      </div>
    </div>
    <div class="group">
      <h3 id="actHdr">互动动作</h3>
      <div class="grid" id="actionGrid"></div>
    </div>
  </div>
</div>
<script id="pack" type="application/json">__DATA__</script>
<script>
const PACK = JSON.parse(document.getElementById("pack").textContent);
let skin = "pajama", action = "calm", lang = "zh_TW", parallax = 0.8, autoOrbit = false, paused = false;
let targetX = 0, targetY = 0, camX = 0, camY = 0, elapsed = 0, lastT = performance.now();

const canvas = document.getElementById("gl");
const gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: true });
const badge = document.getElementById("statusBadge");

const VS = `__mesh.vert__`;
const FS = `__paint.frag__`;
const FULL = `__full.vert__`;
const PROP = `__prop.frag__`;
function mkShader(type, src){
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  return s;
}
let prog, prop, vao, idxCount = 0;
const texCache = {}, pending = [];
function loadTex(b64, isGray){
  const key = b64;
  if(texCache[key]) return texCache[key];
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0,0,0,0]));
  const img = new Image();
  pending.push(new Promise((done,fail)=>{img.onerror=fail; img.addEventListener("load",done)}));
  img.onload = () => {
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  };
  img.src = "data:image/png;base64," + b64;
  texCache[key] = tex;
  return tex;
}

if(gl){
  prog = gl.createProgram();
  gl.attachShader(prog, mkShader(gl.VERTEX_SHADER, VS));
  gl.attachShader(prog, mkShader(gl.FRAGMENT_SHADER, FS));
  gl.linkProgram(prog);
  prop = gl.createProgram();
  gl.attachShader(prop, mkShader(gl.VERTEX_SHADER, FULL));
  gl.attachShader(prop, mkShader(gl.FRAGMENT_SHADER, PROP));
  gl.linkProgram(prop);
  for(const program of [prog,prop]){
    if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  }
  const res = 60, verts = [], idxs = [];
  for(let r=0;r<=res;r++) for(let c=0;c<=res;c++) verts.push(c/res, r/res);
  for(let r=0;r<res;r++) for(let c=0;c<res;c++){
    const i = r*(res+1)+c, s = res+1;
    idxs.push(i, i+1, i+s, i+s, i+1, i+s+1);
  }
  idxCount = idxs.length;
  vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const vbo = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const ibo = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idxs), gl.STATIC_DRAW);
}

const images = {};
const ctx = gl ? null : canvas.getContext("2d");
async function preload(){
  const requests = [];
  for(const [outfit, data] of Object.entries(PACK.skins)){
    images[outfit] = {};
    for(const [key, png] of Object.entries(data.tex)){
      if(gl) {
        loadTex(png, false);
        loadTex(data.depth[key], true);
      } else {
        const im = new Image();
        im.src = "data:image/png;base64," + png;
        images[outfit][key] = im;
        requests.push(im.decode());
      }
    }
  }
  await Promise.all([...requests,...pending]);
}
function render(now){
  const dt = Math.min(0.05, (now - lastT)/1000); lastT = now;
  if(!paused) elapsed += dt;
  const tx = autoOrbit ? Math.sin(now/1000 * 0.9) * 0.95 : targetX;
  const ty = autoOrbit ? Math.cos(now/1000 * 0.7) * 0.55 : targetY;
  camX += (tx*parallax - camX) * Math.min(1, dt*8);
  camY += (ty*parallax - camY) * Math.min(1, dt*8);
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(2, window.devicePixelRatio||1);
  if(canvas.width !== Math.round(rect.width*dpr) || canvas.height !== Math.round(rect.height*dpr)){
    canvas.width = Math.round(rect.width*dpr); canvas.height = Math.round(rect.height*dpr);
  }
  const [duration,frames] = PACK.timelines[action];
  const f = frames[Math.floor((elapsed % duration) * frames.length / duration) % frames.length];
  const k0 = f[0], k1 = k0, fb = 0;
  const label = PACK.actions.find(a=>a[0]===action);
  badge.textContent = label[lang==="zh_TW"?2:1] + (gl?" · 3D":" · 2D");
  if(gl && prog){
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0,0,0,0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(prog); gl.bindVertexArray(vao);

    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].tex[k0], false));
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].depth[k0], true));
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].tex[k1], false));
    gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].depth[k1], true));
    gl.uniform1i(gl.getUniformLocation(prog,"spriteTex"), 0);
    gl.uniform1i(gl.getUniformLocation(prog,"depthMap"), 1);
    gl.uniform1i(gl.getUniformLocation(prog,"spriteTexNext"), 2);
    gl.uniform1i(gl.getUniformLocation(prog,"depthMapNext"), 3);
    gl.uniform1f(gl.getUniformLocation(prog,"frameBlend"), fb);
    const margin = action==="crazy" ? .045*Math.min(1,Math.abs(camX)+Math.abs(camY)) : 0;
    gl.uniform3f(gl.getUniformLocation(prog,"look"), camX, camY, 1-margin);
    for(let j=0;j<3;j++){
      gl.uniform4fv(gl.getUniformLocation(prog,"deform"+(j+1)), f.slice(1+j*4,5+j*4));
    }
    gl.uniform4f(gl.getUniformLocation(prog,"extra"), f[13], f[14], 0, 0);
    gl.uniform1f(gl.getUniformLocation(prog,"aspect"), canvas.width/Math.max(1,canvas.height));
    gl.uniform3f(gl.getUniformLocation(prog,"tint"), 1, 1, 1);
    // Pass 1: rear volumetric thickness shell (identical zScale stitches edge seam where thick == 0)
    gl.uniform1f(gl.getUniformLocation(prog,"zScale"), 0.36);
    gl.uniform1f(gl.getUniformLocation(prog,"zBias"), -0.18);
    gl.uniform1f(gl.getUniformLocation(prog,"layerShade"), 0.94);
    gl.drawElements(gl.TRIANGLES, idxCount, gl.UNSIGNED_SHORT, 0);
    // Pass 2: plump foreground relief
    gl.uniform1f(gl.getUniformLocation(prog,"zScale"), 0.36);
    gl.uniform1f(gl.getUniformLocation(prog,"zBias"), 0.0);
    gl.uniform1f(gl.getUniformLocation(prog,"layerShade"), 1.0);
    gl.drawElements(gl.TRIANGLES, idxCount, gl.UNSIGNED_SHORT, 0);
    if(f[15] && f[19]>.01){
      gl.disable(gl.DEPTH_TEST);
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
      gl.useProgram(prop);
      const h = canvas.height;
      gl.uniform2f(gl.getUniformLocation(prop,"center"), canvas.width*.5+(f[16]*.44+camX*.025)*h,
                   h*(.5+f[17]*.44+camY*.025));
      gl.uniform1f(gl.getUniformLocation(prop,"size"),h*(f[15]===1?.105:.088));
      gl.uniform1i(gl.getUniformLocation(prop,"kind"),f[15]);
      gl.uniform1f(gl.getUniformLocation(prop,"phase"),f[18]);
      gl.uniform1f(gl.getUniformLocation(prop,"alpha"),f[19]);
      gl.drawArrays(gl.TRIANGLES,0,3);
    }
  } else {
    ctx.clearRect(0,0,canvas.width,canvas.height);
    const side=Math.min(canvas.width,canvas.height);
    ctx.save();
    ctx.translate(canvas.width/2+side*(f[2]+f[11])/2,canvas.height-side*(f[1]+f[12])/2);
    ctx.rotate(-f[3]);
    ctx.scale(f[5],f[6]);
    ctx.drawImage(images[skin][k0],-side/2,-side,side,side);
    ctx.restore();
  }
  requestAnimationFrame(render);
}

const grid = document.getElementById("actionGrid");
function buildActions(){
  grid.innerHTML = "";
  PACK.actions.forEach(([id, cn, tw]) => {
    const b = document.createElement("button");
    b.textContent = lang==="zh_CN"?cn:tw;
    if(id===action) b.className = "active";
    b.onclick = () => { action = id; elapsed=0; buildActions(); };
    grid.appendChild(b);
  });
}
function syncLang(){
  const tw = lang==="zh_TW";
  document.getElementById("actHdr").textContent=tw?"互動動作":"互动动作";
  document.getElementById("titleTxt").textContent = tw?"捏捏yoo · 裸視 3D 視差桌寵預覽":"捏捏yoo · 裸视 3D 视差桌宠预览";
  document.getElementById("subTxt").textContent = tw?"移動滑鼠或拖曳體驗離軸 3D 視差 · 按 1/2 切換豬鼻睡衣與水手服 JK 造型":"移动鼠标或拖拽体验离轴 3D 视差 · 按 1/2 切换猪鼻睡衣与水手服 JK 造型";
  document.getElementById("skinPajama").textContent = tw?"1 · 豬鼻睡衣":"1 · 猪鼻睡衣";
  document.getElementById("skinJk").textContent = tw?"2 · 水手服 JK":"2 · 水手服 JK";
  document.getElementById("langBtn").textContent = tw?"简体中文":"繁體中文";
  document.getElementById("viewHdr").textContent = tw?"3D 視角控制":"3D 视角控制";
  document.getElementById("parLabel").textContent = tw?"視差強度":"视差强度";
  document.getElementById("orbitBtn").textContent = tw?"自動環視":"自动环视";
  document.getElementById("pauseBtn").textContent = tw?(paused?"繼續動作":"暫停動作"):(paused?"继续动作":"暂停动作");
  document.getElementById("resetBtn").textContent = tw?"回正視角 (Esc)":"回正视角 (Esc)";
  document.getElementById("skinPajama").classList.toggle("active", skin==="pajama");
  document.getElementById("skinJk").classList.toggle("active", skin==="jk");
  document.getElementById("orbitBtn").classList.toggle("active", autoOrbit);
  document.getElementById("pauseBtn").classList.toggle("active", paused);
  buildActions();
}
document.getElementById("skinPajama").onclick = () => { skin="pajama"; syncLang(); };
document.getElementById("skinJk").onclick = () => { skin="jk"; syncLang(); };
document.getElementById("langBtn").onclick = () => { lang = lang==="zh_CN"?"zh_TW":"zh_CN"; syncLang(); };
document.getElementById("orbitBtn").onclick = () => { autoOrbit=!autoOrbit; syncLang(); };
document.getElementById("pauseBtn").onclick = () => { paused=!paused; syncLang(); };
document.getElementById("resetBtn").onclick = () => { autoOrbit=false; targetX=0; targetY=0; syncLang(); };
document.getElementById("parRange").oninput = e => { parallax = Number(e.target.value)/100; document.getElementById("parVal").textContent = e.target.value+"%"; };
window.addEventListener("pointermove", e => {
  const r = canvas.getBoundingClientRect();
  targetX = Math.max(-1, Math.min(1, ((e.clientX - r.left)/r.width - 0.5)*2));
  targetY = Math.max(-1, Math.min(1, (0.5 - (e.clientY - r.top)/r.height)*2));
});
window.addEventListener("keydown", e => {
  if(e.key==="1"){ skin="pajama"; syncLang(); }
  else if(e.key==="2"){ skin="jk"; syncLang(); }
  else if(e.key==="Escape"){ autoOrbit=false; targetX=0; targetY=0; syncLang(); }
  else if(e.key===" "){ e.preventDefault(); paused=!paused; syncLang(); }
});
syncLang();
preload().then(()=>requestAnimationFrame(render));
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
