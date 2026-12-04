# NodeMotion · Promo Pulse

El ID de este diseño es `promo-pulse`. Por Skill, sigue las etapas de la [guía común de Promos](../../../skills/nodemotion/promo/SKILL.md#seguir-las-etapas-por-skill) y usa el contexto que devuelve `chat.py context --template promo-pulse` para cada etapa. En `script` llegan las escenas y las reglas de ritmo. En `media` llegan los slots que usan esas escenas y se pueden buscar candidatos para cada uno.

Usa el ciclo de 46 escenas y los 18 slots activos. Aprovecha los encuadres, trípticos, recortes y contadores para dar ritmo sin perder el hilo del tema. Empieza con un entero en los contadores que deban usar el componente nativo y elige palabras cortas para los recortes de video. Prepara las portadas con las composiciones crema y verde del diseño.

Entrega el guion, las fuentes, los medios licenciados, los textos para los cinco destinos y los dos títulos A/B. Con Skill, usa `chat.py submit` y sigue la sesión devuelta. En MCP, consulta cada etapa con `v2_get_nodemotion_context` y entrega el plan en `v2_create_video.promo_plan`. El estudio recibe el borrador preparado para la confirmación de la revisión.

Si estás modificando la plantilla, consulta el [contrato de producción](../../../templates/_tools/nodemotion/promo/production/templates/promo-pulse.json) y el [índice del motor](../../../templates/_tools/nodemotion/promo/designs/promo-pulse/QUICK.md).
