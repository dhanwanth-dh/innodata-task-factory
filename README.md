# innodata-task-factory

Automated task factory for the **Innodata AI Hackathon — Track 1: Coding Task Factory**.

Generates Harbor-compatible coding tasks targeting `pallets/click` 8.1.8, validates them with `harbor run`, and writes a `validation_report.json`.

---

## Requirements

- Python 3.11+
- Docker (running, accessible to the current user)
- Git
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/docs/api-key)

---

## Setup

```bash
# 1. Clone this repo
git clone <repo-url>
cd innodata-task-factory

# 2. Create the virtual environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install "harbor==0.25.*" google-genai pytest

# 3. Clone click 8.1.8 into ./repos/click
mkdir -p repos
git clone https://github.com/pallets/click repos/click
cd repos/click && git checkout 8.1.8 && cd ../..

# 4. Set your Gemini API key
export GEMINI_API_KEY="your-key-here"
```

---

## Running the factory

### Generate all 5 tasks and validate

```bash
source .venv/bin/activate
python3 factory.py
```

This will:
1. Use Gemini to generate `instruction.md`, `solution/solve.sh`, and tests for each task
2. Run a 3-try auto-repair loop (apply patch locally → run pytest → ask Gemini to fix on failure)
3. Run `harbor run` with `nop` (expect reward 0.0) and `oracle` (expect reward 1.0) on all 5 tasks
4. Write results to `validation_report.json`

Output lands in `generated_tasks/task-{1..5}/` and `logs/generated/`.

### Quick demo (1 task, no API key needed)

```bash
bash demo.sh
```

Uses the pre-validated task-2 (`click.styled_error`) from `generated_tasks/task-2` and runs both harbor checks.

### Dry-run (all 5 tasks, no API key needed)

```bash
source .venv/bin/activate
python3 dry_run.py
```

Uses hardcoded correct patches to exercise the full pipeline — generation, repair loop, Docker builds, and harbor validation — without calling Gemini.

---

## Project layout

```
.
├── factory.py              # Main factory: Gemini generation + harbor validation
├── dry_run.py              # Full pipeline dry-run with hardcoded patches
├── demo.sh                 # Single-task demo (no API key required)
├── validation_report.json  # Results from the last full run
├── repos/
│   └── click/              # pallets/click at tag 8.1.8
├── tasks/
│   └── sample-task-1/      # Hand-crafted reference task (click.echo_error)
├── generated_tasks/
│   ├── task-1/             # option validation   — click.validate_range()
│   ├── task-2/             # error formatting    — click.styled_error()
│   ├── task-3/             # env var fallback    — click.envvar_default()
│   ├── task-4/             # type coercion       — click.CSV type
│   └── task-5/             # group hooks         — Group.add_before/after_invoke_hook()
└── logs/
    ├── nop/                # harbor logs for sample-task-1 nop runs
    ├── oracle/             # harbor logs for sample-task-1 oracle runs
    └── generated/          # harbor logs for generated tasks
```

Each generated task contains:

```
task-N/
├── task.toml               # Harbor task config (schema 1.4, shared verifier)
├── instruction.md          # Agent-facing task description
├── solution/
│   └── solve.sh            # Oracle solution script
└── tests/
    ├── test.sh             # Verifier entry point (writes reward.txt)
    ├── fail_to_pass.json   # Test IDs that must flip fail→pass
    ├── pass_to_pass.json   # Existing click tests that must stay passing
    ├── test_task_N.py      # New pytest tests for the feature
    ├── Dockerfile          # Verifier image
    ├── pkgs/               # Offline Python wheels (no network in Docker)
    └── click-src/          # Clean click 8.1.8 source (editable install)
```

---

## Environment notes

Docker containers in this environment have no outbound internet access. All Python packages are pre-downloaded as wheels into each task's `environment/pkgs/` and `tests/pkgs/` directories and installed with `--no-index --find-links`. The click source is copied in as `click-src/` and installed with `--no-build-isolation -e`.
