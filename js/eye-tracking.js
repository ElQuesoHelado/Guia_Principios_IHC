/* Optional webcam overlay. Explicit saved calibration; never mouse-derived gaze. */
(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const toggle = $('#gaze-toggle'), panel = $('#gaze-panel'), overlay = $('#gaze-overlay');
  const marker = $('#gaze-marker'), canvas = $('#gaze-trail'), ctx = canvas.getContext('2d');
  const pointControl = $('#gaze-show-point'), trailControl = $('#gaze-show-trail');
  const camera = $('#gaze-camera'), resolution = $('#gaze-resolution'), startButton = $('#gaze-start');
  const status = $('#gaze-status'), description = $('#gaze-description'), errorBox = $('#gaze-error');
  const assetBase = new URL('assets/eye-tracking/', document.baseURI).href;
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let engine = null, loadPromise = null, generation = 0, mode = 'off';
  let target = null, position = null, lastValid = 0, samples = [], frame = null;
  const M = window.LinguaGazeMath, signal = new M.Signal();
  let invalidSince = null, invalidMode = null, lastResultTimestamp = -Infinity, sessionStarted = 0;
  let streamSettings = null;
  const calibration = new window.LinguaGazeCalibration(() => {
    clearVisual();
    if (!calibration.active) showPanel();
  });
  if (calibration.profile) {
    const saved = calibration.profile.camera;
    if (saved.deviceId) {camera.add(new Option('Cámara del ajuste guardado', saved.deviceId)); camera.value = saved.deviceId;}
    resolution.value = saved.height >= 1080 ? '1080' : '720';
  }
  const labels = {off: 'Desactivado', loading: 'Cargando', active: 'Activo', missing: 'Rostro no detectado', closed: 'Ojos cerrados', stale: 'Esperando mirada', paused: 'En pausa', error: 'No disponible'};

  function setMode(value, message) {
    mode = value;
    if (status.textContent !== labels[value]) status.textContent = labels[value];
    panel.dataset.state = value;
    const session = !engine ? 'off' : value === 'loading' ? 'loading' : 'running';
    toggle.dataset.session = session;
    toggle.dataset.state = session === 'running' ? 'active' : value;
    toggle.setAttribute('aria-label', `Seguimiento de mirada: ${session === 'running' ? 'cámara activa' : labels[value]}`);
    const running = Boolean(engine);
    startButton.querySelector('span:last-child').textContent = running ? value === 'loading' ? 'Cancelar inicio' : 'Detener seguimiento' : 'Activar seguimiento';
    if (message && description.textContent !== message) description.textContent = message;
  }

  function clearVisual() {
    target = position = null; samples = []; lastValid = 0;
    signal.reset(); invalidSince = invalidMode = null;
    marker.hidden = true; overlay.hidden = true;
    ctx.clearRect(0, 0, innerWidth, innerHeight);
  }

  function resize() {
    const scale = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(innerWidth * scale); canvas.height = Math.round(innerHeight * scale);
    canvas.style.width = `${innerWidth}px`; canvas.style.height = `${innerHeight}px`;
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    clearVisual();
  }

  // A child of the open modal participates in its top layer without taking focus.
  function overlayHost() {
    const host = [...document.querySelectorAll('dialog[open]')].at(-1) || document.body;
    if (overlay.parentElement !== host) host.append(overlay);
    if (host !== document.body) closePanel(false);
  }

  function showPanel() {
    panel.hidden = false; toggle.setAttribute('aria-expanded', 'true');
    $('#gaze-close').focus();
  }
  function closePanel(restoreFocus = true) {
    if (panel.hidden) return;
    panel.hidden = true; toggle.setAttribute('aria-expanded', 'false');
    if (restoreFocus) toggle.focus();
  }

  function loseSignal(value, now, message) {
    if (invalidSince === null) invalidSince = now;
    invalidMode = {value, message};
    // Retain a recent point through one blink; never draw through sustained loss.
    samples = [];
    if (now - invalidSince >= signal.lossGrace) {
      hideVisual(); setMode(value, message);
      if (now - invalidSince > signal.ttl) signal.reset();
    }
  }

  function hideVisual() {
    target = position = null; samples = [];
    marker.hidden = true; overlay.hidden = true;
    ctx.clearRect(0, 0, innerWidth, innerHeight);
  }

  function acceptResult(result) {
    if (!engine || mode === 'loading' || document.hidden) return;
    const now = performance.now();
    signal.observe(now, Number.isFinite(result.timestamp) ? now - result.timestamp : null);
    // Capture timestamps, not arrival time, determine whether a result is fresh.
    const timestamp = result.timestamp;
    if (!Number.isFinite(timestamp) || timestamp > now + 100 || timestamp < sessionStarted || timestamp <= lastResultTimestamp || now - timestamp > signal.ttl) {
      loseSignal('stale', now, 'Esperando una estimación reciente de la cámara.'); return;
    }
    lastResultTimestamp = timestamp;
    if (calibration.active) {calibration.consume(result, now); return;}
    if (!result.faceDetected) {loseSignal('missing', now, 'Colócate frente a la cámara, con el rostro visible.'); return;}
    if (result.gazeState !== 'open') {loseSignal('closed', now, 'El punto reaparecerá cuando los ojos estén visibles.'); return;}
    const raw = result.rawNormPog;
    if (!M.finitePoint(raw)) {loseSignal('stale', now, 'Esperando una estimación válida de la cámara.'); return;}
    const p = calibration.apply(raw);
    if (!M.finitePoint(p) || p.some(n => Math.abs(n) > .5)) {
      loseSignal('stale', now, 'La estimación está fuera de la página. Puedes ajustar la mirada desde este panel.'); return;
    }
    const filtered = signal.push(p, timestamp, now);
    if (!filtered) return;
    invalidSince = invalidMode = null;
    target = {x: (filtered[0] + .5) * innerWidth, y: (filtered[1] + .5) * innerHeight};
    lastValid = timestamp;
    if (mode !== 'active') setMode('active', 'Seguimiento activo. Puedes cerrar este panel y utilizar la página.');
    if (frame === null) frame = requestAnimationFrame(draw);
  }

  function draw(now) {
    frame = null;
    if (!engine) return;
    if (invalidSince !== null && now - invalidSince >= signal.lossGrace) {
      hideVisual(); setMode(invalidMode.value, invalidMode.message);
      if (now - invalidSince > signal.ttl) signal.reset();
    } else if (target && now - lastValid > signal.ttl) {
      hideVisual(); signal.reset(); setMode('stale', 'Esperando nuevas imágenes de la cámara.');
    }
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    if (target) {
      position = {...target};
      overlay.hidden = !(pointControl.checked || (trailControl.checked && !reducedMotion.matches));
      marker.hidden = !pointControl.checked;
      marker.style.transform = `translate3d(${position.x - 12}px,${position.y - 12}px,0)`;
      if (trailControl.checked && !reducedMotion.matches) {
        samples.push({...position, t: now});
        samples = samples.filter(p => now - p.t <= 2000);
        ctx.lineCap = 'round'; ctx.lineJoin = 'round';
        for (let i = 1; i < samples.length; i++) {
          const a = samples[i - 1], b = samples[i], age = 1 - (now - b.t) / 2000;
          ctx.strokeStyle = `rgba(13,148,136,${age * .55})`; ctx.lineWidth = 1 + age * 3;
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        }
      } else samples = [];
    }
    frame = requestAnimationFrame(draw);
  }

  async function loadEngine() {
    if (window.LinguaGazeEngine) return;
    if (!loadPromise) loadPromise = new Promise((resolve, reject) => {
      const script = document.createElement('script'); script.src = new URL('engine.js', assetBase).href;
      script.onload = resolve;
      script.onerror = () => {script.remove(); loadPromise = null; reject(new Error('No se pudo cargar el seguimiento. Abre la página desde localhost o HTTPS.'));};
      document.head.append(script);
    });
    await loadPromise;
  }

  function stop() {
    generation++;
    const previous = engine; engine = null; previous?.stop();
    cancelAnimationFrame(frame); frame = null;
    clearVisual(); streamSettings = null; calibration.setCamera(null); $('#gaze-actual').textContent = '—';
    setMode('off', 'La cámara está desactivada. Puedes volver a activar el seguimiento cuando quieras.');
  }

  function fail(error) {
    stop();
    const messages = {
      NotAllowedError: 'No se concedió acceso a la cámara. Permítelo desde el navegador y vuelve a intentarlo.',
      NotFoundError: 'No se encontró una cámara. Conecta una y vuelve a intentarlo.',
      NotReadableError: 'La cámara está ocupada o no está disponible. Cierra otras aplicaciones que la utilicen.',
      OverconstrainedError: 'La cámara seleccionada ya no está disponible. Elige otra y vuelve a intentarlo.',
    };
    errorBox.textContent = messages[error.name] || error.message || 'No se pudo iniciar el seguimiento.';
    errorBox.hidden = false; setMode('error', 'Puedes seguir utilizando la página sin el seguimiento.');
    panel.hidden = false; toggle.setAttribute('aria-expanded', 'true');
  }

  async function listCameras(selected) {
    if (!navigator.mediaDevices?.enumerateDevices) return;
    const devices = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');
    camera.replaceChildren(new Option('Cámara predeterminada', ''));
    devices.forEach((d, i) => camera.add(new Option(d.label || `Cámara ${i + 1}`, d.deviceId)));
    camera.value = [...camera.options].some(o => o.value === selected) ? selected : '';
  }

  async function start() {
    if (engine) return;
    if (!['http:', 'https:'].includes(location.protocol) || !isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      fail(new Error('Abre la página mediante HTTPS o http://localhost:8000 para utilizar la cámara.')); return;
    }
    const run = ++generation;
    sessionStarted = performance.now(); lastResultTimestamp = -Infinity;
    errorBox.hidden = true;
    // A cancellable placeholder also covers lazy asset loading.
    engine = {stop() {}};
    setMode('loading', 'Preparando el seguimiento en este equipo…');
    try {
      await loadEngine();
      if (run !== generation) return;
      const instance = new window.LinguaGazeEngine({
        video: $('#gaze-video'), baseUrl: assetBase,
        onProgress: text => {if (run === generation) description.textContent = text;},
        onResult: result => {if (run === generation) acceptResult(result);},
        onError: error => {if (run === generation) fail(error);},
      });
      engine = instance;
      const settings = await instance.start(camera.value, resolution.value);
      if (run !== generation) return;
      streamSettings = settings || {};
      calibration.setCamera(streamSettings);
      $('#gaze-actual').textContent = settings?.width && settings?.height ? `${settings.width} × ${settings.height}` : 'Disponible';
      setMode('stale', 'Modelo listo. Mira la pantalla para comenzar.');
      overlayHost(); resize();
      if (document.hidden) {instance.pause?.(true); setMode('paused', 'El seguimiento se reanudará al volver a esta pestaña.');}
      frame = requestAnimationFrame(draw);
      listCameras(settings?.deviceId || camera.value).catch(() => {});
    } catch (error) {if (run === generation) fail(error);}
  }

  toggle.addEventListener('click', () => panel.hidden ? showPanel() : closePanel());
  $('#gaze-close').addEventListener('click', () => closePanel());
  startButton.addEventListener('click', () => engine ? stop() : start());
  for (const control of [camera, resolution]) control.addEventListener('change', () => {if (engine) {stop(); start();}});
  for (const control of [pointControl, trailControl]) control.addEventListener('change', () => {
    samples = []; ctx.clearRect(0, 0, innerWidth, innerHeight);
    marker.hidden = !target || !pointControl.checked;
    if (!pointControl.checked && !trailControl.checked) overlay.hidden = true;
  });
  document.addEventListener('click', e => {if (!panel.hidden && !e.target.closest('#gaze-calibration') && !panel.contains(e.target) && !toggle.contains(e.target)) closePanel(false);});
  document.addEventListener('keydown', e => {if (e.key === 'Escape' && !panel.hidden) {e.stopPropagation(); closePanel();}}, true);
  document.addEventListener('visibilitychange', () => {
    if (!engine || mode === 'loading') return;
    engine.pause?.(document.hidden); clearVisual();
    setMode(document.hidden ? 'paused' : 'stale', document.hidden ? 'El seguimiento se reanudará al volver a esta pestaña.' : 'Esperando nuevas imágenes de la cámara.');
  });
  navigator.mediaDevices?.addEventListener('devicechange', () => listCameras(camera.value).catch(() => {}));
  const modalObserver = new MutationObserver(overlayHost);
  for (const modal of document.querySelectorAll('dialog')) modalObserver.observe(modal, {attributes: true, attributeFilter: ['open']});
  window.addEventListener('resize', resize);
  window.addEventListener('scroll', clearVisual, {passive: true});
  window.addEventListener('pagehide', stop);
  function motionPreference() {
    trailControl.disabled = reducedMotion.matches;
    trailControl.closest('.gaze-switch-row').querySelector('p').textContent = reducedMotion.matches
      ? 'Desactivado por tu preferencia de movimiento reducido'
      : 'Rastro suave de los últimos 2 segundos';
    clearVisual();
  }
  reducedMotion.addEventListener('change', motionPreference);
  motionPreference();
  resize();
  // Inspection API; no injection of simulated gaze in the application.
  window.LinguaEyeTracking = {start, stop, getState: () => ({mode, running: Boolean(engine), point: pointControl.checked, trail: trailControl.checked, reducedMotion: reducedMotion.matches, resolution: streamSettings ? {...streamSettings} : null, calibration: calibration.state, staleAfter: signal.ttl})};
})();
