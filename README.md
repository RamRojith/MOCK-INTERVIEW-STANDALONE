# Mock Interview — Standalone

A standalone Django project that runs the `mock_interview` app outside the ERP.
It ships with local stub apps (`user_accounts`, `faculty_management`), a local
SQLite database, and a **DUMMY_MODE** that makes every inference seam
(LLM / speech-to-text / text-to-speech / RAG) run fully offline. No Ollama,
Whisper, Kokoro, Piper or Qdrant is required.

## Configuration (`.env`)

Create a `.env` file next to `manage.py` with these development defaults. A real
process environment variable always wins over a value in this file. The secret
key is a development placeholder — replace it before sharing a deployment.

```ini
# Local settings for this machine. Git-ignored; never commit real secrets.
# Read by mock_interview_site/settings.py at startup. A real process env var
# wins over anything here, so `$env:FOO=...` still overrides this file.

# ── Django core ─────────────────────────────────────────────────────────────
MOCK_INTERVIEW_SECRET_KEY=dev-only-insecure-key-change-me-mock-interview-fork
MOCK_INTERVIEW_DEBUG=true
# ALLOWED_HOSTS is hard-coded to ["*"] in this standalone settings module.

# ── Inference mode ──────────────────────────────────────────────────────────
# true = offline stand-ins for LLM/TTS/RAG. STT below is independent.
MOCK_INTERVIEW_DUMMY_MODE=true
# false = real Faster-Whisper (installed). true = canned transcript.
MOCK_INTERVIEW_DUMMY_STT=false
# Left unset on purpose: mock_interview_site/local_settings.py sets real TTS.
# MOCK_INTERVIEW_DUMMY_TTS=false

# ── Ollama (only used when DUMMY_MODE=false) ────────────────────────────────
MOCK_INTERVIEW_OLLAMA_BASE_URL=http://127.0.0.1:11434
# MOCK_INTERVIEW_OLLAMA_MODEL=qwen3:8b
# MOCK_INTERVIEW_OLLAMA_INTERACTIVE_MODEL=qwen3:1.7b
# MOCK_INTERVIEW_OLLAMA_REPORT_MODEL=qwen3:1.7b
# MOCK_INTERVIEW_OLLAMA_TIMEOUT=120
# MOCK_INTERVIEW_OLLAMA_CONTEXT_TOKENS=4096
# MOCK_INTERVIEW_OLLAMA_MAX_OUTPUT_TOKENS=1024
# MOCK_INTERVIEW_OLLAMA_THINK=false
# MOCK_INTERVIEW_LLM_ROUTE_QUESTION=qwen2.5:7b-instruct,llama-3.1:8b,mistral:7b-instruct
# MOCK_INTERVIEW_LLM_ROUTE_INTERACTIVE=qwen2.5:7b-instruct,llama-3.1:8b,mistral:7b-instruct
# MOCK_INTERVIEW_LLM_ROUTE_EVALUATION=qwen2.5:7b-instruct,llama-3.1:8b,mistral:7b-instruct
# MOCK_INTERVIEW_LLM_ROUTE_REPORT=qwen3:8b,qwen2.5:7b-instruct,llama-3.1:8b
# MOCK_INTERVIEW_LLM_ROUTE_DEFAULT=qwen2.5:7b-instruct,llama-3.1:8b

# ── Speech recognition ──────────────────────────────────────────────────────
# Left unset on purpose: local_settings.py picks "small" for this 8 GB
# CPU-only laptop, where large-v3-turbo cannot allocate. Uncomment to override.
# MOCK_INTERVIEW_WHISPER_MODEL=small
# MOCK_INTERVIEW_WHISPER_DEVICE=cpu
# MOCK_INTERVIEW_WHISPER_COMPUTE_TYPE=int8
# MOCK_INTERVIEW_WHISPER_BEAM_SIZE=1
# MOCK_INTERVIEW_WHISPER_REPETITION_PENALTY=1.15
# MOCK_INTERVIEW_WHISPER_NO_REPEAT_NGRAM_SIZE=4

# ── Speech synthesis ────────────────────────────────────────────────────────
# Kokoro model paths come from local_settings.py (%LOCALAPPDATA%\mock-interview
# \models\kokoro) so the models stay outside OneDrive. Override if you move them.
# MOCK_INTERVIEW_KOKORO_ONNX_MODEL=
# MOCK_INTERVIEW_KOKORO_ONNX_VOICES=
# MOCK_INTERVIEW_KOKORO_VOICE=af_heart
# MOCK_INTERVIEW_TTS_BACKEND=auto
# MOCK_INTERVIEW_TTS_SPEED=0.95
# MOCK_INTERVIEW_TTS_CACHE_ENABLED=true
# MOCK_INTERVIEW_TTS_CACHE_DIR=tts_cache
# MOCK_INTERVIEW_PIPER_VOICE_MODEL=

# ── RAG (only used when DUMMY_MODE=false) ───────────────────────────────────
# RAG_QDRANT_URL=http://127.0.0.1:6333
# RAG_QDRANT_COLLECTION=mock_interview_documents
# RAG_EMBEDDING_MODEL=BAAI/bge-m3
# RAG_EMBEDDING_DIMENSION=1024
# RAG_CHUNK_SIZE=512
# RAG_CHUNK_OVERLAP=64
# RAG_TOP_K_CHUNKS=5
# RAG_MAX_DOCUMENT_BYTES=52428800

# ── Pipeline, worker, limits ────────────────────────────────────────────────
# MOCK_INTERVIEW_ALLOW_DETERMINISTIC_FALLBACK=true
# MOCK_INTERVIEW_FAST_INTERVIEW_PIPELINE=true
# MOCK_INTERVIEW_LATENCY_LOG=true
# MOCK_INTERVIEW_INTERVIEW_WORKER_AUTO_START=true
# MOCK_INTERVIEW_INTERVIEW_WORKER_INTERVAL=2.0
# MOCK_INTERVIEW_INTERVIEW_EVAL_STALE_SECONDS=600
# MOCK_INTERVIEW_INTERVIEW_EVAL_MAX_ATTEMPTS=3
# MOCK_INTERVIEW_MAX_RESUME_BYTES=5242880
# MOCK_INTERVIEW_MAX_ANSWER_AUDIO_BYTES=26214400
```

## Quick start

```powershell
cd standalone
python manage.py migrate
python manage.py seed_dummy_data
python manage.py runserver
```

Open http://127.0.0.1:8000/ and log in at `/login/`.

### Demo logins (password: `demo@1234`)

| Role      | Employee ID | Name                 |
|-----------|-------------|----------------------|
| Superuser | `9999`      | System Admin         |
| Student   | `1001`      | Arjun Kumar          |
| Student   | `1002`      | Divya Sharma         |
| Faculty   | `2001`      | Prof. Meena R        |
| HOD       | `3001`      | Dr. Suresh Kumar     |
| Mentor    | `4001`      | Prof. Anil Varghese  |

## What the seed creates
- departments, roles, faculty profiles and a student roster
- a parsed resume + a generated ATS resume check (PDF + DOCX)
- a faculty teaching document with chunks (RAG source)
- a faculty-created interview with a student assignment
- two completed interviews with per-question evaluations, reports and PDFs

## DUMMY_MODE
`MOCK_INTERVIEW['DUMMY_MODE']` defaults to `True` (env `MOCK_INTERVIEW_DUMMY_MODE`).
When enabled:

* `ai/ollama_client.chat_json` serves resume normalization from a canned profile
  and raises `LocalModelError` for everything else, which activates the app's
  built-in deterministic fallbacks.
* `speech/stt.py` returns a canned transcript and never loads Whisper. This
  branch can be controlled on its own with `MOCK_INTERVIEW['DUMMY_STT']`
  (env `MOCK_INTERVIEW_DUMMY_STT`): it is off automatically as soon as
  `faster_whisper` is installed, and can be forced on for fully offline runs.
* `speech/tts.py` writes a short silent WAV instead of calling Kokoro/Piper.
  TTS can be switched independently with `MOCK_INTERVIEW['DUMMY_TTS']`
  (env `MOCK_INTERVIEW_DUMMY_TTS`), which defaults to `DUMMY_MODE`. Dummy
  audio is always reported as **not ready** by the device check; the room
  keeps recording locked when the question cannot be spoken.
* `rag/embeddings.py` + `rag/vectorstore.py` use deterministic pseudo-embeddings
  and an in-memory vector store.

Set `MOCK_INTERVIEW_DUMMY_MODE=false` to use the real local models/services.

## Real speech recognition (Faster-Whisper)

Installing the engine is enough to switch STT to real transcription; the LLM
and TTS stand-ins keep working:

```powershell
python -m pip install faster-whisper
```

The model is downloaded from Hugging Face on first use. The default is
`large-v3-turbo`. On CPU-only machines `small` is a good trade-off between
accuracy and speed:

```powershell
$env:MOCK_INTERVIEW_WHISPER_MODEL = "small"
```

To check setup, open the device-check page after starting an interview. It
synthesizes a real test sentence, rejects silent/short/malformed WAVs, and
reports speech synthesis and browser playback as separate checks. To force the
canned transcript again (offline demos or CI), set `MOCK_INTERVIEW_DUMMY_STT=true`.

## Real interviewer voice (Kokoro ONNX)

The real TTS path uses the open-source `kokoro-onnx` package and local model
files. It does not call a cloud service and does not require Piper or PyTorch:

```powershell
python -m pip install kokoro-onnx soundfile
```

Download both files from the Kokoro ONNX releases and keep them together:

| File | Approximate size |
|------|------------------|
| `kokoro-v1.0.onnx` | 326 MB |
| `voices-v1.0.bin` | 28 MB |

By default the app looks in
`mock_interview/model_data/kokoro/`. To keep the models outside the repository
(or outside a synced OneDrive folder), point the settings at them:

```powershell
$env:MOCK_INTERVIEW_KOKORO_ONNX_MODEL = "C:\path\to\kokoro-v1.0.onnx"
$env:MOCK_INTERVIEW_KOKORO_ONNX_VOICES = "C:\path\to\voices-v1.0.bin"
$env:MOCK_INTERVIEW_DUMMY_TTS = "false"
```

Useful optional settings:

* `MOCK_INTERVIEW_TTS_BACKEND=kokoro_onnx` forces the ONNX backend. The default
  `auto` prefers the PyTorch `kokoro` package when installed, then ONNX, then
  Piper.
* `MOCK_INTERVIEW_KOKORO_VOICE=af_heart` selects the voice; the interview can
  also store its own `interviewer_voice`.
* `MOCK_INTERVIEW_TTS_SPEED=0.95` controls speaking rate.
* `MOCK_INTERVIEW_TTS_CACHE_ENABLED=true` (default) caches synthesized WAVs in
  `media/tts_cache/`; `MOCK_INTERVIEW_TTS_CACHE_DIR` changes the location.

The first synthesis in a new process is much slower than steady state: loading
the ONNX model takes a few seconds and the first inference is slower than later
ones. The background interview worker warms the engine at startup, and all
synthesis is serialized so the warm-up and a room request cannot race.

The device check separates **speech synthesis** from **browser playback**. It
synthesizes a real probe sentence and only reports the voice as ready if the
result is valid, non-silent PCM. The room follows
`GENERATING_QUESTION → SYNTHESIZING_AUDIO → PLAYING_QUESTION → READY_TO_ANSWER`;
recording stays locked until the browser has actually played the question. If
synthesis, autoplay or playback fails, the failure and a "Retry question audio"
button remain visible instead of silently falling back to text-only.

## Common commands

```
python manage.py migrate
python manage.py seed_dummy_data
python manage.py runserver
python manage.py run_interview_worker        # optional background worker
python manage.py run_mock_interview_benchmark
```

## Running the tests

The app's unit tests use a dedicated settings module (in-memory SQLite,
synchronous pipeline) and pass fully under DUMMY_MODE:

```
python manage.py test mock_interview --settings=mock_interview.tests.settings
```
