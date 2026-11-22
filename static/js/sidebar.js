document.addEventListener('DOMContentLoaded', () => {
  const shell = document.querySelector('[data-dashboard-shell]');
  const sidebar = document.querySelector('[data-sidebar]');
  const toggle = document.querySelector('[data-sidebar-toggle]');
  const backdrop = document.querySelector('[data-sidebar-backdrop]');
  if (!shell || !sidebar || !toggle) return;

  const isAdminLayout = shell.classList.contains('admin-dashboard-shell');
  const mobileLayout = window.matchMedia('(max-width: 1100px)');
  const storageKey = 'hireconnect-admin-sidebar-collapsed';

  if (isAdminLayout) {
    try {
      if (window.localStorage.getItem(storageKey) === 'true') {
        shell.classList.add('is-sidebar-collapsed');
      }
    } catch (error) {
      // Sidebar state remains usable when browser storage is unavailable.
    }
  }

  const setOverlayOpen = (open) => {
    sidebar.classList.toggle('is-open', open);
    if (backdrop) backdrop.hidden = !open;
    document.body.classList.toggle('sidebar-overlay-open', open && Boolean(backdrop));
  };

  const updateToggleState = () => {
    const isMobile = mobileLayout.matches;
    const expanded = isMobile
      ? sidebar.classList.contains('is-open')
      : !shell.classList.contains('is-sidebar-collapsed');
    toggle.setAttribute('aria-expanded', String(expanded));
    toggle.setAttribute(
      'aria-label',
      isMobile ? (expanded ? 'Close navigation' : 'Open navigation')
        : (expanded ? 'Collapse navigation' : 'Expand navigation'),
    );
    if (isAdminLayout && !isMobile) setOverlayOpen(false);
  };

  toggle.addEventListener('click', () => {
    if (mobileLayout.matches) {
      setOverlayOpen(!sidebar.classList.contains('is-open'));
    } else if (isAdminLayout) {
      const collapsed = shell.classList.toggle('is-sidebar-collapsed');
      try {
        window.localStorage.setItem(storageKey, String(collapsed));
      } catch (error) {
        // The in-page toggle still works when browser storage is unavailable.
      }
    } else {
      setOverlayOpen(!sidebar.classList.contains('is-open'));
    }
    updateToggleState();
  });

  backdrop?.addEventListener('click', () => {
    setOverlayOpen(false);
    updateToggleState();
  });

  sidebar.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => {
      if (mobileLayout.matches) {
        setOverlayOpen(false);
        updateToggleState();
      }
    });
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && sidebar.classList.contains('is-open')) {
      setOverlayOpen(false);
      updateToggleState();
      toggle.focus();
    }
  });

  mobileLayout.addEventListener('change', () => {
    setOverlayOpen(false);
    updateToggleState();
  });
  updateToggleState();
});
