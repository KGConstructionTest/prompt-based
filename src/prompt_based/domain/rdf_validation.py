from rdflib import Graph


def validate_rdf(rdf_text: str) -> str:
    """Parse the model's Turtle string and serialize the graph using RDFLib."""
    if not isinstance(rdf_text, str) or not rdf_text.strip():
        raise ValueError("RDF response must be a non-empty Turtle string.")
    try:
        graph = Graph(bind_namespaces="none").parse(data=rdf_text, format="turtle")
    except Exception as exc:  # RDFLib exposes parser-specific exception classes.
        raise ValueError(f"Invalid Turtle: {exc}") from exc
    if not graph:
        raise ValueError("RDF response contains no triples.")
    return graph.serialize(format="turtle")
