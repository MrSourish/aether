export const widgetLabels = {
  model: "Current model",
  agents: "Agent roster",
  research: "Web research",
  notes: "Workspace notes",
  device: "Local device",
  context: "Conversation details",
  voice: "Voice control",
  work: "Work board",
  markets: "Market watch",
  gadgets: "Smart lights",
} as const;

export type WidgetId = keyof typeof widgetLabels;
export type WidgetIntent =
  | { action: "open"; widget: WidgetId }
  | { action: "minimize" | "close" | "clean" | "restore" };

export function findWidgetIntent(text: string, hasWidget: boolean): WidgetIntent | null {
  const words = text.toLowerCase().replace(/[’‘]/g, "'").replace(/[^\p{L}\p{N}'\s]+/gu, " ").trim();
  const widgetReference = /\b(widgets?|panels?|boxes|screen|clutter|workspace)\b/.test(words);
  const demonstrative = /\b(it|that|this|one|them|everything)\b/.test(words);
  const targeted = hasWidget && (widgetReference || demonstrative);
  const brief = words.split(/\s+/).length <= 3;
  if (/\b(clean(?: up)?|clear(?: up| out)?|declutter|tidy(?: up)?|remove (?:the )?(?:extra|unnecessary)|too many|screen is full|screen's full)\b/.test(words)
      && (widgetReference || targeted || brief)) return { action: "clean" };
  if (/\b(minimi[sz]e|collapse|dock|tuck(?: (?:it|that|this))? away|shrink|park|put it away|move .* (?:bottom|down))\b/.test(words)
      && (targeted || brief)) return { action: "minimize" };
  if (/\b(restore|reopen|bring .* back|show .* again|expand)\b/.test(words)
      && (targeted || widgetReference || brief || demonstrative)) return { action: "restore" };
  if (/\b(close|dismiss|hide|remove|get rid of|take .* off)\b/.test(words)
      && (targeted || brief)) return { action: "close" };
  const show = /\b(show|open|see|which|what|view|check|using|running|bring up|tell me|display|take me to)\b/.test(words);
  if (/\b(models?|providers?|engines?|llm|what ai|which ai|what powers you)\b/.test(words) && (show || brief)) {
    return { action: "open", widget: "model" };
  }
  if (/\b(agents?|sub bots?|roster)\b/.test(words) && (show || brief)) return { action: "open", widget: "agents" };
  if (/\b(work board|tasks?|routines?|follow ups?|leads?|what.s due|daily briefing|work briefing)\b/.test(words) && (show || brief)) {
    return { action: "open", widget: "work" };
  }
  if (/\b(market watch|watchlist|stock prices|historical prices)\b/.test(words) && (show || brief)) {
    return { action: "open", widget: "markets" };
  }
  if (/\b(smart lights|home assistant|lighting controls|gadgets)\b/.test(words) && (show || brief)) {
    return { action: "open", widget: "gadgets" };
  }
  if (/\b(research|search the web|look (?:it )?up online)\b/.test(words) && (show || brief || words.startsWith("search"))) {
    return { action: "open", widget: "research" };
  }
  if (/\b(notes?|saved notes)\b/.test(words) && (show || brief)) return { action: "open", widget: "notes" };
  if (/\b(camera|screen preview|local device|device panel)\b/.test(words) && (show || brief)) {
    return { action: "open", widget: "device" };
  }
  if (/\b(details|conversation|transcript|history)\b/.test(words) && (show || brief)) return { action: "open", widget: "context" };
  if (/\b(voice control|wake word|wake phrase|enroll my voice)\b/.test(words) && (show || brief)) {
    return { action: "open", widget: "voice" };
  }
  return null;
}

export function parseWakePhrase(text: string, phrase: string): string | null {
  const words = [...text.matchAll(/[\p{L}\p{N}]+/gu)];
  if (!words.length) return null;
  const normalized = words.map((word) => word[0].toLowerCase());
  const expected = phrase.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];
  const isDefault = expected.join(" ") === "hey aether";
  function afterWake(index: number) {
    const word = words[index];
    return text.slice(word.index! + word[0].length).replace(/^[^\p{L}\p{N}]+/u, "").trim();
  }
  if (isDefault) {
    const names = new Set(["aether", "ether", "aither", "eather", "ethor"]);
    if (names.has(normalized[0]) || /^(?:hey|hello|hi)(?:aether|ether)$/.test(normalized[0])) return afterWake(0);
    const greeting = ["hey", "hay", "hello", "hi", "okay", "ok"].includes(normalized[0]);
    if (greeting && (names.has(normalized[1]) || normalized[1] === "either")) return afterWake(1);
  }
  if (!expected.length || !expected.every((word, index) => normalized[index] === word)) return null;
  return afterWake(expected.length - 1);
}
