import json

import pytest

from prompt_based.domain.rdf_validation import validate_rdf


def test_strict_validation_rejects_predicate_after_comma():
    with pytest.raises(Exception, match="Bad syntax"):
        validate_rdf(
            "@prefix kg: <https://example.org/kg/> .\n"
            "kg:java kg:is kg:language, kg:allows kg:portable_code ."
        )


def test_strict_validation_accepts_objects_then_new_predicate():
    validate_rdf(
        "@prefix kg: <https://example.org/kg/> .\n"
        "kg:java kg:is kg:language, kg:object_oriented_language ; "
        "kg:allows kg:portable_code ."
    )


@pytest.mark.parametrize(
    "rdf",
    [
        "",
        "@prefix kg: <https://example.org/kg/> .",
    ],
)
def test_rejects_empty_graphs(rdf):
    with pytest.raises(ValueError):
        validate_rdf(rdf)


@pytest.mark.parametrize(
    "response",
    [
        "{}",
        "[]",
        "null",
        '{"triples": []}',
        '{"rdf": null}',
        '{"rdf": 1}',
        '{"rdf": []}',
        '{"rdf": "  "}',
        '{"rdf": "x", "extra": true}',
        '```json\n{"rdf": "x"}\n```',
    ],
)
def test_rejects_json_responses(response):
    with pytest.raises(ValueError):
        validate_rdf(response)


@pytest.mark.parametrize("value", ["7,654", "not_a_number"])
def test_rdflib_preserves_syntactically_valid_typed_literals(value):
    turtle = (
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "@prefix wd: <http://www.wikidata.org/entity/> .\n"
        "@prefix kg: <https://example.org/wikidata-description/> .\n"
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
        f'kg:sample kg:measurement "{value}"^^xsd:integer .'
    )
    assert_same_graph(validate_rdf(turtle), turtle)


def test_accepts_valid_typed_numeric_literal():
    turtle = (
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "@prefix wd: <http://www.wikidata.org/entity/> .\n"
        "@prefix kg: <https://example.org/wikidata-description/> .\n"
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
        'kg:sample kg:measurement "7654"^^xsd:integer .'
    )
    validate_rdf(turtle)


def test_serializes_raw_turtle_preserving_escaped_literals():
    raw = '@prefix kg: <urn:kg:> .\nkg:alice kg:says "A \\"quote\\"" .'
    assert_same_graph(validate_rdf("  " + raw + "\n"), "  " + raw + "\n")
    validate_rdf(raw)


def test_accepts_raw_blank_node_subject():
    raw = "[ <urn:kind> <urn:sample> ] <urn:relates> <urn:other> ."
    assert_same_graph(validate_rdf(raw), raw)
    validate_rdf(raw)


def test_serialization_deduplicates_statements_and_preserves_literal_metadata():
    from rdflib import Graph, Literal, URIRef

    raw = (
        "<urn:alice> <urn:knows> <urn:bob> .\n"
        "<urn:alice> <urn:knows> <urn:bob> .\n"
        '<urn:alice> <urn:name> "Alice"@en .'
    )
    serialized = validate_rdf(raw)
    assert serialized != raw
    assert serialized.count("knows") == 1
    graph = Graph().parse(data=serialized, format="turtle")
    assert len(graph) == 2
    assert (URIRef("urn:alice"), URIRef("urn:name"), Literal("Alice", lang="en")) in graph


@pytest.mark.parametrize("response", ['{"rdf":', '{"rdf": "broken}', '"broken JSON'])
def test_rejects_malformed_json_wrappers(response):
    with pytest.raises(ValueError, match="Invalid Turtle"):
        validate_rdf(response)


@pytest.mark.parametrize(
    "response", ["not RDF", "[] trailing", "```turtle\n<urn:s> <urn:p> <urn:o> .\n```"]
)
def test_raw_invalid_text_still_fails_rdf_validation(response):
    with pytest.raises((ValueError, SyntaxError)):
        validate_rdf(response)


def test_valid_raw_turtle_in_json_wrapper_is_rejected():
    raw = "@prefix kg: <urn:kg:> .\nkg:alice kg:knows kg:bob ."
    assert_same_graph(validate_rdf(raw), raw)
    with pytest.raises(ValueError, match="Invalid Turtle"):
        validate_rdf(json.dumps({"rdf": raw}))


def assert_same_graph(actual, expected):
    from rdflib import Graph
    from rdflib.compare import isomorphic

    assert isomorphic(
        Graph().parse(data=actual, format="turtle"), Graph().parse(data=expected, format="turtle")
    )
