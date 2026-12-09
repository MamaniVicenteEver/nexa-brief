import type { Channel, Platform } from '@/features/channels/model/types';
import { text, type Locale } from '@/shared/lib/locale';

export function getProfileDescription(channel: Channel, platform: Platform, locale: Locale) {
  const body = platform === 'youtube' ? channel.youtubeInvitation?.[locale] : undefined;
  const invitation = body
    ? {
        title: text(locale, `SÉ PARTE DE ${channel.name}`, `BE PART OF ${channel.name}`),
        body,
      }
    : undefined;

  return { intro: channel.description[locale], invitation };
}
