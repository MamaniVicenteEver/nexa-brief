import { avatarFor } from '@/features/avatars/lib/catalog';
import { bannerURL, formats, hasBanner } from '@/features/banners/lib/catalog';
import type { Channel, Platform } from '@/features/channels/model/types';
import type { IdentityLocale } from '@/shared/lib/identity-locale';
import { getIdentityTranslation } from './description';

export function downloadFile(url: string, filename: string) {
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
}

export async function downloadCover(channel: Channel, platform: Platform, locale: IdentityLocale) {
  await document.fonts.ready;
  const sizes: Record<Platform, [number, number]> = {
    youtube: [2560, 1440],
    facebook: [1640, 924],
    instagram: [1080, 1080],
    tiktok: [1080, 1080],
  };
  const [width, height] = sizes[platform];
  const canvas = document.createElement('canvas');
  canvas.lang = locale;
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas unavailable');
  ctx.fillStyle = '#172a22';
  ctx.fillRect(0, 0, width, height);
  ctx.strokeStyle = channel.accent;
  ctx.globalAlpha = 0.28;
  ctx.lineWidth = 1;
  for (let x = -height; x < width; x += width / 16) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x + height, height);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  ctx.textAlign = 'center';
  ctx.fillStyle = '#d2c4a8';
  ctx.font = `600 ${width * 0.012}px "Manrope Variable",Arial`;
  ctx.fillText('NODE MEDIA NETWORK', width / 2, height * 0.43);
  ctx.fillStyle = '#f3f0e8';
  let fontSize = width * 0.065;
  ctx.font = `500 ${fontSize}px "Newsreader Variable",Georgia`;
  while (ctx.measureText(channel.name).width > width * 0.66) {
    fontSize -= 2;
    ctx.font = `500 ${fontSize}px "Newsreader Variable",Georgia`;
  }
  ctx.fillText(channel.name, width / 2, height * 0.54);
  ctx.font = `500 ${width * 0.013}px "Manrope Variable",Arial`;
  ctx.fillStyle = '#d2c4a8';
  const { category } = getIdentityTranslation(channel, locale);
  ctx.fillText(category, width / 2, height * 0.59, width * 0.7);
  const blob = await new Promise<Blob>((resolve, reject) =>
    canvas.toBlob(
      (value) => (value ? resolve(value) : reject(new Error('Empty image'))),
      'image/png',
    ),
  );
  const url = URL.createObjectURL(blob);
  downloadFile(url, `${channel.id}-${platform}-${locale.toLowerCase()}-cover.png`);
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

async function imageFor(url: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.src = url;
  await image.decode();
  return image;
}

async function saveCanvas(canvas: HTMLCanvasElement, filename: string, maxBytes?: number) {
  let blob: Blob | null = null;
  for (let quality = 0.92; quality >= 0.28; quality -= 0.07) {
    blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, 'image/jpeg', quality),
    );
    if (blob && (!maxBytes || blob.size <= maxBytes)) break;
  }
  if (!blob || (maxBytes && blob.size > maxBytes)) throw new Error('Image too large');
  const url = URL.createObjectURL(blob);
  downloadFile(url, filename);
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

export async function downloadAssignedBanner(
  channel: Channel,
  platform: Platform,
  template: import('@/features/configuration/lib/settings').TemplateId,
) {
  const { templateAsset } = await import('@/features/configuration/lib/settings');
  if (hasBanner(channel.id, template)) {
    const { width, height } = formats[platform];
    downloadFile(
      bannerURL(channel.id, platform),
      `${channel.id}-${platform}-${width}x${height}.jpg`,
    );
    return;
  }
  const response = await fetch('/banners/youtube/plataformas.json');
  if (!response.ok) throw new Error('Missing platform configuration');
  const data = await response.json();
  const selected = data.platforms.find((item: { id: string }) => item.id === platform);
  const asset = selected?.assets[0];
  if (!asset) throw new Error('Missing export format');
  const image = await imageFor(templateAsset(channel.id, template, 'banner'));
  const canvas = document.createElement('canvas');
  canvas.width = asset.width;
  canvas.height = asset.height;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas unavailable');
  const source = asset.source;
  ctx.drawImage(image, source.x, source.y, source.w, source.h, 0, 0, canvas.width, canvas.height);
  await saveCanvas(canvas, `${channel.id}-${platform}-${template}-portada.jpg`, asset.maxJpegBytes);
}

export async function downloadAssignedProfile(
  channel: Channel,
  template: import('@/features/configuration/lib/settings').TemplateId,
) {
  const avatar = avatarFor(channel.id, template);
  if (template === 'default' || avatar) {
    downloadFile(avatar?.image ?? channel.medallion, `${channel.id}-perfil.png`);
    return;
  }
  const { templateAsset } = await import('@/features/configuration/lib/settings');
  const image = await imageFor(templateAsset(channel.id, template, 'perfil'));
  const canvas = document.createElement('canvas');
  canvas.width = 1080;
  canvas.height = 1080;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas unavailable');
  ctx.drawImage(image, 0, 0, 1080, 1080);
  await saveCanvas(canvas, `${channel.id}-${template}-perfil.jpg`);
}
