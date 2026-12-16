import type { Localized } from '@/features/channels/model/types';
import { templateAsset, type TemplateId } from '@/features/configuration/lib/settings';

interface Avatar {
  name: Localized;
  image: string;
}

// Only published metadata is needed by the browser.
const profiles = import.meta.glob<Avatar>('../data/channels/*.json', {
  eager: true,
  import: 'profile',
});

export function avatarFor(channel: string, choice: TemplateId) {
  return choice === 'v1' ? profiles['../data/channels/' + channel + '.json'] : undefined;
}

export function avatarURL(channel: string, choice: TemplateId, original: string) {
  if (choice === 'default') return original;
  return avatarFor(channel, choice)?.image ?? templateAsset(channel, choice, 'perfil');
}
