export function bindTemplateSection(dialog: HTMLDialogElement, sync: () => void) {
  let section: HTMLElement | undefined;
  let selected = '';
  const sections = [...dialog.querySelectorAll<HTMLElement>('[data-template-section]')];

  const select = (requested: string) => {
    const buttons = [
      ...(section?.querySelectorAll<HTMLButtonElement>('[data-select-template]') ?? []),
    ];
    const active =
      buttons.find((button) => button.dataset.selectTemplate === requested) ?? buttons[0];
    selected = active?.dataset.selectTemplate ?? '';
    for (const button of buttons) button.setAttribute('aria-pressed', String(button === active));
    return active;
  };

  for (const item of sections) {
    for (const button of item.querySelectorAll<HTMLButtonElement>('[data-select-template]')) {
      button.addEventListener('click', () => {
        select(button.dataset.selectTemplate ?? '');
        sync();
      });
    }
  }

  return {
    get selected() {
      return selected;
    },
    show(channel: string, requested = '') {
      section = sections.find((item) => item.dataset.templateSection === channel);
      for (const item of sections) item.hidden = item !== section;
      const active = select(requested);
      if (selected) active?.focus();
    },
  };
}
