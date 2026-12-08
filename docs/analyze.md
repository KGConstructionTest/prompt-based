# API

[README](../README.md) · [Run guide](how-to-run.md) · [Prompts](prompt.md)

## GET /health

Returns `200` when Ollama and the configured model are available; otherwise `503`. The body includes `status` and `ollama` with availability details.

## POST /analyze

### Request

Accepts a JSON object. Only `text` is required.

```json
{"text": "Alice knows Bob."}
```

| Field | Description |
| --- | --- |
| `text` | Non-empty source text. Outer whitespace is trimmed. |
| `prompt_name` | Optional template path under `prompt/`; defaults to the setting in `.env`. |
| `system_prompt_name` | Optional system prompt path under `prompt/`; defaults to the setting in `.env`. |
| `max_rdf_attempts` | Optional integer, clamped to 1-3; defaults to 3. |
| `idempotence_key` | Optional log correlation key; generated when omitted. Does not deduplicate requests. |

### Processing and response

Example response structure (`200`); RDFLib controls the Turtle formatting:

```json
{
  "text": "Alice knows Bob.",
  "rdf": "@prefix kg: <https://example.org/wikidata-description/> .\nkg:alice kg:knows kg:bob ."
}
```

Ollama is called at `/api/generate`. The model response must contain an RDF string as raw Turtle. JSON wrappers and JSON triples arrays are invalid model output. RDFLib parses that [response](prompt.md) and serializes the graph as Turtle for the HTTP response's `rdf` string field. Validation checks parsing and nonempty graph content, without additional namespace, relationship or datatype policies. RDFLib may change formatting, prefix order, repeated statements and literal spelling. JSONL logs preserve the original model response separately from the serialized RDF. Invalid output is retried with feedback using the same model.

### Status codes

| Status | Cause |
| --- | --- |
| `200` | Analysis completed. |
| `400` | Invalid request fields or prompt path. |
| `404` | Prompt file not found. |
| `422` | Invalid model output after all attempts; includes `attempts` and `details`. |
| `502` | Ollama request failed or model unavailable. |
| `504` | Ollama request timed out. |

Errors include an `error` message.

## Configuration and logs

Configure the model and log paths in `.env`; see [.env.example](../.env.example).
