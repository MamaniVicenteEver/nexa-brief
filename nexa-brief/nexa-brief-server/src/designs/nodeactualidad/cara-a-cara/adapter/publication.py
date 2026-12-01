"""Publication data supplied together with the script."""

import json
from src.core.agente.flow import clean
from src.core.explainer import cara_a_cara_production as cc


def apply_publication(root, publication, sources):
    data = {key: clean(str(publication.get(key, "")), key, max_len=500) for key in cc.PUBLICATION_LIMITS}
    data["sources"] = sources
    (root / "publish.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
