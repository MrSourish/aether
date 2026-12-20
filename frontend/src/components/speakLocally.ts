import { api } from "../api/client";

let audio: HTMLAudioElement | null = null;
let render: AbortController | null = null;
let quietUntil = 0;

export function stopLocalSpeech() {
  render?.abort();
  render = null;
  audio?.pause();
  audio = null;
  window.speechSynthesis?.cancel();
}

export function isLocalSpeechPlaying() {
  return Boolean((audio && !audio.paused) || window.speechSynthesis?.speaking || Date.now() < quietUntil);
}

export async function speakLocally(text: string, fallbackLanguage: string, gender: string) {
  stopLocalSpeech();
  const language = /[\u0900-\u097f]/.test(text) ? "hi-IN" : fallbackLanguage;
  const job = new AbortController();
  render = job;
  try {
    const result = await api.request<{ format: "audio/wav"; base64: string }>("/voice/render", {
      method: "POST", signal: job.signal,
      body: JSON.stringify({ text: text.slice(0, 750), language, gender }),
    }, 17000);
    if (job.signal.aborted) return;
    const player = new Audio(`data:${result.format};base64,${result.base64}`);
    audio = player;
    player.addEventListener("ended", () => {
      if (audio === player) audio = null;
      quietUntil = Date.now() + 250;
    }, { once: true });
    await player.play();
    return;
  } catch {
    if (job.signal.aborted) return;
    audio?.pause();
    audio = null;
  } finally {
    if (render === job) render = null;
  }
  if (!window.speechSynthesis) throw new Error("Local speech playback is unavailable in this browser.");
  const voices = window.speechSynthesis.getVoices().filter(
    (voice) => voice.localService && voice.lang.toLowerCase().startsWith(language.slice(0, 2).toLowerCase()),
  );
  const names = gender === "female" ? /\b(female|zira|hazel|heera|samantha)\b/i : /\b(male|david|mark|hemant|ravi|daniel|alex)\b/i;
  const voice = voices.find((candidate) => names.test(candidate.name)) ?? voices[0];
  if (!voice) throw new Error(`No local ${language} voice is installed on this device.`);
  window.speechSynthesis.cancel();
  const line = new SpeechSynthesisUtterance(text.slice(0, 3500));
  line.voice = voice;
  line.lang = voice.lang;
  line.onend = () => { quietUntil = Date.now() + 250; };
  window.speechSynthesis.speak(line);
}
