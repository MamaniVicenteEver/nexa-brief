// Sovereign · fuentes del motor. SovereignDisplay (Oswald 700, latín y cirílico) la carga el reproductor al arrancar;
// las demás se cargan solo cuando una capa las pide (campo font), así un video sin CJK no descarga nada extra.
export const FONTS = {
  SovereignDisplay: { url: 'fonts/Oswald-700.ttf', weight: '700', scripts: 'latín, cirílico' },
  SovereignCJK: { url: 'fonts/NotoSerifTC-Black.subset.woff2', weight: '900', scripts: 'chino tradicional y simplificado frecuentes (6.200 glifos), kana, latín' },
};
const loading = new Map();
export function ensureFont(engineBase, family) {
  const spec = FONTS[family];
  if (!spec || family === 'SovereignDisplay') return Promise.resolve();
  if (!loading.has(family)) loading.set(family, (async () => {
    const face = new FontFace(family, `url(${new URL(spec.url, engineBase)})`, { weight: spec.weight });
    await face.load(); document.fonts.add(face);
  })());
  return loading.get(family);
}
