// Checks the shipped CNN/weights without a person's image or a webcam.
const tf = require('@tensorflow/tfjs');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  await tf.setBackend('cpu');
  await tf.ready();
  const folder = path.resolve(__dirname, '../../assets/eye-tracking/web');
  const json = JSON.parse(fs.readFileSync(path.join(folder, 'model.json')));
  const bytes = Buffer.concat(json.weightsManifest.flatMap(g => g.paths.map(p => fs.readFileSync(path.join(folder, p)))));
  const model = await tf.loadLayersModel(tf.io.fromMemory({
    modelTopology: json.modelTopology,
    weightSpecs: json.weightsManifest.flatMap(g => g.weights),
    weightData: bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
  }));
  model.getLayer('cnn_encoder').trainable = false;
  const inputs = model.inputs.map(input => tf.zeros(input.shape.map(n => n === null ? 1 : n)));
  const output = model.predict(inputs);
  if (Array.isArray(output) || output.shape.join(',') !== '1,2') throw Error('Salida de mirada inesperada');
  const values = [...await output.data()];
  if (!values.every(Number.isFinite)) throw Error('Predicción no finita');
  console.log('BlazeGaze: pesos reales cargados; inferencia CPU devuelve dos coordenadas finitas con entrada sintética.');
  tf.dispose([...inputs, output]); model.dispose();
})().catch(error => {console.error(error); process.exitCode = 1;});
