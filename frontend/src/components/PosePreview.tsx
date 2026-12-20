import { useEffect, useState } from "react";
import { FilesetResolver, PoseLandmarker } from "@mediapipe/tasks-vision";
import loader from "../../node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_internal.js?url";
import binary from "../../node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_internal.wasm?url";
import portableLoader from "../../node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_nosimd_internal.js?url";
import portableBinary from "../../node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_nosimd_internal.wasm?url";

export function PosePreview({ video }: { video: HTMLVideoElement }) {
  const [status, setStatus] = useState("Loading the local pose model…");

  useEffect(() => {
    let active = true;
    let timer = 0;
    let model: PoseLandmarker | null = null;
    async function start() {
      try {
        const simd = await FilesetResolver.isSimdSupported();
        const loaded = await PoseLandmarker.createFromOptions({
          wasmLoaderPath: simd ? loader : portableLoader,
          wasmBinaryPath: simd ? binary : portableBinary,
        }, {
          baseOptions: { modelAssetPath: import.meta.env.BASE_URL + "models/pose-landmarker-lite.task" },
          runningMode: "VIDEO", numPoses: 1,
        });
        if (!active) { loaded.close(); return; }
        model = loaded;
        setStatus("Step back until both shoulders are visible.");
        let lastTime = -1;
        timer = window.setInterval(() => {
          if (!active || video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA || video.currentTime === lastTime) return;
          lastTime = video.currentTime;
          try {
            const [landmarks] = loaded.detectForVideo(video, performance.now()).landmarks;
            const left = landmarks?.[11];
            const right = landmarks?.[12];
            if (!left || !right || Math.min(left.visibility, right.visibility) < .65) {
              setStatus("Both shoulders need to be visible.");
              return;
            }
            const rise = Math.abs(left.y - right.y) * video.videoHeight;
            const run = Math.abs(left.x - right.x) * video.videoWidth;
            const angle = Math.round(Math.atan2(rise, run) * 180 / Math.PI);
            const hands = [landmarks[15], landmarks[16]].filter((hand) =>
              hand && hand.visibility >= .65 && hand.y < Math.min(left.y, right.y),
            ).length;
            setStatus("Shoulder line " + angle + "° from horizontal · " + hands + " raised hands detected");
          } catch {
            window.clearInterval(timer);
            setStatus("Pose tracking stopped. Turn the preview off and try again.");
          }
        }, 300);
      } catch {
        if (active) setStatus("The local pose model could not start on this device.");
      }
    }
    void start();
    return () => { active = false; window.clearInterval(timer); model?.close(); };
  }, [video]);

  return <p className="a-muted" role="status">{status}</p>;
}
