# Bundle candidato: productor MCP nativo

El bundle se aplicó y compiló sobre copias locales de los snapshots del backend y gateway vigentes al preparar el cambio. **No está desplegado ni se ha habilitado en producción.** `backend.patch` contiene los hooks y los 13 archivos nuevos enumerados en `files.txt`; `gateway.patch` conserva los contratos JSON nativos, permite medios vacíos solo para estos diseños y excluye borradores de revisión de las búsquedas de videos terminados. `enable-after-validation.patch` es independiente: aplícalo únicamente en la imagen de prueba o tras superar la aceptación acordada.

Los tres usan el flujo y productor existentes. El resultado es un borrador `needs_review`, con `ready_to_record:false`; no aprueba, graba ni publica. Vida solo admite acciones sin diálogo: genera silencio PCM de duración compilada. Sovereign admite silencio y recursos JPG ingeridos para el propio trabajo; todavía no admite audio seleccionado ni PNG con alfa. Stencil es silencioso y solo 16:9. La revisión automática muestra cuadros, pero requiere revisión humana de interpretación, derechos y composición; no sustituye una revisión editorial.

## Aplicar a copias aisladas

En un contenedor o checkout desechable, con los snapshots correctos y sin montar el perfil activo ni HDD, desde la raíz de cada proyecto:

```sh
patch --dry-run -p1 -d /app < /bundle/backend.patch
patch -p1 -d /app < /bundle/backend.patch
patch --dry-run -p1 -d /mcp < /bundle/gateway.patch
patch -p1 -d /mcp < /bundle/gateway.patch
# Solo en la copia de prueba, una vez aplicados los cambios anteriores:
patch --dry-run -p1 -d /app < /bundle/enable-after-validation.patch
patch -p1 -d /app < /bundle/enable-after-validation.patch
```

El backend debe tener los tres flows `src/designs/...`, sus definiciones/catálogos canónicos en `_tools/design-definitions/`, los motores y esquemas canónicos, y las dependencias Node de Vida. Stencil necesita además el bridge de recursos del grabador/servidor de medios y Sovereign el reproductor que respeta `config.audio:null`. Los tres índices inyectan el bootstrap de cierre; Stencil redirige al motor canónico, por lo que este debe cargar también el bootstrap para conservarlo tras la navegación.

`backend.patch` declara `jsonschema>=4.23,<5`. En el servidor inspeccionado hay `jsonschema 4.26.0` instalado y en el lock transitivo; la actualización del lock para la dependencia directa se hace aparte. No reconstruyas con un lock congelado desactualizado.

## Smoke con productor real

`real_producer_smoke.py` crea y elimina un perfil temporal v3 en el directorio scratch indicado. Inicializa solo dos categorías sintéticas y un catálogo Stencil vacío registrado para la prueba; los datos JSON nacen vacíos. No lee el perfil activo, no llama modelos, no graba ni publica. La credencial y la revisión automática en segundo plano son sustituidas por dobles explícitos; usa el productor, sus adaptadores, rutas de etapa y persistencia JSON reales. Comprueba creación idempotente, montaje y borrador editorial. Por defecto inicia un servidor HTTP efímero en localhost y abre cada player con Playwright, sin guardar capturas ni video; bloquea solicitudes externas. Una biblioteca vacía no verifica las siluetas reales.

```sh
NEXA_SMOKE_ROOT=/tmp /app/.venv/bin/python -u /bundle/real_producer_smoke.py \
  --vida-fixture /bundle/fixtures/vida-encuentro-sintetico.json
```

Para limitarlo al productor añade `--skip-browser`; ese resultado deja el player sin comprobar. Deben existir Node y Chromium en la imagen y un `/tmp` aislado y escribible. El código fuente y motores deben estar montados solo lectura; nunca montes el perfil activo ni el HDD. Si falla alguna precondición, conserva el error y no habilites la creación.

La prueba local `../tests/asgi_gateway_smoke.py` complementa este smoke: ejecuta herramientas Gateway reales contra APIRouter y flujo reales vía `httpx.ASGITransport`, con productores/persistencia, credenciales, selección de paquete y revisión visual simulados. Pasó los tres recorridos hasta el borrador para revisión, incluida una repetición idempotente. No certifica OAuth, una instancia real del productor ni los recursos de producción. Las pruebas de adaptador y compilador nativo están en `../tests/`.
