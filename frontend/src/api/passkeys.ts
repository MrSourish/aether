import { api } from "./client";

type Ceremony<T> = { ceremony_id: string; options: T };

function passkeyApi() {
  if (!window.isSecureContext || !window.PublicKeyCredential?.parseCreationOptionsFromJSON ||
      !window.PublicKeyCredential?.parseRequestOptionsFromJSON) {
    throw new Error("Device passkeys require a current browser on HTTPS or localhost.");
  }
  return window.PublicKeyCredential;
}

export async function enrollPasskey(password: string) {
  const webauthn = passkeyApi();
  const ceremony = await api.request<Ceremony<PublicKeyCredentialCreationOptionsJSON>>(
    "/auth/passkeys/register/options",
    { method: "POST", body: JSON.stringify({ password }) },
  );
  const credential = await navigator.credentials.create({
    publicKey: webauthn.parseCreationOptionsFromJSON(ceremony.options),
  });
  if (!(credential instanceof webauthn)) throw new Error("Passkey enrollment was canceled.");
  return api.request("/auth/passkeys/register/verify", {
    method: "POST",
    body: JSON.stringify({ ceremony_id: ceremony.ceremony_id, credential: credential.toJSON() }),
  });
}

export async function signInWithPasskey() {
  const webauthn = passkeyApi();
  const ceremony = await api.request<Ceremony<PublicKeyCredentialRequestOptionsJSON>>(
    "/auth/passkeys/login/options", { method: "POST" },
  );
  const credential = await navigator.credentials.get({
    publicKey: webauthn.parseRequestOptionsFromJSON(ceremony.options),
  });
  if (!(credential instanceof webauthn)) throw new Error("Passkey sign-in was canceled.");
  return api.request<{ access_token: string }>("/auth/passkeys/login/verify", {
    method: "POST",
    body: JSON.stringify({ ceremony_id: ceremony.ceremony_id, credential: credential.toJSON() }),
  });
}
