import { avatarFor } from '@/features/avatars/lib/catalog';
import { bindAvatar } from '@/features/avatars/lib/preview';
import { bindBanner } from '@/features/banners/lib/preview';
import { designs, hasBanner } from '@/features/banners/lib/catalog';
import { homePath, readLocale, text } from '@/shared/lib/locale';
import {
  defaultChoice,
  loadSettings,
  saveSettings,
  templateAsset,
  type Choice,
  type TemplateId,
  type VisualSettings,
} from './settings';

export function initializeSettings() {
  const root = document.querySelector<HTMLElement>('[data-visual-settings]');
  if (!root) return;
  const form = root.querySelector<HTMLFormElement>('[data-settings-form]')!;
  const channel = root.querySelector<HTMLSelectElement>('[data-settings-channel]')!;
  const banner = root.querySelector<HTMLFieldSetElement>('[data-settings-banner]')!;
  const profile = root.querySelector<HTMLFieldSetElement>('[data-settings-profile]')!;
  const save = root.querySelector<HTMLButtonElement>('[data-settings-save]')!;
  const reset = root.querySelector<HTMLButtonElement>('[data-settings-reset]')!;
  const status = root.querySelector<HTMLElement>('[data-settings-status]')!;
  const preview = root.querySelector<HTMLElement>('.settings__preview')!;
  const showBanner = bindBanner(root.querySelector<HTMLElement>('[data-banners]')!);
  const bannerName = root.querySelector<HTMLElement>('[data-banner-name]')!;
  const initialName = bannerName.textContent;
  const params = new URLSearchParams(location.search);
  const requested = params.get('canal');
  if (requested && [...channel.options].some((option) => option.value === requested))
    channel.value = requested;
  const originalCover = root.querySelector<HTMLElement>('[data-preview-cover-default]')!;
  const coverImage = root.querySelector<HTMLImageElement>('[data-preview-cover-image]')!;
  const showAvatar = bindAvatar(root.querySelector<HTMLElement>('[data-avatar]')!);
  const avatarName = root.querySelector<HTMLElement>('[data-avatar-name]')!;
  const initialAvatarName = avatarName.textContent;
  const locale = readLocale(root.dataset.locale);
  const tr = (es: string, en: string, ptBr: string) => text(locale, es, en, ptBr);
  let draft: VisualSettings = { version: 1, channels: {} };
  let revision = '';
  let saved = '';
  let loaded = false;
  const snapshot = () =>
    JSON.stringify(
      Object.entries(draft.channels)
        .filter(([, choice]) => choice.banner !== 'default' || choice.profile !== 'default')
        .sort(([a], [b]) => a.localeCompare(b)),
    );
  const setText = (selector: string, value: string) => {
    const el = root.querySelector(selector);
    if (el) el.textContent = value;
  };
  const update = () => {
    const option = channel.selectedOptions[0];
    if (!option) return;
    const current = draft.channels[channel.value] || defaultChoice();
    for (const [group, value, warning] of [
      [banner, current.banner, '[data-banner-legacy]'],
      [profile, current.profile, '[data-profile-legacy]'],
    ] as const) {
      group.querySelectorAll<HTMLInputElement>('input[type="radio"]').forEach((input) => {
        input.checked = input.value === value;
      });
      root.querySelector<HTMLElement>(warning)!.hidden = value === 'default' || value === 'v1';
    }
    const name = option.dataset.name || '';
    setText('[data-preview-name]', name);
    setText('[data-preview-cover-name]', name);
    setText('[data-preview-category]', option.dataset.category || '');
    preview.style.setProperty('--preview-accent', option.dataset.accent || '#385d6b');
    originalCover.hidden = current.banner !== 'default';
    root.toggleAttribute('data-banner-channel', Object.hasOwn(designs, channel.value));
    const custom = hasBanner(channel.value, current.banner);
    bannerName.textContent = designs[channel.value]?.name[locale] ?? initialName;
    showBanner(custom ? channel.value : null);
    coverImage.hidden = current.banner === 'default' || custom;
    if (!coverImage.hidden) coverImage.src = templateAsset(channel.value, current.banner, 'banner');
    else coverImage.removeAttribute('src');
    avatarName.textContent = avatarFor(channel.value, 'v1')?.name[locale] ?? initialAvatarName;
    showAvatar(channel.value, name, current.profile, option.dataset.medallion || '');
    const link = root.querySelector<HTMLAnchorElement>('[data-open-selected]')!;
    link.href = `${homePath(locale)}?canal=${encodeURIComponent(channel.value)}&red=youtube`;
    save.disabled = !loaded || snapshot() === saved;
    reset.disabled = !loaded;
    if (loaded && save.disabled && status.dataset.draft) {
      status.textContent = tr(
        'Sin cambios pendientes.',
        'No pending changes.',
        'Sem alterações pendentes.',
      );
      delete status.dataset.draft;
    }
  };
  const change = (kind: keyof Choice, group: HTMLFieldSetElement) => {
    const selected = group.querySelector<HTMLInputElement>('input:checked');
    if (!selected) return;
    draft.channels[channel.value] = {
      ...(draft.channels[channel.value] || defaultChoice()),
      [kind]: selected.value as TemplateId,
    } satisfies Choice;
    status.dataset.draft = 'true';
    status.textContent = tr(
      'Hay cambios sin guardar.',
      'You have unsaved changes.',
      'Há alterações não salvas.',
    );
    update();
  };
  channel.addEventListener('change', update);
  banner.addEventListener('change', () => change('banner', banner));
  profile.addEventListener('change', () => change('profile', profile));
  reset.addEventListener('click', () => {
    status.dataset.draft = 'true';
    draft.channels[channel.value] = defaultChoice();
    status.textContent = tr(
      'Valores predeterminados preparados. Guarda para aplicarlos.',
      'Defaults restored. Save to apply them.',
      'Padrões restaurados. Salve para aplicá-los.',
    );
    update();
  });
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!loaded) return;
    save.disabled = true;
    try {
      const submitted = snapshot();
      revision = await saveSettings(draft, revision);
      saved = submitted;
      if (submitted !== snapshot()) {
        update();
        return;
      }
      delete status.dataset.draft;
      status.textContent = tr(
        'Configuración guardada para todos los dispositivos.',
        'Settings saved for all devices.',
        'Configuração salva para todos os dispositivos.',
      );
    } catch (error) {
      status.textContent =
        error instanceof Error
          ? error.message
          : tr('No se pudo guardar.', 'Could not save.', 'Não foi possível salvar.');
    }
    update();
  });
  for (const control of [channel, banner, profile]) control.disabled = true;
  loadSettings()
    .then((result) => {
      draft = result.settings;
      revision = result.revision;
      saved = snapshot();
      loaded = true;
      for (const control of [channel, banner, profile]) control.disabled = false;
      status.textContent = tr(
        'Configuración compartida cargada.',
        'Shared settings loaded.',
        'Configuração compartilhada carregada.',
      );
      if (
        requested === channel.value &&
        params.get('portada') === 'v1' &&
        hasBanner(requested, 'v1') &&
        draft.channels[requested]?.banner !== 'v1'
      ) {
        banner.querySelector<HTMLInputElement>('input[value="v1"]')!.checked = true;
        change('banner', banner);
      }
      if (
        requested === channel.value &&
        params.get('perfil') === 'v1' &&
        avatarFor(requested, 'v1') &&
        draft.channels[requested]?.profile !== 'v1'
      ) {
        profile.querySelector<HTMLInputElement>('input[value="v1"]')!.checked = true;
        change('profile', profile);
      }
      update();
    })
    .catch(() => {
      status.textContent = tr(
        'No se pudo cargar la configuración compartida.',
        'Shared settings could not be loaded.',
        'Não foi possível carregar a configuração compartilhada.',
      );
    });
  update();
}
