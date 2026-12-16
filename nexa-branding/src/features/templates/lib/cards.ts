export function initializeTemplateCards() {
  for (const cards of document.querySelectorAll<HTMLElement>('[data-template-cards]')) {
    const emblem = cards.closest('.network-emblem');
    const channel = cards.dataset.templateCards;
    const toggle = emblem?.querySelector<HTMLButtonElement>(`[data-template-toggle="${channel}"]`);
    const node = emblem?.querySelector<HTMLButtonElement>(
      `.emblem-node[data-open-channel="${channel}"]`,
    );
    if (!node || !toggle) continue;

    let pinned = false;
    let timer = 0;
    const show = (open: boolean) => {
      window.clearTimeout(timer);
      cards.hidden = !open;
      toggle.setAttribute('aria-expanded', String(open));
    };
    const scheduleClose = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        if (!pinned && !cards.contains(document.activeElement)) show(false);
      }, 200);
    };
    for (const item of [node, toggle, cards]) {
      item.addEventListener('pointerenter', (event) => {
        if (event.pointerType === 'mouse') show(true);
      });
      item.addEventListener('pointerleave', scheduleClose);
    }
    toggle.addEventListener('click', () => {
      pinned = !pinned;
      show(pinned);
    });
    document.addEventListener('pointerdown', (event) => {
      if (!(event.target instanceof Node)) return;
      if ([node, toggle, cards].some((item) => item.contains(event.target as Node))) return;
      if (document.documentElement.classList.contains('dialog-open')) return;
      pinned = false;
      show(false);
    });
    document.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape' || cards.hidden) return;
      if (document.documentElement.classList.contains('dialog-open')) return;
      if (cards.contains(document.activeElement)) toggle.focus();
      pinned = false;
      show(false);
    });
    cards.addEventListener('focusout', (event) => {
      if (event.relatedTarget && !cards.contains(event.relatedTarget as Node)) scheduleClose();
    });
  }
}
