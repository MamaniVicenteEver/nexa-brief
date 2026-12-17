# Prototipo · Rough

Conserva el ID público `rough` y consulta las etapas en [flow.json](agent-flow/flow.json). El diseño utiliza el motor compartido `explainer-kit` y sus ilustraciones dibujadas a mano. Los contratos de identidad, idioma y localización están en [localization/](localization/); el servicio común de ediciones los resuelve desde el paquete. Las voces y reglas de EN y PT permanecen en borrador hasta completar su revisión. La narración usa el perfil indicado en [narration.json](profiles/narration.json). Las escenas se anclan a la transcripción y se revisan en ambos formatos.

## Dirección de episodios nuevos

1. El MCP entrega primero direction. Antes de buscar, compara dos o tres propuestas de audiencia y tarea. Envía la decisión con v2_submit_direction o entregar_direccion. En igualdad de puntos decide qué se entiende mejor al verlo. El servidor conserva el motivo y las exclusiones en el trabajo. La estrategia de títulos nunca sustituye al público.
2. Sigue la promesa ganadora en investigación, guion hablado, medios, escenas y portadas. Los límites indicados por el servidor cambian con la duración. Las fuentes de respaldo pueden ser más numerosas que las ideas narradas.
3. Revisa de oído la unión de tomas identificada en narration.qc.json, el ritmo y las palabras que detectó Whisper. El narrador español conserva un único perfil. El humor depende de la frase, no de una voz distinta.
4. En el catálogo hay seis escenas nuevas. modelDuel compara, computeBudget mide, contextLens localiza evidencia, agentRun sigue herramientas y evalLoop distingue cambios de validación. Asigna duración según las frases. turn y resolve marcan dos fracciones del tiempo de la escena. Para cerrar, decision mantiene dos opciones bajo common.question mientras se escucha la elección. No requiere cambiar el outro, grabar ni publicar.
