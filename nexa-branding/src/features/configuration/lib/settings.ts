export const templateIds = ['default', 'v1', 'v2', 'v3', 'v4'] as const;
export type TemplateId = (typeof templateIds)[number];
export interface Choice {
  banner: TemplateId;
  profile: TemplateId;
}
export interface VisualSettings {
  version: 1;
  channels: Record<string, Choice>;
}
export const defaultChoice = (): Choice => ({ banner: 'default', profile: 'default' });
export const templateAsset = (
  channelId: string,
  template: TemplateId,
  kind: 'banner' | 'perfil',
) => {
  if (
    !/^[a-z][a-z0-9-]*$/.test(channelId) ||
    template === 'default' ||
    !templateIds.includes(template)
  )
    throw new Error('Plantilla no válida');
  return `/banners/youtube/por-canal/${channelId}-${template}-${kind}.jpg`;
};
export async function loadSettings(): Promise<{ settings: VisualSettings; revision: string }> {
  const response = await fetch('/api/visual-settings', { cache: 'no-store' });
  if (!response.ok) throw new Error('No se pudo cargar la configuración compartida.');
  const revision = response.headers.get('etag');
  if (!revision) throw new Error('La configuración no tiene versión.');
  return { settings: (await response.json()) as VisualSettings, revision };
}
export async function saveSettings(settings: VisualSettings, revision: string): Promise<string> {
  const response = await fetch('/api/visual-settings', {
    method: 'PUT',
    headers: { 'content-type': 'application/json', 'if-match': revision },
    body: JSON.stringify(settings),
  });
  if (response.status === 409)
    throw new Error('Otra persona cambió la configuración. Recarga la página antes de guardar.');
  if (!response.ok) throw new Error('No se pudo guardar la configuración.');
  const next = response.headers.get('etag');
  if (!next) throw new Error('El servidor no devolvió la nueva versión.');
  return next;
}
