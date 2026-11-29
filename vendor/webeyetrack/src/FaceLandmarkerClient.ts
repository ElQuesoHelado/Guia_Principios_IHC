import { FaceLandmarker, FilesetResolver, DrawingUtils, FaceLandmarkerResult } from "@mediapipe/tasks-vision";

// References
// https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/web_js#video
export default class FaceLandmarkerClient {
  private faceLandmarker: any;

  constructor() {
  }

  async initialize(baseUrl: string = self.location.origin + '/') {
    // MediaPipe needs a graphics context to upload images even with CPU inference.
    const canvas = typeof OffscreenCanvas === 'function' ? new OffscreenCanvas(1, 1) : null;
    if (!canvas?.getContext('webgl2')) {
      throw Object.assign(new Error('Este navegador no tiene gráficos web disponibles para el seguimiento. Prueba un navegador actualizado con aceleración gráfica habilitada.'), {name: 'GraphicsUnavailableError'});
    }
    const filesetResolver = await FilesetResolver.forVisionTasks(
      new URL('mediapipe/', baseUrl).href
    );
    this.faceLandmarker = await FaceLandmarker.createFromOptions(filesetResolver, {
      canvas,
      baseOptions: {
        modelAssetPath: new URL('face_landmarker.task', baseUrl).href,
        delegate: "CPU",
      },
      outputFaceBlendshapes: true,
      outputFacialTransformationMatrixes: true,
      runningMode: "VIDEO",
      numFaces: 1,
    });
  }

  async processFrame(frame: ImageData, timestamp: number): Promise<FaceLandmarkerResult | null> {
    if (!this.faceLandmarker) {
      console.error("FaceLandmarker is not loaded yet.");
      return null;
    }

    let result: FaceLandmarkerResult;
    result = this.faceLandmarker.detectForVideo(frame, timestamp);
    return result;
  }
}
