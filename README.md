# AETHER — Personal Intelligence Platform

Aether combines a React command center with a FastAPI backend and PostgreSQL. The command center supports personal planning, business drafting, web research, and task-focused agents.

PostgreSQL stores account data, notes, and conversations. Gemini and Ollama provide model responses through the same gateway.

## Command center

- **Personal and Business** have independent conversation histories and notes per account. Personal can reference existing memories and profile information. Business can reference saved business records.
- **Agents** run with the selected model provider, a workspace, and optional note-category restrictions. Each agent has its own conversation history.
- **Research** looks up public topics with DuckDuckGo Instant Answers, opens sources in your browser, and lets you add a source to a message draft.
- **Device** previews your camera or screen with browser permission. Closing the panel stops capture.
- **Work board** keeps Personal and Business tasks separate, tracks Business leads, and advances daily or weekly routines after completion. The board shows due items while it is open.
- **Market watch** stores historical closing prices, displays the last session change and 20-session average, and accepts a `date,close` CSV. Set `ALPHA_VANTAGE_API_KEY` in the backend to fetch daily closes.
- **Smart lights** reads and controls Home Assistant lights assigned to one Aether account. On the backend set `AETHER_HOME_URL`, `AETHER_HOME_TOKEN`, `AETHER_HOME_OPERATOR_ID` from `/api/v1/auth/me`, and a comma-separated `AETHER_HOME_LIGHTS` list such as `light.office,light.desk`.
- **Posture tracking** runs on-device from the camera preview and reports the visible shoulder line and raised hands. It is an opt-in measurement of the current frame.
- **Learning library** lets you record sourced concepts, check freshness, and list gaps from built-in topic checklists.
- **Voice control** matches the speaker locally using acoustic embeddings. With both speaker models installed, enrollment uses three recordings and verifies a separate fourth recording before saving. **Control → Voice control** lets you choose a microphone, test your enrolled voice, and start hands-free listening. The optional multilingual Whisper model translates spoken requests into English for the assistant. The Windows backend renders spoken replies as WAV using installed voices. A passkey or password protects account sign-in.
- **Device sign-in** uses WebAuthn platform passkeys. Enroll under **Control → Settings and passkeys**. The device chooses face, fingerprint, or PIN.
- **Model Management** checks provider connections and changes the running server's default reasoning route. Backend environment settings supply provider credentials and the default after a restart. The chosen provider receives the request and its workspace context.
- **GitHub Manager** publishes a draft pull request after a designated account reviews and approves it. The feature branch must already be on GitHub. Configure `AETHER_GITHUB_REPOSITORY`, `AETHER_GITHUB_PUBLISHER_ID` from `/api/v1/auth/me`, and a repository-scoped `GITHUB_TOKEN` with pull-request write permission.
- **Development Review** can export the generated scaffold and smoke test after the test passes. Review implementation changes before publishing a branch.

Unattended browser workflows, remote device command execution, and autonomous code pushes and deployments remain unimplemented.

---

## Key Capabilities & Architecture

### 1. Authentication, Roles & Ephemeral Guest Mode
- **Strict Login Requirement:** No one can use AETHER without authenticating.
- **Biometric Authentication:** Platform passkeys use the device's existing verification method alongside password sign-in.
- **Admin & Multi-User Isolation:**
  - The **Admin** can create and manage multiple users.
  - **Master Control:** Only the Admin holds master/system-wide control. Regular users are strictly isolated to their own data, integrations, and sub-bots.
- **Guest Mode Lifecycle:**
  - Any logged-in user can launch a **Guest Mode** session.
  - While active, the guest operates in an isolated sandbox.
  - **On Guest Mode Close:**
    - For the guest and the host user, all guest session data is immediately cleared/inaccessible.
    - For the **Admin**, the session's data is flagged as **Guest Data** and retained for review—the Admin is prompted to either **Keep** or **Permanently Delete** it.

---

### 2. Data Architecture: Fast, Low-Token, Isolated & Linked
To achieve **maximum speed**, **minimal token usage**, and **strict data separation**, AETHER uses a **Hybrid PostgreSQL + Sharded Category** model:
- **PostgreSQL (`pgvector` + `JSONB`)** stores all structured records, permissions, cross-domain links, and vector embeddings.
- **Intent-Routed Retrieval:** When a user asks a question, AETHER first classifies the intent to determine *which* domain and category to query (instead of scanning all user data), reads only the relevant slice, and responds with clear references.

#### Per-User Domain & Category Structure
Every user's data is isolated under their `user_id` and split into two distinct domains:

```text
user_<id>/
├── personal/
│   ├── profile/        # Personality, preferences, likes/dislikes, habits
│   ├── relations/
│   │   ├── family/     # Family members, relationships, key dates
│   │   └── friends/    # Friends, social circles, notes
│   ├── ideas/          # Raw personal ideas (can be linked/promoted to business)
│   ├── memories/       # Old memories, journals, life events
│   ├── tasks/          # Personal to-dos & reminders
│   ├── goals/          # Short/long-term personal goals
│   ├── plans/          # Personal plans & schedules
│   └── dreams/         # Aspirations & long-term vision
│
└── professional/
    ├── businesses/     # Multiple businesses, types, shared departments
    ├── plans/          # Business plans, structures, roadmaps
    ├── objectives/     # OKRs, KPIs, milestones
    ├── marketing/      # Campaigns, positioning, audience data
    ├── competitors/    # Competitor analysis & market intelligence
    ├── side_hustles/   # Side projects & experiments
    └── appointments/   # Meetings, deadlines, work calendar
```

#### Cross-Domain Linking & Combined Reasoning
Although **Personal** and **Professional** data are stored separately, they are **explicitly linked**:
- **Idea-to-Business:** A personal idea (`personal/ideas`) can be linked to and evolved into a business (`professional/businesses`).
- **Linked Records:** The knowledge API can return relationships the user explicitly creates between personal and business entries.
- **Multi-Business & Department Intelligence:** If a user owns multiple businesses, AETHER remembers them, recognizes overlapping business types, and suggests shared departments or cross-business workflows when planning work.

---

### 3. Integrations & Universal Plugins
- **Personalized Integrations (Per-User, Per-Domain):**
  - Integrations such as **Email**, **YouTube**, calendars, etc., are configured **per user** and **separated by domain** (e.g., Personal Email vs. Business Email).
- **Universal Plugins (Platform-Wide):**
  - Core/universal plugins (e.g., performance accelerators, shared utilities) are installed **once** at the platform level and work seamlessly across all users' Personal and Professional scopes without per-user reinstallation.

---

### 4. AI Persona, Sub-Bots & Hardware Control
- **Renameable AI:** Users can rename their AI assistant (e.g., from `AETHER` to `Jarvis`), and the assistant operates under that identity.
- **Sub-Bots with Scoped Permissions:**
  - Users can create specialized **Sub-Bots** for specific tasks.
  - Each sub-bot only receives access to the **exact data slices** the user explicitly permits.
  - Select the main assistant or a scoped agent from the command center.
- **Hardware & Device Management:**
  - Browser camera and screen previews are available in the Device panel.

---

## Repository Structure

```text
aether/
├── frontend/          # React + TypeScript + Vite + Tailwind + Framer Motion + R3F
├── backend/           # Python + FastAPI + Pydantic + SQLAlchemy + Alembic
├── docs/              # Architecture, Database, API, Security, Deployment, Roadmap
├── infrastructure/    # Easypanel & deployment configs
├── scripts/           # Backup, setup, and maintenance scripts
├── .github/           # GitHub Actions CI workflows
├── docker-compose.yml # Local multi-service orchestration (db, backend, frontend)
├── .env.example       # Environment variable template
└── README.md
```

## Documentation

- [JARVIS-inspired capability map](docs/JARVIS_CAPABILITIES.md)

- [System Architecture](docs/ARCHITECTURE.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [API Conventions](docs/API_CONVENTIONS.md)
- [Security Architecture](docs/SECURITY.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)

## Install with Docker Compose

Start [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) on Windows in Linux container mode. On Linux, use Docker Engine with the [Compose plugin](https://docs.docker.com/compose/install/linux/). From the repository root in PowerShell, create `.env` on the first install.

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace `AETHER_SECRET_KEY` and `POSTGRES_PASSWORD` with unique values. Use a long URL-safe database password so it can be used in the connection URL. Build the containers and wait for PostgreSQL and the API to come up.

```powershell
docker compose up --build -d --wait
```

Open [Aether](http://localhost:3000). For a fresh installation, open the [registration endpoint](http://localhost:3000/docs#/auth/register_api_v1_auth_register_post), choose **Try it out**, and submit your name, email, and a password of at least eight characters. Sign in with that account. PostgreSQL, uploads, and downloaded voice models persist in Docker volumes. A fresh Docker database starts with its own accounts.

Text-to-speech is included in the backend image. To enable local speaker verification, wake detection, and transcription, download the voice models once, then enroll in **Control → Voice control**.

```powershell
docker compose exec backend python -m app.voice.setup
docker compose restart backend
```

Use `docker compose down` to stop the stack and keep your data. For an install on a different local port, set `AETHER_DOCKER_PORT` and `AETHER_DOCKER_FRONTEND_ORIGIN` together before enrolling passkeys. Open the app with the configured origin to use its passkeys.

## Quick Start (Local Development)

### 1. Environment
```bash
cp .env.example .env
```

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

For a direct backend run, configure `backend/.env` using `backend/.env.example`, point it to a running PostgreSQL database, and set up Gemini or a running Ollama instance. Use your existing account, or create an account via `POST /api/v1/auth/register` in the local API docs for a fresh database.

Open the Vite frontend at `http://localhost:5173`. Passkey enrollment and sign-in must use the same frontend origin. Set `AETHER_PASSKEY_ORIGIN` and `AETHER_ALLOWED_ORIGINS` for a separately deployed HTTPS frontend.

For hands-free voice on the local backend, run the following from `backend/` using the backend's virtual environment, then restart the API.

```sh
python -m pip install -e ".[voice]"
python -m app.voice.setup
```
