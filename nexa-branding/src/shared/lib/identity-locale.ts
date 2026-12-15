import { siteLanguages, type Locale } from './locale';

export const chineseScripts = [
  { locale: 'zh-Hans', label: '简体中文' },
  { locale: 'zh-Hant', label: '繁體中文' },
] as const;

export type ChineseScript = (typeof chineseScripts)[number]['locale'];
export type IdentityLocale = Locale | ChineseScript;

export function readIdentityLocale(value: string | null): IdentityLocale | undefined {
  return [...siteLanguages, ...chineseScripts].find(({ locale }) => locale === value)?.locale;
}

export const isChinese = (locale: IdentityLocale): locale is ChineseScript =>
  locale === 'zh-Hans' || locale === 'zh-Hant';
