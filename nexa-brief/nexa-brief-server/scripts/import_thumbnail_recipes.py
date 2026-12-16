"""Import the approved authoring library into the server thumbnail kit."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from shutil import copyfile

SLUGS = """
four-protagonists year-in-focus panoramic-headline global-question two-words
change-of-era imperial-poster moving-symbol leader-and-territory map-chronology
chapter-series year-and-rear-portrait year-and-central-figure diagonal-year imperial-header
campaign-rivals map-and-headline campaign-axis vertical-story central-headline
vertical-battle vertical-duel before-and-after blockade-point face-to-face impossible-price
last-day conqueror-and-map face-and-headline two-eras-one-face
question-and-object mission-and-alarm face-of-the-company disputed-key
""".split()
RECIPE_IDS = {f"miniatura{index}": slug for index, slug in enumerate(SLUGS, 1)}
COLLECTIONS = {
    "nodeatlas": ("node_atlas", "NodeAtlas", None),
    "nodetech": ("node_tech", "NodeTech", "rough"),
    "nodeconomy": ("node_economy", "NodeEconomy", None),
    "contraste": ("contrast", "Contraste", None),
}
KEYS = {
    "acento": "accent", "accion": "action", "adaptacion": "adaptation", "agregar": "add",
    "alinear": "align", "alternativa": "alternative", "alto": "height", "ancho": "width",
    "antes": "before", "anio": "year", "archivo": "archive", "autor": "author",
    "bandoA": "sideA", "bandoB": "sideB", "bisel": "bevel", "bloque": "block",
    "borde": "outline", "buscar": "search", "caja": "box", "campo": "field",
    "canal": "channel", "capas": "layers", "capitulo": "chapter", "categoria": "category",
    "centro": "center", "centroDerecha": "centerRight", "centroIzquierda": "centerLeft",
    "cielo": "sky", "cierre": "finish", "cifra": "figure", "circuito": "circuit",
    "ciudad": "city", "colores": "colors", "comprobarA320px": "checkAt320px",
    "condicion": "condition", "contenido": "content", "consulta": "query",
    "correccion": "correction", "corregir": "correct", "criterio": "criterion",
    "datos": "inputs", "decision": "decision", "degradado": "gradient",
    "dependencias": "dependencies", "derecha": "right", "descartarSi": "rejectIf",
    "descripcion": "description", "despues": "after", "detalles": "details",
    "diseno": "design", "edicion": "edition", "ejemplos": "examples", "emblema": "emblem",
    "encuadre": "framing", "enfasis": "emphasis", "enlace": "link", "epiteto": "epithet",
    "escena": "scene", "espaciado": "spacing", "espejo": "mirror",
    "espejoHorizontal": "mirrorHorizontal", "estilo": "style", "evitarSi": "avoidIf",
    "familia": "family", "filtro": "filter", "fin": "end", "flecha": "arrow",
    "foco": "focus", "fondo": "background", "formato": "format", "franja": "ribbon",
    "fuente": "font", "fusion": "blend", "generacion": "generation", "giro": "rotation",
    "globo": "globe", "gris": "gray", "grosor": "thickness", "guia": "guide",
    "guiones": "dashes", "heredaDe": "extends", "identidad": "identity",
    "imagen": "image", "imagenes": "images", "inicio": "start", "instruccion": "instruction",
    "izquierda": "left", "ladoA": "sideA", "ladoB": "sideB", "letra": "ink",
    "licencia": "license", "linea1": "line1", "linea2": "line2", "lugar": "place",
    "manos": "hands", "manuscrita": "handwritten", "mapa": "map", "marca": "brand",
    "maxCaracteresSugerido": "suggestedMaxCharacters", "maximo": "maximum", "medio": "media",
    "metodo": "method", "minimo": "minimum", "modificar": "override", "monocromo": "monochrome",
    "nexo": "connector", "ninguna": "none", "nombre": "name", "norte": "north", "nota": "note",
    "objeto": "object", "obra": "artwork", "ocultar": "hide", "onda": "waveform",
    "opacidad": "opacity", "opcional": "optional", "orden": "order", "origen": "origin",
    "papel": "paper", "pareja": "pair", "parte": "part", "pasado": "past",
    "paso": "step", "pasos": "stops", "periodo": "period", "permiteGenerar": "allowGeneration",
    "personaje": "character", "pregunta": "question", "presente": "present", "principal": "primary",
    "protagonista": "subject", "punto": "dot", "radio": "radius", "rasgado": "torn",
    "recorte": "clip", "referencia": "reference", "relleno": "fill", "requisito": "requirement",
    "resolucion": "size", "reticula": "grid", "retrato": "portrait", "rotulo": "label",
    "secundario": "secondary", "seleccionPareja": "pairSelection", "sello": "seal",
    "senal": "signal", "serie": "series", "siDetalle": "whenDetail", "siFalla": "onFailure",
    "siMarca": "whenBrand", "siTexto": "whenText", "silueta": "silhouette", "simbolo": "symbol",
    "sitio": "site", "sombra": "shadow", "suavizarBorde": "softEdge", "subtitulo": "subtitle",
    "sujeto": "actor", "superficie": "surface", "sur": "south", "tamanoObjetivoPx": "targetSizePx",
    "tecla": "keycap", "tecnica": "technical", "tema": "topic", "texto": "text", "textos": "texts",
    "tiempo": "time", "tinta": "ink", "tipo": "type", "tipografias": "fonts", "titular": "headline",
    "transparenciaObligatoria": "requiresAlpha", "tratamiento": "treatment", "trazo": "stroke",
    "trayectoria": "trajectory", "usarSi": "useIf", "valor": "value", "vista": "view",
}
SYMBOL_FIELDS = {
    "type", "field", "color", "ink", "emphasis", "align", "background", "whenBrand",
    "whenText", "whenDetail", "brand", "font", "filter", "id", "order", "hide", "dependencies", "pair",
}
SYMBOLS = {**KEYS, **RECIPE_IDS, **{key: value[0] for key, value in COLLECTIONS.items()}}
JS_IDENTIFIERS = {
    **KEYS, "fuentes": "fontFamilies", "tipografias": "fonts", "cargarImagen": "loadImage",
    "ruta": "path", "lista": "promise", "activo": "isActive", "grupo": "group", "clave": "key",
    "validar": "validate", "plantilla": "recipe", "recortar": "clipPolygon", "puntos": "points",
    "foto": "drawPhoto", "capa": "layer", "escala": "scale", "mascara": "mask",
    "escribir": "drawText", "cuerpo": "fontSize", "partes": "segments", "medidas": "metrics",
    "altura": "textHeight", "margen": "margin", "fragmento": "segment", "rasgar": "clipTornEdge",
    "semilla": "seed", "grano": "grain", "tono": "tone", "claro": "light", "letras": "textStyle",
    "proporcion": "ratio", "longitud": "length", "diametro": "diameter", "pico": "peak",
    "amplitud": "amplitude", "cara": "face", "luz": "light", "pintar": "drawLayer",
    "entrada": "overrides", "fotos": "photos", "combinar": "mergeInputs", "resultado": "result",
    "ajuste": "settings", "posicion": "position", "pareja": "pair",
}
TOKEN = re.compile(r"\b[A-Za-z_]\w*\b")


def convert(value, assets, field=""):
    if isinstance(value, dict):
        return {KEYS.get(key, key): convert(item, assets, KEYS.get(key, key)) for key, item in value.items()}
    if isinstance(value, list):
        return [convert(item, assets, "color" if field == "stops" else field) for item in value]
    if isinstance(value, str):
        if value in assets:
            return assets[value]
        if field in {"id", "extends", "identity"}:
            return SYMBOLS.get(value, value)
        if field in SYMBOL_FIELDS:
            if value.startswith("$"):
                return "$" + KEYS.get(value[1:], value[1:])
            return KEYS.get(value, value)
    return value


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_engine(source, kit):
    engine = kit / "engine"
    engine.mkdir(parents=True, exist_ok=True)
    code = (source / "motor.js").read_text(encoding="utf-8")
    draw, tail = code.split("  async function leer(archivo)", 1)
    merge = tail[tail.index("  function combinar("):tail.index("  async function crear(")]
    code = draw + merge + "  window.nodeatlas = { render }\n})()\n"
    code = re.sub(r"/\*.*?\*/\n|^[ \t]*//[^\n]*\n", "", code, flags=re.M | re.S)
    code = code.replace("window.portatil?.imagenes[ruta] ?? ruta", "ruta")
    code = code.replace("const pareja = plantilla.guia?.pareja", "const pareja = plantilla.guia?.pareja")
    code = TOKEN.sub(lambda match: JS_IDENTIFIERS.get(match[0], match[0]), code)
    for spanish, english in {
        "Falta una image": "An image is missing", "No se pudo cargar la image ": "Could not load image ",
        "El ID de la miniatura no coincide": "Thumbnail ID does not match the recipe",
        "Elige logo, text o none en el field brand.": "Brand mode must be logo, text or none.",
        "Revisa el field ": "Invalid field ", "Se necesita un color hexadecimal de seis cifras en ": "Expected a six-digit hex color for ",
        "Usa true o false en details.": "Expected true or false for details.",
        "La mitad ": "The ", " aún usa la image de muestra. Revisa que ambas imágenes cuenten la misma historia antes de exportar.": " side still uses the sample image.",
    }.items():
        code = code.replace(spanish, english)
    code = code.replace("Revisa ", "Invalid ").replace(" del framing ", " framing: ").replace(". Admite valores de ", ". Expected values from ").replace(" + ' a ' + max", " + ' to ' + max")
    (engine / "canvas-renderer.js").write_text("// Thumbnail layers use percentages of the canvas.\n" + code, encoding="utf-8")
    fonts = re.findall(r"@font-face\{[^\n]+\}", (source / "galeria.css").read_text())
    (engine / "fonts.css").write_text("\n".join(fonts).replace("fuentes/", "../assets/fonts/") + "\n")
    for file in (source / "fuentes").iterdir():
        if file.is_file():
            target = kit / "assets/fonts" / file.name
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(file, target)


def import_library(source, kit):
    data = kit / "data"
    assets = {}
    original_assets = {}
    for index, file in enumerate(sorted((source / "imagenes").iterdir()), 1):
        if not file.is_file():
            continue
        relative = f"assets/samples/sample-{index:02d}{file.suffix.lower()}"
        target = kit / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(file, target)
        assets["imagenes/" + file.name] = relative
        original_assets[file.stem] = relative

    credits = [
        {**convert(item, assets), "asset": original_assets[item["id"]]}
        for item in load(source / "data/recursos.json") if item["id"] in original_assets
    ]
    save(data / "credits.json", credits)
    entries = []
    catalog = load(source / "data/catalogo.json")
    for collection, (category_id, name, _) in COLLECTIONS.items():
        identity = convert(load(source / f"data/identidades/{collection}.json"), assets)
        identity["id"] = category_id
        save(data / f"identities/{category_id}.json", identity)
        save(data / f"collections/{category_id}.json", {"id": category_id, "name": name, "allow_shared": True, "option_count": 2})
    for row in catalog["plantillas"]:
        legacy_id = row["id"]
        recipe_id = RECIPE_IDS[legacy_id]
        collection = row["identidad"]
        category_id, _, design_id = COLLECTIONS[collection]
        origin = row.get("origen")
        base_id = RECIPE_IDS[origin["id"]] if origin else recipe_id
        authoring = source / row["carpeta"]
        folder = data / "recipes" / base_id
        if origin:
            variant = convert(load(authoring / "variantes" / f"{collection}.json"), assets)
            variant.update(id=recipe_id, extends=base_id)
            recipe_path = folder / "variants" / category_id / f"{design_id or 'default'}.json"
            save(recipe_path, variant)
        else:
            base = convert(load(authoring / "base.json"), assets)
            base["revision"] = 1
            recipe_path = folder / "base.json"
            save(recipe_path, base)
            save(folder / "guide.json", convert(load(authoring / "guia.json"), assets))
        example = convert(load(source / f"data/ejemplos/{collection}/{legacy_id}.json"), assets)
        sample_path = data / "examples" / category_id / (design_id or "default") / f"{recipe_id}.json"
        save(sample_path, example)
        entries.append({
            "id": recipe_id, "legacy_id": legacy_id, "number": int(legacy_id.removeprefix("miniatura")),
            "base_id": base_id, "category_id": category_id, "design_id": design_id,
            "name": row["nombre"], "family": row["familia"], "description": row["descripcion"],
            "use_if": row["usarSi"], "avoid_if": row["evitarSi"], "format": row["formato"],
            "shared": collection in {"nodeatlas", "contraste"}, "recipe": recipe_path.relative_to(kit).as_posix(),
            "example": sample_path.relative_to(kit).as_posix(),
        })
    save(data / "index.json", {"recipes": entries})
    build_engine(source, kit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--kit", type=Path, default=Path(__file__).resolve().parents[1] / "src/templates/_tools/thumbnail-kit")
    args = parser.parse_args()
    import_library(args.source, args.kit)
