"""Only entry point to the private server: route allowlist and a dedicated credential."""
from __future__ import annotations

import re
from typing import Literal, get_args

import httpx

from ..config import Settings
from ..security.error_mask import ApiError

_JOB_ID = r"[A-Za-z0-9_-]{1,128}"
_COMPONENT_TYPE = r"[a-z][a-z0-9_.-]{1,79}"
_DESIGN_CONTEXT_PATH = re.compile(r"^/design-context/(?:vida-en-escena|promo-silhouette|sovereign-reel|frontline-briefing)/(?:stages/(?:research|script|media|scenes|publication)|components(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,127})?)$")
_DESIGN_CONTEXT_PAGE = re.compile(r"^/design-context/(?:vida-en-escena|promo-silhouette|sovereign-reel|frontline-briefing)/components$")
_GET_JOB_PATH = re.compile(
    rf"^/jobs/{_JOB_ID}(?:/(?:instrucciones|resultado|avance|catalogo-piezas(?:/{_COMPONENT_TYPE})?"
    rf"|thumbnail-recipes(?:/[a-z0-9][a-z0-9-]{{0,79}})?"
    rf"|recetas/[0-9]{{1,2}}|musica/[A-Za-z0-9_-]{{4,64}}|revision/(?:16x9|9x16)/[0-9]{{1,2}}))?$"
)
_POST_JOB_PATH = re.compile(rf"^/jobs/{_JOB_ID}/(?:direccion|investigacion|guion|medios|escenas|revision|publicacion|reanudar)$")
_MOTION_CORRECTION_PATH = re.compile(r"^/jobs/motion-p-[a-f0-9]{32}/correccion$")
_MOTION_PUBLICATION_PATH = re.compile(r"^/jobs/motion-l-[a-f0-9]{12}/motion-publication$")
_MOTION_CONTEXT_PATH = re.compile(r"^/motion/context/[a-z][a-z0-9-]{1,63}/(?:audio|brief|research|script|media|publication)$")
EditionLocale = Literal["en-US", "pt-BR", "zh-CN", "zh-TW"]
ExternalEditionScope = Literal["en-US", "pt-BR", "zh-CN", "zh-TW", "zh-both"]
EDITION_LOCALES = get_args(EditionLocale)
_EDITION_LOCALE_PATH = r"[a-z]{2}-[A-Z]{2}"
_LOCALIZATION_PATH = re.compile(rf"^/jobs/{_JOB_ID}/localizaciones/{_EDITION_LOCALE_PATH}$")
_EDITION_BATCH_PATH = re.compile(rf"^/jobs/{_JOB_ID}/edition-batch$")
_EDITION_SCOPE_PATH = rf"(?:{_EDITION_LOCALE_PATH}|zh-both)"
_LOCALIZATION_CONTEXT_PATH = re.compile(rf"^/jobs/{_JOB_ID}/localizaciones/{_EDITION_SCOPE_PATH}/contexto$")
_LOCALIZATION_STATUS_PATH = re.compile(rf"^/jobs/{_JOB_ID}/localizaciones/{_EDITION_SCOPE_PATH}$")
_LOCALIZATION_SUBMISSION_PATH = re.compile(rf"^/jobs/{_JOB_ID}/localizaciones/{_EDITION_SCOPE_PATH}/entrega$")
_THUMBNAIL_PAGE_PATH = re.compile(rf"^/jobs/{_JOB_ID}/thumbnail-recipes$")
_COMPONENT_PAGE_PATH = re.compile(rf"^/jobs/{_JOB_ID}/catalogo-piezas$")
_IMAGE_STAGE_PATH = re.compile(r"^/images/designs/[a-z][a-z0-9_-]{0,127}/stages/[a-z][a-z0-9_]{0,63}$")
VISUAL_CATEGORY_PATH = "/visual-identity/categories"
_VISUAL_ID = r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}"
_VISUAL_PATH = re.compile(rf"{VISUAL_CATEGORY_PATH}(?:/?|/{_VISUAL_ID}(?:/{_VISUAL_ID})?)")
_VISUAL_FILTERS = {"componentes", "detalle", "diseno", "formato", "demo", "pieza", "plataforma", "variante"}
_VISUAL_IDS = {"categorias", "plantillas"}
_VISUAL_ERROR = {400: "ERR_INVALID_INPUT", 401: "ERR_FORBIDDEN", 403: "ERR_FORBIDDEN",
                 404: "ERR_NOT_FOUND", 422: "ERR_INVALID_INPUT", 429: "ERR_RATE_LIMIT"}
_IMAGE_JOB = r"ijob_[a-f0-9]{32}"
_GET_IMAGE_JOB_PATH = re.compile(rf"^/images/jobs/{_IMAGE_JOB}(?:/instructions|/assets/[A-Za-z0-9_-]{{1,128}})?$")
_POST_IMAGE_JOB_PATH = re.compile(rf"^/images/jobs/{_IMAGE_JOB}/(?:render|stages/(?:research|copy|media|slides|publication))$")
_FAMILY = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class Backend:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = httpx.AsyncClient(base_url=f"{settings.backend_url}/api/v1/agente", timeout=30.0)

    def _token(self) -> str:
        try:
            return self._settings.backend_token_file.read_text(encoding="utf-8").strip()
        except OSError:
            raise ApiError("ERR_UNAVAILABLE") from None

    def _check(self, method: str, path: str, params: dict | None = None) -> None:
        if not isinstance(path, str) or "?" in path or "#" in path or "\\" in path or "%" in path:
            raise ApiError("ERR_FORBIDDEN")
        if _VISUAL_PATH.fullmatch(path):
            if method != "GET":
                raise ApiError("ERR_FORBIDDEN")
            self._check_visual_params(path, params)
            return
        allowed = (
            method == "GET" and path in {"/catalogo", "/catalog-unified", "/capabilities", "/images/catalog", "/images/capabilities"}
            or method == "POST" and path in {"/jobs", "/creation-status", "/images/jobs", "/images/creation-status"}
            or method == "POST" and path in {
                "/studio-editions/context", "/studio-editions/deliver", "/studio-editions/status",
            }
            or method == "GET" and bool(_GET_JOB_PATH.fullmatch(path) or _MOTION_CONTEXT_PATH.fullmatch(path) or _DESIGN_CONTEXT_PATH.fullmatch(path))
            or method == "POST" and bool(_POST_JOB_PATH.fullmatch(path) or _MOTION_CORRECTION_PATH.fullmatch(path)
                                         or _MOTION_PUBLICATION_PATH.fullmatch(path))
            or method in {"GET", "POST"} and bool(_EDITION_BATCH_PATH.fullmatch(path))
            or method == "GET" and bool(_LOCALIZATION_STATUS_PATH.fullmatch(path))
            or method == "POST" and bool(_LOCALIZATION_PATH.fullmatch(path))
            or method == "GET" and bool(_LOCALIZATION_CONTEXT_PATH.fullmatch(path))
            or method == "POST" and bool(_LOCALIZATION_SUBMISSION_PATH.fullmatch(path))
            or method == "GET" and bool(_IMAGE_STAGE_PATH.fullmatch(path))
            or method == "GET" and bool(_GET_IMAGE_JOB_PATH.fullmatch(path))
            or method == "POST" and bool(_POST_IMAGE_JOB_PATH.fullmatch(path))
        )
        if not allowed:
            raise ApiError("ERR_FORBIDDEN")
        if params is None:
            return
        if method == "GET" and _THUMBNAIL_PAGE_PATH.fullmatch(path):
            if (not isinstance(params, dict) or set(params) - {"scope", "format"}
                    or params.get("scope", "auto") not in ("auto", "own", "shared")
                    or params.get("format", "16:9") not in ("16:9", "9:16")):
                raise ApiError("ERR_INVALID_INPUT")
            return
        if method == "GET" and _MOTION_CONTEXT_PATH.fullmatch(path):
            query = params.get("query") if isinstance(params, dict) and set(params) == {"query"} else None
            if not isinstance(query, str) or len(query) > 80 or _CONTROL.search(query):
                raise ApiError("ERR_INVALID_INPUT")
            return
        if method == "GET" and path == "/catalog-unified":
            if (not isinstance(params, dict) or set(params) != {"content_type"}
                    or not isinstance(params["content_type"], str)
                    or params["content_type"] not in {"all", "video", "image_post"}):
                raise ApiError("ERR_INVALID_INPUT")
            return
        if method == "GET" and _DESIGN_CONTEXT_PAGE.fullmatch(path):
            if not isinstance(params, dict) or set(params) - {"query", "offset", "limit"}:
                raise ApiError("ERR_INVALID_INPUT")
            query, offset, limit = params.get("query", ""), params.get("offset", 0), params.get("limit", 24)
            if (not isinstance(query, str) or len(query) > 100 or _CONTROL.search(query)
                    or isinstance(offset, bool) or not isinstance(offset, int) or offset < 0
                    or isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50):
                raise ApiError("ERR_INVALID_INPUT")
            return
        if method != "GET" or not _COMPONENT_PAGE_PATH.fullmatch(path) or not isinstance(params, dict):
            raise ApiError("ERR_FORBIDDEN")
        if set(params) - {"query", "familia", "offset", "limit"}:
            raise ApiError("ERR_FORBIDDEN")
        query = params.get("query")
        family = params.get("familia")
        offset = params.get("offset", 0)
        limit = params.get("limit", 24)
        if query is not None and (not isinstance(query, str) or len(query) > 100 or _CONTROL.search(query)):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "query", "problema": "use at most 100 characters"}])
        if family is not None and (not isinstance(family, str) or not _FAMILY.fullmatch(family)):
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "familia", "problema": "use a valid family identifier"}])
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "offset", "problema": "use an integer greater than or equal to zero"}])
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise ApiError("ERR_INVALID_INPUT", [{"campo": "limit", "problema": "use an integer from 1 to 50"}])

    @staticmethod
    def _check_visual_params(path: str, params: dict | None) -> None:
        if params is None:
            return
        suffix = path.removeprefix(VISUAL_CATEGORY_PATH).strip("/")
        depth = len(suffix.split("/")) if suffix else 0
        allowed = set(_VISUAL_FILTERS)
        if depth == 0:
            allowed |= _VISUAL_IDS
        elif depth == 1:
            allowed.add("plantillas")
        else:
            allowed.remove("detalle")
        if not isinstance(params, dict) or set(params) - allowed:
            raise ApiError("ERR_INVALID_INPUT")
        for key, value in params.items():
            if key in {"componentes", "detalle"}:
                valid = isinstance(value, bool)
            elif key in _VISUAL_IDS:
                valid = (isinstance(value, list) and 0 < len(value) <= 128
                         and all(isinstance(ident, str) and re.fullmatch(_VISUAL_ID, ident) for ident in value))
            elif key == "formato":
                valid = isinstance(value, str) and re.fullmatch(r"[1-9][0-9]?[:x][1-9][0-9]?", value)
            else:
                valid = isinstance(value, str) and re.fullmatch(_VISUAL_ID, value)
            if not valid:
                raise ApiError("ERR_INVALID_INPUT")

    async def request(self, method: str, path: str, json: dict | None = None,
                      params: dict | None = None, *, idempotency_key: str | None = None) -> httpx.Response:
        self._check(method, path, params)
        if idempotency_key is not None and (
            method != "POST" or path not in {"/jobs", "/images/jobs"} or not isinstance(idempotency_key, str)
            or not re.fullmatch(r"[0-9a-f]{48}", idempotency_key)
        ):
            raise ApiError("ERR_INVALID_INPUT")
        visual = bool(_VISUAL_PATH.fullmatch(path))
        headers = {} if visual else {"X-Nexa-Agente": self._token()}
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        try:
            response = await self._client.request(
                method, f"{self._settings.backend_url}/api/v1{path}" if visual else path, json=json,
                params={key: value for key, value in (params or {}).items() if value is not None},
                headers=headers,
                timeout=180.0 if method == "POST" and path.endswith("/stages/media") else 30.0,
            )
        except httpx.HTTPError:
            raise ApiError("ERR_UNAVAILABLE") from None
        if response.status_code >= 400:
            if visual:
                raise ApiError(_VISUAL_ERROR.get(response.status_code, "ERR_UNAVAILABLE"))
            detail = {}
            try:
                detail = response.json().get("detail", {})
            except ValueError:
                pass
            code = detail.get("codigo") if isinstance(detail, dict) else None
            raise ApiError(code or "ERR_UNAVAILABLE", detail.get("campos") if isinstance(detail, dict) else None)
        return response

    async def json(self, method: str, path: str, body: dict | None = None,
                   params: dict | None = None, *, idempotency_key: str | None = None) -> dict:
        return (await self.request(method, path, body, params, idempotency_key=idempotency_key)).json()
