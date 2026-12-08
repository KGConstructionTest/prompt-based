# Run guide

[README](../README.md) · [API](analyze.md) · [Testing](how-to-test.md)

## Requirements

Use Python 3.12. A running Ollama instance with the configured model. Run all commands from `prompt-based/` in the combined workspace, or the repository root if this project is checked out separately.

## Install

PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Bash (Linux/macOS):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Configure and start

Copy [.env.example](../.env.example) only if `.env` does not exist:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Bash equivalent: `test -f .env || cp .env.example .env`.

Edit the model, endpoints, limits, and log paths in `.env`. The application loads this file automatically. Keep Ollama running (start `ollama serve` in a separate terminal if necessary), then run:

```powershell
ollama pull llama3.1:8b
python -m prompt_based
```

If you change the model in `.env`, pull that model instead. The default address is `http://127.0.0.1:5000`.

## Verify

From another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/health
```

Bash equivalent: `curl http://127.0.0.1:5000/health`. Once healthy, send the [README request](../README.md#usage). See the [API](analyze.md) for error codes.

## Pipeline settings

The two generation APIs use these defaults in their configuration and `.env.example` files. Settings in an existing `.env` can override them.

| Setting | Default |
| --- | --- |
| `DEFAULT_PROMPT_NAME` | `prompts/few-shot.txt` |
| `DEFAULT_SYSTEM_PROMPT_NAME` | `system/knowledge_graph.txt` |
| `OLLAMA_API_URL` | `http://localhost:11434` |
| `OLLAMA_MODEL` | `llama3.1:8b` |
| `OLLAMA_SEED` | `42` |
| `OLLAMA_TEMPERATURE` | `0` |
| `OLLAMA_TOP_K` / `OLLAMA_TOP_P` / `OLLAMA_MIN_P` | `1` / `1` / `0` |
| `OLLAMA_NUM_CTX` / `OLLAMA_NUM_PREDICT` | `8192` / `2048` |
| `OLLAMA_TIMEOUT_SECONDS` | `660` seconds per model call |
| `OLLAMA_STOP` | Empty; no stop sequence |

Use a base Ollama URL; the client calls `/api/generate`. The ontology adapter uses the same endpoint for grounding and RDF. The model must return an RDF string as raw Turtle for the RDF stage. RDFLib parses it, rejects an empty graph and serializes the graph as Turtle in the HTTP `rdf` field. JSON wrappers are invalid RDF output.

These two pipelines use RDF retries only, with `max_rdf_attempts` clamped to 1-3. A complete request may include several model calls, so the per-call timeout is not a total analysis budget. See the [prompt guide](prompt.md) for the exact template difference and parser behavior.

Prompt-based requires no Wikidata connection or MCP settings.

## Logs and troubleshooting

Runtime log directories are created automatically. Inspect `logs/analyze_log.jsonl` for request events and `logs/ollama_responses.jsonl` for model responses.

- For HTTP 503, inspect the health response and check the configured dependencies.
- For timeouts, check the service endpoints and adjust the relevant timeout in `.env`.
- For invalid or truncated RDF, inspect the validation error and generation token limit.
- After changing dependencies, reinstall with `python -m pip install -e ".[dev]"`.

After source or prompt changes in Docker, rebuild and recreate the service from the workspace root:

```bash
docker compose up -d --build prompt-based
```


### Total analysis deadline

`OLLAMA_TIMEOUT_SECONDS` is also the total analysis budget (660 seconds by default), including grounding and RDF attempts. Each Ollama request and, in ontology-based, each MCP request uses the smaller of its configured timeout and the remaining analysis time. Budget state is isolated per request. An exhausted budget returns HTTP 504 before starting another model call; three attempts are a maximum, not a guarantee that all fit in the deadline. The default notebook read timeout is 700 seconds.
