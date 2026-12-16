import type { Platform } from '@/features/channels/model/types';
import { bannerURL, formats } from './catalog';

type View = 'preview' | 'mobile' | 'full';

export function bindBanner(root: HTMLElement) {
  const networks = root.querySelectorAll<HTMLButtonElement>('[data-network]');
  const views = root.querySelectorAll<HTMLButtonElement>('[data-crop]');
  const art = root.querySelectorAll<HTMLImageElement>('[data-banner-art]');
  const download = root.querySelector<HTMLAnchorElement>('[data-jpeg]')!;
  const kind = root.querySelector<HTMLElement>('[data-kind]')!;
  const dialog = root.querySelector('dialog')!;
  let channel = '',
    network: Platform = 'youtube',
    view: View = 'preview';

  function draw() {
    const format = formats[network];
    const portrait = format.layout === 'portrait';
    const [width, height] =
      view === 'full'
        ? [format.width, format.height]
        : view === 'mobile' && 'mobile' in format
          ? format.mobile
          : format.preview;
    const name = channel.toUpperCase() + ' · ' + format.name;
    const url = bannerURL(channel, network);
    root.style.setProperty('--ratio', String(width! / height!));
    for (const button of networks)
      button.setAttribute('aria-pressed', String(button.dataset.network === network));
    for (const button of views) {
      button.hidden = portrait || (button.dataset.crop === 'full' && format.layout !== 'wide');
      button.setAttribute('aria-pressed', String(button.dataset.crop === view));
    }
    for (const img of art) {
      if (img.getAttribute('src') !== url) img.src = url;
      img.alt = name;
    }
    kind.textContent = (portrait ? kind.dataset.video : kind.dataset.cover)!;
    root.querySelector('[data-size]')!.textContent = `${format.width} × ${format.height} px`;
    dialog.querySelector('[data-heading]')!.textContent = name;
    download.href = url;
    download.download = `${channel}-${network}-${format.width}x${format.height}.jpg`;
  }
  for (const button of networks)
    button.addEventListener('click', () => {
      network = button.dataset.network as Platform;
      view = 'preview';
      draw();
    });
  for (const button of views)
    button.addEventListener('click', () => {
      view = button.dataset.crop as View;
      draw();
    });
  root
    .querySelectorAll('[data-zoom]')
    .forEach((button) => button.addEventListener('click', () => dialog.showModal()));
  dialog.querySelector('[data-close]')!.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (e) => {
    if (e.target === dialog) dialog.close();
  });
  return (id: string | null) => {
    root.hidden = !id;
    if (id && channel !== id) {
      channel = id;
      draw();
    }
  };
}
