# Flujo de Atlas en Movimiento dentro del MCP

## Propósito y alcance

Este adaptador prepara episodios de mapa animado para revisión humana. El operador elige categoría, diseño, duración, tema y estilo. Atlas en Movimiento no admite grabación automática: la escena y el paquete de publicación quedan sujetos a revisión antes de cualquier grabación o publicación.

## Estilos visuales

El catálogo público de Showcase es la fuente de verdad. El adaptador consulta los estilos disponibles en cada pedido y no conserva una copia fija de sus nombres. En la configuración vigente aparecen Clásico, V4 · Atlas, V2 · Mando y V3 · Cine; V4 · Atlas es el estilo predeterminado. Un estilo es una variante visual del mismo diseño, no una plantilla de video separada.

El contrato de estilo, los colores, las fuentes, las piezas disponibles y su revisión proceden de Showcase. Una revisión distinta durante la producción obliga a volver a elegir el estilo. El plan visual solo expone piezas seleccionadas editorialmente para mapas, movimiento, personas y archivos, economía y apoyos. Los parámetros de cada pieza se leen del contrato vigente y los valores de muestra se sustituyen por ejemplos genéricos.

## Etapas

1. **Preparación:** se crea el episodio mediante el productor compartido, se conserva el estilo y su revisión, se prepara la carpeta y se comprueba que la entrada del episodio use el motor común de Atlas.
2. **Investigación:** se entrega un ledger con hechos identificados y fuentes verificables. El adaptador comprueba el mínimo de hechos por duración y que cada fuente citada haya sido entregada.
3. **Guion:** se redacta el texto hablado por segmentos consecutivos. Cuando hay narrativa seleccionada, se comunican sus actos, su orden, intensidad inicial, reglas y restricciones de tono. La validación compartida revisa estructura, duración y narrativa.
4. **Medios y voz:** se entregan imágenes con identificadores y créditos. El sistema produce la voz y la transcripción; si la voz no coincide con el guion, el flujo vuelve a la etapa de guion.
5. **Plan visual:** cada segmento recibe cámara, textos factuales, componentes y medios. Las anclas se validan contra la transcripción real. Se comprueban piezas permitidas, parámetros, identificadores de medios, coordenadas, tiempos, cobertura y disponibilidad en ambos formatos.
6. **Preparación y revisión:** el generador universal construye la escena. Showcase prepara los formatos vertical y horizontal con el estilo elegido; se confirma la revisión del estilo, la entrada del motor y la cobertura visual. Luego el flujo común inicia la publicación para revisión humana.
7. **Publicación:** los textos, fuentes y créditos se preparan mediante el contrato compartido de publicación de Atlas. La revisión comprueba el paquete antes de que alguien grabe o publique.

## Particularidades del flujo

- El diseño es un relato cartográfico: lugares, territorios, rutas, movimientos, infraestructura, documentos y retratos se usan solo cuando aclaran el hecho narrado.
- Los lugares declaran longitud y latitud. Las piezas geográficas validan coordenadas y parámetros contra el catálogo del estilo.
- Cada pieza puede empezar en una palabra pronunciada, con un desfase acotado, una duración o un segmento final. El identificador de imagen debe existir en los medios entregados y su crédito se conserva.
- La misma pieza debe estar disponible en 9:16 y 16:9. La escena final se prepara para ambos contratos antes de avanzar.
- La entrada del episodio invoca el motor compartido de Atlas; el MCP no mantiene un renderizador alternativo.
- La etapa de publicación usa el paquete de publicación común y una revisión estricta. La aprobación humana sigue siendo necesaria.

## Mantenimiento y extensiones

Los textos en inglés y las huellas de los documentos originales viven en `src/designs/nodeatlas/atlas-in-motion/agent-flow/prompts/`. El traductor compartido sigue verificando la huella antes de servir el texto. Cada traducción registra la huella SHA-256 del texto filtrado de origen. Si cambia el origen, el MCP muestra un aviso y el texto vigente en español en lugar de servir una traducción desactualizada. Al modificar `AGENTE-MCP.md` o `GUION-MCP.md`, actualizar la traducción y la huella de las etapas afectadas y ejecutar `test_agente_atlas_en_movimiento.py`, incluida la prueba de detección de cambios.

Al agregar un estilo, actualizar Showcase y confirmar que ambos formatos exponen la misma revisión. Revisar la lista curada de piezas, sus parámetros seguros, sus ejemplos genéricos y la cobertura de los grupos editoriales. No copiar el catálogo ni los tokens dentro del adaptador.

Al agregar una pieza al motor, decidir si encaja en uno de los grupos curados y si requiere un identificador de medio, ancla de voz o regla temporal. Añadir pruebas para parámetros obligatorios, rangos, seguridad de datos y presencia en ambos formatos. Documentar aquí cualquier regla que cambie el flujo visible.

Al agregar capacidades narrativas, como personajes, idiomas o nuevas unidades, definirlas en el contrato específico del diseño y validarlas antes de guardar. Si las capacidades cambian los datos solicitados al operador o las etapas, reflejarlo en esta guía y en los documentos breves que consume el MCP.

## Comprobaciones de aceptación

- Los cuatro estilos vigentes se pueden enumerar y consultar sin una lista duplicada en el adaptador.
- Los planes inválidos reciben errores por campo y no dejan cambios parciales en guion, escena o configuración.
- Cada segmento contiene apoyo visual no textual y cada ancla coincide con voz transcrita.
- El generador universal produce la escena y el análisis de cobertura acepta el resultado.
- La escena mantiene el estilo y su revisión en los dos formatos.
- La preparación termina en revisión; no graba ni publica sin aprobación humana.
