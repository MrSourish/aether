import { FormEvent, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { recordVoiceSample, useWakeVoice } from "./useWakeVoice";

export type WakeProfile = {
  available: boolean;
  enrolled: boolean;
  phrase: string;
  profile_version: number;
  dual_speaker_available: boolean;
  speech_model: string;
};

const prompts = [
  "Aether, show me which model you are using and open the details.",
  "Today I want to organize my workspace and review the notes I saved.",
  "Aether, move the current widget to the bottom and leave the rest alone.",
  "Tell me what you heard, then show me the conversation we were having.",
];

export function WakeVoicePanel({ profile, onProfile, voice }: {
  profile: WakeProfile | null;
  onProfile: (profile: WakeProfile) => void;
  voice: ReturnType<typeof useWakeVoice>;
}) {
  const [password, setPassword] = useState("");
  const [phrase, setPhrase] = useState(profile?.phrase ?? "Hey Aether");
  const [inputs, setInputs] = useState<MediaDeviceInfo[]>([]);
  const [editing, setEditing] = useState(false);
  const [samples, setSamples] = useState<(Blob | null)[]>([]);
  const [recording, setRecording] = useState<number | "check" | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [checkText, setCheckText] = useState("");
  const capture = useRef<AbortController | null>(null);
  const enabled = voice.state !== "off";
  const sampleCount = profile?.dual_speaker_available ? 4 : 2;
  const complete = samples.filter(Boolean).length === sampleCount;
  const current = Array.from({ length: sampleCount }, (_, index) => samples[index]).findIndex((sample) => !sample);

  useEffect(() => () => capture.current?.abort(), []);
  useEffect(() => { if (profile) setPhrase(profile.phrase); }, [profile]);

  useEffect(() => {
    const devices = navigator.mediaDevices;
    if (!devices) return;
    function update() {
      void devices.enumerateDevices()
        .then((found) => setInputs(found.filter((device) => device.kind === "audioinput")))
        .catch(() => {});
    }
    update();
    devices.addEventListener("devicechange", update);
    return () => devices.removeEventListener("devicechange", update);
  }, []);

  async function record(target: number | "check") {
    if (recording !== null || busy) return;
    voice.stop();
    const recorder = new AbortController();
    capture.current = recorder;
    setRecording(target);
    setCheckText("");
    setMessage("Recording for six seconds. Speak at your usual volume.");
    try {
      const sample = await recordVoiceSample(recorder.signal, voice.deviceId);
      if (recorder.signal.aborted) return;
      if (target === "check") {
        setMessage("Checking the microphone recording against your saved voice…");
        const form = new FormData();
        form.append("audio", sample, "microphone-check.wav");
        const report = await api.request<{ matched: boolean; text: string | null }>(
          "/voice/wake/check", { method: "POST", body: form, signal: recorder.signal }, 30000,
        );
        if (recorder.signal.aborted) return;
        setCheckText(report.text ?? "");
        setMessage(report.matched ? "Voice matched on this microphone."
          : "Speech was captured, but it did not match your saved profile. Try the microphone you enrolled with or update the profile.");
      } else {
        setSamples((previous) => {
          const next = [...previous];
          next[target] = sample;
          return next;
        });
        setMessage("Sample recorded.");
      }
    } catch (error) {
      if (!recorder.signal.aborted) setMessage(error instanceof Error ? error.message : "Recording failed.");
    } finally {
      if (!recorder.signal.aborted) setRecording(null);
    }
  }

  function startUpdate() {
    voice.stop();
    setSamples([]);
    setMessage("");
    setCheckText("");
    setEditing(true);
  }

  async function enroll(event: FormEvent) {
    event.preventDefault();
    if (!profile || !complete || !password) return;
    setBusy(true);
    setMessage("Checking that the recordings come from the same speaker…");
    try {
      const form = new FormData();
      form.append("password", password);
      const names = ["first", "second", "third", "check"];
      for (let index = 0; index < sampleCount; index++) {
        const sample = samples[index];
        if (sample) form.append(names[index], sample, names[index] + ".wav");
      }
      const enrolled = await api.request<{ profile_version: number }>(
        "/voice/wake/enroll", { method: "POST", body: form }, 60000,
      );
      onProfile({ ...profile, enrolled: true, profile_version: enrolled.profile_version });
      setSamples([]);
      setEditing(false);
      setMessage(enrolled.profile_version === 2 ? "Profile saved. The separate test recording matched both speaker models." : "Voice profile saved.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Enrollment failed.");
    } finally {
      setBusy(false);
      setPassword("");
    }
  }

  async function savePhrase(event: FormEvent) {
    event.preventDefault();
    if (!profile) return;
    setBusy(true);
    try {
      const result = await api.request<{ phrase: string }>("/voice/wake", {
        method: "PATCH", body: JSON.stringify({ phrase: phrase.trim() }),
      });
      onProfile({ ...profile, phrase: result.phrase });
      setMessage("Wake phrase saved.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not save the wake phrase.");
    } finally {
      setBusy(false);
    }
  }

  async function forget() {
    if (!profile) return;
    voice.stop();
    setBusy(true);
    try {
      await api.request("/voice/wake/enroll", { method: "DELETE" });
      onProfile({ ...profile, enrolled: false, profile_version: 0, phrase: "Hey Aether" });
      setSamples([]);
      setCheckText("");
      setMessage("Voice enrollment removed.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not remove the voice enrollment.");
    } finally {
      setBusy(false);
    }
  }

  if (!profile) return <p className="a-muted">Loading voice settings…</p>;
  if (!profile.available) return <p className="a-muted">The local voice engine and models must be installed before enrollment.</p>;
  const recordingBusy = recording !== null || busy;
  return <div className="a-stack">
    <label className="a-stack">
      <span className="a-label">Microphone</span>
      <select className="a-field" value={voice.deviceId} disabled={recordingBusy}
        onChange={(event) => {
          voice.changeInput(event.target.value);
          setMessage("Microphone selected.");
          setCheckText("");
          setSamples([]);
        }}>
        <option value="">System default</option>
        {inputs.filter((input) => input.deviceId && input.deviceId !== "default").map((input, index) =>
          <option key={input.deviceId} value={input.deviceId}>{input.label || "Microphone " + (index + 1)}</option>,
        )}
      </select>
    </label>
    {profile.enrolled && !editing ? <>
      <div className="a-actions">
        <button className="a-button" disabled={recordingBusy} onClick={() => void record("check")}>Test my voice</button>
        <button className="a-button" disabled={recordingBusy} onClick={startUpdate}>
          {profile.profile_version === 2 ? "Update voice profile" : "Upgrade voice profile"}
        </button>
      </div>
      {checkText && <p className="a-muted">Transcript from your microphone test: “{checkText}”</p>}
      <form className="a-stack tool-form" onSubmit={savePhrase}>
        <label>Wake phrase<input className="a-field" value={phrase} maxLength={64} minLength={2} required
          onChange={(event) => setPhrase(event.target.value)} /></label>
        <button className="a-button" disabled={recordingBusy || !phrase.trim()}>Save wake phrase</button>
      </form>
      <div className="a-actions">
        <button className="a-button" disabled={recordingBusy} onClick={enabled ? voice.stop : () => void voice.start()}>
          {enabled ? "Stop listening" : "Start hands-free listening"}
        </button>
        <button className="a-text-button" disabled={recordingBusy} onClick={() => void forget()}>Forget enrolled voice</button>
      </div>
      <p className="a-muted">Say “{profile.phrase}” and your request. Speech model: {profile.speech_model}.</p>
      {voice.lastHeard && <p className="a-muted">Last verified speech: “{voice.lastHeard}”</p>}
    </> : <form className="a-stack tool-form" onSubmit={enroll}>
      <p className="a-muted">{sampleCount === 4
        ? "Record three samples and one separate voice check. Use the same microphone and distance for all four."
        : "Record two samples. Use the same microphone and distance for both."}</p>
      {current >= 0 && <>
        <p><strong>{current === 3 ? "Separate voice check" : "Sample " + (current + 1)}</strong><br />{prompts[current]}</p>
        <button className="a-button" type="button" disabled={recordingBusy}
          onClick={() => void record(current)}>{recording === current ? "Recording…" : "Record " + (current === 3 ? "voice check" : "sample " + (current + 1))}</button>
      </>}
      {samples.map((sample, index) => sample && <button className="a-text-button" key={index} type="button" disabled={recordingBusy}
        onClick={() => void record(index)}>{recording === index ? "Recording…" : "Record " + (index === 3 ? "voice check" : "sample " + (index + 1)) + " again"}</button>)}
      <label>Account password<input className="a-field" type="password" autoComplete="current-password" required
        value={password} onChange={(event) => setPassword(event.target.value)} /></label>
      <div className="a-actions">
        <button className="a-button" disabled={recordingBusy || !complete}>Verify and save profile</button>
        {editing && <button type="button" className="a-text-button" disabled={recordingBusy}
          onClick={() => { setEditing(false); setSamples([]); setPassword(""); setMessage(""); }}>Cancel</button>}
      </div>
    </form>}
    {(message || voice.error) && <p role="status" className="a-muted">{voice.error || message}</p>}
  </div>;
}
