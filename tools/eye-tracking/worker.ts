import * as tf from '@tensorflow/tfjs';
import WebEyeTrack from '../../vendor/webeyetrack/src/WebEyeTrack';

// Deliberately no click training or neural adaptation. Calibration uses only
// raw numeric predictions on the main thread; images never leave this worker.
let tracker: WebEyeTrack | null = null;
self.onmessage = async ({data}) => {
  try {
    if (data.type === 'init') {
      await tf.setBackend('cpu');
      await tf.ready();
      tracker = new WebEyeTrack();
      await tracker.initialize(data.baseUrl);
      self.postMessage({type: 'ready'});
    } else if (data.type === 'frame' && tracker) {
      const result = await tracker.step(data.frame, data.timestamp);
      // No frames, eye crops or facial landmarks leave the worker.
      self.postMessage({type: 'gaze', result: {
        normPog: result.normPog, rawNormPog: result.rawNormPog, gazeState: result.gazeState,
        faceDetected: result.facialLandmarks.length > 0,
        timestamp: result.timestamp, duration: result.durations.total,
      }});
    }
  } catch (error) {
    self.postMessage({type: 'error', code: error instanceof Error ? error.name : 'Error', message: error instanceof Error ? error.message : String(error)});
  }
};
