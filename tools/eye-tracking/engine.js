// Browser adapter: no calibration listeners, uploads, recording or persistence.
class GazeEngine {
  constructor({video, baseUrl, onResult, onError, onProgress}) {
    Object.assign(this, {video, baseUrl, onResult, onError, onProgress});
    this.stopped = false;
    this.busy = false;
    this.paused = false;
    this.lastFrame = -Infinity;
    this.canvas = document.createElement('canvas');
    this.ctx = this.canvas.getContext('2d', {willReadFrequently: true});
  }

  async start(deviceId, resolution = '720') {
    try {
      this.onProgress('Permite el acceso a la cámara para continuar.');
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          ...(deviceId ? {deviceId: {exact: deviceId}} : {facingMode: 'user'}),
          width: {ideal: resolution === '1080' ? 1920 : 1280},
          height: {ideal: resolution === '1080' ? 1080 : 720},
          frameRate: {ideal: 24, max: 30},
        },
      });
      if (this.stopped) {stream.getTracks().forEach(t => t.stop()); return;}
      this.stream = stream;
      const track = stream.getVideoTracks()[0];
      track.addEventListener('ended', () => {if (!this.stopped) this.onError(new Error('La cámara se desconectó. Vuelve a conectarla y activa el seguimiento.'));});
      this.video.srcObject = stream;
      await this.video.play();
      if (this.stopped) return;
      this.settings = track.getSettings();
      this.onProgress('Cargando el modelo de mirada…');
      await new Promise((resolve, reject) => {
        this.rejectReady = reject;
        this.worker = new Worker(new URL('worker.js', this.baseUrl));
        this.timeout = setTimeout(() => reject(new Error('El modelo tardó demasiado en cargar. Comprueba que abriste la página desde localhost o HTTPS.')), 60000);
        this.worker.onerror = () => {
          const error = new Error('No se pudo iniciar el modelo. Recarga la página o prueba otro navegador actualizado.');
          if (!this.ready) reject(error); else this.onError(error);
        };
        this.worker.onmessage = ({data}) => {
          if (this.stopped) return;
          if (data.type === 'ready') {
            clearTimeout(this.timeout); this.ready = true; this.rejectReady = null; resolve();
          } else if (data.type === 'gaze') {
            this.busy = false;
            if (!this.paused && !document.hidden) this.onResult(data.result);
          } else if (data.type === 'error') {
            const error = new Error(data.code === 'GraphicsUnavailableError' ? data.message : 'El modelo no pudo procesar la imagen. Detén y vuelve a activar el seguimiento.');
            if (!this.ready) reject(error); else this.onError(error);
          }
        };
        this.worker.postMessage({type: 'init', baseUrl: this.baseUrl});
      });
      if (!this.stopped) this.tick();
      return this.settings;
    } catch (error) {
      this.stop();
      throw error;
    }
  }

  tick() {
    if (this.stopped) return;
    this.raf = requestAnimationFrame(() => this.tick());
    const now = performance.now();
    if (this.paused || document.hidden || this.busy || now - this.lastFrame < 50 || this.video.readyState < 2) return;
    try {
      const {videoWidth: width, videoHeight: height} = this.video;
      if (!width || !height) return;
      if (this.canvas.width !== width || this.canvas.height !== height) {
        this.canvas.width = width; this.canvas.height = height;
      }
      this.ctx.drawImage(this.video, 0, 0, width, height);
      const frame = this.ctx.getImageData(0, 0, width, height);
      this.busy = true; this.lastFrame = now;
      this.worker.postMessage({type: 'frame', frame, timestamp: now}, [frame.data.buffer]);
    } catch (error) {this.onError(error);}
  }

  pause(value) {this.paused = value;}

  stop() {
    this.stopped = true;
    clearTimeout(this.timeout);
    cancelAnimationFrame(this.raf);
    this.worker?.terminate();
    this.stream?.getTracks().forEach(t => t.stop());
    if (this.video.srcObject === this.stream) {this.video.pause(); this.video.srcObject = null;}
    this.canvas.width = this.canvas.height = 0;
    this.rejectReady?.(new DOMException('Seguimiento detenido', 'AbortError'));
    this.rejectReady = null;
  }
}

window.LinguaGazeEngine = GazeEngine;
