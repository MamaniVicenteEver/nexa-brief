export const siteLanguages = [
  { locale: 'es', label: 'ES', name: 'Español' },
  { locale: 'en', label: 'EN', name: 'English' },
  { locale: 'pt-BR', label: 'PT-BR', name: 'Português do Brasil' },
] as const;

export type Locale = (typeof siteLanguages)[number]['locale'];

const routes = {
  es: { home: '/', channels: '/canales/', settings: '/configuracion/', identity: '/identidad/' },
  en: {
    home: '/en/',
    channels: '/en/channels/',
    settings: '/en/settings/',
    identity: '/en/identity/',
  },
  'pt-BR': {
    home: '/pt-br/',
    channels: '/pt-br/canais/',
    settings: '/pt-br/configuracao/',
    identity: '/pt-br/identidade/',
  },
} as const satisfies Record<Locale, Record<string, string>>;

export const readLocale = (value: string | undefined): Locale =>
  siteLanguages.find(({ locale }) => locale === value)?.locale ?? 'es';

export const text = <T>(locale: Locale, es: T, en: T, ptBr: T): T =>
  ({ es, en, 'pt-BR': ptBr })[locale];

export const homePath = (locale: Locale) => routes[locale].home;
export const settingsPath = (locale: Locale) => routes[locale].settings;
export const identityPath = (locale: Locale) => routes[locale].identity;
export const channelPath = (id: string, locale: Locale) => routes[locale].channels + id + '/';

export function alternatePath(pathname: string, target: Locale) {
  for (const route of Object.values(routes)) {
    if (pathname === route.settings) return settingsPath(target);
    if (pathname === route.identity) return identityPath(target);
    if (pathname.startsWith(route.channels)) {
      const id = pathname.slice(route.channels.length).replace(/\/$/, '');
      if (id) return channelPath(id, target);
    }
  }
  return homePath(target);
}
