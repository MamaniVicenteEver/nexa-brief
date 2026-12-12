import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createBrandingServer } from './visual-settings-server.mjs';
const root = dirname(dirname(fileURLToPath(import.meta.url)));
const channels = JSON.parse(
  readFileSync(join(root, 'src/features/channels/data/channels.json'), 'utf8'),
);
const server = createBrandingServer({
  distDir: join(root, 'dist'),
  settingsPath: process.env.NEXA_VISUAL_SETTINGS_PATH || join(root, 'data/visual-settings.json'),
  allowedChannels: new Set(channels.map((channel) => channel.id)),
});
const port = Number(process.env.PORT || 4321);
server.listen(port, process.env.HOST || '0.0.0.0', () =>
  console.log(`Nexa Branding en el puerto ${port}`),
);
