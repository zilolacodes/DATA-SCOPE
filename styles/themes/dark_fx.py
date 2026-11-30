"""
DATA-SCOPE: Dark-mode-only interactive effects - the "Circuit Field".

THUNDER_FIELD_JS paints a precise, technological backdrop in dark mode:

  * PCB-style traces routed on a grid (straight runs with 45-degree turns),
    ending in node pads - static, so nothing wriggles.
  * Packets of emerald/cyan light that travel along the traces at constant
    speed: the "current" running through the board.
  * Digital lightning: every few seconds a short, stepped discharge jumps
    between two nodes along the grid and fades - the thunder, made electric
    rather than organic.
  * A slow scan line that sweeps down and lifts the dot grid as it passes.
  * Interaction: the dot grid lights and bulges under the cursor, thin network
    lines connect the cursor to nearby nodes, and a click sends a ripple across
    the grid and fires packets out of the nearest nodes.

The dot grid itself is drawn by CSS in styles/themes/dark.py (GRID px apart,
fixed to the viewport); the engine lights dots at the same positions.

Isolation rules:
  * Only styles/theme.py (the dispatcher) imports this module.
    styles/themes/light.py must never import it (enforced by tests).
  * The engine renders ONLY while <html data-ds-theme="dark">. In light mode
    its canvas is display:none and the loop is stopped.

Performance: traces, pads and vias are drawn once into an off-screen layer per
viewport size; each frame blits that layer and draws a few hundred small
primitives. Stops when the tab is hidden; one still frame for reduced motion.
"""

DARK_GRID_PX = 26  # keep in step with the dot-grid background-size in dark.py

THUNDER_FIELD_JS = r"""
(function () {
  "use strict";
  var W = window, D = document, ROOT = D.documentElement, RT = W.__dsRuntime;
  if (!RT || RT.darkFieldMounted) return;
  RT.darkFieldMounted = true;

  var GRID = __GRID__;
  var mqReduce = W.matchMedia("(prefers-reduced-motion: reduce)");
  var INTERACTIVE = 'button,a,input,textarea,select,label,summary,[role="button"],' +
    '[role="radio"],[role="tab"],[role="option"],[role="menu"],[role="menuitem"],' +
    '[role="menuitemradio"],[role="slider"],[role="grid"],[data-baseweb="select"],' +
    '[data-baseweb="popover"],[data-testid="stDataFrame"],[data-testid="stFileUploader"],' +
    '[data-testid="stVegaLiteChart"],canvas,iframe';

  var C = { trace: "39,213,139", pad: "91,255,176", hot: "91,255,176", cyan: "25,232,200",
            arc: "205,255,236", grid: "39,213,139" };
  // Eight directions in angular order, so +-1 is a 45 degree turn.
  var DIRS = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];

  var canvas = D.createElement("canvas");
  canvas.id = "ds-dark-field";
  canvas.setAttribute("aria-hidden", "true");
  canvas.style.cssText = "position:fixed;left:0;top:0;width:100vw;height:100vh;" +
    "pointer-events:none;z-index:0;opacity:0;display:none;transition:opacity .9s ease;";
  D.body.appendChild(canvas);
  var ctx = canvas.getContext("2d");
  var layer = D.createElement("canvas"), lctx = layer.getContext("2d");

  var vw = 1, vh = 1, scale = 1, minDt = 1 / 64, lite = false;
  var traces = [], nodes = [], packets = [], ripples = [], arcs = [];
  var mouse = { x: 0, y: 0, tx: 0, ty: 0, k: 0, active: false, seen: false };
  var running = false, raf = 0, last = 0, costEma = 2, dtEma = 16.7, governedAt = 0;
  var nextArc = 3, lastPointer = "", clock = 0;

  function rgba(c, a) { return "rgba(" + c + "," + a + ")"; }
  function rng(seed) {
    var s = seed >>> 0;
    return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
  }

  function buildLayout() {
    var R = rng(20261109 ^ (Math.round(vw) * 7919) ^ (Math.round(vh) * 104729));
    var cols = Math.floor(vw / GRID), rows = Math.floor(vh / GRID);
    traces = []; nodes = [];
    var want = Math.round(Math.min(34, Math.max(14, (vw * vh) / 52000)));
    for (var t = 0; t < want * 2 && traces.length < want; t++) {
      var cx = 1 + Math.floor(R() * Math.max(1, cols - 2));
      var cy = 1 + Math.floor(R() * Math.max(1, rows - 2));
      var pts = [[cx * GRID, cy * GRID]], dir = Math.floor(R() * 4) * 2;
      var segs = 3 + Math.floor(R() * 4);
      for (var s = 0; s < segs; s++) {
        var d = DIRS[dir], len = 2 + Math.floor(R() * 7);
        var nx = Math.max(1, Math.min(cols - 1, cx + d[0] * len));
        var ny = Math.max(1, Math.min(rows - 1, cy + d[1] * len));
        if (nx === cx && ny === cy) break;
        cx = nx; cy = ny; pts.push([cx * GRID, cy * GRID]);
        dir = (dir + (R() < 0.5 ? 1 : 7)) % 8;            // turn 45 degrees
      }
      if (pts.length < 3) continue;
      var lens = [0], total = 0;
      for (var i = 1; i < pts.length; i++) {
        total += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
        lens.push(total);
      }
      var idx = traces.length;
      traces.push({ pts: pts, lens: lens, total: total, w: R() < 0.25 ? 1.6 : 1 });
      nodes.push({ x: pts[0][0], y: pts[0][1], t: idx, end: 0, flash: 0 });
      nodes.push({ x: pts[pts.length - 1][0], y: pts[pts.length - 1][1], t: idx, end: 1, flash: 0 });
    }
    drawLayer();
    packets = [];
    var n = lite ? Math.round(traces.length * 0.5) : Math.round(traces.length * 0.9);
    for (var p = 0; p < n; p++) packets.push(spawnPacket(R));
  }

  function drawLayer() {
    layer.width = canvas.width; layer.height = canvas.height;
    lctx.setTransform(scale, 0, 0, scale, 0, 0);
    lctx.clearRect(0, 0, vw, vh);
    lctx.lineJoin = "miter"; lctx.lineCap = "square";
    for (var i = 0; i < traces.length; i++) {
      var tr = traces[i];
      lctx.beginPath();
      lctx.moveTo(tr.pts[0][0], tr.pts[0][1]);
      for (var j = 1; j < tr.pts.length; j++) lctx.lineTo(tr.pts[j][0], tr.pts[j][1]);
      lctx.strokeStyle = rgba(C.trace, 0.07); lctx.lineWidth = tr.w + 4; lctx.stroke();
      lctx.strokeStyle = rgba(C.trace, 0.30); lctx.lineWidth = tr.w; lctx.stroke();
      for (j = 1; j < tr.pts.length - 1; j++) {               // vias at the bends
        lctx.fillStyle = rgba(C.trace, 0.45);
        lctx.fillRect(tr.pts[j][0] - 1.5, tr.pts[j][1] - 1.5, 3, 3);
      }
    }
    for (i = 0; i < nodes.length; i++) {                      // node pads
      var nd = nodes[i];
      lctx.fillStyle = "rgba(3,9,7,0.9)";
      lctx.beginPath(); lctx.arc(nd.x, nd.y, 4, 0, 6.2832); lctx.fill();
      lctx.strokeStyle = rgba(C.pad, 0.55); lctx.lineWidth = 1.2; lctx.stroke();
    }
  }

  function spawnPacket(R, onTrace, fromEnd) {
    R = R || Math.random;
    var t = onTrace !== undefined ? onTrace : Math.floor(R() * traces.length);
    var tr = traces[t];
    var dir = fromEnd === undefined ? (R() < 0.5 ? 1 : -1) : (fromEnd === 0 ? 1 : -1);
    return { t: t, s: fromEnd === undefined ? R() * tr.total : (dir > 0 ? 0 : tr.total),
             v: (70 + R() * 130) * dir, c: R() < 0.72 ? C.hot : C.cyan,
             tail: 26 + R() * 30, boost: 0 };
  }

  function posAt(tr, s, out) {
    if (s <= 0) { out[0] = tr.pts[0][0]; out[1] = tr.pts[0][1]; return; }
    if (s >= tr.total) { var e = tr.pts[tr.pts.length - 1]; out[0] = e[0]; out[1] = e[1]; return; }
    for (var i = 1; i < tr.lens.length; i++) {
      if (s <= tr.lens[i]) {
        var a = tr.pts[i - 1], b = tr.pts[i], f = (s - tr.lens[i - 1]) / (tr.lens[i] - tr.lens[i - 1]);
        out[0] = a[0] + (b[0] - a[0]) * f; out[1] = a[1] + (b[1] - a[1]) * f; return;
      }
    }
  }

  var P = [0, 0], Q = [0, 0];
  function drawPackets(dt) {
    ctx.lineCap = "round";
    for (var i = 0; i < packets.length; i++) {
      var pk = packets[i], tr = traces[pk.t];
      if (!tr) { packets[i] = spawnPacket(); continue; }
      pk.s += pk.v * dt * (1 + pk.boost); pk.boost *= Math.pow(0.2, dt);
      if (pk.s < -pk.tail || pk.s > tr.total + pk.tail) {
        var end = pk.v > 0 ? 1 : 0;
        flashNode(pk.t, end);
        packets[i] = spawnPacket(); continue;
      }
      posAt(tr, pk.s, P);
      var steps = 6, prevX = P[0], prevY = P[1];
      for (var k = 1; k <= steps; k++) {
        posAt(tr, pk.s - Math.sign(pk.v) * pk.tail * k / steps, Q);
        ctx.strokeStyle = rgba(pk.c, (0.85 * (1 - k / (steps + 1))).toFixed(3));
        ctx.lineWidth = 1.8;
        ctx.beginPath(); ctx.moveTo(prevX, prevY); ctx.lineTo(Q[0], Q[1]); ctx.stroke();
        prevX = Q[0]; prevY = Q[1];
      }
      var g = ctx.createRadialGradient(P[0], P[1], 0, P[0], P[1], 9);
      g.addColorStop(0, rgba(pk.c, 0.55)); g.addColorStop(1, rgba(pk.c, 0));
      ctx.fillStyle = g; ctx.fillRect(P[0] - 9, P[1] - 9, 18, 18);
      ctx.fillStyle = rgba(C.arc, 0.95); ctx.fillRect(P[0] - 1.2, P[1] - 1.2, 2.4, 2.4);
    }
  }

  function flashNode(t, end) {
    for (var i = 0; i < nodes.length; i++) if (nodes[i].t === t && nodes[i].end === end) { nodes[i].flash = 1; return; }
  }

  function drawNodes(dt) {
    for (var i = 0; i < nodes.length; i++) {
      var nd = nodes[i];
      if (nd.flash <= 0.01) continue;
      nd.flash *= Math.pow(0.05, dt);
      ctx.strokeStyle = rgba(C.hot, (0.9 * nd.flash).toFixed(3)); ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.arc(nd.x, nd.y, 4 + 7 * (1 - nd.flash), 0, 6.2832); ctx.stroke();
      ctx.fillStyle = rgba(C.hot, (0.8 * nd.flash).toFixed(3));
      ctx.beginPath(); ctx.arc(nd.x, nd.y, 2.6, 0, 6.2832); ctx.fill();
    }
  }

  // Digital lightning: a stepped discharge along the grid between two nodes.
  function spawnArc() {
    if (nodes.length < 2) return;
    var a = nodes[Math.floor(Math.random() * nodes.length)], b = null;
    for (var tries = 0; tries < 24 && !b; tries++) {
      var c = nodes[Math.floor(Math.random() * nodes.length)];
      var d = Math.hypot(c.x - a.x, c.y - a.y);
      if (d > 120 && d < 380) b = c;
    }
    if (!b) return;
    var pts = [[a.x, a.y]], x = a.x, y = a.y, guard = 0;
    while ((x !== b.x || y !== b.y) && guard++ < 80) {
      var dx = b.x - x, dy = b.y - y, r = Math.random();
      if (r < 0.14) {                                       // a sideways jog
        if (Math.abs(dx) > Math.abs(dy)) y += (Math.random() < 0.5 ? 1 : -1) * GRID;
        else x += (Math.random() < 0.5 ? 1 : -1) * GRID;
      } else if (Math.random() * (Math.abs(dx) + Math.abs(dy)) < Math.abs(dx)) {
        x += Math.sign(dx) * GRID;
      } else {
        y += Math.sign(dy) * GRID;
      }
      pts.push([x, y]);
    }
    arcs.push({ pts: pts, age: 0, life: 0.55 });
    a.flash = 1; b.flash = 1;
  }

  function drawArcs(dt) {
    for (var i = arcs.length - 1; i >= 0; i--) {
      var ar = arcs[i]; ar.age += dt;
      if (ar.age > ar.life) { arcs.splice(i, 1); continue; }
      var f = 1 - ar.age / ar.life;
      var flick = ar.age < 0.16 ? 0.55 + 0.45 * Math.random() : 1;
      ctx.beginPath(); ctx.moveTo(ar.pts[0][0], ar.pts[0][1]);
      for (var j = 1; j < ar.pts.length; j++) ctx.lineTo(ar.pts[j][0], ar.pts[j][1]);
      ctx.lineJoin = "miter";
      ctx.strokeStyle = rgba(C.cyan, (0.20 * f * flick).toFixed(3)); ctx.lineWidth = 7; ctx.stroke();
      ctx.strokeStyle = rgba(C.arc, (0.85 * f * flick).toFixed(3)); ctx.lineWidth = 1.5; ctx.stroke();
    }
  }

  function dot(x, y, size, a, c) {
    ctx.fillStyle = rgba(c, a.toFixed(3));
    ctx.fillRect(x - size / 2, y - size / 2, size, size);
  }

  // Grid dots under the cursor, along the scan line, and on click ripples.
  function drawGridLights(t, dt) {
    var R = 175, mk = mouse.k;
    if (mk > 0.02) {
      var mx = mouse.x, my = mouse.y;
      var g0 = Math.floor((mx - R) / GRID), g1 = Math.ceil((mx + R) / GRID);
      var h0 = Math.floor((my - R) / GRID), h1 = Math.ceil((my + R) / GRID);
      for (var gx = g0; gx <= g1; gx++) for (var gy = h0; gy <= h1; gy++) {
        var x = gx * GRID, y = gy * GRID, ex = x - mx, ey = y - my, d = Math.sqrt(ex * ex + ey * ey);
        if (d >= R) continue;
        var f = (1 - d / R) * mk, push = 7 * f / (d + 1);
        dot(x + ex * push, y + ey * push, 1.4 + 2.2 * f, 0.10 + 0.75 * f * f, C.grid);
      }
      // network lines from the cursor to nearby nodes
      var near = [];
      for (var i = 0; i < nodes.length; i++) {
        var nd = nodes[i], dd = Math.hypot(nd.x - mx, nd.y - my);
        if (dd < 250) near.push([dd, nd]);
      }
      near.sort(function (p, q) { return p[0] - q[0]; });
      ctx.lineWidth = 1;
      for (i = 0; i < Math.min(5, near.length); i++) {
        var a = (1 - near[i][0] / 250) * 0.45 * mk;
        ctx.strokeStyle = rgba(C.cyan, a.toFixed(3));
        ctx.beginPath(); ctx.moveTo(mx, my); ctx.lineTo(near[i][1].x, near[i][1].y); ctx.stroke();
        ctx.strokeStyle = rgba(C.hot, (a * 1.6).toFixed(3));
        ctx.beginPath(); ctx.arc(near[i][1].x, near[i][1].y, 7, 0, 6.2832); ctx.stroke();
      }
      // HUD crosshair with a coordinate read-out (same geometry as light mode)
      ctx.strokeStyle = rgba(C.hot, (0.65 * mk).toFixed(3)); ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(mx - 16, my); ctx.lineTo(mx - 5, my); ctx.moveTo(mx + 5, my); ctx.lineTo(mx + 16, my);
      ctx.moveTo(mx, my - 16); ctx.lineTo(mx, my - 5); ctx.moveTo(mx, my + 5); ctx.lineTo(mx, my + 16);
      ctx.stroke();
      ctx.font = "600 10px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
      ctx.fillStyle = rgba(C.hot, (0.80 * mk).toFixed(3));
      var lx = ("0000" + Math.round(mx)).slice(-4), ly = ("0000" + Math.round(my)).slice(-4);
      ctx.fillText("X " + lx + "  Y " + ly, mx + 14, my + 26);
    }
    if (!lite) {                                            // the scan line
      var span = vh + 240, sy = ((t % 16) / 16) * span - 120;
      var band = 46, r0 = Math.floor((sy - band) / GRID), r1 = Math.ceil((sy + band) / GRID);
      var line = ctx.createLinearGradient(0, sy - band, 0, sy + band);
      line.addColorStop(0, rgba(C.grid, 0)); line.addColorStop(0.5, rgba(C.grid, 0.05)); line.addColorStop(1, rgba(C.grid, 0));
      ctx.fillStyle = line; ctx.fillRect(0, sy - band, vw, band * 2);
      for (var ry = r0; ry <= r1; ry++) {
        var yy = ry * GRID, fy = 1 - Math.abs(yy - sy) / band;
        if (fy <= 0) continue;
        for (var rx = 0; rx * GRID <= vw; rx++) dot(rx * GRID, yy, 1.6, 0.30 * fy, C.grid);
      }
    }
    for (var w = ripples.length - 1; w >= 0; w--) {          // click ripples
      var rp = ripples[w]; rp.age += dt;
      if (rp.age > 1.4) { ripples.splice(w, 1); continue; }
      var rr = rp.age * 560, s = 1 - rp.age / 1.4, bw = 22;
      ctx.strokeStyle = rgba(C.cyan, (0.35 * s).toFixed(3)); ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(rp.x, rp.y, rr, 0, 6.2832); ctx.stroke();
      var c0 = Math.floor((rp.x - rr - bw) / GRID), c1 = Math.ceil((rp.x + rr + bw) / GRID);
      var d0 = Math.floor((rp.y - rr - bw) / GRID), d1 = Math.ceil((rp.y + rr + bw) / GRID);
      for (var cx = Math.max(0, c0); cx <= c1; cx++) for (var cy = Math.max(0, d0); cy <= d1; cy++) {
        var px = cx * GRID, py = cy * GRID, dist = Math.hypot(px - rp.x, py - rp.y), off = Math.abs(dist - rr);
        if (off < bw) dot(px, py, 2.2, 0.8 * s * (1 - off / bw), C.hot);
      }
    }
  }

  function resize() {
    vw = Math.max(1, W.innerWidth); vh = Math.max(1, W.innerHeight);
    scale = Math.min(W.devicePixelRatio || 1, 2) * (lite ? 0.75 : 1);
    canvas.width = Math.max(1, Math.round(vw * scale));
    canvas.height = Math.max(1, Math.round(vh * scale));
    buildLayout();
  }

  function frame(t, dt) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = "source-over";
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(layer, 0, 0);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.globalCompositeOperation = "lighter";
    drawGridLights(t, dt);
    drawPackets(dt);
    drawArcs(dt);
    drawNodes(dt);
    if (dt > 0) {
      nextArc -= dt;
      if (nextArc <= 0) { spawnArc(); nextArc = 4.5 + Math.random() * 4.5; }
    }
  }

  function publishPointer() {
    var v = mouse.k > 0.02 ? Math.round(mouse.x) + "|" + Math.round(mouse.y) : "off";
    if (v === lastPointer) return;
    lastPointer = v;
    ROOT.style.setProperty("--ds-mx", v === "off" ? "-999px" : Math.round(mouse.x) + "px");
    ROOT.style.setProperty("--ds-my", v === "off" ? "-999px" : Math.round(mouse.y) + "px");
  }

  function govern(now) {
    if (lite || now - governedAt < 2000) return;
    if (costEma > 8 || dtEma > 34) { lite = true; minDt = 1 / 32; governedAt = now; resize(); }
  }

  function loop(nowMs) {
    if (!running) return;
    raf = W.requestAnimationFrame(loop);
    var t = nowMs / 1000;
    if (last && t - last < minDt * 0.9) return;
    var dt = last ? Math.min(0.06, t - last) : 1 / 60;
    if (last) dtEma = dtEma * 0.92 + (t - last) * 1000 * 0.08;
    last = t; clock = t;
    mouse.k += ((mouse.active ? 1 : 0) - mouse.k) * Math.min(1, dt * 6);
    var e = Math.min(1, dt * 14);
    mouse.x += (mouse.tx - mouse.x) * e; mouse.y += (mouse.ty - mouse.y) * e;
    var c0 = performance.now();
    frame(t, dt);
    costEma = costEma * 0.9 + (performance.now() - c0) * 0.1;
    govern(c0);
    publishPointer();
  }

  function drawStill() { var k = mouse.k; mouse.k = 0; frame(clock || 6, 0); mouse.k = k; }
  function start() {
    if (mqReduce.matches) { stop(); drawStill(); return; }
    if (running || D.hidden) return;
    running = true; last = 0; raf = W.requestAnimationFrame(loop);
  }
  function stop() { running = false; if (raf) W.cancelAnimationFrame(raf); raf = 0; }

  function apply(theme, how) {
    if (theme === "dark") {
      ROOT.setAttribute("data-ds-fx", "on");
      canvas.style.display = "block";
      if (how === "reveal" || how === "init") {
        canvas.style.transition = "none"; canvas.style.opacity = "1";
        drawStill();                               // the transition's new snapshot has it
      } else {
        canvas.style.transition = "opacity .9s ease";
        W.requestAnimationFrame(function () { canvas.style.opacity = "1"; });
      }
      lastPointer = ""; start();
    } else {
      ROOT.removeAttribute("data-ds-fx");
      if (how === "reveal" || how === "init") {
        canvas.style.transition = "none"; canvas.style.opacity = "0"; canvas.style.display = "none"; stop();
      } else {
        canvas.style.transition = "opacity .6s ease"; canvas.style.opacity = "0";
        setTimeout(function () { if (RT.theme() !== "dark") { canvas.style.display = "none"; stop(); } }, 650);
      }
    }
  }

  function on(target, type, fn, opts) {
    target.addEventListener(type, fn, opts);
    RT.addCleanup(function () { target.removeEventListener(type, fn, opts); });
  }
  on(W, "resize", function () { resize(); if (mqReduce.matches && RT.theme() === "dark") drawStill(); });
  on(W, "pointermove", function (e) {
    mouse.tx = e.clientX; mouse.ty = e.clientY;
    if (!mouse.seen) { mouse.x = mouse.tx; mouse.y = mouse.ty; mouse.seen = true; }
    mouse.active = true;
  }, { passive: true });
  on(D, "mouseout", function (e) { if (!e.relatedTarget) mouse.active = false; });
  on(W, "blur", function () { mouse.active = false; });
  on(W, "pointerdown", function (e) {
    if (RT.theme() !== "dark" || e.button !== 0 || mqReduce.matches) return;
    var tg = e.target;
    if (tg && tg.closest && tg.closest(INTERACTIVE)) return;
    if (ripples.length > 3) ripples.shift();
    ripples.push({ x: e.clientX, y: e.clientY, age: 0 });
    var near = nodes.map(function (n) { return [Math.hypot(n.x - e.clientX, n.y - e.clientY), n]; })
                    .sort(function (a, b) { return a[0] - b[0]; }).slice(0, 4);
    for (var i = 0; i < near.length; i++) {
      var pk = spawnPacket(null, near[i][1].t, near[i][1].end);
      pk.boost = 1.6; pk.c = C.hot; packets.push(pk); near[i][1].flash = 1;
    }
    if (packets.length > traces.length * 2) packets.splice(0, packets.length - traces.length * 2);
  }, { passive: true });
  on(D, "visibilitychange", function () { if (D.hidden) stop(); else if (RT.theme() === "dark") start(); });
  on(mqReduce, "change", function () { if (RT.theme() === "dark") { stop(); start(); } });

  RT.addCleanup(function () { stop(); canvas.remove(); ROOT.removeAttribute("data-ds-fx"); });
  RT.onTheme(apply);
  resize();
  apply(RT.theme(), "init");

  // Diagnostics for the browser tests.
  RT.darkFieldStats = function () {
    return { running: running, lite: lite, costMs: +costEma.toFixed(2), frameMs: +dtEma.toFixed(2),
             traces: traces.length, packets: packets.length, arcs: arcs.length, ripples: ripples.length };
  };
  RT.darkFieldFull = function () { lite = false; minDt = 1 / 64; governedAt = performance.now() + 1e9; resize(); };
})();
""".replace("__GRID__", str(DARK_GRID_PX))
