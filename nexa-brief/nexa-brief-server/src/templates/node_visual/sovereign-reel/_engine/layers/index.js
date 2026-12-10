// Sovereign · registro de tipos de capa. Para sumar un componente: crear el módulo, exportar
// { prepare(R, L), draw(R, L, state, f) } y registrarlo aquí y en catalog.json.
import { image, solid, quad, portal, text, pillar } from './basic.js';
import { flag, sunburst, rays, smoke, particles, flash, star, squadron } from './fx.js';
import { mapboard } from './mapboard.js';
import { roundel, searchlight } from './nation.js';

import { forgeWorkers } from './forge.js';
import { extrude, flames, bombs, water, lens, crumble } from './front.js';

export const LAYERS = { image, solid, quad, portal, text, pillar, flag, sunburst, rays, smoke, particles, flash, star, squadron, mapboard, roundel, searchlight, 'forge-workers': forgeWorkers, extrude, flames, bombs, water, lens, crumble };
