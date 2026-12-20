import { FormEvent, useState } from "react";
import { api } from "./api/client";
import { signInWithPasskey } from "./api/passkeys";
import { DeviceIdentity } from "./components/DeviceIdentity";
import { stopLocalSpeech } from "./components/speakLocally";
import { WidgetId } from "./components/widgetIntent";
import { CommandLayout } from "./layouts/CommandLayout";
import { ConfigCenterView } from "./pages/ConfigCenterView";
import { DevelopmentReview } from "./pages/DevelopmentReview";
import { DomainLearningView } from "./pages/DomainLearningView";
import { HomeCommandView } from "./pages/HomeCommandView";
import { GitHubPublisher } from "./pages/GitHubPublisher";
import { ImportCenterView } from "./pages/ImportCenterView";
import { IntelligenceCategoryView } from "./pages/IntelligenceCategoryView";
import { LearningCenterView } from "./pages/LearningCenterView";
import { MemoryExplorerView } from "./pages/MemoryExplorerView";
import { OperationsView } from "./pages/OperationsView";
import { PredictiveIntelligenceView } from "./pages/PredictiveIntelligenceView";
import { ProviderControl } from "./pages/ProviderControl";
import { AssistantPreferences, NavSectionId } from "./types/aether";

const INTEL_CATEGORIES = new Set<NavSectionId>([
  "identity",
  "personality",
  "behaviour",
  "interests",
  "preferences",
  "values",
  "relationships",
  "goals",
  "experiences",
]);

export function App() {
  const [authenticated, setAuthenticated] = useState(false);
  const [section, setSection] = useState<NavSectionId>("home");
  const [voiceLang, setVoiceLang] = useState<"en-US" | "hi-IN">("en-US");
  const [voiceGender, setVoiceGender] = useState<"male" | "female">("male");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [signingIn, setSigningIn] = useState(false);
  const [widgetRequest, setWidgetRequest] = useState<{ id: WidgetId } | null>(null);

  async function handleLogin(e: FormEvent) {
    e.preventDefault();
    await startSession(() => api.login(username, password));
  }

  async function startSession(signIn: () => Promise<{ access_token: string }>) {
    setError(null);
    setSigningIn(true);
    try {
      const res = await signIn();
      api.setToken(res.access_token);
      setPassword("");
      const preferences = await api.request<AssistantPreferences>("/operations/preferences", {}, 4000).catch(() => null);
      setVoiceLang(preferences?.voice_language ?? "en-US");
      setVoiceGender(preferences?.voice_gender ?? "male");
      setSection(preferences?.default_workspace === "professional" ? "workspace" : "home");
      setAuthenticated(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setSigningIn(false);
    }
  }

  if (!authenticated) {
    return (
      <main className="a-login">
        <div className="login-card">
          <div className="a-orbit login-orbit" aria-hidden="true">
            <div className="orbit-outer" /><div className="orbit-track" />
            <div className="orbit-inner" /><div className="orbit-core" />
          </div>
          <h1>Aether</h1>
          <p className="a-muted">Sign in to your workspace</p>
          <form onSubmit={handleLogin} className="a-stack">
            <input
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Username"
              aria-label="Username"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              className="a-field"
            />
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password"
              aria-label="Password"
              autoComplete="current-password"
              className="a-field"
            />
            {error && <p className="a-error" role="alert">{error}</p>}
            <button type="submit" className="send-button" disabled={signingIn}>Sign in</button>
            <button type="button" className="a-button" disabled={signingIn}
              onClick={() => void startSession(signInWithPasskey)}>Use a device passkey</button>
          </form>
        </div>
      </main>
    );
  }

  function renderSection() {
    if (section === "home" || section === "workspace") {
      return <HomeCommandView voiceLang={voiceLang} voiceGender={voiceGender}
        initialDomain={section === "workspace" ? "professional" : "personal"}
        widgetRequest={widgetRequest} />;
    }
    if (section === "memory") return <MemoryExplorerView />;
    if (section === "imports") return <ImportCenterView />;
    if (section === "knowledge") return <LearningCenterView />;
    if (section === "domains") return <DomainLearningView />;
    if (section === "predictions") return <PredictiveIntelligenceView />;
    if (section === "models") return <ProviderControl />;
    if (section === "github") return <GitHubPublisher />;
    if (section === "development") return <DevelopmentReview />;
    if (section === "security") return <DeviceIdentity />;
    if (INTEL_CATEGORIES.has(section)) {
      return <IntelligenceCategoryView category={section} title={section.toUpperCase()} />;
    }
    if (section === "settings") {
      return (
        <ConfigCenterView
          voiceLang={voiceLang}
          voiceGender={voiceGender}
          onVoiceLangChange={setVoiceLang}
          onVoiceGenderChange={setVoiceGender}
        />
      );
    }
    return <OperationsView section={section} />;
  }

  return (
    <CommandLayout
      active={section}
      onSelect={(next) => { setWidgetRequest(null); setSection(next); }}
      onWidget={(id) => {
        if (section !== "home" && section !== "workspace") setSection("home");
        setWidgetRequest({ id });
      }}
      onLogout={async () => {
        const logout = api.request("/auth/logout", { method: "POST" });
        api.setToken(null);
        setWidgetRequest(null);
        setSection("home");
        setAuthenticated(false);
        stopLocalSpeech();
        try {
          await logout;
        } catch {
          setError("Signed out on this device. The server could not confirm session revocation.");
        }
      }}
    >
      {renderSection()}
    </CommandLayout>
  );
}

export default App;
