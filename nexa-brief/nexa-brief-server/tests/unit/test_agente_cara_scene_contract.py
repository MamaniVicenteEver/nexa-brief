"""The English internal scene models preserve the existing backend contract."""
from src.core.agente.designs import cara_a_cara


def test_scene_models_keep_legacy_wire_keys_and_english_internal_names():
    scene = {
        "sujetos": [{"id": "one", "titulo": "First", "medio": "photo-one"},
                    {"id": "two", "titulo": "Second", "medio": "photo-two"}],
        "planos": [{"t": index * 5, "modo": "duo", "titular": "Headline",
                    "sujetos": ["one", "two"]} for index in range(12)],
        "apoyos": [{"sujeto": "one", "medio": "photo-one", "at": 3, "dur": 4}],
    }
    model = cara_a_cara._Scenes.model_validate(scene)
    assert model.subjects[0].title == "First"
    assert model.shots[0].mode == "duo"
    assert model.supporting_media[0].duration == 4
    assert cara_a_cara._shape(scene) == model.model_dump(by_alias=True)
    assert cara_a_cara._shape(scene)["sujetos"][0]["medio"] == "photo-one"
    assert cara_a_cara._Escenas is cara_a_cara._Scenes
