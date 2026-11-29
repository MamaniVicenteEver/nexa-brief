# NodeAtlas · Atlas Neón Geopolítica

- Identificador estable: `atlas`; adaptador `atlas_neon`. No usa personaje ni anuncia selección de estilo o voz sin capacidad declarada por el motor.
- Motor único: `explainer-kit`, familia `atlas`. Las piezas y parámetros disponibles se consultan desde el catálogo de Atlas; los componentes y recursos del motor no se duplican.
- Etapas: creación idempotente, investigación y fuentes, guion, voz y transcripción, medios con licencia, plan de escenas, revisión técnica y visual en 16:9 y 9:16 y publicación con miniatura.
- Escenas: el plan contiene planos con componentes del catálogo de Atlas o comunes, parámetros validados, y exactamente un segundo o ancla por plano. La apertura comienza en cero y admite `atlas.introv1`, `atlas.introv2`, `atlas.title` o `common.tabloid`. Se comprueba el storyboard con el validador del motor antes de pasar a revisión.
- La creación, guion, audio y publicación reutilizan funciones compartidas con Rough; los objetivos de duración se calculan con la voz del diseño efectivo. La política exclusiva de componentes de Rough no se aplica a Atlas.
- Al cambiar el catálogo, una validación, estilos o el flujo, actualizar este documento y sus pruebas. Las pruebas automatizadas son aisladas; aún falta verificar una producción real con proveedores y revisión visual antes de considerar el diseño listo para publicación.
