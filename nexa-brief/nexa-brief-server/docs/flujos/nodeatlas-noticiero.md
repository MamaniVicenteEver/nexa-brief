# NodeAtlas · Resumen geopolítico / Atlas noticiero

- Identidad: `sandbox-a476d9552a6cf43f01c78eb8`; adaptador `noticiero`. No requiere personaje.
- Etapas: investigación, guion con voz de noticiero y transcripción, medios, plan de escenas, revisión y paquete de publicación v2. Las reglas específicas y el catálogo provienen del kit del diseño.
- El motor declara los estilos Original y Dynamic News. La selección debe validarse contra el catálogo del motor y mantenerse desde el alta hasta la composición y la validación; cada estilo puede restringir componentes.
- El servidor convierte el plan validado en escenas del motor compartido. En la copia candidata, la revisión estricta inspecciona cuadros en 16:9 y 9:16 antes de pasar al paquete de publicación; rechaza cuadros vacíos, errores JavaScript y capas que tapen el texto. La validación final del paquete es obligatoria antes de marcar el resultado listo para revisión.
- Preparar un episodio no graba ni publica. Probar cada estilo y un episodio real antes de dar por completa su integración.
- Las instrucciones inglesas de investigación, guion, medios y escenas se mantienen en `english_guidance.py` junto a la huella SHA-256 del texto que el contrato extrae de la documentación española. Si cambia el documento o sus secciones, actualizar la traducción y la huella, y ejecutar las pruebas de instrucciones. Ante una diferencia se entrega el original con una advertencia explícita para no ocultar reglas nuevas.
