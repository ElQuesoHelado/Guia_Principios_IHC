/* Pure gaze processing; no camera, DOM, storage or participant data. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.LinguaGazeMath = api;
})(typeof globalThis === 'object' ? globalThis : this, () => {
  'use strict';
  const VERSION = 'blazegaze-video-raw-v2';
  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
  const finitePoint = p => Array.isArray(p) && p.length === 2 && p.every(Number.isFinite);
  const median = a => {const b = [...a].sort((x, y) => x - y); return (b[Math.floor((b.length - 1) / 2)] + b[Math.ceil((b.length - 1) / 2)]) / 2;};
  const center = points => [0, 1].map(i => median(points.map(p => p[i])));
  function apply(matrix, p) {
    return [matrix[0] * p[0] + matrix[1] * p[1] + matrix[2], matrix[3] * p[0] + matrix[4] * p[1] + matrix[5]];
  }
  function solve(a, b) {
    a = a.map((row, i) => [...row, b[i]]);
    for (let i = 0; i < 3; i++) {
      let pivot = i;
      for (let j = i + 1; j < 3; j++) if (Math.abs(a[j][i]) > Math.abs(a[pivot][i])) pivot = j;
      [a[i], a[pivot]] = [a[pivot], a[i]];
      if (Math.abs(a[i][i]) < 1e-9) throw Error('Las muestras no distinguen las zonas de la pantalla.');
      const scale = a[i][i];
      for (let k = i; k < 4; k++) a[i][k] /= scale;
      for (let j = 0; j < 3; j++) if (j !== i) {
        const f = a[j][i];
        for (let k = i; k < 4; k++) a[j][k] -= f * a[i][k];
      }
    }
    return a.map(row => row[3]);
  }
  function fit(pairs) {
    if (pairs.length < 9 || pairs.some(p => !finitePoint(p.raw) || !finitePoint(p.target))) throw Error('Faltan muestras válidas.');
    const mean = [0, 1].map(i => pairs.reduce((n, p) => n + p.raw[i], 0) / pairs.length);
    const xx = pairs.reduce((n, p) => n + (p.raw[0] - mean[0]) ** 2, 0);
    const yy = pairs.reduce((n, p) => n + (p.raw[1] - mean[1]) ** 2, 0);
    const xy = pairs.reduce((n, p) => n + (p.raw[0] - mean[0]) * (p.raw[1] - mean[1]), 0);
    if (Math.min(xx, yy) < 1e-6 || xx * yy - xy * xy < .005 * xx * yy) throw Error('La mirada no distingue suficientes posiciones.');
    const sx = Math.sqrt(xx / pairs.length), sy = Math.sqrt(yy / pairs.length);
    const rows = pairs.map(p => [(p.raw[0] - mean[0]) / sx, (p.raw[1] - mean[1]) / sy, 1]);
    const gram = [0, 1, 2].map(i => [0, 1, 2].map(j => rows.reduce((n, r) => n + r[i] * r[j], 0)));
    const matrix = [0, 1].flatMap(axis => {
      const b = [0, 1, 2].map(i => rows.reduce((n, r, j) => n + r[i] * pairs[j].target[axis], 0));
      const [a, c, d] = solve(gram, b);
      return [a / sx, c / sy, d - a * mean[0] / sx - c * mean[1] / sy];
    });
    if (matrix.some(n => !Number.isFinite(n) || Math.abs(n) > 100)) throw Error('El ajuste no es estable.');
    return matrix;
  }
  function error(matrix, pairs, geometry = {width: 1, height: 1}) {
    return median(pairs.map(p => {
      const value = matrix ? apply(matrix, p.raw) : p.raw;
      return Math.hypot((value[0] - p.target[0]) * geometry.width, (value[1] - p.target[1]) * geometry.height) / Math.hypot(geometry.width, geometry.height);
    }));
  }
  function validProfile(p) {
    return Boolean(p && p.schema === 1 && p.processing === VERSION && Array.isArray(p.matrix) && p.matrix.length === 6 &&
      p.matrix.every(n => Number.isFinite(n) && Math.abs(n) <= 100) && Number.isFinite(p.error) && p.error >= 0 && p.error <= .1 &&
      typeof p.created === 'string' && p.camera && typeof p.camera.deviceId === 'string' &&
      Number.isFinite(p.camera.width) && p.camera.width > 0 && Number.isFinite(p.camera.height) && p.camera.height > 0);
  }
  function compatible(p, settings) {
    return validProfile(p) && Boolean(settings && p.camera.deviceId === (settings.deviceId || '') &&
      p.camera.width === settings.width && p.camera.height === settings.height);
  }
  class Signal {
    constructor() {this.arrival = null; this.intervals = []; this.latencies = []; this.reset();}
    reset() {this.history = []; this.value = null; this.timestamp = null;}
    get ttl() {return clamp(Math.max(3 * (this.intervals.length ? median(this.intervals) : 200), 2 * (this.latencies.length ? median(this.latencies) : 0)), 700, 1800);}
    get lossGrace() {return clamp(1.5 * (this.intervals.length ? median(this.intervals) : 200), 300, 700);}
    observe(arrival, latency) {
      if (this.arrival !== null && arrival > this.arrival) this.intervals = [...this.intervals.slice(-8), arrival - this.arrival];
      if (Number.isFinite(latency) && latency >= 0) this.latencies = [...this.latencies.slice(-8), latency];
      this.arrival = arrival;
    }
    push(p, timestamp, arrival) {
      if (!finitePoint(p) || !Number.isFinite(timestamp) || !Number.isFinite(arrival) ||
          (this.timestamp !== null && timestamp <= this.timestamp)) return null;
      if (this.timestamp !== null && timestamp - this.timestamp > this.ttl) this.reset();
      const dt = this.timestamp === null ? 0 : timestamp - this.timestamp;
      this.history = [...this.history.slice(-2), p];
      // Once warm, an isolated outlier cannot drag the point across the page.
      const next = this.history.length < 3 ? (this.value || p) : center(this.history);
      const tau = this.value && Math.hypot(next[0] - this.value[0], next[1] - this.value[1]) > .12 ? 65 : 160;
      const alpha = 1 - Math.exp(-dt / tau);
      this.value = this.value ? this.value.map((n, i) => n + alpha * (next[i] - n)) : [...next];
      this.timestamp = timestamp;
      return [...this.value];
    }
  }
  const targets = [
    [-.4, -.4], [0, -.4], [.4, -.4], [.4, 0], [0, 0], [-.4, 0], [-.4, .4], [0, .4], [.4, .4],
    [-.2, -.2], [.2, 0], [-.2, .2],
  ];
  class Calibration {
    constructor(now, geometry = {width: 1, height: 1}, bounds = {left: -.4, right: .4, top: -.4, bottom: .4}) {
      this.geometry = geometry; this.index = 0; this.began = now; this.samples = []; this.pairs = []; this.lastTimestamp = -Infinity;
      this.targets = targets.map(([x, y]) => [bounds.left + (x + .4) / .8 * (bounds.right - bounds.left), bounds.top + (y + .4) / .8 * (bounds.bottom - bounds.top)]);
    }
    get target() {return this.targets[this.index];}
    get done() {return this.index === targets.length;}
    sample(p, timestamp, now) {
      if (this.done || !finitePoint(p) || timestamp <= this.lastTimestamp || timestamp < this.began + 600 || now - timestamp > 1800) return false;
      this.lastTimestamp = timestamp;
      this.samples.push({p: [...p], timestamp});
      if (this.samples.length < 6 || timestamp - this.samples[0].timestamp < 1200) return false;
      this.pairs.push({raw: center(this.samples.map(s => s.p)), target: this.target});
      this.index++; this.began = now; this.samples = [];
      return true;
    }
    finish() {
      if (!this.done) throw Error('La calibración aún no ha terminado.');
      const matrix = fit(this.pairs.slice(0, 9)), validation = this.pairs.slice(9);
      const corrected = error(matrix, validation, this.geometry), original = error(null, validation, this.geometry);
      if (corrected > .1 || corrected > original * 1.05 + .002) throw Error('El ajuste no superó la comprobación. Conserva el anterior o inténtalo con mejor iluminación.');
      return {matrix, error: corrected};
    }
  }
  return {VERSION, clamp, finitePoint, median, apply, fit, error, validProfile, compatible, Signal, Calibration};
});
