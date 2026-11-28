# Third-Party Software, Models & Dependencies

Every external component, Python package, database, and local AI model used by FlagAtlas is listed below with its pinned version, source, and verified licence.

## 1. Platform & Runtime Dependencies

| Component | Version | Source | Licence (SPDX) | Purpose |
|---|---|---|---|---|
| Flagsmith (OSS) | `2.295.2` | `https://github.com/Flagsmith/flagsmith` / `docker.flagsmith.com/flagsmith/flagsmith:latest` | `BSD-3-Clause` | Self-hosted feature flag platform (strictly read-only sibling checkout in `flagsmith/`) |
| PostgreSQL | `17.2` (Windows local binaries) / `15.5-alpine` (Docker) | `https://www.postgresql.org/` | `PostgreSQL` | Flagsmith relational datastore (local PGDATA isolated in `.runtime/pgdata/`) |
| Ollama Model (`llama3.2:3b`) | `3b-instruct-q4_K_M` | `https://ollama.com/library/llama3.2` | `Llama3.2` | Local instruct LLM (~2.0 GB VRAM) for read-only explanations & suggestions (with deterministic template fallback) |

## 2. Direct Python Dependencies (`requirements.txt`, Python `3.11.9`)

Verified directly from installed `.venv` package metadata (`importlib.metadata`):

| Package | Version | Source (PyPI) | Licence (SPDX) |
|---|---|---|---|
| `fastapi` | `0.165.0` | `https://pypi.org/project/fastapi/0.165.0/` | `MIT` |
| `uvicorn` | `0.54.0` | `https://pypi.org/project/uvicorn/0.54.0/` | `BSD-3-Clause` |
| `httpx` | `0.29.0` | `https://pypi.org/project/httpx/0.29.0/` | `BSD-3-Clause` |
| `pydantic` | `2.14.4` | `https://pypi.org/project/pydantic/2.14.4/` | `MIT` |
| `pydantic-settings` | `2.16.3` | `https://pypi.org/project/pydantic-settings/2.16.3/` | `MIT` |
| `python-dotenv` | `1.2.4` | `https://pypi.org/project/python-dotenv/1.2.4/` | `BSD-3-Clause` |
| `pyyaml` | `6.0.4` | `https://pypi.org/project/PyYAML/6.0.4/` | `MIT` |
| `detect-secrets` | `1.5.0` | `https://pypi.org/project/detect-secrets/1.5.0/` | `Apache-2.0` |
| `rank-bm25` | `0.2.2` | `https://pypi.org/project/rank-bm25/0.2.2/` | `Apache-2.0` |
| `pytest` | `9.2.0` | `https://pypi.org/project/pytest/9.2.0/` | `MIT` |
| `pytest-asyncio` | `1.5.0` | `https://pypi.org/project/pytest-asyncio/1.5.0/` | `Apache-2.0` |
| `jinja2` | `3.1.6` | `https://pypi.org/project/Jinja2/3.1.6/` | `BSD-3-Clause` |
| `python-multipart` | `0.0.34` | `https://pypi.org/project/python-multipart/0.0.34/` | `Apache-2.0` |
| `pyjwt` | `2.15.1` | `https://pypi.org/project/PyJWT/2.15.1/` | `MIT` |
| `bcrypt` | `5.0.0` | `https://pypi.org/project/bcrypt/5.0.0/` | `Apache-2.0` |

## 3. Transitive Python Dependencies Installed in `.venv`

All remaining packages installed by `uv pip install -r requirements.txt` (verified from `.venv` metadata):

| Package | Version | Source (PyPI) | Licence (SPDX) |
|---|---|---|---|
| `annotated-doc` | `0.0.7` | `https://pypi.org/project/annotated-doc/0.0.7/` | `MIT` |
| `annotated-types` | `0.8.0` | `https://pypi.org/project/annotated-types/0.8.0/` | `MIT` |
| `anyio` | `4.16.0` | `https://pypi.org/project/anyio/4.16.0/` | `MIT` |
| `certifi` | `2026.11.20` | `https://pypi.org/project/certifi/2026.11.20/` | `MPL-2.0` |
| `charset-normalizer` | `3.5.3` | `https://pypi.org/project/charset-normalizer/3.5.3/` | `MIT` |
| `click` | `8.5.1` | `https://pypi.org/project/click/8.5.1/` | `BSD-3-Clause` |
| `cloudpickle` | `3.1.3` | `https://pypi.org/project/cloudpickle/3.1.3/` | `BSD-3-Clause` |
| `colorama` | `0.4.6` | `https://pypi.org/project/colorama/0.4.6/` | `BSD-3-Clause` |
| `filelock` | `4.3.1` | `https://pypi.org/project/filelock/4.3.1/` | `MIT` |
| `fsspec` | `2026.9.0` | `https://pypi.org/project/fsspec/2026.9.0/` | `BSD-3-Clause` |
| `h11` | `0.16.0` | `https://pypi.org/project/h11/0.16.0/` | `MIT` |
| `hf-xet` | `1.8.0` | `https://pypi.org/project/hf-xet/1.8.0/` | `Apache-2.0` |
| `httpcore` | `1.0.9` | `https://pypi.org/project/httpcore/1.0.9/` | `BSD-3-Clause` |
| `httpcore2` | `2.16.2` | `https://pypi.org/project/httpcore2/2.16.2/` | `BSD-3-Clause` |
| `httpx2` | `2.16.2` | `https://pypi.org/project/httpx2/2.16.2/` | `BSD-3-Clause` |
| `huggingface-hub` | `2.5.0` | `https://pypi.org/project/huggingface-hub/2.5.0/` | `Apache-2.0` |
| `idna` | `3.20` | `https://pypi.org/project/idna/3.20/` | `BSD-3-Clause` |
| `iniconfig` | `2.3.1` | `https://pypi.org/project/iniconfig/2.3.1/` | `MIT` |
| `joblib` | `1.6.0` | `https://pypi.org/project/joblib/1.6.0/` | `BSD-3-Clause` |
| `markdown-it-py` | `4.3.0` | `https://pypi.org/project/markdown-it-py/4.3.0/` | `MIT` |
| `markupsafe` | `3.0.4` | `https://pypi.org/project/MarkupSafe/3.0.4/` | `BSD-3-Clause` |
| `mdurl` | `0.1.2` | `https://pypi.org/project/mdurl/0.1.2/` | `MIT` |
| `mpmath` | `1.3.0` | `https://pypi.org/project/mpmath/1.3.0/` | `BSD-3-Clause` |
| `narwhals` | `2.29.0` | `https://pypi.org/project/narwhals/2.29.0/` | `MIT` |
| `networkx` | `3.6.1` | `https://pypi.org/project/networkx/3.6.1/` | `BSD-3-Clause` |
| `numpy` | `2.4.6` | `https://pypi.org/project/numpy/2.4.6/` | `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` |
| `opentelemetry-api` | `1.45.2` | `https://pypi.org/project/opentelemetry-api/1.45.2/` | `Apache-2.0` |
| `packaging` | `26.4` | `https://pypi.org/project/packaging/26.4/` | `Apache-2.0 OR BSD-2-Clause` |
| `pluggy` | `1.7.0` | `https://pypi.org/project/pluggy/1.7.0/` | `MIT` |
| `pydantic-core` | `2.50.5` | `https://pypi.org/project/pydantic_core/2.50.5/` | `MIT` |
| `pygments` | `2.21.0` | `https://pypi.org/project/Pygments/2.21.0/` | `BSD-2-Clause` |
| `regex` | `2026.11.25` | `https://pypi.org/project/regex/2026.11.25/` | `Apache-2.0 AND CNRI-Python` |
| `requests` | `2.34.2` | `https://pypi.org/project/requests/2.34.2/` | `Apache-2.0` |
| `rich` | `15.0.0` | `https://pypi.org/project/rich/15.0.0/` | `MIT` |
| `safetensors` | `0.8.0` | `https://pypi.org/project/safetensors/0.8.0/` | `Apache-2.0` |
| `scikit-learn` | `1.9.1` | `https://pypi.org/project/scikit-learn/1.9.1/` | `BSD-3-Clause` |
| `scipy` | `1.17.1` | `https://pypi.org/project/scipy/1.17.1/` | `BSD-3-Clause` |
| `setuptools` | `84.2.1` | `https://pypi.org/project/setuptools/84.2.1/` | `MIT` |
| `shellingham` | `1.5.4` | `https://pypi.org/project/shellingham/1.5.4/` | `ISC` |
| `starlette` | `1.10.0` | `https://pypi.org/project/starlette/1.10.0/` | `BSD-3-Clause` |
| `sympy` | `1.14.0` | `https://pypi.org/project/sympy/1.14.0/` | `BSD-3-Clause` |
| `threadpoolctl` | `3.8.0` | `https://pypi.org/project/threadpoolctl/3.8.0/` | `BSD-3-Clause` |
| `tokenizers` | `0.23.3` | `https://pypi.org/project/tokenizers/0.23.3/` | `Apache-2.0` |
| `torch` | `2.15.0` | `https://pypi.org/project/torch/2.15.0/` | `Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause` |
| `tqdm` | `4.70.1` | `https://pypi.org/project/tqdm/4.70.1/` | `MPL-2.0 AND MIT` |
| `transformers` | `5.24.1` | `https://pypi.org/project/transformers/5.24.1/` | `Apache-2.0` |
| `truststore` | `0.10.5` | `https://pypi.org/project/truststore/0.10.5/` | `MIT` |
| `typer` | `0.29.3` | `https://pypi.org/project/typer/0.29.3/` | `MIT` |
| `typing-extensions` | `4.16.0` | `https://pypi.org/project/typing_extensions/4.16.0/` | `PSF-2.0` |
| `typing-inspection` | `0.4.5` | `https://pypi.org/project/typing-inspection/0.4.5/` | `MIT` |
| `urllib3` | `2.8.0` | `https://pypi.org/project/urllib3/2.8.0/` | `MIT` |

## 4. Frontend & Presentation Dependencies (V6 Upgrade)

| Package / Asset | Version | Source | Licence (SPDX) | Purpose |
|---|---|---|---|---|
| `react` / `react-dom` | `19.3.1` | npm | `MIT` | Core frontend framework |
| `@xyflow/react` | `13.0.3` | npm | `MIT` | Interactive graph canvas (Flow Routes & Attack Surface) |
| `dagre` / `@types/dagre` | `^0.8.5` | npm | `MIT` | Deterministic hierarchical graph layout engine |
| `mermaid` | `^11.4.1` | npm | `MIT` | Bundled client-side dark theme diagram renderer |
| `framer-motion` | `^12.4.7` | npm | `MIT` | Smooth scroll, transitions, and layout animations |
| `cmdk` | `^1.0.4` | npm | `MIT` | Fast, accessible Command Palette (Ctrl/Cmd+K) |
| `three` / `@types/three` | `0.187.0` | npm | `MIT` | WebGL runtime for Constellation and Hero globe |
| `react-force-graph-2d` | `1.29.2` | npm | `MIT` | 2D Constellation canvas force simulation |
| `react-force-graph-3d` | `1.29.2` | npm | `MIT` | 3D Constellation WebGL force graph |
| `three-spritetext` | `^1.9.4` | npm | `MIT` | Crisp camera-facing labels for 3D constellation |
| `recharts` | `3.11.1` | npm | `MIT` | Dashboard telemetry, timeline & incident charts |
| `lucide-react` | `1.81.0` | npm | `ISC` | UI icon symbols |
| `@fontsource/fraunces` | `^5.1.1` | npm | `OFL-1.1` | Self-hosted editorial display serif font |
| `@fontsource-variable/inter` | `^5.1.1` | npm | `OFL-1.1` | Self-hosted clean UI sans font |
| `@fontsource-variable/jetbrains-mono` | `^5.1.2` | npm | `OFL-1.1` | Self-hosted code, hash, & coordinate font |
| 3D Icon Suite | `1.0.0` | `frontend/public/3d-icons/` | `CC0-1.0` | Curated self-hosted illuminated 3D icons (offline) |

