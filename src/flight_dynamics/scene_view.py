"""Browser scene for the flight landscape.

The page owns the camera. Financial values arrive already placed in world
coordinates, so the view does not recompute them.
"""

from __future__ import annotations

import json


def scene_html(scene: dict) -> str:
    payload = json.dumps(scene, separators=(",", ":")).replace("<", "\\u003c")
    return _PAGE.replace("__SCENE__", payload)


_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Financial Flight Dynamics</title>
<style>
  html, body { margin: 0; height: 100%; background: #020617; color: #e2e8f0;
    font-family: "Segoe UI", Inter, system-ui, sans-serif; overflow: hidden; }
  #app { position: relative; height: 100%; }
  #stage { position: absolute; left: 0; right: 0; top: 0; bottom: 148px; }
  canvas { display: block; width: 100%; height: 100%; touch-action: none; }
  .panel { position: absolute; border: 1px solid rgba(56, 189, 248, 0.45);
    background: rgba(2, 8, 23, 0.82); box-shadow: 0 0 22px rgba(34, 211, 238, 0.16);
    border-radius: 14px; }
  #title { top: 14px; left: 14px; display: flex; gap: 10px; align-items: center;
    padding: 8px 14px 8px 10px; font-weight: 650; letter-spacing: 0.1px; }
  #title svg { flex: 0 0 auto; }
  #clock { top: 16px; left: 50%; transform: translateX(-50%); padding: 6px 14px;
    color: #7dd3fc; font-variant-numeric: tabular-nums; letter-spacing: 0.04em; }
  #boards { position: absolute; top: 14px; right: 14px; z-index: 4; width: 176px;
    display: flex; flex-direction: column; gap: 8px; }
  #top, #emerging { position: static; min-width: 0; padding: 8px 12px 10px; cursor: pointer; }
  #top .k, #emerging .k { display: flex; align-items: center; gap: 6px; font-size: 11px;
    letter-spacing: 0.14em; text-transform: uppercase; color: #93c5fd; }
  #emerging .k { color: #fde68a; }
  #top ol, #emerging ol { list-style: none; margin: 6px 0 0; padding: 0; }
  #top li, #emerging li { display: flex; align-items: center; gap: 6px; font-size: 13px;
    font-weight: 650; line-height: 1.4; color: #e0f2fe; }
  #hint { display: none; }
  #topn-panel { top: 58px; left: 50%; transform: translateX(-50%); z-index: 4;
    display: flex; align-items: center; gap: 8px; padding: 6px 12px; white-space: nowrap; }
  #topn { width: 150px; accent-color: #22d3ee; }
  #legend { position: absolute; left: 12px; right: 12px; bottom: 70px; z-index: 4;
    display: flex; flex-wrap: wrap; gap: 6px; justify-content: center; padding: 6px 8px; }
  .legend-item { display: inline-flex; align-items: center; gap: 6px; cursor: pointer;
    color: #e2e8f0; background: rgba(2, 8, 23, 0.78); border: 1px solid rgba(148, 163, 184, 0.4);
    border-radius: 999px; padding: 3px 10px 3px 6px; font-size: 12px; }
  .legend-item.off { opacity: 0.38; text-decoration: line-through; }
  .swatch { width: 11px; height: 11px; border-radius: 50%; box-shadow: 0 0 8px currentColor; }
  #controls { position: absolute; left: 12px; right: 12px; bottom: 12px; z-index: 6;
    display: flex; gap: 8px; align-items: center; padding: 8px 10px; }
  #controls button, #controls select { color: #e0f2fe; background: rgba(15, 23, 42, 0.92);
    border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 8px; padding: 5px 10px; cursor: pointer; }
  #controls button:disabled { opacity: 0.4; cursor: default; }
  #scrub { flex: 1; min-width: 80px; accent-color: #22d3ee; }
  #when { color: #bae6fd; font-size: 12px; white-space: nowrap; font-variant-numeric: tabular-nums; }
  #tip { position: absolute; display: none; pointer-events: none; max-width: 260px; padding: 10px 12px;
    border-radius: 12px; background: rgba(2, 6, 23, 0.92); border: 1px solid rgba(125, 211, 252, 0.45);
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35); font-size: 12.5px; line-height: 1.45; z-index: 5; }
  #tip b { font-size: 14px; }
  #tip .muted { color: #94a3b8; }
  #err { position: absolute; inset: 0; display: none; place-items: center; color: #fecaca; padding: 24px; text-align: center; }
</style>
</head>
<body>
<div id="app">
  <div id="stage"><canvas id="c"></canvas></div>
  <div id="title" class="panel">
    <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
      <rect x="1" y="9" width="3" height="7" rx="0.6" fill="#22d3ee"/>
      <rect x="7" y="5" width="3" height="11" rx="0.6" fill="#38bdf8"/>
      <rect x="13" y="2" width="3" height="14" rx="0.6" fill="#67e8f9"/>
    </svg>
    <span>The Financial Flight Dynamics</span>
  </div>
  <div id="clock" class="panel">t = 0</div>
  <div id="topn-panel" class="panel">
    <span>Top</span>
    <input id="topn" type="range" min="1" max="1" value="1" aria-label="Top sectors">
    <span id="topn-label">1</span>
  </div>
  <div id="boards">
    <div id="top" class="panel" title="Highest position scores on this date">
      <div class="k"><span aria-hidden="true">🏆</span> Top performers</div>
      <ol id="top-list"></ol>
    </div>
    <div id="emerging" class="panel" title="Highest Acceleration Index outside the top performers">
      <div class="k"><span aria-hidden="true">↗</span> Emerging</div>
      <ol id="emerging-list"></ol>
    </div>
  </div>
  <div id="hint">Drag to rotate · Right-drag to pan · Scroll to zoom</div>
  <div id="legend" class="panel"></div>
  <div id="controls" class="panel">
    <button id="play" type="button">Play</button>
    <button id="pause" type="button">Pause</button>
    <button id="prev" type="button">Prev</button>
    <input id="scrub" type="range" min="0" max="0" value="0" aria-label="Timeline">
    <button id="next" type="button">Next</button>
    <label>Speed
      <select id="speed" aria-label="Playback speed">
        <option value="0.5">0.5×</option>
        <option value="1" selected>1×</option>
        <option value="2">2×</option>
        <option value="4">4×</option>
      </select>
    </label>
    <span id="when"></span>
    <button id="show-all" type="button" title="Show every sector and its trail">Show all</button>
    <button id="reset" type="button">Reset view</button>
  </div>
  <div id="tip"></div>
  <div id="err">The 3D view could not start.</div>
</div>
<script src="https://unpkg.com/three@0.160.1/build/three.min.js"></script>
<script>
const SCENE = __SCENE__;
const canvas = document.getElementById("c");
const tip = document.getElementById("tip");
const opening = SCENE.frames[0];
document.getElementById("clock").textContent = opening.date || opening.clock || "t = 0";

function rankedSectors(sectors) {
  return sectors.slice().sort(function (a, b) {
    if (a.rank !== b.rank) return a.rank - b.rank;
    return a.symbol < b.symbol ? -1 : a.symbol > b.symbol ? 1 : 0;
  });
}
function emergingSectors(sectors, leaders) {
  const skip = {};
  leaders.forEach(function (sector) { skip[sector.symbol] = true; });
  return sectors.filter(function (sector) { return !skip[sector.symbol]; }).sort(function (a, b) {
    if (a.z !== b.z) return b.z - a.z;
    if (a.y !== b.y) return b.y - a.y;
    return a.symbol < b.symbol ? -1 : a.symbol > b.symbol ? 1 : 0;
  }).slice(0, 3);
}
function paintNames(listId, rows) {
  const list = document.getElementById(listId);
  const key = rows.map(function (sector) { return sector.symbol; }).join("|");
  if (list.dataset.key === key) return;
  list.dataset.key = key;
  list.replaceChildren();
  if (!rows.length) {
    const item = document.createElement("li");
    item.textContent = "None yet";
    list.appendChild(item);
    return;
  }
  rows.forEach(function (sector) {
    const item = document.createElement("li");
    const swatch = document.createElement("span");
    swatch.className = "swatch";
    swatch.style.background = sector.color;
    swatch.style.color = sector.color;
    item.appendChild(swatch);
    item.appendChild(document.createTextNode(sector.name));
    list.appendChild(item);
  });
}
const openingLeaders = rankedSectors(opening.sectors).slice(0, 5);
let shownLeaders = openingLeaders;
let shownEmerging = emergingSectors(opening.sectors, openingLeaders);
paintNames("top-list", shownLeaders);
paintNames("emerging-list", shownEmerging);

function fail(message) {
  const node = document.getElementById("err");
  node.style.display = "grid";
  node.textContent = message;
}

if (!window.THREE) {
  fail("The 3D library did not load. Refresh the page once the network is available.");
} else {
  const THREE = window.THREE;
  const half = SCENE.cube_half;
  const renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, alpha: false });
  renderer.setClearColor(0x020617, 1);
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 200);
  scene.add(new THREE.AmbientLight(0x9ec5ff, 0.45));
  scene.add(new THREE.HemisphereLight(0xe0f2fe, 0x1e293b, 0.7));
  const key = new THREE.PointLight(0xffffff, 1.15, 90);
  key.position.set(-6, 10, 12);
  scene.add(key);
  const rim = new THREE.PointLight(0x22d3ee, 0.55, 70);
  rim.position.set(8, -3, -10);
  scene.add(rim);

  const target = new THREE.Vector3(0, -0.15, 0);
  const home = { theta: -0.34, phi: 1.02, radius: 28 };
  let theta = home.theta;
  let phi = home.phi;
  let radius = home.radius;
  try {
    const saved = JSON.parse(sessionStorage.getItem("flight-camera") || "null");
    if (saved && Number.isFinite(saved.theta) && Number.isFinite(saved.phi) && Number.isFinite(saved.radius)) {
      theta = saved.theta;
      phi = saved.phi;
      radius = saved.radius;
      if (saved.target && saved.target.length === 3) target.set(saved.target[0], saved.target[1], saved.target[2]);
    }
  } catch (err) { /* a blocked store just keeps the home camera */ }
  function rememberCamera() {
    try {
      sessionStorage.setItem("flight-camera", JSON.stringify({
        theta: theta, phi: phi, radius: radius, target: [target.x, target.y, target.z]
      }));
    } catch (err) { /* the view still works without a saved camera */ }
  }

  function applyCamera() {
    const sinPhi = Math.sin(phi);
    camera.position.set(
      target.x + radius * sinPhi * Math.sin(theta),
      target.y + radius * Math.cos(phi),
      target.z + radius * sinPhi * Math.cos(theta)
    );
    camera.lookAt(target);
  }

  function resize() {
    const width = canvas.clientWidth || window.innerWidth;
    const height = canvas.clientHeight || window.innerHeight;
    renderer.setSize(width, height, false);
    camera.aspect = width / Math.max(1, height);
    camera.updateProjectionMatrix();
  }

  function makeSprite(lines, options) {
    const color = options.color || "#e2e8f0";
    const size = options.size || 42;
    const small = options.small || Math.round(size * 0.72);
    const weight = options.weight || 650;
    const background = options.background;
    const padX = options.padX || 18;
    const padY = options.padY || 12;
    const measure = document.createElement("canvas").getContext("2d");
    measure.font = weight + " " + size + "px Segoe UI, sans-serif";
    let width = 0;
    lines.forEach(function (line, index) {
      measure.font = (index === 0 ? weight : 500) + " " + (index === 0 ? size : small) + "px Segoe UI, sans-serif";
      width = Math.max(width, measure.measureText(line).width);
    });
    const canvas2 = document.createElement("canvas");
    const gap = Math.round(size * 0.28);
    canvas2.width = Math.ceil(width + padX * 2);
    canvas2.height = Math.ceil(padY * 2 + lines.length * size + Math.max(0, lines.length - 1) * gap);
    const ctx = canvas2.getContext("2d");
    if (background) {
      ctx.fillStyle = background;
      const r = 18;
      ctx.beginPath();
      ctx.moveTo(r, 0);
      ctx.arcTo(canvas2.width, 0, canvas2.width, canvas2.height, r);
      ctx.arcTo(canvas2.width, canvas2.height, 0, canvas2.height, r);
      ctx.arcTo(0, canvas2.height, 0, 0, r);
      ctx.arcTo(0, 0, canvas2.width, 0, r);
      ctx.closePath();
      ctx.fill();
    }
    let y = padY;
    lines.forEach(function (line, index) {
      ctx.font = (index === 0 ? weight : 500) + " " + (index === 0 ? size : small) + "px Segoe UI, sans-serif";
      ctx.fillStyle = index === 0 ? color : "rgba(226,232,240,0.82)";
      ctx.textBaseline = "top";
      ctx.fillText(line, padX, y);
      y += (index === 0 ? size : small) + gap;
    });
    const texture = new THREE.CanvasTexture(canvas2);
    texture.minFilter = THREE.LinearFilter;
    const material = new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false });
    const sprite = new THREE.Sprite(material);
    const scale = options.scale || 0.011;
    sprite.scale.set(canvas2.width * scale, canvas2.height * scale, 1);
    return sprite;
  }

  const shell = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(half * 2, half * 2, half * 2)),
    new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.22 })
  );
  scene.add(shell);

  function glassPlane(rotation, opacity) {
    const mesh = new THREE.Mesh(
      new THREE.PlaneGeometry(half * 2, half * 2),
      new THREE.MeshBasicMaterial({
        color: 0x7dd3fc,
        transparent: true,
        opacity: opacity,
        side: THREE.DoubleSide,
        depthWrite: false
      })
    );
    mesh.rotation.set(rotation[0], rotation[1], rotation[2]);
    scene.add(mesh);
  }
  function dashedPlane(builder, color, opacity) {
    const positions = [];
    const steps = 11;
    for (let i = 0; i <= steps; i++) {
      builder(positions, -half + (2 * half * i) / steps);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    const lines = new THREE.LineSegments(geometry, new THREE.LineDashedMaterial({
      color: color,
      transparent: true,
      opacity: opacity,
      dashSize: 0.2,
      gapSize: 0.16
    }));
    lines.computeLineDistances();
    scene.add(lines);
  }
  glassPlane([-Math.PI / 2, 0, 0], 0.04);
  dashedPlane(function (positions, t) {
    positions.push(t, 0, -half, t, 0, half, -half, 0, t, half, 0, t);
  }, 0xe0f2fe, 0.7);
  glassPlane([0, Math.PI / 2, 0], 0.035);
  dashedPlane(function (positions, t) {
    positions.push(0, -half, t, 0, half, t, 0, t, -half, 0, t, half);
  }, 0x67e8f9, 0.55);
  glassPlane([0, 0, 0], 0.03);
  dashedPlane(function (positions, t) {
    positions.push(-half, t, 0, half, t, 0, t, -half, 0, t, half, 0);
  }, 0x93c5fd, 0.45);

  const cross = new THREE.BufferGeometry();
  cross.setAttribute("position", new THREE.Float32BufferAttribute([
    -half, 0, 0, half, 0, 0,
    0, -half, 0, 0, half, 0,
    0, 0, -half, 0, 0, half
  ], 3));
  scene.add(new THREE.LineSegments(cross, new THREE.LineBasicMaterial({ color: 0xe0f2fe, transparent: true, opacity: 0.95 })));

  const origin = new THREE.Mesh(
    new THREE.SphereGeometry(0.12, 24, 24),
    new THREE.MeshBasicMaterial({ color: 0xf8fafc })
  );
  scene.add(origin);
  const haloCanvas = document.createElement("canvas");
  haloCanvas.width = haloCanvas.height = 128;
  const haloCtx = haloCanvas.getContext("2d");
  const glow = haloCtx.createRadialGradient(64, 64, 4, 64, 64, 64);
  glow.addColorStop(0, "rgba(255,255,255,0.95)");
  glow.addColorStop(0.35, "rgba(125,211,252,0.35)");
  glow.addColorStop(1, "rgba(125,211,252,0)");
  haloCtx.fillStyle = glow;
  haloCtx.fillRect(0, 0, 128, 128);
  const haloMap = new THREE.CanvasTexture(haloCanvas);
  const originGlow = new THREE.Sprite(new THREE.SpriteMaterial({
    map: haloMap, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false
  }));
  originGlow.scale.set(1.6, 1.6, 1);
  scene.add(originGlow);

  const regionMeshes = [];
  SCENE.regions.forEach(function (region) {
    const material = new THREE.MeshBasicMaterial({
      color: region.color,
      transparent: true,
      opacity: 0,
      depthWrite: false,
      side: THREE.DoubleSide
    });
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(half, half, half), material);
    mesh.position.set(region.wx, region.wy, region.wz);
    mesh.userData.region = region;
    regionMeshes.push(mesh);
    scene.add(mesh);
    const label = makeSprite(
      [region.id + "  " + region.name],
      { color: region.color, size: 30, weight: 700, scale: 0.0064 }
    );
    label.position.set(
      region.wx + Math.sign(region.wx) * 0.15,
      region.wy + Math.sign(region.wy) * 0.55,
      region.wz + Math.sign(region.wz) * 0.15
    );
    scene.add(label);
  });

  function placeAxis(axis) {
    axis.ticks.forEach(function (tick) {
      const sprite = makeSprite([tick.text], {
        color: tick.emphasize ? "#f8fafc" : "#93c5fd",
        size: tick.emphasize ? 34 : 28,
        weight: tick.emphasize ? 720 : 560,
        scale: 0.005
      });
      sprite.position.set(tick.wx, tick.wy, tick.wz);
      scene.add(sprite);
    });
    const title = makeSprite([axis.title.text], { color: "#e0f2fe", size: 30, weight: 650, scale: 0.0044 });
    title.position.set(axis.title.wx, axis.title.wy, axis.title.wz);
    scene.add(title);
  }
  placeAxis(SCENE.axes.x);
  placeAxis(SCENE.axes.y);
  placeAxis(SCENE.axes.z);

  const pickables = [];
  const path = {};
  SCENE.frames.forEach(function (item) {
    item.sectors.forEach(function (sector) {
      if (!path[sector.symbol]) path[sector.symbol] = [];
      path[sector.symbol].push(sector);
    });
  });
  function makeArrow(color) {
    const aim = new THREE.Group();
    const paint = new THREE.MeshStandardMaterial({
      color: color, emissive: color, emissiveIntensity: 0.85, metalness: 0.2, roughness: 0.35
    });
    const headLen = 0.18;
    const shaftLen = 0.26;
    const head = new THREE.Mesh(new THREE.ConeGeometry(0.065, headLen, 16), paint);
    head.rotation.x = Math.PI / 2;
    head.position.z = headLen / 2;
    aim.add(head);
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.034, shaftLen, 12), paint);
    shaft.rotation.x = Math.PI / 2;
    shaft.position.z = -shaftLen / 2;
    aim.add(shaft);
    aim.userData.shaftLen = shaftLen;
    return aim;
  }

  const maxPoints = SCENE.frames.length;
  const actors = [];
  SCENE.frames[0].sectors.forEach(function (sector, flightIndex) {
    const group = new THREE.Group();
    const arrow = makeArrow(sector.color);
    arrow.userData.symbol = sector.symbol;
    group.add(arrow);
    const label = makeSprite([sector.name], {
      color: sector.color,
      size: 32,
      weight: 700,
      background: "rgba(2,6,23,0.82)",
      scale: 0.005,
      padX: 16,
      padY: 10
    });
    label.position.set(0, 0.46, 0);
    group.add(label);
    scene.add(group);

    const trailPositions = new Float32Array(maxPoints * 3);
    const trailColors = new Float32Array(maxPoints * 3);
    const trailGeo = new THREE.BufferGeometry();
    trailGeo.setAttribute("position", new THREE.BufferAttribute(trailPositions, 3));
    trailGeo.setAttribute("color", new THREE.BufferAttribute(trailColors, 3));
    trailGeo.setDrawRange(0, 0);
    const trail = new THREE.Line(trailGeo, new THREE.LineBasicMaterial({
      vertexColors: true, transparent: true, blending: THREE.AdditiveBlending
    }));
    scene.add(trail);

    const dotPositions = new Float32Array(maxPoints * 3);
    const dotColors = new Float32Array(maxPoints * 3);
    const dotGeo = new THREE.BufferGeometry();
    dotGeo.setAttribute("position", new THREE.BufferAttribute(dotPositions, 3));
    dotGeo.setAttribute("color", new THREE.BufferAttribute(dotColors, 3));
    dotGeo.setDrawRange(0, 0);
    const dots = new THREE.Points(dotGeo, new THREE.PointsMaterial({
      size: 0.24,
      vertexColors: true,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      sizeAttenuation: true
    }));
    scene.add(dots);

    group.traverse(function (node) {
      if (node.isMesh) {
        node.userData.symbol = sector.symbol;
        pickables.push(node);
      }
    });
    actors.push({
      symbol: sector.symbol,
      name: sector.name,
      colorHex: sector.color,
      group: group,
      arrow: arrow,
      trail: trail,
      dots: dots,
      color: new THREE.Color(sector.color)
    });
  });

  const trailOff = {};
  let legendKey = "";
  const sectorTotal = Math.max(1, SCENE.frames[0].sectors.length);
  const topSlider = document.getElementById("topn");
  topSlider.max = String(sectorTotal);
  topSlider.value = String(sectorTotal);
  let topCount = sectorTotal;
  document.getElementById("topn-label").textContent = String(sectorTotal);
  topSlider.addEventListener("input", function () {
    topCount = Math.max(1, Math.min(sectorTotal, Number(topSlider.value) || 1));
    document.getElementById("topn-label").textContent = String(topCount);
    legendKey = "";
    renderActors();
  });

  let cursor = Math.max(0, SCENE.frames.length - 1);
  let playing = false;
  let focusSymbols = null;
  let focusRegion = null;
  let hoverRegion = null;
  let playbackSpeed = 1;
  let scrubbing = false;
  let lastStamp = 0;
  const stepSeconds = 0.95;
  const scrub = document.getElementById("scrub");
  const playButton = document.getElementById("play");
  const parsedTail = Number(SCENE.tail_count);
  const tailCount = Math.max(1, Number.isFinite(parsedTail) ? parsedTail : 8);
  const pauseButton = document.getElementById("pause");
  scrub.max = String(Math.max(0, SCENE.frames.length - 1));
  if (SCENE.frames.length < 2) {
    playButton.disabled = true;
    pauseButton.disabled = true;
    document.getElementById("prev").disabled = true;
    document.getElementById("next").disabled = true;
  }

  function smoothstep(t) {
    return t * t * (3 - 2 * t);
  }

  function shownIndex(value) {
    const i0 = Math.floor(value);
    const u = value - i0;
    const i1 = Math.min(SCENE.frames.length - 1, i0 + 1);
    return u < 0.5 ? i0 : i1;
  }

  function writeTrail(actor, points, alpha) {
    const position = actor.trail.geometry.attributes.position.array;
    const color = actor.trail.geometry.attributes.color.array;
    const dotPosition = actor.dots.geometry.attributes.position.array;
    const dotColor = actor.dots.geometry.attributes.color.array;
    const count = points.length;
    for (let i = 0; i < count; i++) {
      const point = points[i];
      const fade = (count === 1 ? 1 : 0.72 + 0.28 * (i / Math.max(1, count - 1))) * alpha;
      position[i * 3] = dotPosition[i * 3] = point.x;
      position[i * 3 + 1] = dotPosition[i * 3 + 1] = point.y;
      position[i * 3 + 2] = dotPosition[i * 3 + 2] = point.z;
      color[i * 3] = dotColor[i * 3] = actor.color.r * fade;
      color[i * 3 + 1] = dotColor[i * 3 + 1] = actor.color.g * fade;
      color[i * 3 + 2] = dotColor[i * 3 + 2] = actor.color.b * fade;
    }
    const last = count ? points[count - 1] : { x: 0, y: 0, z: 0 };
    for (let i = count; i < maxPoints; i++) {
      position[i * 3] = dotPosition[i * 3] = last.x;
      position[i * 3 + 1] = dotPosition[i * 3 + 1] = last.y;
      position[i * 3 + 2] = dotPosition[i * 3 + 2] = last.z;
      color[i * 3] = dotColor[i * 3] = 0;
      color[i * 3 + 1] = dotColor[i * 3 + 1] = 0;
      color[i * 3 + 2] = dotColor[i * 3 + 2] = 0;
    }
    actor.trail.geometry.setDrawRange(0, count < 2 ? 0 : count);
    actor.dots.geometry.setDrawRange(0, count < 1 ? 0 : count);
    actor.trail.visible = count >= 2;
    actor.dots.visible = count >= 1;
    actor.trail.geometry.attributes.position.needsUpdate = true;
    actor.trail.geometry.attributes.color.needsUpdate = true;
    actor.dots.geometry.attributes.position.needsUpdate = true;
    actor.dots.geometry.attributes.color.needsUpdate = true;
    actor.trail.geometry.computeBoundingSphere();
    actor.dots.geometry.computeBoundingSphere();
  }

  function renderActors() {
    const i0 = Math.min(SCENE.frames.length - 1, Math.floor(cursor));
    const i1 = Math.min(SCENE.frames.length - 1, i0 + 1);
    const u = i0 === i1 ? 0 : smoothstep(cursor - i0);
    const chrome = SCENE.frames[shownIndex(cursor)];
    document.getElementById("clock").textContent = chrome.date || chrome.clock;
    shownLeaders = rankedSectors(chrome.sectors).slice(0, 5);
    shownEmerging = emergingSectors(chrome.sectors, shownLeaders);
    paintNames("top-list", shownLeaders);
    paintNames("emerging-list", shownEmerging);
    document.getElementById("when").textContent = (chrome.date ? chrome.date + " · " : "") + chrome.label + (chrome.top.tie ? " · tie" : "");
    if (!scrubbing) scrub.value = String(shownIndex(cursor));
    const ranked = chrome.sectors.slice().sort(function (a, b) {
      if (a.rank !== b.rank) return a.rank - b.rank;
      return a.symbol < b.symbol ? -1 : 1;
    });
    const chosen = {};
    ranked.slice(0, topCount).forEach(function (sector) { chosen[sector.symbol] = sector; });
    renderLegend(chosen);
    actors.forEach(function (actor) {
      const series = path[actor.symbol];
      const start = series[i0];
      const end = series[i1];
      const x = start.wx + (end.wx - start.wx) * u;
      const y = start.wy + (end.wy - start.wy) * u;
      const z = start.wz + (end.wz - start.wz) * u;
      actor.group.position.set(x, y, z);
      const shown = u < 0.5 ? start : end;
      actor.group.userData.sector = shown;
      actor.group.userData.symbol = actor.symbol;
      actor.arrow.userData.sector = shown;
      const inTop = !!chosen[actor.symbol];
      const inRegion = !focusRegion || shown.region_id === focusRegion;
      const named = !focusSymbols || focusSymbols.indexOf(actor.symbol) !== -1;
      const hidden = !!trailOff[actor.symbol];
      const active = inTop && inRegion && named && !hidden;
      actor.group.visible = inTop && !hidden;
      const alpha = active ? 1 : 0.12;
      actor.arrow.traverse(function (node) {
        if (node.isMesh && node.material) {
          node.material.transparent = alpha < 1;
          node.material.opacity = alpha;
          node.material.depthWrite = alpha === 1;
        }
      });
      const rising = i0 > 0 && Number(end.score) > Number(start.score);
      const lead = shown.rank === 1;
      const gain = lead ? 1.55 : (rising ? 1.25 : 1);
      actor.dots.material.size = lead ? 0.42 : (rising ? 0.3 : 0.22);
      const points = [];
      if (active) {
        const begin = Math.max(0, i0 - tailCount + 1);
        for (let i = begin; i <= i0; i++) {
          points.push({ x: series[i].wx, y: series[i].wy, z: series[i].wz });
        }
        if (u > 0) points.push({ x: x, y: y, z: z });
      }
      const previous = u > 0 ? start : (i0 > 0 ? series[i0 - 1] : null);
      const vx = previous ? x - previous.wx : 0;
      const vy = previous ? y - previous.wy : 0;
      const vz = previous ? z - previous.wz : 0;
      const span = Math.sqrt(vx * vx + vy * vy + vz * vz);
      actor.arrow.visible = actor.group.visible && span > 1e-4;
      actor.arrow.scale.set(1, 1, 1);
      if (span > 1e-4) {
        const ux = vx / span;
        const uy = vy / span;
        const uz = vz / span;
        const shaftLen = actor.arrow.userData.shaftLen;
        actor.arrow.position.set(ux * shaftLen, uy * shaftLen, uz * shaftLen);
        actor.arrow.lookAt(x + ux, y + uy, z + uz);
      }
      writeTrail(actor, points, active ? gain : 0);
    });
  }

  function renderLegend(chosen) {
    const symbols = Object.keys(chosen).sort();
    const key = symbols.join("|") + ":" + symbols.map(function (symbol) { return trailOff[symbol] ? "0" : "1"; }).join("");
    if (key === legendKey) return;
    legendKey = key;
    const legend = document.getElementById("legend");
    legend.innerHTML = "";
    symbols.forEach(function (symbol) {
      const sector = chosen[symbol];
      const button = document.createElement("button");
      button.type = "button";
      button.className = "legend-item" + (trailOff[symbol] ? " off" : "");
      button.innerHTML = '<span class="swatch" style="background:' + sector.color + ";color:" + sector.color + '"></span>' + escapeHtml(sector.name);
      button.addEventListener("click", function () {
        trailOff[symbol] = !trailOff[symbol];
        legendKey = "";
        renderActors();
      });
      legend.appendChild(button);
    });
  }

  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let dragging = false;
  let moved = 0;
  let lastX = 0;
  let lastY = 0;
  let dragButton = 0;

  function pointerRay(event) {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
  }

  function aimedRegion(hits) {
    if (!hits.length) return null;
    let best = hits[0];
    let bestGap = raycaster.ray.distanceToPoint(best.object.position);
    for (let i = 1; i < hits.length; i++) {
      const gap = raycaster.ray.distanceToPoint(hits[i].object.position);
      if (gap < bestGap - 1e-4) {
        best = hits[i];
        bestGap = gap;
      }
    }
    return best.object.userData.region;
  }

  function hoverAt(event) {
    pointerRay(event);
    const hits = raycaster.intersectObjects(pickables, false);
    if (!hits.length) {
      const region = aimedRegion(raycaster.intersectObjects(regionMeshes, false));
      if (!region) {
        hoverRegion = null;
        tip.style.display = "none";
        return;
      }
      hoverRegion = region.id;
      tip.innerHTML = "<b style='color:" + region.color + "'>" + escapeHtml(region.id + " · " + region.name) +
        "</b><div>" + escapeHtml(region.detail) + "</div>";
      tip.style.display = "block";
      tip.style.left = Math.min(event.clientX + 14, window.innerWidth - 280) + "px";
      tip.style.top = Math.min(event.clientY + 14, window.innerHeight - 120) + "px";
      return;
    }
    hoverRegion = null;
    const sector = hitData(hits[0].object).sector;
    if (!sector) {
      tip.style.display = "none";
      return;
    }
    const change = sector.change;
    const changeLine = change
      ? "<div class='muted'>Change from previous observation<br>Performance " + signed(change.x) +
        " · Momentum " + signed(change.y) + " · Acceleration " + signed(change.z) + "</div>"
      : "<div class='muted'>First observation in this window</div>";
    const tie = sector.tied ? " · tie" : "";
    tip.innerHTML =
      "<b style='color:" + sector.color + "'>" + escapeHtml(sector.name) + "</b>" +
      "<div>Performance Index " + sector.x.toFixed(2) + "</div>" +
      "<div>Momentum Index " + sector.y.toFixed(2) + "</div>" +
      "<div>Acceleration Index " + sector.z.toFixed(2) + "</div>" +
      (sector.acceleration_change === null || sector.acceleration_change === undefined
        ? ""
        : "<div class='muted'>Momentum Index change " + signed(sector.acceleration_change) + "</div>") +
      "<div>" + escapeHtml(sector.region_id ? sector.region_id + " · " + sector.region_name : sector.region_name) + "</div>" +
      (sector.plane_note ? "<div class='muted'>" + escapeHtml(sector.plane_note) + "</div>" : "") +
      "<div>Rank " + sector.rank + tie + " · Score " + sector.score.toFixed(2) + "</div>" +
      changeLine;
    tip.style.display = "block";
    tip.style.left = Math.min(event.clientX + 14, window.innerWidth - 280) + "px";
    tip.style.top = Math.min(event.clientY + 14, window.innerHeight - 180) + "px";
  }

  function hitData(object) {
    let node = object;
    while (node) {
      if (node.userData && (node.userData.sector || node.userData.symbol || node.userData.region)) return node.userData;
      node = node.parent;
    }
    return {};
  }
  function signed(value) {
    const text = value.toFixed(2);
    return value > 0 ? "+" + text : text;
  }
  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, function (ch) {
      return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch];
    });
  }

  canvas.addEventListener("pointerdown", function (event) {
    dragging = true;
    moved = 0;
    dragButton = event.button;
    lastX = event.clientX;
    lastY = event.clientY;
    try { canvas.setPointerCapture(event.pointerId); } catch (err) { /* already released */ }
  });
  canvas.addEventListener("pointermove", function (event) {
    if (!dragging) {
      hoverAt(event);
      return;
    }
    const dx = event.clientX - lastX;
    const dy = event.clientY - lastY;
    moved += Math.abs(dx) + Math.abs(dy);
    lastX = event.clientX;
    lastY = event.clientY;
    if (dragButton === 2 || event.shiftKey) {
      camera.updateMatrixWorld();
      const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
      const up = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
      const scale = radius * 0.0016;
      target.addScaledVector(right, -dx * scale);
      target.addScaledVector(up, dy * scale);
    } else if (dragButton === 1) {
      radius = Math.min(30, Math.max(7, radius * (1 + dy * 0.004)));
    } else {
      theta -= dx * 0.005;
      phi = Math.min(Math.PI - 0.12, Math.max(0.12, phi - dy * 0.004));
    }
    applyCamera();
    rememberCamera();
  });
  canvas.addEventListener("pointerup", function (event) {
    const wasDrag = moved > 6;
    dragging = false;
    if (wasDrag) return;
    pointerRay(event);
    const hits = raycaster.intersectObjects(pickables, false);
    if (hits.length) {
      const symbol = hitData(hits[0].object).symbol;
      focusRegion = null;
      focusSymbols = focusSymbols && focusSymbols.length === 1 && focusSymbols[0] === symbol ? null : [symbol];
      return;
    }
    const region = aimedRegion(raycaster.intersectObjects(regionMeshes, false));
    if (region) {
      const id = region.id;
      focusSymbols = null;
      focusRegion = focusRegion === id ? null : id;
    }
  });
  canvas.addEventListener("pointerleave", function () {
    hoverRegion = null;
    tip.style.display = "none";
  });
  canvas.addEventListener("wheel", function (event) {
    event.preventDefault();
    radius = Math.min(30, Math.max(7, radius * (event.deltaY > 0 ? 1.08 : 0.92)));
    applyCamera();
    rememberCamera();
  }, { passive: false });
  canvas.addEventListener("contextmenu", function (event) { event.preventDefault(); });
  document.getElementById("reset").addEventListener("click", function () {
    theta = home.theta;
    phi = home.phi;
    radius = home.radius;
    target.set(0, -0.15, 0);
    applyCamera();
    rememberCamera();
  });
  function stepTo(index) {
    playing = false;
    cursor = Math.max(0, Math.min(SCENE.frames.length - 1, index));
    renderActors();
  }
  playButton.addEventListener("click", function () {
    if (SCENE.frames.length < 2) return;
    if (cursor >= SCENE.frames.length - 1) cursor = 0;
    playing = true;
  });
  pauseButton.addEventListener("click", function () {
    playing = false;
  });
  document.getElementById("prev").addEventListener("click", function () { stepTo(Math.ceil(cursor) - 1); });
  document.getElementById("next").addEventListener("click", function () { stepTo(Math.floor(cursor) + 1); });
  document.getElementById("speed").addEventListener("change", function (event) {
    playbackSpeed = Number(event.target.value) || 1;
  });
  scrub.addEventListener("input", function () {
    scrubbing = true;
    playing = false;
    cursor = Number(scrub.value);
    renderActors();
  });
  scrub.addEventListener("change", function () { scrubbing = false; });
  document.getElementById("show-all").addEventListener("click", function () {
    focusSymbols = null;
    focusRegion = null;
    Object.keys(trailOff).forEach(function (symbol) { delete trailOff[symbol]; });
    topCount = sectorTotal;
    topSlider.value = String(sectorTotal);
    document.getElementById("topn-label").textContent = String(sectorTotal);
    legendKey = "";
    renderActors();
  });
  document.getElementById("top").addEventListener("click", function () {
    if (!shownLeaders.length) return;
    focusRegion = null;
    focusSymbols = shownLeaders.map(function (sector) { return sector.symbol; });
  });
  document.getElementById("emerging").addEventListener("click", function () {
    if (!shownEmerging.length) return;
    focusRegion = null;
    focusSymbols = shownEmerging.map(function (sector) { return sector.symbol; });
  });

  window.addEventListener("resize", resize);
  resize();
  applyCamera();
  renderActors();
  renderer.setAnimationLoop(function (time) {
    if (lastStamp) {
      const dt = Math.min(0.05, (time - lastStamp) / 1000);
        if (playing && SCENE.frames.length > 1) {
        cursor += (dt * playbackSpeed) / stepSeconds;
        if (cursor >= SCENE.frames.length) cursor = 0;
      }
    }
    lastStamp = time;
    renderActors();
    renderer.render(scene, camera);
  });
}
</script>
</body>
</html>
"""
