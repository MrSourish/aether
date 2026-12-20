const API_BASE = import.meta.env.DEV ? "/api/v1" : import.meta.env.VITE_API_BASE_URL || "/api/v1";

class AetherApiClient {
  private token: string | null = null;

  setToken(token: string | null) {
    this.token = token;
  }

  getToken(): string | null {
    return this.token;
  }

  async request<T>(path: string, options: RequestInit = {}, timeoutMs = 15000): Promise<T> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    const signal = options.signal ? AbortSignal.any([options.signal, controller.signal]) : controller.signal;

    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string> | undefined),
    };
    if (!(options.body instanceof FormData)) {
      headers["Content-Type"] = headers["Content-Type"] || "application/json";
    }
    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }

    try {
      let res: Response;
      try {
        res = await fetch(`${API_BASE}${path}`, {
          ...options,
          headers,
          signal,
        });
      } catch (error) {
        if (controller.signal.aborted) {
          throw new Error("Aether’s backend took too long to respond.");
        }
        if (error instanceof TypeError) {
          throw new Error("Cannot reach Aether’s backend. Check that the local server is running.");
        }
        throw error;
      }
      const json = await res.json().catch(() => ({}));
      if (!res.ok) {
        const msg = json?.error?.message || (
          res.status >= 500 ? "Aether’s backend is unavailable." : `HTTP ${res.status}`
        );
        throw new Error(msg);
      }
      return json.data as T;
    } finally {
      clearTimeout(timer);
    }
  }

  health() {
    return this.request<{ service: string; environment: string; database: string }>("/health");
  }

  login(email: string, password: string) {
    return this.request<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }

  register(email: string, password: string, full_name: string) {
    return this.request("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    });
  }

  listIntelligence(category?: string, q?: string) {
    const params = new URLSearchParams();
    if (category) params.set("category", category);
    if (q) params.set("q", q);
    const qs = params.toString();
    return this.request<any[]>(`/intelligence/records${qs ? `?${qs}` : ""}`);
  }

  analyticsSummary() {
    return this.request<any>("/intelligence/analytics/summary");
  }

  listMemories(category?: string, q?: string) {
    const params = new URLSearchParams();
    if (category) params.set("category", category);
    if (q) params.set("q", q);
    const qs = params.toString();
    return this.request<any[]>(`/memory/items${qs ? `?${qs}` : ""}`);
  }

  retrieveContext(query: string, limit = 5) {
    return this.request<any>("/memory/retrieve", {
      method: "POST",
      body: JSON.stringify({ query, limit }),
    });
  }

  captureMemory(raw_content: string) {
    return this.request<any>("/memory/capture", {
      method: "POST",
      body: JSON.stringify({ source_type: "user_entry", raw_content }),
    });
  }

  listProviders() {
    return this.request<Record<string, any>>("/ai/providers");
  }

  listImports() {
    return this.request<any[]>("/imports/jobs");
  }

  uploadImport(file: File) {
    const form = new FormData();
    form.append("file", file);
    return this.request<any>("/imports/upload", { method: "POST", body: form });
  }

  listExports() {
    return this.request<any[]>("/training/exports");
  }

  createExport() {
    return this.request<any>("/training/exports", {
      method: "POST",
      body: JSON.stringify({ min_confidence: 0.6 }),
    });
  }

  listProposals() {
    return this.request<any[]>("/development/proposals");
  }

  approveProposal(id: string) {
    return this.request<any>(`/development/proposals/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ notes: "Approved via GUI" }),
    });
  }

  executeProposal(id: string) {
    return this.request<any>(`/development/proposals/${id}/execute`, { method: "POST" });
  }

  verifyIntelligence(id: string, status: string) {
    return this.request<any>(`/intelligence/records/${id}/verify`, {
      method: "POST",
      body: JSON.stringify({ verification_status: status }),
    });
  }

  createBackup() {
    return this.request<any>("/backups", { method: "POST" });
  }
}

export const api = new AetherApiClient();
