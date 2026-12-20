import { lazy, Suspense, useEffect, useRef, useState } from "react";

const PosePreview = lazy(() => import("./PosePreview").then((module) => ({ default: module.PosePreview })));

export function LocalPeripherals({ onUseFile }: { onUseFile: (name: string, content: string) => void }) {
  const [mode, setMode] = useState<"camera" | "screen" | null>(null);
  const [pending, setPending] = useState(false);
  const [pose, setPose] = useState(false);
  const [error, setError] = useState("");
  const [file, setFile] = useState<{ name: string; content: string } | null>(null);
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const active = useRef(false);

  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
      stream.current?.getTracks().forEach((track) => track.stop());
      stream.current = null;
    };
  }, []);

  function stop() {
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    if (video.current) video.current.srcObject = null;
    setPose(false);
    setMode(null);
  }

  async function start(next: "camera" | "screen") {
    setPending(true);
    setError("");
    try {
      const devices = navigator.mediaDevices;
      if (!devices) throw new Error("Device access requires HTTPS or localhost.");
      const captured = next === "camera"
        ? await devices.getUserMedia({ video: true, audio: false })
        : await devices.getDisplayMedia({ video: true, audio: false });
      if (!active.current || !video.current) {
        captured.getTracks().forEach((track) => track.stop());
        return;
      }
      stream.current = captured;
      video.current.srcObject = captured;
      captured.getVideoTracks()[0]?.addEventListener("ended", stop, { once: true });
      setMode(next);
    } catch (cause) {
      if (active.current) setError(cause instanceof Error ? cause.message : "Could not start preview.");
    } finally {
      if (active.current) setPending(false);
    }
  }

  return <div className="a-stack">
    <p className="a-muted">Preview your camera or screen on this device. Closing the panel stops capture.</p>
    <div className="a-actions">
      <button className="a-button" disabled={pending || !!mode} onClick={() => void start("camera")}>Camera preview</button>
      <button className="a-button" disabled={pending || !!mode} onClick={() => void start("screen")}>Screen preview</button>
      {mode && <button className="a-button" onClick={stop}>Stop preview</button>}
      {mode === "camera" && <button className="a-button" aria-pressed={pose} onClick={() => setPose(!pose)}>
        {pose ? "Stop pose tracking" : "Track posture"}
      </button>}
    </div>
    <video className="a-preview" ref={video} autoPlay muted playsInline hidden={!mode} />
    {mode === "camera" && pose && video.current && <Suspense fallback={<p className="a-muted">Loading pose tracking…</p>}>
      <PosePreview video={video.current}/>
    </Suspense>}
    <label className="a-stack tool-form">
      Read a local text file
      <input className="a-field" type="file" accept=".txt,.md,.csv,.json,.log"
        onChange={async (event) => {
          const selected = event.target.files?.[0];
          setFile(null);
          setError("");
          if (!selected) return;
          try {
            const text = await selected.slice(0, 24000).text();
            if (active.current) setFile({ name: selected.name, content: text.slice(0, 4500) });
          } catch {
            if (active.current) setError("The browser could not read this file.");
          }
        }} />
    </label>
    {file && <>
      <pre className="detail-answer max-h-44 overflow-auto text-sm">{file.content}</pre>
      <button className="a-button" onClick={() => onUseFile(file.name, file.content)}>Add preview to message draft</button>
    </>}
    {error && <p className="a-error" role="alert">{error}</p>}
  </div>;
}
