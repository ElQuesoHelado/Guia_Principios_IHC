/* Deterministic behavior tests; never a substitute for webcam accuracy checks. */
const assert = require('node:assert/strict');
const M = require('../../js/gaze-math.js');
let checks = 0;
function check(value, label) {assert.ok(value, label); checks++;}
const near = (a, b, e = 1e-8) => Math.abs(a - b) < e;
const points = [-.4, 0, .4].flatMap(x => [-.4, 0, .4].map(y => [x, y]));
const expected = [1.4, .3, -.2, -.2, .8, .15];
const pairs = points.map(raw => ({raw, target: M.apply(expected, raw)}));
const matrix = M.fit(pairs);
check(matrix.every((n, i) => near(n, expected[i])), 'Recupera desplazamiento, escala, rotación y ejes cruzados');
check(M.error(matrix, pairs) < 1e-8, 'El ajuste recupera coordenadas normalizadas');
assert.throws(() => M.fit(points.map(() => ({raw: [.1, .1], target: [0, 0]})))); checks++;
assert.throws(() => M.fit(points.map(p => ({raw: [p[0], 2 * p[0]], target: p})))); checks++;
assert.throws(() => M.fit(pairs.slice(0, 3))); checks++;
const profile = {schema: 1, processing: M.VERSION, matrix, error: .02, created: '2026-11-29', camera: {deviceId: 'camera-a', width: 1280, height: 720}};
check(M.validProfile(profile), 'Perfil válido');
check(!M.validProfile({...profile, matrix: [NaN, 0, 0, 0, 0, 0]}), 'Rechaza coeficientes no finitos');
check(!M.validProfile({...profile, processing: 'anterior'}), 'No reutiliza otra versión del procesamiento');
check(M.compatible(profile, profile.camera), 'Reutiliza la cámara y resolución guardadas');
check(!M.compatible(profile, {...profile.camera, deviceId: 'camera-b'}), 'No aplica ajuste de otra cámara');
check(!M.compatible(profile, {...profile.camera, height: 1080}), 'No aplica ajuste de otra resolución');

const signal = new M.Signal();
for (let t = 0; t <= 200; t += 50) signal.push([0, 0], t, t);
check(signal.push([.45, -.45], 250, 250).every(n => Math.abs(n) < .001), 'Rechaza un salto aislado');
signal.push([0, 0], 300, 300);
check(signal.push([0, 0], 350, 350).every(n => Math.abs(n) < .001), 'No arrastra el salto posterior');
for (let t = 400; t <= 700; t += 50) signal.push([.3, -.3], t, t);
check(signal.value.every((n, i) => Math.abs(n - [.3, -.3][i]) < .02), 'Un cambio sostenido llega en 300 ms a 20 Hz');
check(signal.push([.1, 0], 700, 750) === null, 'Rechaza muestras fuera de orden');
check(signal.push([Infinity, 0], 800, 800) === null, 'No filtra datos inválidos');
check(near(signal.push([-.3, .2], 3000, 3000)[0], -.3), 'Una ausencia larga reinicia la posición sin unir trayectorias');
signal.reset();
let inputEnergy = 0, outputEnergy = 0;
for (let i = 0; i < 100; i++) {
  const p = [.03 * Math.sin(i * 2), .03 * Math.cos(i * 3)];
  const value = signal.push(p, i * 50, i * 50);
  if (i > 10) {inputEnergy += p[0] ** 2 + p[1] ** 2; outputEnergy += value[0] ** 2 + value[1] ** 2;}
}
check(outputEnergy < inputEnergy / 3, 'Reduce el ruido de una fijación sintética');
check(signal.ttl === 700, 'Caducidad mínima de 700 ms');
check(signal.lossGrace === 300, 'Tolerancia breve de 300 ms con imágenes frecuentes');
for (let i = 0; i < 10; i++) signal.observe(i * 550, 400);
check(signal.ttl === 1650, 'Caducidad adaptada a inferencia lenta');
check(signal.lossGrace === 700, 'Una única pérdida a baja frecuencia no provoca destello entre imágenes');
signal.observe(100000, 100000);
check(signal.ttl <= 1800, 'Caducidad máxima limitada');

const calibration = new M.Calibration(0);
check(!calibration.sample([0, 0], 500, 500), 'No recoge antes del tiempo de estabilización');
let now = 0;
while (!calibration.done) {
  const target = calibration.target;
  // The model has a large bias and unequal scale. Raw x may exceed .5.
  const raw = [(target[0] + .35) / .65, (target[1] - .25) / 1.2];
  const began = calibration.began;
  for (let j = 0; j < 7; j++) {
    now = began + 650 + j * 220;
    calibration.sample(raw, now, now);
  }
}
const result = calibration.finish();
check(result.error < 1e-8, 'Nueve puntos corrigen sesgo grande y tres puntos independientes lo comprueban');
check(M.apply(result.matrix, [.35 / .65, -.25 / 1.2]).every(n => Math.abs(n) < 1e-8), 'Se calibra antes de recortar coordenadas');
const failed = new M.Calibration(0);
failed.index = 12;
failed.pairs = [...pairs.map(p => ({raw: p.raw, target: p.raw})), ...points.slice(0, 3).map(p => ({raw: p, target: [.4, .4]}))];
assert.throws(() => failed.finish()); checks++;
console.log(`Procesamiento: ${checks} comprobaciones OK (señal y calibración sintéticas).`);
