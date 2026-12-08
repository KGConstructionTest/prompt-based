# Prompts and RDF processing

[README](../README.md) | [API](analyze.md) | [Testing](how-to-test.md)

## Templates

| Setting | Default path under `prompt/` |
| --- | --- |
| `DEFAULT_SYSTEM_PROMPT_NAME` | `system/knowledge_graph.txt` |
| `DEFAULT_PROMPT_NAME` | `prompts/few-shot.txt` |
| RDF retry template | `prompts/retry.txt` |

The [system prompt](../prompt/system/knowledge_graph.txt) and [few-shot template](../prompt/prompts/few-shot.txt) define extraction. The service substitutes the complete source into `${USER_TEXT}` once, preserving placeholder-like text in the input. The four examples cover Mandela's inauguration, a river flowing into a lake, the discovery of radium, and a workshop with coordinated actions and a part relationship. They illustrate extraction and format; they are not facts to add to the input graph.

Prompt-based makes no Wikidata requests. It generates directly from the system prompt, examples and source text, using descriptive `kg:` resources for uncertain identities.

## Comparison with ontology-based

Both projects share the system prompt, examples, remaining task instructions, retry template and default LLM settings. The ontology few-shot template adds exactly this one sentence:

> Use Wikidata MCP during grounding to resolve entities before generating the RDF graph.

Ontology additionally performs MCP grounding and supplies the retrieved results as separate evidence. The combined-workspace regression check verifies this exact prompt difference and matching default paths.

## RDF output and validation

The RDF generation stage uses Ollama's `/api/generate`, with `model`, `system`, `prompt`, `options` and `stream=false`. No `format`, JSON Schema or grammar is sent for RDF generation.

The model returns the RDF string itself as raw Turtle. RDFLib parses it, the service rejects an empty graph, and RDFLib serializes the graph with `graph.serialize(format="turtle")`. The HTTP API places that serialized string in its `rdf` field.

Validation has no additional namespace, relationship, datatype or QID-provenance policy. A label-only graph is accepted. RDFLib datatype warnings alone do not trigger a retry. Prefix names and order, labels, explicit triples and source-supported facts are prompt instructions, rather than extra parser checks. A used prefix must still be declared for Turtle to parse.

Serialization may reorder prefixes and statements, use Turtle abbreviations, remove duplicate statements and normalize literal values. The serialized HTTP value need not match the model text byte for byte. JSON envelopes, JSON-quoted RDF strings, triples arrays and Markdown fences are not extracted or repaired; they fail Turtle parsing.

## RDF retries

There are up to three RDF attempts, including the initial response. `max_rdf_attempts` can lower that limit and is clamped to 1-3. With three attempts, the second uses the original task, complete latest response and parser error through `prompts/retry.txt`; the final attempt regenerates from the original task through `prompts/regenerate.txt`, excluding invalid drafts and parser excerpts to reduce copying. With a two-attempt budget, the second attempt is regeneration. Both strategies preserve the source, system prompt, model parameters and completed MCP evidence. Raw failures and errors remain in the logs. No additional attempt is introduced.

Focused diagnostics can identify parser lines, missing objects, unbound prefixes, incomplete statements, bare numeric datatype suffixes, prose, extra tokens, four-resource statements and repeated complete statements. Four-resource feedback identifies the actual lines and explains why renaming a predicate does not remove an extra term. They provide feedback without modifying the graph. The retry builder is RDF-only; it has no NED correction mode or diagnostics for the removed datatype-lexical validator. Both projects use the same [retry template](../prompt/prompts/retry.txt).

## Loading and changes

Prompt files are loaded per request. Restart the API after Python changes. Docker images contain copies of the source and prompts, so rebuild and recreate a running service after either changes. Historical logs retain the prompts used at the time; `system_prompt_sha256` identifies the actual system text sent.

## Implementation and logs

[KnowledgeGraphService](../src/prompt_based/application/services.py) calls [OllamaClient.generate](../src/prompt_based/infrastructure/ollama_client.py). [validate_rdf](../src/prompt_based/domain/rdf_validation.py) parses and serializes the result with RDFLib.

`logs/analyze_log.jsonl` records `llm_rdf_request`, `rdf_validated`, `rdf_validation_failed` and request lifecycle events. `logs/ollama_responses.jsonl` records `llm_rdf_response`: the original generation payload is retained separately from the serialized `rdf` value. Correlation uses `idempotence_key`; it does not deduplicate requests.

Missing-object feedback explains that extending a predicate name still leaves a two-term statement, gives a generic invalid/valid three-term example, and asks the model to check every statement. Both base prompts demonstrate coordinated actions with separate object terms. Corrections are generated by the model; the application never invents an object or repairs Turtle before RDFLib parsing.

The shared few-shot prompt also demonstrates coordinated actions (a workshop creates furniture while repairing tools) as two complete triples. Retry diagnostics list each detected two-term resource statement with its actual subject, predicate and `object=MISSING`, including statements after the first parser error. The final retry instruction asks for re-extraction from the original source rather than copying the invalid draft. These diagnostics do not supply or invent object values.

For excess resource terms, retry diagnostics enumerate every actual term and report the count instead of just quoting the line. The shared prompt models linking-verb relation phrases with one property (for example, `kg:part_of`). Corrections must rebuild the relation from source, rather than rename an extra term or remove its final object. This applies to arbitrary source texts; there are no entity-specific rewrite rules.

The shared instructions no longer recommend a generic `kg:is` property for relation phrases. A linking verb belongs to the phrase represented by a single source-derived property. This is a generation instruction; RDFLib validation still accepts any syntactically valid RDF predicate. The corrective retry preserves the complete invalid draft and parser error as correction context and ends with the original task. The final regeneration prompt contains only fresh extraction instructions and the original task; invalid drafts remain in logs.

Excess-term diagnostics recognize quoted literals with language tags or datatype suffixes as single RDF objects, so they also identify an extra resource immediately before a literal. RDF-type prefix errors explain the standard `a` keyword or its RDF namespace declaration. An intransitive activity may use a source-derived literal rather than an invented recipient. These are correction instructions, not local graph rewrites or additional validation policies.
