import nodeatlas from '../data/nodeatlas.json';

const byChannel = { [nodeatlas.channel]: nodeatlas.templates };

export function templatesFor(id: string) {
  return Object.hasOwn(byChannel, id) ? byChannel[id]! : [];
}
