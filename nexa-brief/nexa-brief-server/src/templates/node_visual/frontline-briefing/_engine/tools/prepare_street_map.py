#!/usr/bin/env python3
"""Prepara un mapa local y su ficha para city_plan. Ejecutar desde nexa-brief-server."""
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path.cwd()))

ATTRIBUTION = '© OpenStreetMap contributors'
WIDTH, HEIGHT = 2400, 1500
STYLE_REVISION = 1
HOME = 'https://frontline-map.invalid'


def map_style():
    def fill(id_, source, color, filter_=None):
        return {'id': id_, 'type': 'fill', 'source': 'urban', 'source-layer': source,
                'paint': {'fill-color': color}, **({'filter': filter_} if filter_ else {})}

    def road(id_, color, width, is_bridge=False):
        bridge = ['==', ['coalesce', ['get', 'is_bridge'], False], is_bridge]
        return {'id': id_, 'type': 'line', 'source': 'urban', 'source-layer': 'roads',
                'filter': ['all', bridge, ['!=', ['coalesce', ['get', 'is_tunnel'], False], True],
                           ['in', ['get', 'kind'], ['literal', ['highway', 'major_road', 'minor_road', 'path']]]],
                'layout': {'line-cap': 'round', 'line-join': 'round'},
                'paint': {'line-color': color, 'line-width': ['match', ['get', 'kind'],
                           'highway', width * 2.2, 'major_road', width * 1.75, 'path', width * 0.42, width]}}

    return {'version': 8, 'sources': {'urban': {'type': 'vector', 'url': 'pmtiles://' + HOME + '/map.pmtiles'}},
            'layers': [{'id': 'paper', 'type': 'background', 'paint': {'background-color': '#c7c4b7'}},
                       fill('green', 'landuse', '#abad9c', ['in', ['get', 'kind'],
                            ['literal', ['park', 'garden', 'forest', 'grass', 'nature_reserve']]]),
                       fill('woods', 'landcover', '#abad9c', ['in', ['get', 'kind'], ['literal', ['forest', 'grass']]]),
                       fill('water', 'water', '#656f71', ['==', ['geometry-type'], 'Polygon']),
                       fill('buildings', 'buildings', '#77766c', ['==', ['get', 'kind'], 'building']),
                       road('streets-edge', '#a6a298', 5.1), road('streets', '#efe9dc', 4.0),
                       road('bridges-edge', '#474e4f', 6.0, True), road('bridges', '#ede6d7', 4.0, True)]}


PAGE = b"""<!doctype html><meta charset="utf-8">
<style>html,body,#map {margin:0;width:100%;height:100%;overflow:hidden} .maplibregl-canvas {display:block}</style>
<div id="map"></div>
<script type="module">
  import * as maplibre from './maplibre-gl.mjs';
  import { PMTiles, Protocol } from './pmtiles.js';
  maplibre.setWorkerUrl(new URL('./maplibre-gl-worker.mjs', location.href).href);
  window.renderStreetMap = async (bbox, style) => {
    const r = await fetch('./map.pmtiles');
    if (!r.ok) throw Error('No se pudo leer el recorte PMTiles');
    const data = await r.arrayBuffer();
    const protocol = new Protocol();
    const source = new URL('./map.pmtiles', location.href).href;
    maplibre.addProtocol('pmtiles', protocol.tile);
    protocol.add(new PMTiles({getKey: () => source, getBytes: async (offset, length) =>
      ({data: data.slice(offset, offset + length)})}));
    return new Promise((resolve, reject) => {
      const map = new maplibre.Map({container:'map', style, pixelRatio:1,
        bounds: [[bbox[0],bbox[1]],[bbox[2],bbox[3]]], fadeDuration:0, attributionControl:false,
        interactive:false, renderWorldCopies:false,
        canvasContextAttributes:{preserveDrawingBuffer:true,antialias:true}});
      map.on('error', event => reject(event.error));
      map.once('idle', () => {
        const streets = map.queryRenderedFeatures({layers:['streets','bridges']}).length;
        if (!streets) { reject(Error('El sector no contiene calles visibles')); return; }
        resolve(streets);
      });
    });
  };
</script>"""


def render(archive, bbox, output, vendor):
    from playwright.sync_api import sync_playwright

    def resource(route):
        name = route.request.url.removeprefix(HOME + '/')
        if name == '':
            route.fulfill(body=PAGE, content_type='text/html; charset=utf-8')
        elif name == 'map.pmtiles':
            route.fulfill(path=archive, content_type='application/octet-stream')
        elif name in {'maplibre-gl.mjs', 'maplibre-gl-worker.mjs', 'maplibre-gl-shared.mjs', 'pmtiles.js'}:
            route.fulfill(path=vendor / name, content_type='text/javascript')
        else:
            route.abort()

    with sync_playwright() as p:
        executable = os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH') or shutil.which('chromium')
        browser = p.chromium.launch(executable_path=executable, args=['--use-gl=angle',
                                    '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        try:
            page = browser.new_page(viewport={'width': WIDTH, 'height': HEIGHT})
            page.route('**/*', resource)
            page.goto(HOME + '/')
            page.wait_for_function("typeof window.renderStreetMap === 'function'", timeout=15000)
            page.evaluate("""([bbox, style]) => Promise.race([renderStreetMap(bbox, style),
                             new Promise((_, reject) => setTimeout(() => reject(Error('Tiempo de espera del mapa')), 25000))])""",
                          [bbox, map_style()])
            page.locator('.maplibregl-canvas').screenshot(path=output, timeout=15000)
        finally:
            browser.close()


def field(parser, value, message):
    if not value:
        parser.error(message)


def valid_bbox(bbox):
    w, s, e, n = bbox
    return (-180 < w < e < 180 and -85 < s < n < 85 and
            (e - w) * math.cos(math.radians((s + n) / 2)) <= .18 and n - s <= .18)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True, help='nombre del sector en el catálogo de recursos')
    parser.add_argument('--resources', type=Path, help='carpeta de recursos de mapas; por defecto, resources/map del perfil activo')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--bbox', type=float, nargs=4, metavar=('OESTE', 'SUR', 'ESTE', 'NORTE'))
    group.add_argument('--historical-image', type=Path, help='imagen local de una fuente histórica verificada')
    parser.add_argument('--build', help='versión de Protomaps en formato YYYYMMDD.pmtiles')
    parser.add_argument('--year', type=int, help='año de la cartografía histórica')
    parser.add_argument('--source', help='URL oficial de la fuente histórica')
    parser.add_argument('--credit', help='atribución para el mapa histórico, hasta 80 caracteres')
    parser.add_argument('--license', help='licencia de la fuente histórica')
    args = parser.parse_args()
    profile = os.environ.get('NEXA_PROFILE_DIR')
    field(parser, args.resources or profile, 'Indica --resources o el perfil activo NEXA_PROFILE_DIR.')
    root = (args.resources or Path(profile) / 'resources/map').resolve()
    if args.bbox:
        field(parser, valid_bbox(args.bbox), 'Usa un recorte urbano válido en orden oeste, sur, este, norte.')
        if any(v is not None for v in (args.year, args.source, args.credit, args.license)):
            parser.error('La fuente de un mapa actual se obtiene del recorte de Protomaps.')
        from src.adapters.maps import vector
        atlas = Path('src/templates/nodeatlas/_atlas').resolve()
        if not (atlas / 'vendor/pmtiles.js').is_file():
            atlas = vector.ATLAS
        # El Atlas activo puede estar en la ruta de producción. Reusa su binario si existe.
        if (atlas / 'cache/bin/pmtiles').is_file():
            vector.FALLBACK = atlas / 'cache/bin/pmtiles'
        build = args.build or vector.latest_build()
        dataset = {'provider': 'Protomaps / OpenStreetMap', 'build': build, 'bbox': args.bbox, 'style': STYLE_REVISION}
        metadata = {'source_url': 'https://build.protomaps.com/' + build, 'license': 'ODbL',
                    'attribution': ATTRIBUTION, 'era': 'current'}
    else:
        if args.build or not args.year or not args.source or not args.license or not args.credit:
            parser.error('Para un mapa histórico indica --year, --source, --credit y --license.')
        if not args.historical_image.is_file() or not args.source.startswith('https://') or len(args.credit) > 80 or '\n' in args.credit:
            parser.error('El mapa histórico requiere una imagen existente, una fuente HTTPS y un crédito de una línea.')
        dataset = {'provider': 'archivo histórico', 'sha256': hashlib.sha256(args.historical_image.read_bytes()).hexdigest(),
                   'year': args.year, 'source': args.source}
        metadata = {'source_url': args.source, 'license': args.license, 'attribution': args.credit,
                    'era': 'historical', 'year': args.year}

    key = hashlib.sha256(json.dumps([dataset, metadata], sort_keys=True).encode()).hexdigest()[:20]
    resource_id = f'frontline-map-{key}'
    out = root / resource_id
    root.mkdir(parents=True, exist_ok=True)
    out.mkdir(exist_ok=True)
    image = out / 'map.png'
    manifest = out / 'resource.json'
    with (out / '.prepare.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        hit = image.is_file() and manifest.is_file()
        if hit:
            hit = json.loads(manifest.read_text()).get('sha256') == hashlib.sha256(image.read_bytes()).hexdigest()
        if not hit:
            with tempfile.TemporaryDirectory(prefix='.frontline-map-', dir=out) as temp:
                work = Path(temp)
                staged = work / 'map.png'
                if args.bbox:
                    archive = work / 'map.pmtiles'
                    vector.extract(tuple(args.bbox), 15, archive, build=build)
                    render(archive, args.bbox, staged, atlas / 'vendor')
                else:
                    from PIL import Image
                    with Image.open(args.historical_image) as source:
                        source.convert('RGB').save(staged)
                from PIL import Image
                with Image.open(staged) as source:
                    width, height = source.size
                record = {'id': resource_id, 'category': 'node_visual', 'type': 'map', 'name': args.name,
                          'tags': ['frontline', metadata['era']], 'file': 'map.png', 'width': width, 'height': height,
                          'sha256': hashlib.sha256(staged.read_bytes()).hexdigest(), 'used_by': [], 'query': dataset,
                          'author': dataset['provider'] if args.bbox else args.credit, **metadata}
                info = work / 'resource.json'
                info.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
                os.replace(staged, image)
                os.replace(info, manifest)
    print(json.dumps({'resource_id': resource_id, 'path': str(image), 'manifest': str(manifest),
                      'reused': hit, 'streetMap': {'src': f'maps/{resource_id}.png',
                      **{k: metadata[k] for k in ('era', 'attribution', 'year') if k in metadata}}},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
