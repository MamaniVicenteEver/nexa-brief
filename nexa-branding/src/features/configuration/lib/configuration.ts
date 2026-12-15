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
  const banner = root.querySelector<HTMLSelectElement>('[data-settings-banner]')!;
  const profile = root.querySelector<HTMLSelectElement>('[data-settings-profile]')!;
  const save = root.querySelector<HTMLButtonElement>('[data-settings-save]')!;
  const reset = root.querySelector<HTMLButtonElement>('[data-settings-reset]')!;
  const status = root.querySelector<HTMLElement>('[data-settings-status]')!;
  const preview = root.querySelector<HTMLElement>('.settings__preview')!;
  const originalCover = root.querySelector<HTMLElement>('[data-preview-cover-default]')!;
  const coverImage = root.querySelector<HTMLImageElement>('[data-preview-cover-image]')!;
  const avatar = root.querySelector<HTMLImageElement>('[data-preview-avatar]')!;
  const locale = readLocale(root.dataset.locale);
  const tr = (es: string, en: string, ptBr: string) => text(locale, es, en, ptBr);
  let draft: VisualSettings = { version: 1, channels: {} };
  let revision = '';
  let saved = '';
  let loaded = false;
  const setText = (selector: string, value: string) => {
    const el = root.querySelector(selector);
    if (el) el.textContent = value;
  };
  const update = () => {
    const option = channel.selectedOptions[0];
    if (!option) return;
    const current = draft.channels[channel.value] || defaultChoice();
    banner.value = current.banner;
    profile.value = current.profile;
    const name = option.dataset.name || '';
    setText('[data-preview-name]', name);
    setText('[data-preview-cover-name]', name);
    setText('[data-preview-identity]', name);
    setText('[data-preview-category]', option.dataset.category || '');
    preview.style.setProperty('--preview-accent', option.dataset.accent || '#385d6b');
    originalCover.hidden = current.banner !== 'default';
    coverImage.hidden = current.banner === 'default';
    if (current.banner !== 'default')
      coverImage.src = templateAsset(channel.value, current.banner, 'banner');
    else coverImage.removeAttribute('src');
    avatar.src =
      current.profile === 'default'
        ? option.dataset.medallion || ''
        : templateAsset(channel.value, current.profile, 'perfil');
    const link = root.querySelector<HTMLAnchorElement>('[data-open-selected]')!;
    link.href = `${homePath(locale)}?canal=${encodeURIComponent(channel.value)}&red=youtube`;
    save.disabled = !loaded || JSON.stringify(draft) === saved;
    reset.disabled = !loaded;
  };
  const change = () => {
    draft.channels[channel.value] = {
      banner: banner.value as TemplateId,
      profile: profile.value as TemplateId,
    } satisfies Choice;
    status.textContent = tr(
      'Hay cambios sin guardar.',
      'You have unsaved changes.',
      'Há alterações não salvas.',
    );
    update();
  };
  channel.addEventListener('change', update);
  banner.addEventListener('change', change);
  profile.addEventListener('change', change);
  reset.addEventListener('click', () => {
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
      revision = await saveSettings(draft, revision);
      saved = JSON.stringify(draft);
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
      saved = JSON.stringify(draft);
      loaded = true;
      for (const control of [channel, banner, profile]) control.disabled = false;
      status.textContent = tr(
        'Configuración compartida cargada.',
        'Shared settings loaded.',
        'Configuração compartilhada carregada.',
      );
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
