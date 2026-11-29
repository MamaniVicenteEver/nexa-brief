# Recuperación de creaciones interrumpidas

## Estado

El código integrado implementa la reserva persistente, la clave privada de idempotencia y el registro de la clave al crear la producción. Un reintento después de perder la respuesta recupera la misma producción y asocia el trabajo al propietario en una transacción. Se probó ese caso con la pasarela y el router en memoria; el backend y la nueva pasarela están activos, pero este caso aún no se ha probado con datos reales.

La implementación devuelve `ERR_NEEDS_REVIEW` si el backend se interrumpe después de guardar el registro inicial pero antes de terminar de preparar el diseño: no crea un duplicado, pero tampoco reanuda automáticamente la preparación parcial. Es necesaria una recuperación específica por adaptador para que esos intentos no permanezcan pendientes. Los intentos inciertos cuentan para la cuota. Ante un rechazo en el primer intento, la pasarela consulta el estado bajo el mismo bloqueo y solo libera el intento si el backend confirma que no existe una producción. Tras un intento incierto anterior, conserva la reserva: una consulta posterior no demuestra que una petición previa no siga en tránsito.

## Diseño y pendientes

1. Dentro del bloqueo de admisión del propietario, la pasarela guarda un intento pendiente con una clave aleatoria, propietario, fecha y hash del cuerpo canónico. No guarda el tema ni los detalles de texto.
2. La pasarela envía la clave en un encabezado interno `Idempotency-Key`. El backend comprueba la clave y el hash bajo un bloqueo compartido y devuelve el trabajo existente cuando corresponde. La clave y el hash deben guardarse en el registro inicial de la producción; añadirlos después dejaría abierta otra ventana de fallo.
3. Al obtener el identificador, la pasarela guarda el alias y completa el intento en una sola transacción. Conserva los intentos ante timeout, cancelación y fallos ambiguos, y los cuenta conservadoramente para las cuotas hasta reconciliarlos.
4. Una consulta interna protegida por la misma exclusión mutua comprueba si existe una producción antes de retirar un intento rechazado; la clave se envía en el cuerpo de la petición para no aparecer en las URL de los registros. Los reintentos reutilizan la clave pendiente del mismo propietario y cuerpo. Una vez completado el intento, otra petición idéntica representa un nuevo trabajo. Sigue pendiente la conciliación automática al arrancar, sin esperar otra solicitud.

Los contratos MCP v1 y v2 pueden conservarse: comparten la función de admisión y el encabezado es privado. Los registros históricos no necesitan migración. Sin una clave aportada por el cliente, no puede distinguirse inequívocamente un reintento de una nueva petición idéntica mientras el intento anterior es ambiguo.

La protección actual cubre la pérdida de respuesta entre el backend y la pasarela. Si la pasarela guarda correctamente el trabajo pero su respuesta se pierde antes de llegar al cliente, una petición posterior idéntica se trata como un trabajo nuevo. Resolver ese último caso requiere un identificador de solicitud estable aportado por el cliente y un contrato público para recuperar el resultado; no se debe deducir automáticamente que dos solicitudes idénticas son la misma intención.

## Cambios y comprobaciones necesarios

Los cambios están en `tools/admission.py`, `store/jobs.py` y `gateway/backend_client.py`; en el backend, en el router `agente.py`, `flow.py`, el productor y los adaptadores registrados. Se comprobó en memoria una respuesta perdida, la reutilización de la clave tras reabrir SQLite, cuotas, concurrencia y una escritura del registro inicial mediante el productor real con dependencias simuladas. Falta comprobar la recuperación de preparación parcial y probar procesos backend reales independientes, así como el despliegue y los datos reales. La exclusión mutua cubre procesos que comparten el mismo almacén y directorio de leases; con hosts independientes se requiere coordinación adicional.
