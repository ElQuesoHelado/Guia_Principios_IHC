import {build} from 'esbuild';
import {mkdir, copyFile, readdir, writeFile, readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const out = path.join(root, 'assets/eye-tracking');
await mkdir(path.join(out, 'mediapipe'), {recursive: true});
for (const [entry, name] of [['engine.js', 'engine.js'], ['worker.ts', 'worker.js']]) {
  await build({
    entryPoints: [path.join(here, entry)], outfile: path.join(out, name),
    bundle: true, minify: true, format: 'iife', platform: 'browser', target: 'es2020',
    nodePaths: [path.join(here, 'node_modules')], legalComments: 'linked',
    define: {'process.env.NODE_ENV': '"production"'},
  });
}
const wasm = path.join(here, 'node_modules/@mediapipe/tasks-vision/wasm');
for (const name of await readdir(wasm)) {
  if (/\.(js|wasm)$/.test(name)) await copyFile(path.join(wasm, name), path.join(out, 'mediapipe', name));
}
await copyFile(path.join(here, 'node_modules/@mediapipe/tasks-vision/README.md'), path.join(out, 'mediapipe/README.md'));
const files = [];
async function inventory(folder) {
  for (const entry of await readdir(folder, {withFileTypes: true})) {
    const file = path.join(folder, entry.name);
    if (entry.isDirectory()) await inventory(file);
    else if (entry.name !== 'manifest.json') {
      const bytes = await readFile(file);
      files.push({path: path.relative(out, file), bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex')});
    }
  }
}
await inventory(out);
await writeFile(path.join(out, 'manifest.json'), JSON.stringify({upstream: 'RedForestAI/WebEyeTrack', commit: '75fbd2f5f784f2eb3a39675a8dcbf1b01c697f1c', calibration: 'explicit-browser-affine-v1', clickAdaptation: false, processing: 'blazegaze-video-raw-v2', files}, null, 2) + '\n');
console.log(`Seguimiento compilado: ${files.length} archivos locales.`);
