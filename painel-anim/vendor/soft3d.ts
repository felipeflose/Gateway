// Mini renderizador 3D em Canvas 2D (CPU), sem WebGL.
// Feito para o estilo PS2: low-poly, flat shading, fog, painter's algorithm.
// Funciona em qualquer Chrome headless, inclusive servidores sem GPU
// (onde o WebGL do three.js falha com "Error creating WebGL context").

export type V3 = [number, number, number];

const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const mul = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = (a: V3): V3 => {
  const l = Math.hypot(a[0], a[1], a[2]) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
};

const rotX = (p: V3, a: number): V3 => [p[0], p[1] * Math.cos(a) - p[2] * Math.sin(a), p[1] * Math.sin(a) + p[2] * Math.cos(a)];
const rotY = (p: V3, a: number): V3 => [p[0] * Math.cos(a) + p[2] * Math.sin(a), p[1], -p[0] * Math.sin(a) + p[2] * Math.cos(a)];

/** c = centro da malha, usado pra orientar a normal pra fora (independe da ordem dos vertices) */
export type Face = { pts: V3[]; color: string; emissive?: number; unlit?: boolean; c: V3 };

const hex = (c: string): V3 => {
  const n = parseInt(c.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
};

/** malhas basicas, ja transformadas pro mundo */
export const mesh = {
  box(c: V3, s: V3, ry: number, color: string, scale = 1): Face[] {
    const [hx, hy, hz] = mul(s, 0.5 * scale);
    const v: V3[] = [
      [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
      [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz],
    ].map((p) => add(rotY(p as V3, ry), c));
    const f = [[0, 1, 2, 3], [5, 4, 7, 6], [4, 0, 3, 7], [1, 5, 6, 2], [3, 2, 6, 7], [4, 5, 1, 0]];
    return f.map((ix) => ({ pts: ix.map((i) => v[i]), color, c }));
  },
  octa(c: V3, r: number, rx: number, ry: number, color: string, emissive = 0): Face[] {
    const v: V3[] = ([[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]] as V3[]).map((p) => add(rotY(rotX(p, rx), ry), c));
    const f = [[0, 2, 4], [4, 2, 1], [1, 2, 5], [5, 2, 0], [0, 4, 3], [4, 1, 3], [1, 5, 3], [5, 0, 3]];
    return f.map((ix) => ({ pts: ix.map((i) => v[i]), color, emissive, c }));
  },
  ico(c: V3, r: number, rx: number, ry: number, color: string, emissive = 0): Face[] {
    const t = (1 + Math.sqrt(5)) / 2;
    const raw: V3[] = [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]];
    const v = raw.map((p) => add(rotY(rotX(mul(norm(p), r), rx), ry), c));
    const f = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
    return f.map((ix) => ({ pts: ix.map((i) => v[i]), color, emissive, c }));
  },
  /** viga entre dois pontos (prisma de 4 lados), p = 0..1 de crescimento */
  beam(a: V3, b: V3, w: number, color: string, p = 1): Face[] {
    const d = sub(b, a);
    const e = add(a, mul(d, p));
    const dir = norm(d);
    const up: V3 = Math.abs(dir[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0];
    const s1 = mul(norm(cross(dir, up)), w);
    const s2 = mul(norm(cross(dir, s1)), w);
    const ring = (o: V3): V3[] => [add(add(o, s1), s2), add(sub(o, s1), s2), sub(sub(o, s1), s2), sub(add(o, s1), s2)];
    const r0 = ring(a);
    const r1 = ring(e);
    const mid = add(a, mul(sub(e, a), 0.5));
    return [0, 1, 2, 3].map((i) => ({ pts: [r0[i], r0[(i + 1) % 4], r1[(i + 1) % 4], r1[i]], color, unlit: true, c: mid }));
  },
};

export type Cam = { pos: V3; look: V3; fov: number };

export type CenaGL = {
  fundo: string;
  fog: { color: string; near: number; far: number };
  luz: V3; // direcao da luz (de onde vem)
  grade?: { y: number; x0: number; x1: number; z0: number; z1: number; passo: number; cor: string; chao: string };
  faces: Face[];
};

/** desenha a cena num canvas 2D (resolucao do proprio canvas) */
export const render = (ctx: CanvasRenderingContext2D, w: number, h: number, cam: Cam, sc: CenaGL) => {
  const f = norm(sub(cam.look, cam.pos));
  const r = norm(cross(f, [0, 1, 0]));
  const u = cross(r, f);
  const focal = h / 2 / Math.tan(((cam.fov / 2) * Math.PI) / 180);
  const near = 0.15;
  const toCam = (p: V3): V3 => {
    const d = sub(p, cam.pos);
    return [dot(d, r), dot(d, u), dot(d, f)];
  };
  const proj = (c: V3): [number, number] => [Math.round(w / 2 + (c[0] / c[2]) * focal), Math.round(h / 2 - (c[1] / c[2]) * focal)];
  const fogC = hex(sc.fog.color);
  const fogK = (z: number) => Math.max(0, Math.min(1, (z - sc.fog.near) / (sc.fog.far - sc.fog.near)));
  const mix = (c: V3, k: number): string => {
    const m = c.map((x, i) => Math.round(x * (1 - k) + fogC[i] * k));
    return `rgb(${m[0]},${m[1]},${m[2]})`;
  };

  // ceu
  ctx.fillStyle = sc.fundo;
  ctx.fillRect(0, 0, w, h);

  // chao: preenche abaixo do horizonte e desenha a grade
  if (sc.grade) {
    const g = sc.grade;
    const fh = norm([f[0], 0, f[2]]);
    const far = toCam(add(add(cam.pos, mul(fh, 1000)), [0, g.y - cam.pos[1], 0]));
    const hy = far[2] > near ? proj(far)[1] : 0;
    const grad = ctx.createLinearGradient(0, Math.max(0, hy), 0, h);
    grad.addColorStop(0, sc.fog.color);
    grad.addColorStop(1, g.chao);
    ctx.fillStyle = grad;
    ctx.fillRect(0, Math.max(0, hy), w, h);
    ctx.lineWidth = 1;
    const linha = (a: V3, b: V3) => {
      let ca = toCam(a);
      let cb = toCam(b);
      if (ca[2] < near && cb[2] < near) return;
      if (ca[2] < near) ca = add(ca, mul(sub(cb, ca), (near - ca[2]) / (cb[2] - ca[2])));
      if (cb[2] < near) cb = add(cb, mul(sub(ca, cb), (near - cb[2]) / (ca[2] - cb[2])));
      const k = fogK((ca[2] + cb[2]) / 2);
      const pa = proj(ca);
      const pb = proj(cb);
      ctx.strokeStyle = mix(hex(g.cor), k);
      ctx.beginPath();
      ctx.moveTo(pa[0] + 0.5, pa[1] + 0.5);
      ctx.lineTo(pb[0] + 0.5, pb[1] + 0.5);
      ctx.stroke();
    };
    for (let x = g.x0; x <= g.x1; x += g.passo) linha([x, g.y, g.z0], [x, g.y, g.z1]);
    for (let z = g.z0; z <= g.z1; z += g.passo) linha([g.x0, g.y, z], [g.x1, g.y, z]);
  }

  // faces: culling, sombreamento, fog, ordenacao
  const L = norm(sc.luz);
  const lista: { p: [number, number][]; z: number; cor: string }[] = [];
  for (const face of sc.faces) {
    const cs = face.pts.map(toCam);
    if (cs.some((c) => c[2] < near)) continue;
    let n = norm(cross(sub(face.pts[1], face.pts[0]), sub(face.pts[2], face.pts[0])));
    const centro = mul(face.pts.reduce((a, b) => add(a, b), [0, 0, 0] as V3), 1 / face.pts.length);
    if (dot(n, sub(centro, face.c)) < 0) n = mul(n, -1) as V3;
    if (dot(n, sub(centro, cam.pos)) > 0) continue; // de costas
    const base = hex(face.color);
    let k = 1;
    if (!face.unlit) k = 0.42 + 0.78 * Math.max(0, dot(n, L)) + (face.emissive ?? 0);
    const tint: V3 = [0.92, 0.95, 1.08]; // luz ambiente azulada
    const lit: V3 = base.map((x, i) => Math.min(255, x * k * (face.unlit ? 1 : tint[i]))) as V3;
    const z = cs.reduce((a, c) => a + c[2], 0) / cs.length;
    lista.push({ p: cs.map(proj), z, cor: mix(lit, fogK(z)) });
  }
  lista.sort((a, b) => b.z - a.z);
  for (const it of lista) {
    ctx.fillStyle = it.cor;
    ctx.strokeStyle = it.cor; // fecha frestas entre faces
    ctx.lineWidth = 1;
    ctx.beginPath();
    it.p.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }
};
