import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';

const features = fileURLToPath(new URL('../src/features/', import.meta.url));
const read = (path) => readFileSync(join(features, path), 'utf8').trim();
const json = (path) => JSON.parse(read(path));
const channels = json('channels/data/channels.json');
const [kind, id] = process.argv.slice(2);
const channel = channels.find((entry) => entry.id === id);
if (!channel || !['perfil', 'banner'].includes(kind)) {
  console.error('Uso: node scripts/visual-prompt.mjs <perfil|banner> <canal>');
  console.error(channels.map((entry) => entry.id).join(', '));
  process.exit(1);
}

const feature = kind === 'perfil' ? 'avatars' : 'banners';
const designPath = feature + '/data/channels/' + id + '.json';
const draftPath = 'channels/data/visual-drafts/' + id + '.json';
const published = existsSync(join(features, designPath));
if (!published && !existsSync(join(features, draftPath))) {
  console.error('Crea src/features/' + draftPath + ' siguiendo la guía de ' + feature);
  process.exit(1);
}

function promptData() {
  if (!published) {
    const draft = json(draftPath);
    return {
      canal: channel.name,
      identidad: draft.identidad,
      paleta: draft.paleta,
      ...draft[kind],
    };
  }
  const design = json(designPath);
  if (kind === 'perfil') return design.prompt;
  const art = json('banners/prompts/' + id + '.json');
  return {
    canal: channel.name,
    identidad: art.identidad,
    paleta: design.palette,
    gesto: art.gesto,
    escenas: design.panels.map((panel, i) => [panel.label, art.escenas[i]]),
    tratamiento: design.treatment,
  };
}

console.log(read(feature + '/prompts/base.md'));
console.log();
if (kind === 'perfil') console.log('Adjuntar el símbolo transparente de public' + channel.symbol);
else
  console.log(
    'Cada escena contiene [etiqueta, motivo]. Respeta los formatos de banners/data/formats.json.',
  );
console.log(published ? 'Referencia publicada' : 'Propuesta de trabajo pendiente de revisión');
console.log(JSON.stringify(promptData(), null, 2));
