import type { Channel, IdentityTranslation, Platform } from '@/features/channels/model/types';
import { isChinese, type IdentityLocale } from '@/shared/lib/identity-locale';

export function getIdentityTranslation(
  channel: Channel,
  locale: IdentityLocale,
): IdentityTranslation {
  if (isChinese(locale)) {
    return channel.identityTranslations?.[locale] ?? getIdentityTranslation(channel, 'es');
  }
  return {
    category: channel.category[locale],
    description: channel.description[locale],
    topics: channel.topics[locale],
    youtubeInvitation: channel.youtubeInvitation?.[locale],
  };
}

const invitationHeadings = {
  es: 'SÉ PARTE DE',
  en: 'BE PART OF',
  'pt-BR': 'FAÇA PARTE DA',
  'zh-Hans': '加入',
  'zh-Hant': '加入',
} satisfies Record<IdentityLocale, string>;

export function getProfileDescription(
  channel: Channel,
  platform: Platform,
  locale: IdentityLocale,
) {
  const copy = getIdentityTranslation(channel, locale);
  const body = platform === 'youtube' ? copy.youtubeInvitation : undefined;
  const invitation = body
    ? { title: [invitationHeadings[locale], channel.name].join(' '), body }
    : undefined;

  return { intro: copy.description, invitation };
}

const outros = {
  es: [
    'Gracias por acompañarnos',
    'Comparte · Suscríbete · Sigue explorando',
    'Tu apoyo hace posible la próxima historia.',
  ],
  en: [
    'Thanks for joining us',
    'Share · Subscribe · Keep exploring',
    'Your support makes the next story possible.',
  ],
  'pt-BR': [
    'Obrigado por nos acompanhar',
    'Compartilhe · Inscreva-se · Continue explorando',
    'Seu apoio torna possível a próxima história.',
  ],
  'zh-Hans': ['感谢你的陪伴', '分享 · 订阅 · 继续探索', '有你的支持，我们才能继续讲述更多故事。'],
  'zh-Hant': ['謝謝你的陪伴', '分享 · 訂閱 · 繼續探索', '有你的支持，我們才能繼續說更多故事。'],
} satisfies Record<IdentityLocale, [string, string, string]>;

export const getOutro = (locale: IdentityLocale) => outros[locale];
