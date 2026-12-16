# 🚀 LinkedIn SSI Booster — Quickstart Cheatsheet

> **Recommended launcher:** use `bash run.sh` for Docker workflows. It detects
> NVIDIA, AMD Vulkan, or Intel GPU support, applies the correct Compose override, exports
> audio runtime variables, and falls back to CPU when needed.

## 1. First-time setup

For native Ubuntu with AMD Radeon, follow the complete
[AMD Linux quickstart](docs/amd-linux-quickstart.md) first: install Docker and
Vulkan, configure your private files and database password, build the images,
initialize the models, and verify GPU offloading. Use the `core` profile on
AMD-only hosts; `full` requires NVIDIA for FLUX.

For Windows with an NVIDIA GPU, follow the steps below. For other hardware,
see the [Docker deployment guide](docs/docker-deployment.md) and
[setup guide](docs/setup.md). Docker users do not need a local Python venv.
Do not overwrite existing `.env`, persona, or calendar files when updating.

### Windows WSL 2 NVIDIA first install

These steps suit a laptop with 32 GB RAM and a 6 GB NVIDIA GPU, such as an
RTX 4050. They are a starting point, not a guarantee of full GPU offload or
speed. The `core` profile supports text generation and Rei previews; the `full`
profile adds FLUX image generation, for which the project recommends an NVIDIA
GPU with at least 12 GB VRAM.

1. Install [WSL 2 and Ubuntu](https://learn.microsoft.com/en-us/windows/wsl/install),
   [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/),
   Git, and an up-to-date NVIDIA Windows driver with WSL support. Enable the
   Docker Desktop WSL 2 engine and integration for the Ubuntu distribution;
   see [Docker's WSL guide](https://docs.docker.com/desktop/features/wsl/).
   Start Docker Desktop. Run the remaining commands in the **Ubuntu WSL
   terminal**, not PowerShell. A restart may be needed after installation.
2. Verify `docker version`, `docker compose version`, `docker info`, and
   `nvidia-smi` work in that terminal. NVIDIA GPU access also needs Docker
   Desktop's [GPU prerequisites](https://docs.docker.com/desktop/features/gpu/).
   Online, cache the CUDA probe image that `run.sh` requires:

   ```bash
   docker pull nvidia/cuda:12.4.1-base-ubuntu22.04
   docker run --pull=never --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
   ```

   Confirm the container lists the NVIDIA GPU. Fix driver or Docker passthrough
   failures before proceeding; the launcher can otherwise choose CPU or
   another backend. The probe and `docker info` must both succeed.
3. Clone the repository into the WSL filesystem, then create private files
   **without replacing existing ones**:

   ```bash
   git clone https://github.com/samjd-zz/linkedin_ssi_booster.git
   cd linkedin_ssi_booster
   cp -n .env.example .env
   cp -n data/avatar/persona_graph.example.json data/avatar/persona_graph.json
   cp -n data/avatar/domain_knowledge.example.json data/avatar/domain_knowledge.json
   cp -n data/avatar/narrative_memory.example.json data/avatar/narrative_memory.json
   cp -n content_calendar.example.py content_calendar.py
   ```

   If the destination already exists, use the existing checkout rather than
   cloning over it. In `.env`, privately set a unique, strong **alphanumeric**
   `POSTGRES_PASSWORD`. PostgreSQL starts even with `DATABASE_ENABLED=false`;
   its port is published on host interfaces, so review firewall exposure.
   The password is initialized on first database-volume creation; changing
   `.env` alone does not update an existing database password.

   For this GPU, start with `OLLAMA_MODEL=qwen2.5:7b`,
   `OLLAMA_MODEL_FALLBACK=qwen2.5:3b`, and `OLLAMA_NUM_CTX=8192`. The smaller
   fallback may be less capable. The context window must fit both the prompt
   and generated text. More context uses more memory; increase it if prompts
   are truncated and resources permit. Model weights plus context and runtime
   overhead may exceed 6 GB, resulting in partial CPU offload. NVIDIA shared
   GPU memory borrows system RAM; it is not extra
   dedicated VRAM and should not be assumed to provide full-GPU performance.
   Docker overrides `OLLAMA_BASE_URL` for the app. A Buffer key is needed
   for live Buffer operations, not the previews below.

   Edit the persona graph and calendar with the new user's own facts and
   topics; review the shipped `domain_knowledge_*.json` packs, which are
   automatically loaded. For multiple users sharing an installation, use the
   [multi-client runbook](docs/multi-client-runbook.md) to isolate their data.
   Never paste secrets or private persona files into logs, issues, or chat.
4. Build and initialize from the repository root. The first run downloads
   images, language models, both configured Ollama models, and an Argos model:

   ```bash
   bash run.sh --profile core config --quiet
   bash run.sh --profile core build app argos-init
   bash run.sh --profile core up -d ollama postgres
   bash run.sh --profile core run --rm ollama-init
   bash run.sh --profile core exec ollama ollama list
   bash run.sh --profile core run --rm app python main.py --help
   ```

   Confirm `run.sh` reports **NVIDIA GPU detected**, the initializer succeeds,
   and `ollama list` contains both configured models. The app does not wait
   for `ollama-init`; do not generate until the models are available. Argos
   initialization is required by the app and runs on its first start.
   If the model list is wrong or initialization fails, inspect the error and
   retry; do not assume a cached-model message alone proves availability.
5. Test without publishing or submitting:

   ```bash
   bash run.sh --profile core run --rm app python main.py --schedule --week 1 --dry-run
   bash run.sh --profile core run --rm app python main.py --rei-generate --rei-preview --rei-theme "a new beginning"
   ```

   Rei preview does not save or submit the song. While a model is loaded,
   inspect GPU offload with `bash run.sh --profile core exec ollama ollama ps`
   and `nvidia-smi`; run these during generation or shortly afterward, before
   the model unloads. A CPU/GPU split is possible. If NVIDIA detection fails,
   check the probe above and that `docker info` exposes an NVIDIA runtime;
   `/dev/dxg` detection alone does not prove NVIDIA CUDA was selected.

**For the installation agent:** preserve existing configurations and data,
ask before changing system settings or installing prerequisites, and never
request passwords in chat. Do not schedule posts, call live Buffer operations,
submit songs, or delete Docker volumes as part of setup. Report which checks
actually passed on the new machine and any remaining blockers.

## 2. Generate & Schedule Posts

- **Preview week 1 posts (no Buffer calls):**

  ```bash
  bash run.sh --profile core run --rm app python main.py --schedule --week 1 --dry-run
  ```

- **Schedule week 1 posts to Buffer (LinkedIn):**

  ```bash
  bash run.sh --profile core run --rm app python main.py --schedule --week 1
  ```

- **Schedule to all channels:**

  ```bash
  bash run.sh --profile core run --rm app python main.py --schedule --week 1 --channel all
  ```

## 3. Console Mode — Persona Chat & Tuning

- **Chat with your persona (no Buffer calls):**

  ```bash
  bash run.sh --profile core run --rm -it app python main.py --console
  ```

  - Test how well the system knows your background, projects, and skills.
  - Try factual questions ("What projects did I do with Neo4j?"), career queries, or ask for advice.
  - Use this mode to tune your persona graph and see how changes affect grounding.
  - Console mode never writes to Buffer or posts anything — it's safe for experimentation.
  - Use `/help` to see the full command list, including `/verify`, `/avatar-explain`, `/dot-report`, `/graph-stats`, `/katzilla`, `/rei`, `/rei-toei`, and `/art`.
  - `/art` renders FLUX art from the most recent AI reply in the current console session; you can add an optional topic hint to narrow the visual prompt.

## 4. Curate AI News

- **Preview curation (no Buffer calls):**

  ```bash
  bash run.sh --profile core run --rm app python main.py --curate --dry-run
  ```

- **Push curated ideas to Buffer (review before publishing):**

  ```bash
  bash run.sh --profile core run --rm app python main.py --curate
  ```

- **Schedule curated posts directly:**

  ```bash
  bash run.sh --profile core run --rm app python main.py --curate --type post --channel linkedin
  ```

  - With the default balanced confidence policy, low-confidence output is routed to Buffer Ideas for review while medium and high confidence output can post directly.
  - `--type post` requests direct posting, but the confidence policy can still downgrade low-confidence content to Ideas or block it entirely.

## 5. Learning & Explainability

- **Reconcile published posts (improves future curation ranking):**

  ```bash
  bash run.sh --profile core run --rm app python main.py --reconcile
  ```

- **Show grounding facts after each post:**

  ```bash
  bash run.sh --profile core run --rm app python main.py --curate --avatar-explain
  ```

- **Print learning report from moderation events:**

  ```bash
  bash run.sh --profile core run --rm app python main.py --avatar-learn-report
  ```

## 6. SSI Tracking

- **Record today's SSI scores:**

  ```bash
  bash run.sh --profile core run --rm app python main.py --save-ssi 10.49 9.69 11.0 12.15
  ```

- **Print SSI report:**

  ```bash
  bash run.sh --profile core run --rm app python main.py --report
  ```

## 7. Test Everything

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

Verified Intel WSL2 laptop Rei Toei preview:

```bash
bash run.sh --profile core build app
bash run.sh --profile core run --rm app \
  python main.py --rei-generate --rei-preview \
  --rei-theme "intel laptop gpu activated"
```

---

**Pro tips:**

- Edit your persona in `data/avatar/persona_graph.json` for best results.
- Tweak keywords/feeds in `.env` (`CURATOR_KEYWORDS`, `CURATOR_RSS_FEEDS`).
- All generation is local — no cloud AI keys required.
- All learning data is stored locally and gitignored.
