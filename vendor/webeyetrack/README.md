# WebEyeTrack · núcleo para Lingua IA

Fuente: https://github.com/RedForestAI/WebEyeTrack

Commit fijado: `75fbd2f5f784f2eb3a39675a8dcbf1b01c697f1c`.
Se conserva la licencia MIT original en `LICENSE`.

Se incluyen únicamente BlazeGaze, detección facial, geometría, filtro y tipos.
Los pesos originales están en `assets/eye-tracking/web/` y proceden de
`js/examples/minimal-example/public/web/` del mismo commit.

Cambios locales: `WebEyeTrack.initialize` transmite la URL base al detector facial;
`FaceLandmarkerClient` carga el detector y el runtime WASM desde el mismo origen,
utiliza CPU, modo VIDEO con timestamps crecientes, comprueba el contexto gráfico del worker y conserva la transformación facial original. La adquisición de cámara
y el worker son adaptadores propios en `tools/eye-tracking/`.

No se distribuye el proxy original que registra clics. El worker propio solo admite
inicialización e inferencia; no llama a `adapt` ni a `handleClick`. La predicción
emplea los pesos preentrenados sin entrenamiento. Se expone `rawNormPog` antes de
recortarlo y se retira el Kalman por cuadro. Fuera del núcleo, `js/gaze-math.js`
aplica un ajuste afín explícito (si existe) y filtra la señal usando timestamps.
`js/gaze-calibration.js` guarda únicamente coeficientes y metadatos; nunca las
imágenes de soporte ni una secuencia de mirada. No certifica precisión.

BlazeGaze necesita imágenes de los ojos, orientación y origen facial calculados
por esta cadena; no se sustituye por el cursor o por una animación simulada.

Referencia: Davalos et al. (2025), *WebEyeTrack: Scalable Eye-Tracking for the Browser
via On-Device Few-Shot Personalization*, https://arxiv.org/abs/2508.19544.
