---
name: nodemotion-promo
description: Preparación de promos NodeMotion con un diseño existente y el productor compartido.
---

Aplica [CALIDAD.md](../../CALIDAD.md), [ORQUESTACION.md](../../ORQUESTACION.md) según tu rol y [PLANTILLA-INFORME.md](../../PLANTILLA-INFORME.md) al entregar. Si solo te piden listar diseños, usa el [catálogo del índice](../../README.md#listar-categorías-y-diseños-de-video).

## Elegir el diseño

Abre únicamente la ficha que corresponda al ID resuelto:

| ID | Skill del diseño |
|---|---|
| `promo-editorial` | [Editorial](../../../designs/nodemotion/promo-editorial/SKILL.md) |
| `promo-kinetic` | [Kinetic](../../../designs/nodemotion/promo-kinetic/SKILL.md) |
| `promo-trendy` | [Trendy](../../../designs/nodemotion/promo-trendy/SKILL.md) |
| `promo-dynamic` | [Dynamic](../../../designs/nodemotion/promo-dynamic/SKILL.md) |
| `promo-urban` | [Urban](../../../designs/nodemotion/promo-urban/SKILL.md) |
| `promo-sports` | [Sports](../../../designs/nodemotion/promo-sports/SKILL.md) |
| `promo-breaking` | [Breaking](../../../designs/nodemotion/promo-breaking/SKILL.md) |
| `promo-mono` | [Mono](../../../designs/nodemotion/promo-mono/SKILL.md) |
| `promo-pulse` | [Pulse](../../../designs/nodemotion/promo-pulse/SKILL.md) |

## Seguir las etapas por Skill

Desde la raíz de `nexa-brief-server`, usa el mismo ID en `context` y `submit`. En `alfred-server`, pasa `--api-port 8002` a ambos comandos.

```bash
CHAT=src/templates/_tools/nodemotion/promo/tools/chat.py
python3 "$CHAT" context --template "$DESIGN_ID" --stage brief --api-port 8002
```

1. Consulta `brief`, luego `research`, `script`, `media` y `publication`. Cada respuesta trae los prompts y contratos de esa etapa. En `media`, usa `--query` con los términos de la escena y consulta [MEDIOS.md](../../MEDIOS.md) si necesitas buscar o registrar un recurso.
2. Sigue [Entrega de un plan](../../../templates/_tools/nodemotion/promo/production/OPERATE.md#entrega-de-un-plan-desde-skill-o-mcp) para armar el JSON, enviarlo con `submit` y guardar el ID de sesión. Reutiliza el mismo plan o sesión para recuperar el estado y las correcciones.
3. Revisa el borrador en Showcase con la [lista de calidad](../../../templates/_tools/nodemotion/promo/production/QUALITY.md). La entrega queda en **Revisar** con vista previa, paquete editorial y miniaturas A/B. La aprobación de la revisión es humana.

Para crear o cambiar una plantilla reutilizable, sigue la [guía de autoría](../../../../docs/nodemotion-template-authoring.md).
