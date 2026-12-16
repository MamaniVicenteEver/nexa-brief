import formats from '../data/formats.json';
import layouts from '../data/layouts.json';
import type { Localized, Platform } from '@/features/channels/model/types';

export type Layout = typeof layouts.wide;
export type Panel = {
  image: string;
  bleed?: [number, number];
  source?: [number, number, number, number];
  label: string;
  labels?: Partial<Record<keyof typeof layouts, string>>;
  focus: number[];
  position: number[];
  zoom: number;
  tagY: number;
  curve?: number[];
  soften?: number;
};
export interface Design {
  name: Localized;
  brand: string;
  topic: string;
  palette: {
    background: string;
    accent: string;
    title: string;
    subtitle: string;
    label: string;
    ink: string;
  };
  fonts: { title: string; subtitle: string; label: string };
  treatment: {
    grain: number;
    contrast: number;
    saturation: number;
    photoOverlay?: { color: string; opacity: number };
    warmth: number;
    seed: number;
    titleWeight: number;
    subtitleWeight: number;
  };
  layouts?: Partial<Record<keyof typeof layouts, Partial<Layout>>>;
  rough?: {
    grid: { spacing: number; radius: number; opacity: number };
    trace: { width: number; amplitude: number; terminal: number };
    sketch: { color: string; opacity: number; scale: number };
    tag: { background: string; marker: string; opacity: number };
    tapeAngle: number;
  };
  panels: Panel[];
}
export const designs = Object.fromEntries(
  Object.entries(
    import.meta.glob<Design>('../data/channels/*.json', { eager: true, import: 'default' }),
  ).map(
    ([path, design]) =>
      [
        path
          .split('/')
          .pop()!
          .replace(/\.json$/, ''),
        design,
      ] as const,
  ),
);
export { formats, layouts };
export const bannerURL = (channel: string, network: Platform) =>
  `/banners/${channel}/${network}.jpg`;
export function hasBanner(channel: string, choice: string) {
  return choice === 'v1' && Object.hasOwn(designs, channel);
}
