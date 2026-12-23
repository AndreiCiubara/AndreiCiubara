// Collects the numbers behind the profile's figures from the repositories of the website and of porism.
//
//   node tools/collect.mjs ../portfolio ../porism > tools/figures.json

import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { gunzipSync } from 'node:zlib';

const [site, porism] = process.argv.slice(2).map(p => resolve(p));
const load = path => import(pathToFileURL(`${site}/js/projects/${path}`));
const round = (v, digits = 2) => Number(v.toFixed(digits));

// The website's tables: a gzipped file with a JSON header and arrays of rounded differences
function table(name) {
  const bytes = gunzipSync(readFileSync(`${site}/assets/data/${name}.bin.gz`)), size = bytes.readUInt32LE(0);
  const { meta, arrays } = JSON.parse(bytes.toString('utf8', 4, 4 + size)), out = { ...meta };
  let at = 4 + size;
  for (const [key, { shape, step }] of Object.entries(arrays)) {
    const n = shape.reduce((a, b) => a * b), length = shape.at(-1), values = new Array(n);
    for (let i = 0, sum = 0; i < n; i++) {
      if (i % length === 0) sum = 0;
      sum = (sum + bytes[at + i] + 256 * bytes[at + n + i]) << 16 >> 16;
      values[i] = sum * step;
    }
    at += 2 * n;
    out[key] = Object.assign(values, { shape });
  }
  return out;
}

/* ---- porism: the thirty olympiad figures, solved by the engine itself, and the time each proof took ---- */

async function olympiad() {
  const { parse, shapesOfCall } = await load('porism/language.js');
  const { problems, definitions } = JSON.parse(readFileSync(`${site}/assets/porism/problems.json`, 'utf8'));
  const clock = { clock_time_get: (id, precision, at) => { new DataView(engine.memory.buffer).setBigUint64(at, process.hrtime.bigint(), true); return 0; } };
  const { instance } = await WebAssembly.instantiate(readFileSync(`${site}/assets/porism/porism.wasm`), { wasi_snapshot_preview1: clock });
  const engine = instance.exports;
  engine._initialize();
  const write = string => { const bytes = Buffer.from(`${string}\0`), at = engine.alloc(bytes.length); new Uint8Array(engine.memory.buffer, at, bytes.length).set(bytes); return at; };
  const read = at => { const memory = new Uint8Array(engine.memory.buffer); return Buffer.from(memory.slice(at, memory.indexOf(0, at))).toString(); };

  const rows = readFileSync(`${porism}/results/latest/imo_ag_30.csv`, 'utf8').trim().split('\n').slice(1).map(row => row.split(','));
  const time = new Map(rows.map(([name, , , seconds]) => [name.replace('translated_imo_', ''), Number(seconds)]));

  return problems.map(([name, text]) => {
    const args = [write(name), write(text)], answer = engine.solve(...args, 20000, 4, 4, 1), { status, proof } = JSON.parse(read(answer));
    [...args, answer].forEach(engine.release);
    if (status !== 'proved') throw new Error(`${name}: ${status}`);

    // Turned so that the second and third points lie on a level with the first above
    const problem = parse(proof.problem, definitions), [a, b, c] = problem.points.map(p => proof.points[p]);
    let turn = -Math.atan2(c[1] - b[1], c[0] - b[0]);
    if (Math.sin(turn) * (a[0] - b[0]) + Math.cos(turn) * (a[1] - b[1]) < 0) turn += Math.PI;
    const at = p => { const [x, y] = proof.points[p]; return [Math.cos(turn) * x - Math.sin(turn) * y, -Math.sin(turn) * x - Math.cos(turn) * y]; };

    const shapes = problem.clauses.flatMap(k => k.calls.flatMap(shapesOfCall)).map(([kind, names]) => {
      const p = names.map(at);
      if (kind === 'line') { // from one end of the points on it to the other
        let best = [p[0], p[1]];
        for (const u of p) for (const v of p) if (Math.hypot(u[0] - v[0], u[1] - v[1]) > Math.hypot(best[0][0] - best[1][0], best[0][1] - best[1][1])) best = [u, v];
        return ['line', ...best[0], ...best[1]];
      }
      if (kind === 'about') return ['circle', ...p[0], Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1])];
      const [[x, y], [bx, by], [cx, cy]] = [p[0], [p[1][0] - p[0][0], p[1][1] - p[0][1]], [p[2][0] - p[0][0], p[2][1] - p[0][1]]];
      const d = 2 * (bx * cy - by * cx), u = (cy * (bx * bx + by * by) - by * (cx * cx + cy * cy)) / d, v = (bx * (cx * cx + cy * cy) - cx * (bx * bx + by * by)) / d;
      return ['circle', x + u, y + v, Math.hypot(u, v)];
    });

    // Fitted into a square of side 100: always the points, and the circles unless they would make the rest small
    const inside = problem.points.map(at);
    const frame = points => { const xs = points.map(p => p[0]), ys = points.map(p => p[1]), l = Math.min(...xs), r = Math.max(...xs), t = Math.min(...ys), b = Math.max(...ys), k = 100 / Math.max(r - l, b - t); return [k, 50 - k * (l + r) / 2, 50 - k * (t + b) / 2]; };
    let view = frame(inside);
    for (const [kind, x, y, r] of shapes) if (kind === 'circle') { const box = [[x - r, y - r], [x + r, y + r]], next = frame([...inside, ...box]); if (next[0] > .62 * view[0]) { inside.push(...box); view = next; } }
    const [k, dx, dy] = view, X = x => round(dx + k * x), Y = y => round(dy + k * y);
    const drawn = shapes.map(([kind, ...v]) => kind === 'line' ? ['line', X(v[0]), Y(v[1]), X(v[2]), Y(v[3])] : ['circle', X(v[0]), Y(v[1]), round(k * v[2])]);
    return { name, seconds: time.get(name), shapes: [...new Map(drawn.map(s => [s.join(), s])).values()] };
  });
}

/* ---- portfolio-lab and vol-lab: what their backtests found ---- */

function growth() {
  const { start, months, strategies, stats, ...D } = table('portfolio');
  const key = Object.keys(D).find(k => D[k]?.shape?.[0] === strategies.length && D[k].shape[1] === months);
  return { start, strategies, final: stats.map(s => round(s[4], 1)), curves: strategies.map((_, s) => Array.from({ length: months }, (_, t) => round(D[key][s * months + t], 3))) };
}

function returns() {
  const { from, models, every, hits, ret, day, logvar, quantile } = table('vol'), n = ret.length, model = 0;
  const risk = t => -Math.exp(logvar[model * n + t] / 2) * quantile[model * quantile.shape[1] + Math.min(Math.floor(t / every), quantile.shape[1] - 1)];
  const dates = Array.from(day, d => new Date(Date.parse(from) + 864e5 * d).toISOString().slice(0, 10)), days = [...Array(n).keys()];
  const breaches = days.filter(t => ret[t] < -risk(t));
  if (breaches.length !== hits[model]) throw new Error(`${breaches.length} breaches, and the study has ${hits[model]}`);
  return { model: models[model], first: dates[0], last: dates.at(-1), years: dates.map(d => Number(d.slice(0, 4))), ret: Array.from(ret, v => round(v, 2)), risk: days.map(t => round(risk(t), 2)), breaches };
}

/* ---- Network Brain: the synthetic network, everyone placed beside the people of the same community ---- */

async function brain() {
  const { network, louvain, near } = await load('brain/graph.js'), g = network(), { community, count } = louvain(g);
  const size = Array(count).fill(0);
  community.forEach(c => size[c]++);
  const rank = [...size.keys()].sort((a, b) => size[b] - size[a] || a - b), group = Array.from(community, c => rank.indexOf(c));
  const row = [...Array(g.n).keys()].sort((a, b) => group[a] - group[b] || a - b), seat = [];
  row.forEach((p, k) => { seat[p] = k; });
  const ties = [];
  for (let i = 0; i < g.n; i++) for (const j of near(g, i)) if (j > i) ties.push([Math.min(seat[i], seat[j]), Math.max(seat[i], seat[j])]);
  return { sizes: rank.map(c => size[c]), ties: ties.sort((a, b) => a[0] - b[0] || a[1] - b[1]) };
}

/* ---- Astraia: which answer supports which disclosure, and where it stands in the report ---- */

function report() {
  const { steps, requirements } = JSON.parse(readFileSync(`${site}/assets/data/astraia.json`, 'utf8'));
  return { steps: steps.map(s => ({ title: s.title, answers: s.fields.map(f => ({ name: f.name, code: f.code, answer: f.answer })) })), codes: requirements.map(([standard, code, , chapter]) => ({ standard, code, chapter })) };
}

process.stdout.write(`${JSON.stringify({ olympiad: await olympiad(), growth: growth(), returns: returns(), brain: await brain(), report: report() })}\n`);
