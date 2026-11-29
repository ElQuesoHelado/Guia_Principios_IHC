/* One explicit browser-local adjustment. No images, click training or gaze log. */
(() => {
  'use strict';
  const M = window.LinguaGazeMath, KEY = 'lingua-gaze-calibration-v1';
  window.LinguaGazeCalibration = class {
    constructor(onChange) {
      this.onChange = onChange;
      this.dialog = document.querySelector('#gaze-calibration');
      this.button = document.querySelector('#gaze-calibrate');
      this.remove = document.querySelector('#gaze-forget');
      this.restore = document.querySelector('#gaze-restore');
      this.note = document.querySelector('#gaze-calibration-note');
      this.targetElement = document.querySelector('#gaze-calibration-target');
      this.progress = document.querySelector('#gaze-calibration-progress');
      this.message = document.querySelector('#gaze-calibration-message');
      this.saved = false;
      try {
        const p = JSON.parse(localStorage.getItem(KEY));
        if (M.validProfile(p)) {this.profile = p; this.saved = true;}
      } catch (_) { /* Unavailable or invalid storage must not block the tutor. */ }
      this.button.addEventListener('click', () => this.start());
      this.remove.addEventListener('click', () => {
        try {localStorage.removeItem(KEY);} catch (_) {this.storageError = true; this.render(); return;}
        this.removed = this.profile;
        this.profile = null; this.saved = false; this.storageError = false; this.render(); this.onChange();
      });
      this.restore.addEventListener('click', () => {
        if (!this.removed) return;
        this.profile = this.removed; this.removed = null; this.saved = false;
        try {localStorage.setItem(KEY, JSON.stringify(this.profile)); this.saved = true;} catch (_) { /* Session-only recovery. */ }
        this.storageError = false; this.render(); this.onChange();
      });
      document.querySelector('#gaze-calibration-cancel').addEventListener('click', () => this.cancel());
      this.dialog.addEventListener('cancel', e => {e.preventDefault(); this.cancel();});
      this.dialog.addEventListener('close', () => {if (this.run) this.cancel();});
      window.addEventListener('resize', () => {if (this.run) this.cancel('Cambió el tamaño de la ventana. El ajuste anterior se conserva.');});
      document.addEventListener('visibilitychange', () => {if (document.hidden && this.run) this.cancel('Calibración interrumpida. El ajuste anterior se conserva.');});
      this.render();
    }
    setCamera(settings) {this.settings = settings; if (!settings && this.run) this.cancel(); this.render();}
    get applied() {return M.compatible(this.profile, this.settings);}
    get active() {return Boolean(this.run);}
    get state() {return {status: this.run ? 'calibrating' : this.profile ? this.settings && !this.applied ? 'incompatible' : this.saved ? 'saved' : 'session' : 'none', applied: this.applied, error: this.profile?.error ?? null};}
    apply(p) {return this.applied ? M.apply(this.profile.matrix, p) : p;}
    render() {
      this.button.disabled = !this.settings;
      this.button.textContent = this.profile ? 'Reemplazar calibración' : 'Calibrar este portátil';
      this.remove.hidden = !this.profile;
      this.restore.hidden = !this.removed;
      this.note.textContent = this.storageError ? 'No se pudo eliminar el ajuste del navegador.' : this.profile
        ? this.settings && !this.applied ? 'Ajuste no aplicado: la cámara o su resolución cambió. Vuelve a la configuración anterior o reemplázalo.'
          : `${this.saved ? 'Ajuste guardado en este navegador' : 'Ajuste disponible solo durante esta visita'}. Error de comprobación: ${(this.profile.error * 100).toFixed(1)} % de la diagonal. Aproximado para otras personas.`
        : 'Sin ajuste guardado. Calibra una vez y se cargará al volver a esta dirección en el mismo navegador.';
    }
    start() {
      if (!this.settings || this.run) return;
      this.returnFocus = document.activeElement;
      this.dialog.showModal();
      this.message.textContent = 'Comprobación 3 de 3 · Sigue mirando el círculo';
      const top = Math.max(innerHeight * .1, this.dialog.querySelector('.gaze-calibration-header').getBoundingClientRect().bottom + 42);
      const bottom = Math.min(innerHeight * .9, this.dialog.querySelector('.gaze-calibration-footer').getBoundingClientRect().top - 42);
      if (bottom - top < 150 || innerWidth < 250) {
        this.dialog.close(); this.note.textContent = 'Amplía la ventana para disponer de espacio para los puntos de calibración.'; return;
      }
      const bounds = {left: Math.max(.1, 42 / innerWidth) - .5, right: Math.min(.9, 1 - 42 / innerWidth) - .5, top: top / innerHeight - .5, bottom: bottom / innerHeight - .5};
      this.run = new M.Calibration(performance.now(), {width: innerWidth, height: innerHeight}, bounds);
      this.previousMessage = '';
      this.onChange(); this.paint();
      document.querySelector('#gaze-calibration-cancel').focus();
      this.timer = setInterval(() => {
        if (this.run && performance.now() - this.run.began > 12000) this.cancel('No se recibieron suficientes muestras válidas. Prueba con el rostro visible y mejor iluminación. El ajuste anterior se conserva.');
      }, 250);
    }
    paint() {
      if (!this.run) return;
      const [x, y] = this.run.target;
      this.targetElement.style.left = `${(x + .5) * 100}%`;
      this.targetElement.style.top = `${(y + .5) * 100}%`;
      this.progress.value = this.run.index;
      const text = this.run.index < 9 ? `Punto ${this.run.index + 1} de 9 · Mira el centro del círculo` : `Comprobación ${this.run.index - 8} de 3 · Sigue mirando el círculo`;
      if (text !== this.previousMessage) {this.message.textContent = text; this.previousMessage = text;}
    }
    consume(result, now) {
      if (!this.run) return;
      const p = result.rawNormPog;
      if (!result.faceDetected || result.gazeState !== 'open' || !M.finitePoint(p) || !Number.isFinite(result.timestamp)) return;
      if (!this.run.sample(p, result.timestamp, now)) return;
      if (!this.run.done) {this.paint(); return;}
      try {
        const fit = this.run.finish();
        const profile = {schema: 1, processing: M.VERSION, ...fit, created: new Date().toISOString(), viewport: {...this.run.geometry}, camera: {
          deviceId: this.settings.deviceId || '', width: this.settings.width, height: this.settings.height,
        }};
        if (!M.validProfile(profile)) throw Error('No se pudo identificar la configuración de cámara.');
        this.saved = false;
        try {localStorage.setItem(KEY, JSON.stringify(profile)); this.saved = true;} catch (_) { /* Session-only adjustment is still usable. */ }
        this.profile = profile; this.removed = null; this.storageError = false;
        this.cancel();
      } catch (error) {this.cancel(error.message + ' El ajuste anterior se conserva.');}
    }
    cancel(message) {
      if (!this.run) return;
      this.run = null; clearInterval(this.timer);
      this.dialog.close(); this.render(); this.onChange();
      if (message) this.note.textContent = message;
      if (this.returnFocus?.isConnected) this.returnFocus.focus();
    }
  };
})();
