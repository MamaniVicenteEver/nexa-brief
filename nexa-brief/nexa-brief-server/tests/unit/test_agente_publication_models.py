"""English publication models retain the historical backend wire format."""
from src.core.agente import publication, publicacion


def test_publication_model_uses_english_attributes_and_legacy_aliases():
    example = publication.publication_example()
    payload = publication.PublicationInput.model_validate(example)
    assert payload.titles.youtube[0].text == example["titulos"]["youtube"][0]["texto"]
    assert payload.titulos is payload.titles
    assert payload.miniatura.texto_imagen.imagen == "id-de-imagen"
    payload.miniatura.elegida = "A"
    assert payload.thumbnail.chosen == "A"
    wire = payload.model_dump()
    assert "titulos" in wire and "titles" not in wire
    assert wire["miniatura"]["elegida"] == "A"
    assert publicacion is publication

    result = publication.build_package_data(payload, category="node_atlas", segment_starts={"s01": 0},
                                            research=[], licenses=[])
    assert result["thumbnail"]["chosen"] == "text_only"
    assert result["description"]["chapters"][0]["title"] == "Primer tema"
