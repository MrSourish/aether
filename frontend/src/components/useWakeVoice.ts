import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { isLocalSpeechPlaying } from "./speakLocally";
import workletUrl from "./microphoneFrames.js?url";

const sampleRate = 16000;
const frameSize = 640;

export function wavFromFrames(frames: Float32Array[]) {
  const length = frames.reduce((count, frame) => count + frame.length, 0);
  const buffer = new ArrayBuffer(44 + length * 2);
  const view = new DataView(buffer);
  for (const [start, tag] of [[0, "RIFF"], [8, "WAVE"], [12, "fmt "], [36, "data"]] as const) {
    for (let index = 0; index < tag.length; index++) view.setUint8(start + index, tag.charCodeAt(index));
  }
  view.setUint32(4, 36 + length * 2, true);
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  view.setUint32(40, length * 2, true);
  let offset = 44;
  for (const frame of frames) {
    for (const sample of frame) {
      view.setInt16(offset, Math.max(-32768, Math.min(32767, sample * 32768)), true);
      offset += 2;
    }
  }
  return new Blob([buffer], { type: "audio/wav" });
}

async function openMicrophone(onFrame: (frame: Float32Array) => void, signal: AbortSignal, deviceId?: string) {
  if (!navigator.mediaDevices || !window.AudioWorkletNode) {
    throw new Error("Microphone access requires a current browser on localhost or HTTPS.");
  }
  const context = new AudioContext({ sampleRate });
  let stream: MediaStream | undefined;
  let node: AudioWorkletNode | undefined;
  function stop() {
    if (node) {
      node.port.onmessage = null;
      node.disconnect();
    }
    stream?.getTracks().forEach((track) => track.stop());
    if (context.state !== "closed") void context.close().catch(() => {});
  }
  signal.addEventListener("abort", stop, { once: true });
  try {
    await context.resume();
    stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1, echoCancellation: true, noiseSuppression: true,
        deviceId: deviceId ? { exact: deviceId } : undefined,
      },
    });
    signal.throwIfAborted();
    await context.audioWorklet.addModule(workletUrl);
    signal.throwIfAborted();
    node = new AudioWorkletNode(context, "aether-microphone-frames");
    node.port.onmessage = (event: MessageEvent<Float32Array>) => onFrame(event.data);
    const mute = context.createGain();
    mute.gain.value = 0;
    context.createMediaStreamSource(stream).connect(node).connect(mute).connect(context.destination);
  } catch (error) {
    stop();
    throw error;
  }
}

function rms(frame: Float32Array) {
  return Math.sqrt(frame.reduce((sum, sample) => sum + sample * sample, 0) / frame.length);
}

export async function recordVoiceSample(signal: AbortSignal, deviceId?: string) {
  const capture = new AbortController();
  const cancel = () => capture.abort();
  signal.addEventListener("abort", cancel, { once: true });
  const frames: Float32Array[] = [];
  let timeout = 0;
  try {
    return await new Promise<Blob>((resolve, reject) => {
      capture.signal.addEventListener("abort", () => reject(new DOMException("Canceled", "AbortError")), { once: true });
      if (signal.aborted) { cancel(); return; }
      void openMicrophone((frame) => {
        frames.push(frame);
        if (frames.length * frameSize < sampleRate * 6) return;
        if (frames.filter((item) => rms(item) > 0.006).length < 45) {
          reject(new Error("Too little speech was captured. Try again closer to the microphone."));
          return;
        }
        resolve(wavFromFrames(frames));
      }, capture.signal, deviceId).then(() => {
        if (!capture.signal.aborted) timeout = window.setTimeout(
          () => reject(new Error("The microphone did not return audio.")), 8000,
        );
      }).catch(reject);
    });
  } finally {
    window.clearTimeout(timeout);
    cancel();
    signal.removeEventListener("abort", cancel);
  }
}

type VoiceActivity = "idle" | "speech" | "checking" | "audio_too_short" | "speaker_mismatch" | "no_words" | "wake_missed" | "wake_candidate" | "accepted";

export function useWakeVoice(onUtterance: (text: string) => Promise<boolean>, paused: boolean, onWakeCandidate: () => void) {
  const [state, setState] = useState<"off" | "starting" | "listening">("off");
  const [error, setError] = useState("");
  const [activity, setActivity] = useState<VoiceActivity>("idle");
  const [lastHeard, setLastHeard] = useState("");
  const [deviceId, setDeviceId] = useState("");
  const running = useRef<AbortController | null>(null);
  const latest = useRef({ onUtterance, paused, onWakeCandidate });
  latest.current = { onUtterance, paused, onWakeCandidate };

  useEffect(() => () => running.current?.abort(), []);

  function stop() {
    running.current?.abort();
    running.current = null;
    setState("off");
    setActivity("idle");
    setLastHeard("");
  }

  function changeInput(next: string) {
    if (next === deviceId) return;
    stop();
    setError("");
    setDeviceId(next);
  }

  async function start() {
    if (running.current) return;
    const mic = new AbortController();
    running.current = mic;
    setState("starting");
    setError("");
    setActivity("idle");
    let history: Float32Array[] = [];
    let phrase: Float32Array[] = [];
    let silence = 0;
    let voiced = 0;
    let processing = false;
    let noise = 0.003;
    let queued: Float32Array[] | null = null;

    async function recognize(frames: Float32Array[]) {
      processing = true;
      setActivity("checking");
      try {
        const data = new FormData();
        data.append("audio", wavFromFrames(frames), "utterance.wav");
        const result = await api.request<{
          text: string | null;
          stage?: "audio_too_short" | "speaker_mismatch" | "no_words" | "matched" | "wake_candidate";
        }>("/voice/wake/utterance", {
          method: "POST", body: data, signal: mic.signal,
        }, 20000);
        if (mic.signal.aborted) return;
        if (result.text) {
          setLastHeard(result.text);
          const accepted = await latest.current.onUtterance(result.text);
          if (!mic.signal.aborted) setActivity(accepted ? "accepted" : "wake_missed");
        } else {
          setLastHeard("");
          if (result.stage === "wake_candidate") latest.current.onWakeCandidate();
          setActivity(result.stage === "audio_too_short" || result.stage === "no_words" || result.stage === "wake_candidate"
            ? result.stage : "speaker_mismatch");
        }
      } catch (cause) {
        if (!mic.signal.aborted) {
          stop();
          setError(cause instanceof Error ? cause.message : "Hands-free listening stopped.");
        }
      } finally {
        processing = false;
        const next = queued;
        queued = null;
        if (next && !mic.signal.aborted && !latest.current.paused && !isLocalSpeechPlaying()) {
          void recognize(next);
        }
      }
    }

    try {
      await api.request("/voice/wake/prepare", { method: "POST", signal: mic.signal }, 30000);
      mic.signal.throwIfAborted();
      await openMicrophone((frame) => {
        if (latest.current.paused || isLocalSpeechPlaying()) {
          history = [];
          phrase = [];
          voiced = 0;
          silence = 0;
          queued = null;
          return;
        }
        const level = rms(frame);
        const speaking = level > Math.max(0.006, noise * 2.5);
        if (!phrase.length) {
          history.push(frame);
          if (history.length > 9) history.shift();
          if (!speaking) noise = noise * 0.96 + level * 0.04;
          voiced = speaking ? voiced + 1 : 0;
          if (voiced >= 2) {
            phrase = history;
            history = [];
            setActivity("speech");
          }
          return;
        }
        phrase.push(frame);
        silence = speaking ? 0 : silence + 1;
        if (speaking) voiced++;
        if (silence < 16 && phrase.length < 350) return;
        const captured = phrase;
        phrase = [];
        if (voiced >= 5 && captured.length >= 22) {
          if (processing) queued = captured;
          else void recognize(captured);
        }
        else setActivity("audio_too_short");
        voiced = 0;
        silence = 0;
      }, mic.signal, deviceId);
      if (!mic.signal.aborted) setState("listening");
    } catch (cause) {
      if (!mic.signal.aborted) {
        stop();
        setError(cause instanceof Error ? cause.message : "Microphone could not start.");
      }
    }
  }

  return { start, stop, state, error, activity, lastHeard, deviceId, changeInput };
}
