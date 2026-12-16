import { bindTemplateSection } from '@/features/templates/lib/section';
import { avatarURL } from '@/features/avatars/lib/catalog';
import { bannerURL, formats, hasBanner } from '@/features/banners/lib/catalog';
import { channels } from '@/features/channels/model/registry';
import { platforms, type Channel, type Platform } from '@/features/channels/model/types';
import {
  isChinese,
  readIdentityLocale,
  type ChineseScript,
  type IdentityLocale,
} from '@/shared/lib/identity-locale';
import { channelPath, readLocale, text } from '@/shared/lib/locale';
import {
  downloadFile,
  downloadCover,
  downloadAssignedBanner,
  downloadAssignedProfile,
} from './downloads';
import {
  defaultChoice,
  loadSettings,
  templateAsset,
  type VisualSettings,
} from '@/features/configuration/lib/settings';
import { getIdentityTranslation, getOutro, getProfileDescription } from './description';

export function initializePreview() {
  const dialog = document.querySelector<HTMLDialogElement>('#channel-preview');
  if (!dialog) return;
  const locale = readLocale(dialog.dataset.locale);
  let identityLocale: IdentityLocale = locale;
  let chineseScript: ChineseScript = 'zh-Hans';
  let current: Channel | undefined;
  let platform: Platform = 'youtube';
  let trigger: HTMLElement | null = null;
  let visualSettings: VisualSettings = { version: 1, channels: {} };
  let settingsAvailable = true;
  const status = dialog.querySelector<HTMLElement>('[data-preview-status]');
  const message = (es: string, en: string, ptBr: string) => {
    if (status) status.textContent = text(locale, es, en, ptBr);
  };
  const copyText = async (value: string) => {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(value);
      return;
    }
    const previous = document.activeElement as HTMLElement | null;
    const area = document.createElement('textarea');
    area.value = value;
    area.setAttribute('readonly', '');
    area.style.cssText = 'position:fixed;left:0;top:0;opacity:0;width:1px;height:1px';
    dialog.append(area);
    area.focus();
    area.select();
    const copied = document.execCommand('copy');
    area.remove();
    previous?.focus();
    if (!copied) throw new Error('Copy unavailable');
  };
  const tabs = [...dialog.querySelectorAll<HTMLButtonElement>('[data-platform]')];
  const panels = [...dialog.querySelectorAll<HTMLElement>('[role="tabpanel"]')];
  const profiles = [...dialog.querySelectorAll<HTMLElement>('[data-profile-channel]')];
  const outroPanels = [...dialog.querySelectorAll<HTMLElement>('[data-outro-channel]')];
  const languageOptions = [
    ...dialog.querySelectorAll<HTMLInputElement>('[data-identity-language]'),
  ];
  const scriptOptions = [...dialog.querySelectorAll<HTMLInputElement>('[data-chinese-script]')];
  const chineseLanguage = dialog.querySelector<HTMLElement>('[data-chinese-language]')!;
  const chineseScripts = dialog.querySelector<HTMLFieldSetElement>('[data-chinese-scripts]')!;

  const setIdentityText = (container: HTMLElement, selector: string, value: string) => {
    const target = container.querySelector<HTMLElement>(selector);
    if (!target) return;
    target.textContent = value;
    target.lang = identityLocale;
  };

  const renderIdentity = () => {
    if (!current) return;
    const channel = current;
    const translation = getIdentityTranslation(channel, identityLocale);
    const activeLanguage = isChinese(identityLocale) ? 'zh' : identityLocale;
    chineseLanguage.hidden = !channel.identityTranslations;
    chineseScripts.hidden = activeLanguage !== 'zh';
    languageOptions.forEach((input) => (input.checked = input.value === activeLanguage));
    scriptOptions.forEach((input) => (input.checked = input.value === chineseScript));

    for (const container of profiles) {
      if (container.dataset.profileChannel !== channel.id) continue;
      const network = container.dataset.profilePlatform as Platform;
      const { intro, invitation } = getProfileDescription(channel, network, identityLocale);
      setIdentityText(container, '[data-identity-category]', translation.category);
      setIdentityText(container, '[data-identity-description]', intro);
      const invitationBlock = container.querySelector<HTMLElement>('[data-identity-invitation]');
      if (invitationBlock) {
        invitationBlock.hidden = !invitation;
        setIdentityText(invitationBlock, '[data-invitation-title]', invitation?.title ?? '');
        setIdentityText(invitationBlock, '[data-invitation-body]', invitation?.body ?? '');
      }
      const topics = container.querySelector<HTMLElement>('[data-identity-topics]');
      const firstTile = topics?.firstElementChild;
      if (topics && firstTile) {
        topics.replaceChildren(
          ...translation.topics.map((topic, index) => {
            const tile = firstTile.cloneNode(true) as HTMLElement;
            const number = tile.querySelector<HTMLElement>('[data-topic-number]')!;
            number.textContent = String(index + 1).padStart(2, '0');
            setIdentityText(tile, '[data-topic-name]', topic);
            return tile;
          }),
        );
      }
    }

    const outro = outroPanels.find((panel) => panel.dataset.outroChannel === channel.id);
    if (outro) {
      const [thanks, actions, support] = getOutro(identityLocale);
      setIdentityText(outro, '[data-outro-thanks]', thanks);
      setIdentityText(outro, '[data-outro-actions]', actions);
      setIdentityText(outro, '[data-outro-support]', support);
    }
  };

  const selectIdentity = (requested: IdentityLocale) => {
    identityLocale = isChinese(requested) && !current?.identityTranslations ? locale : requested;
    if (isChinese(identityLocale)) chineseScript = identityLocale;
    renderIdentity();
  };

  const applyVisualSettings = () => {
    if (!current) return;
    const channelId = current.id;
    const choice = visualSettings.channels[channelId] || defaultChoice();
    profiles.forEach((container) => {
      if (container.dataset.profileChannel !== channelId) return;
      const original = container.querySelector<HTMLElement>('[data-default-banner]');
      const custom = container.querySelector<HTMLImageElement>('[data-custom-banner]');
      if (original && custom) {
        original.hidden = choice.banner !== 'default';
        custom.hidden = choice.banner === 'default';
        const network = container.dataset.profilePlatform;
        const designed =
          hasBanner(channelId, choice.banner) && (network === 'youtube' || network === 'facebook');
        if (designed) {
          const [width, height] = formats[network].preview;
          custom.style.aspectRatio = width + ' / ' + height;
          custom.style.height = 'auto';
          custom.src = bannerURL(channelId, network);
        } else {
          custom.style.removeProperty('height');
          custom.style.removeProperty('aspect-ratio');
          if (choice.banner !== 'default')
            custom.src = templateAsset(channelId, choice.banner, 'banner');
          else custom.removeAttribute('src');
        }
      }
      const avatar = container.querySelector<HTMLImageElement>('.profile-preview__avatar');
      if (avatar)
        avatar.src = avatarURL(channelId, choice.profile, avatar.dataset.originalSrc || '');
    });
  };
  loadSettings()
    .then(({ settings }) => {
      visualSettings = settings;
      applyVisualSettings();
    })
    .catch(() => {
      settingsAvailable = false;
      if (dialog.open)
        message(
          'No se pudo cargar la configuración compartida; se muestra el diseño predeterminado.',
          'Shared settings could not be loaded; the default is shown.',
          'Não foi possível carregar a configuração compartilhada. O design padrão está sendo exibido.',
        );
    });
  const syncUrl = () => {
    if (!current) return;
    const url = new URL(location.href);
    url.searchParams.set('canal', current.id);
    url.searchParams.set('red', platform);
    if (identityLocale !== locale || url.searchParams.has('idioma'))
      url.searchParams.set('idioma', identityLocale);
    if (templates.selected) url.searchParams.set('plantilla', templates.selected);
    else url.searchParams.delete('plantilla');
    history.replaceState(null, '', url);
  };
  const templates = bindTemplateSection(dialog, syncUrl);
  const selectPlatform = (next: Platform) => {
    platform = next;
    tabs.forEach((tab) => {
      const selected = tab.dataset.platform === platform;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
    });
    panels.forEach((panel) => {
      panel.hidden = panel.id !== `panel-${platform}`;
    });
    if (current) {
      const profile = current.socials[platform];
      const visit = dialog.querySelector<HTMLAnchorElement>('[data-visit-profile]');
      if (visit) {
        visit.hidden = !profile.url;
        if (profile.url) visit.href = profile.url;
        else visit.removeAttribute('href');
      }
    }
    message('', '', '');
    if (!settingsAvailable)
      message(
        'No se pudo cargar la configuración compartida; se muestra el diseño predeterminado.',
        'Shared settings could not be loaded; the default is shown.',
        'Não foi possível carregar a configuração compartilhada. O design padrão está sendo exibido.',
      );
    syncUrl();
  };
  const open = (
    id: string,
    source: HTMLElement | null = null,
    language: IdentityLocale = locale,
    requestedTemplate = '',
  ) => {
    current = channels.find((channel) => channel.id === id);
    if (!current) return;
    trigger = source;
    profiles.forEach((profile) => (profile.hidden = profile.dataset.profileChannel !== id));
    outroPanels.forEach((panel) => (panel.hidden = panel.dataset.outroChannel !== id));
    selectIdentity(language);
    const title = dialog.querySelector('#preview-title');
    if (title) title.textContent = current.name;
    const detail = dialog.querySelector<HTMLAnchorElement>('[data-channel-detail]');
    if (detail) detail.href = channelPath(id, locale);
    if (!dialog.open) dialog.showModal();
    document.documentElement.classList.add('dialog-open');
    templates.show(id, requestedTemplate);
    applyVisualSettings();
    selectPlatform(platform);
  };
  document
    .querySelectorAll<HTMLElement>('[data-open-channel]')
    .forEach((button) =>
      button.addEventListener('click', () =>
        open(button.dataset.openChannel || '', button, locale, button.dataset.openTemplate),
      ),
    );
  dialog.querySelector('[data-close-preview]')?.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) {
      const rect = dialog.getBoundingClientRect();
      const pointer = event as MouseEvent;
      if (
        pointer.clientX < rect.left ||
        pointer.clientX > rect.right ||
        pointer.clientY < rect.top ||
        pointer.clientY > rect.bottom
      )
        dialog.close();
    }
  });
  dialog.addEventListener('close', () => {
    document.documentElement.classList.remove('dialog-open');
    const url = new URL(location.href);
    url.searchParams.delete('canal');
    url.searchParams.delete('red');
    url.searchParams.delete('idioma');
    url.searchParams.delete('plantilla');
    history.replaceState(null, '', url);
    trigger?.focus();
  });
  for (const option of [...languageOptions, ...scriptOptions]) {
    option.addEventListener('change', () => {
      if (!option.checked) return;
      const language = option.value === 'zh' ? chineseScript : readIdentityLocale(option.value);
      if (!language) return;
      selectIdentity(language);
      const url = new URL(location.href);
      url.searchParams.set('idioma', identityLocale);
      history.replaceState(null, '', url);
      message('', '', '');
    });
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => selectPlatform(tab.dataset.platform as Platform));
    tab.addEventListener('keydown', (event) => {
      let target = index;
      if (event.key === 'ArrowRight') target = (index + 1) % tabs.length;
      else if (event.key === 'ArrowLeft') target = (index - 1 + tabs.length) % tabs.length;
      else if (event.key === 'Home') target = 0;
      else if (event.key === 'End') target = tabs.length - 1;
      else return;
      event.preventDefault();
      const next = tabs[target];
      if (next) {
        selectPlatform(next.dataset.platform as Platform);
        next.focus();
      }
    });
  });
  dialog.querySelector('[data-copy-name]')?.addEventListener('click', async () => {
    if (!current) return;
    try {
      await copyText(current.name);
      message('Nombre copiado.', 'Name copied.', 'Nome copiado.');
    } catch {
      message(
        'No se pudo copiar el nombre.',
        'Name could not be copied.',
        'Não foi possível copiar o nome.',
      );
    }
  });
  dialog.querySelector('[data-copy-description]')?.addEventListener('click', async () => {
    if (!current) return;
    try {
      const { intro, invitation } = getProfileDescription(current, platform, identityLocale);
      const description = invitation
        ? `${intro}\n\n${invitation.title}\n${invitation.body}`
        : intro;
      await copyText(description);
      message('Descripción copiada.', 'Description copied.', 'Descrição copiada.');
    } catch {
      message(
        'No se pudo copiar. Selecciona la descripción del perfil.',
        'Copy unavailable. Select the profile description.',
        'Não foi possível copiar. Selecione a descrição do perfil.',
      );
    }
  });
  for (const [selector, key, suffix] of [
    ['[data-download-logo]', 'medallion', 'logo'],
    ['[data-download-symbol]', 'symbol', 'transparent'],
  ] as const) {
    dialog.querySelector(selector)?.addEventListener('click', () => {
      if (!current) return;
      const asset = current[key];
      downloadFile(asset, `${current.id}-${suffix}.${asset.split('.').pop()}`);
      message('Descarga iniciada.', 'Download started.', 'Download iniciado.');
    });
  }
  dialog.querySelector('[data-download-cover]')?.addEventListener('click', async () => {
    if (!current) return;
    try {
      const choice = visualSettings.channels[current.id] || defaultChoice();
      if (
        hasBanner(current.id, choice.banner) ||
        (choice.banner !== 'default' && (platform === 'youtube' || platform === 'facebook'))
      )
        await downloadAssignedBanner(current, platform, choice.banner);
      else await downloadCover(current, platform, identityLocale);
      message('Portada descargada.', 'Cover downloaded.', 'Capa baixada.');
    } catch {
      message(
        'No se pudo crear la portada. Inténtalo de nuevo.',
        'Cover could not be created. Try again.',
        'Não foi possível criar a capa. Tente novamente.',
      );
    }
  });
  dialog.querySelector('[data-download-profile]')?.addEventListener('click', async () => {
    if (!current) return;
    try {
      const choice = visualSettings.channels[current.id] || defaultChoice();
      await downloadAssignedProfile(current, choice.profile);
      message(
        'Imagen de perfil descargada.',
        'Profile image downloaded.',
        'Imagem de perfil baixada.',
      );
    } catch {
      message(
        'No se pudo descargar la imagen de perfil.',
        'Profile image could not be downloaded.',
        'Não foi possível baixar a imagem de perfil.',
      );
    }
  });
  const params = new URLSearchParams(location.search);
  const requested = params.get('red');
  if (platforms.includes(requested as Platform)) platform = requested as Platform;
  const id = params.get('canal');
  if (id)
    open(
      id,
      null,
      readIdentityLocale(params.get('idioma')) ?? locale,
      params.get('plantilla') ?? '',
    );
}
