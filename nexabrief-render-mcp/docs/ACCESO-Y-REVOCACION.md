# Acceso y revocación de cuentas del MCP

## Respuesta rápida

Sí: cada clave necesita un identificador `usuario`. Es una etiqueta interna elegida por ti, no el nombre de usuario ni el correo de ChatGPT. El servidor usa esa etiqueta como `subject` de OAuth; por eso la revocación apunta a un alias exacto. Usa un alias distinto por cada cuenta o cliente que quieras poder desconectar por separado.

La clave bootstrap guarda `id`, alias, permisos (`scopes`) y fecha de creación UTC junto con el hash SHA-256. El secreto en texto solo se entrega una vez y, si se guarda en archivo, ese archivo queda con permisos `600`. `key_audit.jsonl` registra creación, rotación y revocación sin guardar el secreto, el hash ni el correo de la cuenta.

## Las dos credenciales

1. **Clave bootstrap/API**: sirve para aprobar la conexión inicial en la pantalla OAuth del MCP y también puede usarse directamente como Bearer. No vence automáticamente con la configuración actual. Es la clave que se crea con `nueva_clave.py`.
2. **Tokens OAuth**: ChatGPT recibe un token de acceso (dura 1 hora) y uno de refresco (dura hasta 30 días). El MCP almacena sus hashes en `/data/oauth.db` y los liga al alias aprobado. El cliente renueva el token de acceso usando el de refresco.

Quitar la clave bootstrap no cierra por sí solo una sesión OAuth existente. Para retirar el acceso de una cuenta se revocan la clave y todos los tokens OAuth asociados a su alias.

## Primera cuenta de prueba

La cuenta que señalaste en la captura se registra en el MCP con este alias interno:

```text
chatgpt-prueba-20261124-7f43c2
```

La captura no se copia a los registros del servidor y el correo no se usa como `usuario`. Esta identidad tiene los permisos mínimos de la prueba: `video:create` y `video:read`.

Su clave bootstrap ya existe en el servidor. La fecha se incorporó retrospectivamente desde la fecha de modificación del archivo de secreto, así que es una referencia aproximada, no un registro de auditoría original:

```text
created_at: 2026-11-24T13:43:13Z (UTC; inferido del mtime del archivo)
archivo secreto: ~/.config/nexabrief-render-mcp/keys/chatgpt-prueba-20261124-7f43c2.key
```

Para copiar la clave a la pantalla de consentimiento, ejecuta `cat` en tu terminal SSH del servidor y pégala únicamente en la página OAuth del MCP. No la pegues en este chat, un correo, una captura ni un repositorio:

```bash
cat ~/.config/nexabrief-render-mcp/keys/chatgpt-prueba-20261124-7f43c2.key
```

Luego, desde ChatGPT, conecta el MCP en `https://mcp-nexa-brief.everdev.space/mcp` y autoriza la pantalla de consentimiento con esa clave. Cuando confirmes que la conexión funciona, puedes retirar la clave bootstrap y conservar la sesión OAuth con el comando de “solo clave” explicado abajo.

## Crear una clave para otra cuenta

Elige un alias nuevo. No reutilices un alias entre cuentas si deseas poder revocarlas por separado. En el servidor:

```bash
cd ~/Projects/Git-Projects/nexa-brief/nexabrief-render-mcp
python3 scripts/nueva_clave.py chatgpt-cuenta-2 \
  --scopes video:create,video:read \
  --salida ~/.config/nexabrief-render-mcp/keys/chatgpt-cuenta-2.key
```

El archivo contiene el secreto y solo el usuario propietario puede leerlo (`600`). Pásalo únicamente a la pantalla de consentimiento de esa cuenta. Si ejecutas el comando otra vez con el mismo alias, eso **rota** la clave bootstrap anterior; las sesiones OAuth ya emitidas siguen activas hasta que se revoquen explícitamente.

Metadatos almacenados por clave: UUID `id`, `user`, `scopes`, `created_at` UTC, origen de la fecha y `sha256`. El JSON no guarda la clave en texto. El registro de auditoría está en:

```text
~/.config/nexabrief-render-mcp/key_audit.jsonl
```

## Simular y revocar

Primero consulta qué se revocaría. El comando sin confirmación es una simulación y no cambia datos:

```bash
python3 scripts/revocar_usuario.py chatgpt-cuenta-2
```

Para desconectar **esa identidad completa** de inmediato, repite el mismo alias en `--confirmar`. Se elimina la clave bootstrap y se revocan sus tokens OAuth de acceso y refresco. Los otros alias no se tocan:

```bash
python3 scripts/revocar_usuario.py chatgpt-cuenta-2 \
  --confirmar chatgpt-cuenta-2
```

`--solo-clave` hace algo distinto: quita la clave bootstrap, pero **mantiene activas** las sesiones OAuth. Úsalo después de terminar la conexión inicial si no quieres conservar la clave bootstrap; no lo uses cuando la meta sea desconectar la cuenta:

```bash
python3 scripts/revocar_usuario.py chatgpt-cuenta-2 \
  --solo-clave --confirmar chatgpt-cuenta-2
```

Si una misma cuenta obtuvo acceso bajo más de un alias, revoca cada alias por separado. Una rotación de clave y una revocación total no son lo mismo.

## Apagado de emergencia

Detener el contenedor MCP corta el acceso de todos los clientes a este MCP; no revoca por separado las identidades y el túnel Cloudflare existente también sirve otros servicios Nexa. Para expulsar una cuenta concreta, usa la revocación por alias. No apagues el túnel compartido como método normal de revocación.

## Nota de mantenimiento

La instalación ya tenía una entrada antigua con el alias `prueba`. Se dejó intacta porque no se confirmó a qué conexión pertenece. No la uses para la primera cuenta ni la revoques hasta identificarla. La nueva entrada de prueba queda separada bajo `chatgpt-prueba-20261124-7f43c2`.
