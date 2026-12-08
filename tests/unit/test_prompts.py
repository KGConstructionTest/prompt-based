import re
from pathlib import Path

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDFS

from prompt_based.domain.rdf_validation import validate_rdf

REQUIRED_PREFIXES = (
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    "@prefix wd: <http://www.wikidata.org/entity/> .\n"
    "@prefix kg: <https://example.org/wikidata-description/> .\n"
    "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)


@pytest.mark.parametrize(
    ("index", "expected_relationships"),
    [
        (
            0,
            [
                ("nelson_mandela", "participated_in", "presidential_inauguration"),
                ("presidential_inauguration", "took_place_in", "pretoria"),
            ],
        ),
        (
            1,
            [
                ("river", "flows_into", "lake"),
                ("river", "carries", "water"),
            ],
        ),
        (
            2,
            [
                ("radium_discovery", "discovered_by", "marie_curie"),
                ("radium_discovery", "discovered_by", "pierre_curie"),
                ("radium_discovery", "substance", "radium"),
                ("radium_discovery", "took_place_in", "paris"),
            ],
        ),
        (
            3,
            [
                ("workshop", "creates", "furniture"),
                ("workshop", "repairs", "tools"),
                ("workshop", "part_of", "factory"),
            ],
        ),
    ],
)
def test_user_prompt_has_four_valid_examples(index, expected_relationships):
    prompt = Path("prompt/prompts/few-shot.txt").read_text(encoding="utf-8")
    assert "Return Turtle only" in prompt
    assert "Do not wrap the graph in JSON" in prompt
    assert "QID" in prompt
    assert prompt.count("${USER_TEXT}") == 1
    examples = re.findall(r"Example response:\n(.*?)(?=\nExample text:|\nText:)", prompt, re.S)
    assert len(examples) == 4
    turtle = examples[index].strip()
    assert turtle.startswith(REQUIRED_PREFIXES)
    validate_rdf(turtle)
    graph = Graph().parse(data=turtle, format="turtle")
    kg = "https://example.org/wikidata-description/"
    for subject, predicate, obj in expected_relationships:
        assert (URIRef(kg + subject), URIRef(kg + predicate), URIRef(kg + obj)) in graph
    resources = set(graph.subjects()) | {obj for obj in graph.objects() if isinstance(obj, URIRef)}
    for resource in resources:
        assert (resource, RDFS.label, None) in graph


def test_system_prompt_assigns_role_and_requires_turtle():
    prompt = Path("prompt/system/knowledge_graph.txt").read_text(encoding="utf-8")
    assert prompt.startswith("Role: You are a knowledge graph extraction engineer.")
    assert "Return only the Turtle text itself" in prompt
    assert "do not return JSON, a triples array" in prompt
    assert "prefix declaration" in prompt
    for declaration in REQUIRED_PREFIXES.splitlines():
        assert declaration in prompt
