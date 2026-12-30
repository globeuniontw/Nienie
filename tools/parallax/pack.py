"""Build standalone zero-server WebGL2 3D parallax preview (preview/Nienie-3D.html)."""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SPRITES = ROOT / "assets" / "sprites"
OUT = ROOT / "preview" / "Nienie-3D.html"

PREVIEW_ACTIONS = [
    ("calm", "待机追视", "待機追視"),
    ("butterfly", "逗猫蝴蝶", "逗貓蝴蝶"),
    ("wave", "挥手招呼", "揮手招呼"),
    ("happy", "捧脸微笑", "捧臉微笑"),
    ("walk", "散步", "散步"),
    ("sing", "唱歌 ♪", "唱歌 ♪"),
    ("plushie", "抱抱玩偶", "抱抱玩偶"),
    ("crazy", "小猫发疯！", "小貓發瘋！"),
    ("heart", "双手比心 ♥", "雙手比心 ♥"),
    ("dance", "轻快跳舞", "輕快跳舞"),
    ("stretch", "伸个懒腰", "伸個懶腰"),
    ("shy", "害羞遮脸", "害羞遮臉"),
    ("peek", "歪头探看", "歪頭探看"),
    ("sit", "坐下发呆", "坐下發呆"),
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
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools.nienie3d.relief import build_relief_map

    with Image.open(path) as im:
        hmap = build_relief_map(im, size=size)
    u8 = np.clip(hmap * 255.0, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(u8, "L").save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build() -> Path:
    skins_data: dict[str, dict[str, dict[str, str]]] = {}
    state_map = {
        "idle": "idle/idle_01.png",
        "idle_blink": "idle/idle_02.png",
        "idle_fang": "idle/idle_03.png",
        "idle_deadpan": "idle/idle_04.png",
        "walk": "walk/walk_01.png",
        "walk_2": "walk/walk_02.png",
        "walk_3": "walk/walk_03.png",
        "walk_4": "walk/walk_04.png",
        "sing": "sing/sing_01.png",
        "sing_2": "sing/sing_02.png",
        "sing_3": "sing/sing_03.png",
        "sing_4": "sing/sing_04.png",
        "sit": "sit/sit_01.png",
        "sleep": "sleep/sleep_01.png",
        "drag": "drag/drag_01.png",
        "fall": "fall/fall_01.png",
        "wave": "special/wave.png",
        "happy": "special/happy.png",
        "plushie": "special/plushie.png",
    }
    for skin in ("pajama", "jk"):
        base = SPRITES if skin == "pajama" else (SPRITES / skin)
        tex_dict: dict[str, str] = {}
        dep_dict: dict[str, str] = {}
        for key, rel in state_map.items():
            p = base / rel
            if not p.is_file():
                p = base / "idle" / "idle_01.png"
            tex_dict[key] = _b64_png(p, 256)
            dep_dict[key] = _b64_relief(p, 128)
        skins_data[skin] = {"tex": tex_dict, "depth": dep_dict}

    payload = {
        "skins": skins_data,
        "actions": PREVIEW_ACTIONS,
    }
    html = HTML_TEMPLATE.replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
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
    position: relative; aspect-ratio: 4/3; min-height: 360px; border-radius: 26px;
    border: 1px solid var(--line); overflow: hidden;
    background: radial-gradient(circle at 50% 42%, rgba(255,255,255,0.92), rgba(242,235,255,0.55) 60%, rgba(255,222,236,0.45));
    box-shadow: 0 20px 48px rgba(130, 82, 130, 0.14);
    display: flex; align-items: center; justify-content: center;
  }
  canvas { width: 100%; height: 100%; display: block; cursor: grab; }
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
let skin = "pajama", action = "calm", lang = "zh_CN", parallax = 0.8, autoOrbit = false, paused = false;
let targetX = 0, targetY = 0, camX = 0, camY = 0, elapsed = 0, lastT = performance.now();

const canvas = document.getElementById("gl");
const gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: false, antialias: true });
const badge = document.getElementById("statusBadge");

const VS = `#version 300 es
precision highp float;
layout(location=0) in vec2 a_uv;
uniform sampler2D depthMap;
uniform sampler2D depthMapNext;
uniform float frameBlend;
uniform vec3 look;
uniform vec4 deform1;
uniform vec4 deform2;
uniform vec4 deform3;
uniform float aspect;
uniform float zScale;
uniform float zBias;
out vec2 v_uv;
void main(){
  v_uv = a_uv;
  float d = mix(texture(depthMap, v_uv).r, texture(depthMapNext, v_uv).r, frameBlend);
  float x = (a_uv.x - 0.5) * 2.0;
  float y = (0.5 - a_uv.y) * 2.0;
  float sy = clamp(deform2.y, 0.96, 1.04) * (1.0 + 0.008 * deform2.z);
  float sx = clamp(deform2.x, 0.96, 1.04) * (1.0 + 0.005 * deform2.z);
  x *= sx;
  y = -1.0 + (y + 1.0) * sy;
  x += clamp(deform1.w, -0.04, 0.04) * (y + 1.0) * 0.25;
  float a = clamp(deform1.z, -0.10, 0.10);
  float ca = cos(a), sa = sin(a);
  vec2 rel = vec2(x, y + 0.78);
  x = rel.x*ca - rel.y*sa;
  y = rel.x*sa + rel.y*ca - 0.78;
  float sideW = smoothstep(0.56, 0.92, abs(x)) * smoothstep(0.35, -0.55, y);
  float earW = smoothstep(0.65, 0.94, y) * smoothstep(0.18, 0.55, abs(x));
  float earSide = smoothstep(-0.18, 0.18, x) * 2.0 - 1.0;
  x += clamp(deform2.w * 0.22, -0.012, 0.012) * sideW + clamp(deform3.z, -0.012, 0.012);
  y += clamp(deform3.x * 0.016, -0.008, 0.008) * earW * earSide + clamp(deform1.x, -0.015, 0.040) + clamp(deform3.w, -0.012, 0.012);
  float vol = smoothstep(0.05, 0.35, d);
  float z = d * zScale + zBias * vol;
  float yaw = clamp(look.x * 0.20, -0.22, 0.22);
  float pitch = clamp(look.y * 0.14, -0.15, 0.15);
  float rx = x*cos(yaw) + z*sin(yaw);
  float rz = -x*sin(yaw) + z*cos(yaw);
  float ry = y*cos(pitch) - rz*sin(pitch);
  rz = y*sin(pitch) + rz*cos(pitch);
  float focal = 3.8;
  vec2 cam = vec2(look.x * 0.28, look.y * 0.19);
  vec2 proj = (vec2(rx, ry) - cam*(rz - 0.16)*1.05) * (focal / max(1.0, focal - (rz - 0.16)*0.68)) * 1.015;
  proj.x /= max(0.5, aspect);
  gl_Position = vec4(proj, -rz*0.2, 1.0);
}`;

const FS = `#version 300 es
precision highp float;
uniform sampler2D spriteTex;
uniform sampler2D depthMap;
uniform sampler2D spriteTexNext;
uniform sampler2D depthMapNext;
uniform float frameBlend;
uniform vec3 look;
uniform vec3 tint;
uniform float layerShade;
in vec2 v_uv;
out vec4 frag;
void main(){
  vec4 b0 = texture(spriteTex, v_uv);
  vec4 b1 = texture(spriteTexNext, v_uv);
  float a = mix(b0.a, b1.a, frameBlend);
  vec3 rgb = a > 1e-4 ? mix(b0.rgb * b0.a, b1.rgb * b1.a, frameBlend) / a : b0.rgb;
  vec4 b = vec4(rgb, a);
  if (b.a < 0.02) discard;
  float e = 1.0 / 64.0;
  float hx = texture(depthMap, v_uv + vec2(e,0)).r - texture(depthMap, v_uv - vec2(e,0)).r;
  float hy = texture(depthMap, v_uv + vec2(0,e)).r - texture(depthMap, v_uv - vec2(0,e)).r;
  vec3 n = normalize(vec3(-hx*4.5, hy*4.5, 1.0));
  vec3 key = normalize(vec3(-0.32 + look.x*0.32, 0.48 + look.y*0.25, 0.88));
  float diff = clamp(dot(n, key), 0.0, 1.0);
  float shade = (0.96 + 0.06 * diff) * layerShade;
  vec3 col = b.rgb * shade;
  frag = vec4(clamp(col, 0.0, 1.0), b.a);
}`;

function mkShader(type, src){
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  return s;
}
let prog, vao, idxCount = 0;
const texCache = {};
function loadTex(b64, isGray){
  const key = b64.slice(0, 48) + b64.length + isGray;
  if(texCache[key]) return texCache[key];
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0,0,0,0]));
  const img = new Image();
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
  const res = 44, verts = [], idxs = [];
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

function pickPair(act, t){
  const smooth = u => u*u*(3-2*u);
  const cyc = (arr, rate) => {
    const pos = (t * rate) % arr.length;
    const i = Math.floor(pos), f = pos - i;
    const b = f > 0.7 ? smooth((f - 0.7)/0.3) : 0;
    return [arr[i], arr[(i+1)%arr.length], b];
  };
  if(act==="walk"){
    const arr = ["walk","walk_2","walk_3","walk_4"];
    const i = Math.floor(t * 6.25) % arr.length;
    return [arr[i], arr[i], 0];
  }
  if(act==="sing") return cyc(["sing","sing_2","sing_3","sing_4"], 2.4);
  if(act==="butterfly") return ["wave","wave",0];
  if(act==="heart"||act==="shy") return ["happy","happy",0];
  if(act==="dance"||act==="stretch") return cyc(["wave","idle"], 2.0);
  if(act==="peek") return cyc(["idle_fang","idle_deadpan"], 0.8);
  if(act==="crazy") return cyc(["drag","fall","idle_deadpan","happy"], 4.5);
  if(act==="calm"){
    const u = (t % 3.2) / 3.2;
    if(u > 0.44 && u < 0.54) return ["idle","idle_blink", Math.sin(((u-0.44)/0.10)*Math.PI)];
    return ["idle","idle",0];
  }
  const k = PACK.skins[skin].tex[act] ? act : "idle";
  return [k, k, 0];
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
  badge.textContent = `${skin} · ${action} · WebGL2`;
  if(gl && prog){
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0,0,0,0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(prog); gl.bindVertexArray(vao);
    const [k0, k1, fb] = pickPair(action, elapsed);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].tex[k0], false));
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].depth[k0], true));
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].tex[k1], false));
    gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, loadTex(PACK.skins[skin].depth[k1], true));
    gl.uniform1i(gl.getUniformLocation(prog,"spriteTex"), 0);
    gl.uniform1i(gl.getUniformLocation(prog,"depthMap"), 1);
    gl.uniform1i(gl.getUniformLocation(prog,"spriteTexNext"), 2);
    gl.uniform1i(gl.getUniformLocation(prog,"depthMapNext"), 3);
    gl.uniform1f(gl.getUniformLocation(prog,"frameBlend"), fb);
    gl.uniform3f(gl.getUniformLocation(prog,"look"), camX, camY, 1.0);
    const crazy = action==="crazy";
    const bob = crazy ? 0.032*Math.abs(Math.sin(elapsed*12)) : (action==="walk" ? 0.016*Math.pow(Math.sin(elapsed*Math.PI*3.125), 2) : (action==="dance" ? 0.022*Math.abs(Math.sin(elapsed*6)) : 0.006*Math.sin(elapsed*2.4)));
    const tilt = crazy ? 0.07*Math.sin(elapsed*10) : 0.025*Math.sin(elapsed*1.8);
    const lean = action==="dance"?0.03*Math.sin(elapsed*4.0):(crazy?0.03*Math.cos(elapsed*9):0);
    const shx = crazy ? 0.010*Math.sin(elapsed*42) : 0;
    const shy = crazy ? 0.008*Math.cos(elapsed*48) : 0;
    const sqy = crazy ? 1+0.035*Math.sin(elapsed*12) : 1+0.010*Math.sin(elapsed*2.6);
    gl.uniform4f(gl.getUniformLocation(prog,"deform1"), bob, 0, tilt, lean);
    gl.uniform4f(gl.getUniformLocation(prog,"deform2"), 1/sqy, sqy, 0.5+0.5*Math.sin(elapsed*2.2), 0.015*Math.sin(elapsed*2.6));
    gl.uniform4f(gl.getUniformLocation(prog,"deform3"), crazy?0.35*Math.sin(elapsed*22):0, 0, shx, shy);
    gl.uniform1f(gl.getUniformLocation(prog,"aspect"), canvas.width/Math.max(1,canvas.height));
    gl.uniform3f(gl.getUniformLocation(prog,"tint"), crazy?1.06:1, crazy?0.96:1, crazy?0.96:1);
    // Pass 1: rear volumetric thickness shell
    gl.uniform1f(gl.getUniformLocation(prog,"zScale"), 0.24);
    gl.uniform1f(gl.getUniformLocation(prog,"zBias"), -0.14);
    gl.uniform1f(gl.getUniformLocation(prog,"layerShade"), 0.94);
    gl.drawElements(gl.TRIANGLES, idxCount, gl.UNSIGNED_SHORT, 0);
    // Pass 2: plump foreground relief
    gl.uniform1f(gl.getUniformLocation(prog,"zScale"), 0.36);
    gl.uniform1f(gl.getUniformLocation(prog,"zBias"), 0.0);
    gl.uniform1f(gl.getUniformLocation(prog,"layerShade"), 1.0);
    gl.drawElements(gl.TRIANGLES, idxCount, gl.UNSIGNED_SHORT, 0);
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
    b.onclick = () => { action = id; buildActions(); };
    grid.appendChild(b);
  });
}
function syncLang(){
  const tw = lang==="zh_TW";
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
requestAnimationFrame(render);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
