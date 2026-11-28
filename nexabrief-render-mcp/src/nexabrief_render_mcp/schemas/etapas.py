from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Texto = Annotated[str, Field(max_length=2500)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fuente(_Strict):
    titulo: str = Field(min_length=3, max_length=200)
    url: str = Field(min_length=8, max_length=500, description="Enlace http o https a la fuente.")
    fecha: str = Field("", max_length=20, description="Fecha de la fuente, por ejemplo 2024-05-01.")


class Segmento(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,29}$", description="Id corto del segmento, unico.")
    text: str = Field(min_length=20, max_length=2500, description="Texto hablado, tal como lo piden las instrucciones del diseno.")
    act: str | None = Field(None, min_length=2, max_length=30, description="Acto de la narrativa, solo si el diseno lo pide.")
    tone: str | None = Field(None, min_length=2, max_length=80, description="Tono exacto indicado para el acto, solo si el diseno lo pide.")
    intensity: float | None = Field(None, ge=0, le=1, description="Solo si el diseno lo pide.")
    on_screen_question: str | None = Field(None, max_length=120, description="Solo en el acto que lo pide.")


class Publicacion(_Strict):
    youtube_title: str = Field(min_length=3, max_length=100)
    youtube_description: str = Field(min_length=3, max_length=400)
    instagram_title: str = Field(min_length=3, max_length=100)
    instagram_description: str = Field(min_length=3, max_length=280)
    facebook_title: str = Field(min_length=3, max_length=100)
    facebook_description: str = Field(min_length=3, max_length=280)
    tiktok_caption: str = Field(min_length=3, max_length=100)


class Imagen(_Strict):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$", description="Id corto de la imagen.")
    url: str = Field(min_length=8, max_length=800, description="Direccion directa de la imagen (JPG, PNG o WEBP).")
    muestra: str = Field(min_length=5, max_length=300, description="Que muestra realmente la imagen.")
    licencia: str = Field(min_length=2, max_length=300)
    credito: str = Field(min_length=2, max_length=300)


class Clip(_Strict):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$", description="Id corto del clip.")
    url: str = Field(min_length=8, max_length=800, description="Dirección directa del clip MP4.")
    muestra: str = Field(min_length=5, max_length=300, description="Qué muestra realmente el clip.")
    licencia: str = Field(min_length=2, max_length=300)
    credito: str = Field(min_length=2, max_length=300)


# ── publicación final (paquete v2 del noticiero) ────────────────────────────

Opcion = Literal["A", "B", "C"]


class TituloYouTube(_Strict):
    opcion: Opcion
    texto: str = Field(min_length=3, max_length=100, description="Título de YouTube, máximo 60 caracteres.")
    estrategia: int = Field(ge=1, le=99, description="Número del gancho de la lista `ganchos` del contexto.")
    emocion: str = Field(min_length=2, max_length=40, description="La emoción que corresponde al gancho elegido.")


class FacebookCopy(_Strict):
    titulo: str = Field(min_length=3, max_length=100)
    primera_linea: str = Field(min_length=3, max_length=300, description="Máximo 125 caracteres.")


class TikTokCopy(_Strict):
    texto: str = Field(min_length=3, max_length=200, description="Máximo 150 caracteres.")


class TitulosFinal(_Strict):
    youtube: list[TituloYouTube] = Field(min_length=1, max_length=3)
    elegido: Opcion = "A"
    facebook: FacebookCopy
    tiktok: TikTokCopy


class MiniaturaTexto(_Strict):
    lineas: list[str] = Field(min_length=2, max_length=3, description="Renglones del titular; 5 a 9 palabras en total.")
    resaltado: str = Field(default="", description="Palabra en acento; entera dentro de un renglón.")
    pareja: Opcion = "B"


class RevisionImagen(_Strict):
    imagen: str = Field(description="Id de un medio de la lista del contexto.")
    veredicto: Literal["elegida", "descartada"] = "elegida"
    razon: str = Field(min_length=3, max_length=300)


class MiniaturaImagen(_Strict):
    texto: str = Field(min_length=2, max_length=120, description="2 a 5 palabras.")
    imagen: str = Field(description="Id de un medio de la lista del contexto, con crédito.")
    lado: Literal["left", "right"] = "right"
    composicion: str = Field(min_length=5, max_length=300)
    pareja: Opcion = "A"
    revision: list[RevisionImagen] = Field(default_factory=list)


class MiniaturaTabloide(_Strict):
    texto: str = Field(min_length=2, max_length=120, description="Máximo 6 palabras.")
    imagen: str | None = Field(default=None, description="Id de un medio de la lista del contexto.")
    acento: str = ""
    cifra: str = Field(default="", description="Cifra con dígitos y leyenda, dato del guion.")
    paleta: Literal["brand", "alert"] = "brand"
    modo: Literal["impact", "split"] = "impact"
    marca: bool = False
    foco: list[float] | None = Field(default=None, description="[x, y, r] normalizados sobre la foto visible.")
    pareja: Opcion = "A"
    lado: Literal["left", "right"] = "right"
    revision: list[RevisionImagen] = Field(default_factory=list)


class MiniaturasFinal(_Strict):
    elegida: Opcion = Field(description="A = texto; B = texto e imagen; C = tabloide.")
    texto: MiniaturaTexto
    texto_imagen: MiniaturaImagen
    tabloide: MiniaturaTabloide | None = None


class CapituloFinal(_Strict):
    segmento: str = Field(pattern=r"^s\d{2,3}$", description="Id de un segmento del contexto (s01, s02…).")
    titulo: str = Field(min_length=3, max_length=80)


class DescripcionFinal(_Strict):
    gancho: str = Field(min_length=10, max_length=600)
    contexto: str = Field(min_length=10, max_length=1500)
    reflexion: str = Field(min_length=10, max_length=600)
    pregunta: str = Field(min_length=5, max_length=200)
    capitulos: list[CapituloFinal] = Field(min_length=1, max_length=20, description="Un capítulo por tema; el primero es s01.")
    agradecimiento: str | None = None
    agradecimiento_tema: str = ""


class EtiquetasFinal(_Strict):
    youtube: list[str] = Field(min_length=1, max_length=20)
    hashtags_youtube: list[str] = Field(min_length=1, max_length=5)
    tiktok: list[str] = Field(min_length=1, max_length=6)
    facebook: list[str] = Field(min_length=1, max_length=4)


class PublicacionFinal(_Strict):
    titulos: TitulosFinal
    miniatura: MiniaturasFinal
    descripcion: DescripcionFinal
    etiquetas: EtiquetasFinal
    comentario_fijado: str = Field(min_length=10, max_length=600)
