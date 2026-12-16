import type { TemplateId } from '@/features/configuration/lib/settings';
import { avatarFor, avatarURL } from './catalog';

export function bindAvatar(root: HTMLElement) {
  const image = root.querySelector<HTMLImageElement>('[data-preview-avatar]')!;
  const full = root.querySelector<HTMLImageElement>('[data-avatar-full]')!;
  const download = root.querySelector<HTMLAnchorElement>('[data-avatar-download]')!;
  const dialog = root.querySelector('dialog')!;
  root.querySelector('[data-expand-avatar]')!.addEventListener('click', () => {
    full.src = image.src;
    dialog.showModal();
  });
  root.querySelector('[data-close-avatar]')!.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close();
  });

  return (id: string, name: string, choice: TemplateId, original: string) => {
    const url = avatarURL(id, choice, original);
    if (image.getAttribute('src') !== url) image.src = url;
    root.querySelector('[data-preview-identity]')!.textContent = name;
    root.querySelector('[data-avatar-title]')!.textContent = name;
    const active = avatarFor(id, choice);
    download.hidden = !active;
    if (active) {
      download.href = active.image;
      download.download = id + '-perfil.png';
    } else download.removeAttribute('href');
  };
}
