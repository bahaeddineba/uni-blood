/* ═══════════════════════════════════════════════════════════════════════════
   Qatra — CORE CLIENT ENGINE
   Unified SVG Controls · Theme Sync · Confirm Dialog · Loading Guard · PWA
   ═══════════════════════════════════════════════════════════════════════════ */

(function () {
  function syncThemeIcons(theme) {
    const iconId = theme === 'dark' ? '#ub-moon' : '#ub-sun';
    document.querySelectorAll('.theme-toggle-use').forEach((useEl) => {
      useEl.setAttribute('href', iconId);
    });
  }

  window.toggleTheme = function () {
    const current = document.documentElement.getAttribute('data-theme') || 'dark';
    const next = current === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try {
      localStorage.setItem('uniblood_theme', next);
      localStorage.setItem('uniblood-theme', next);
    } catch (e) {}
    syncThemeIcons(next);
    if (typeof window.initCharts === 'function') {
      try { window.initCharts(); } catch (e) {}
    }
  };

  window.ubToast = function (text, type) {
    let stack = document.querySelector('.toast-stack');
    if (!stack) {
      stack = document.createElement('div');
      stack.className = 'toast-stack';
      document.body.appendChild(stack);
    }
    const toast = document.createElement('div');
    toast.className = 'toast ' + (type || 'success');
    const icon = type === 'error' ? '#ub-alert' : '#ub-check-circle';
    toast.innerHTML =
      '<svg class="ub-icon ub-icon-sm"><use href="' + icon + '"></use></svg>' +
      '<span></span>';
    toast.querySelector('span').textContent = text;
    stack.appendChild(toast);
    setTimeout(() => toast.classList.add('toast-hide'), 4000);
    setTimeout(() => toast.remove(), 4500);
  };

  // Custom In-App Confirmation Modal (Replaces native window.confirm)
  let pendingConfirmAction = null;
  window.ubConfirm = function (opts) {
    const overlay = document.getElementById('ubConfirmModal');
    if (!overlay) {
      if (typeof opts.onConfirm === 'function') opts.onConfirm();
      return;
    }
    const titleEl = document.getElementById('ubConfirmTitle');
    const bodyEl = document.getElementById('ubConfirmBody');
    const okBtn = document.getElementById('ubConfirmSubmitBtn');

    if (titleEl) titleEl.textContent = opts.title || '';
    if (bodyEl) bodyEl.textContent = opts.message || '';
    if (okBtn) {
      okBtn.textContent = opts.confirmLabel || 'Confirm';
      okBtn.className = 'ub-btn ' + (opts.tone === 'danger' ? 'ub-btn-primary' : opts.tone === 'success' ? 'ub-btn-success' : 'ub-btn-primary');
    }
    pendingConfirmAction = opts.onConfirm || null;
    overlay.classList.add('active');
    setTimeout(() => okBtn && okBtn.focus(), 40);
  };

  window.closeUbConfirm = function () {
    const overlay = document.getElementById('ubConfirmModal');
    if (overlay) overlay.classList.remove('active');
    pendingConfirmAction = null;
  };

  document.addEventListener('DOMContentLoaded', () => {
    const initialTheme = document.documentElement.getAttribute('data-theme') || 'dark';
    syncThemeIcons(initialTheme);

    // Keep the country code visible in the UI while submitting a canonical
    // 10-digit local number. Expand a pasted 9-digit international suffix.
    const normalizeAlgerianPhoneDisplay = (input) => {
      const original = input.value.trim();
      const compact = original.replace(/[\s()-]/g, '');
      let national = compact;
      if (national.startsWith('+213')) national = national.slice(4);
      else if (national.startsWith('00213')) national = national.slice(5);
      else if (national.startsWith('213') && national.length === 12) national = national.slice(3);
      if (/^[567]\d{8}$/.test(national)) national = '0' + national;
      if (/^0[567]\d{8}$/.test(national)) input.value = national;
    };
    const normalizePhoneFields = (root) => {
      (root || document).querySelectorAll('[data-algerian-phone]').forEach(normalizeAlgerianPhoneDisplay);
    };
    normalizePhoneFields(document);
    document.addEventListener('focusout', (event) => {
      if (event.target.matches && event.target.matches('[data-algerian-phone]')) {
        normalizeAlgerianPhoneDisplay(event.target);
      }
    });
    document.addEventListener('submit', (event) => {
      normalizePhoneFields(event.target);
    }, true);

    // Use short, field-specific browser messages only when the value is invalid.
    document.querySelectorAll('[data-invalid-message]').forEach((input) => {
      input.addEventListener('invalid', () => {
        if (input.validity.typeMismatch) {
          input.setCustomValidity(input.dataset.invalidMessage || '');
        }
      });
      input.addEventListener('input', () => input.setCustomValidity(''));
    });

    // Password reveal toggles (unified SVG eye/eye-off)
    document.querySelectorAll('[data-toggle-password]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const targetId = btn.getAttribute('data-toggle-password');
        const input = document.getElementById(targetId);
        if (!input) return;
        const showing = input.type === 'password';
        input.type = showing ? 'text' : 'password';
        btn.setAttribute('aria-pressed', showing ? 'true' : 'false');
        const useEl = btn.querySelector('use');
        if (useEl) {
          useEl.setAttribute('href', showing ? '#ub-eye-off' : '#ub-eye');
        }
      });
    });

    // Confirmation dialog hook for sensitive forms
    document.querySelectorAll('form[data-confirm-msg]').forEach((form) => {
      form.addEventListener('submit', (e) => {
        if (form.dataset.confirmed === 'true') return;
        e.preventDefault();
        window.ubConfirm({
          title: form.dataset.confirmTitle || '',
          message: form.dataset.confirmMsg || '',
          confirmLabel: form.dataset.confirmLabel || '',
          tone: form.dataset.confirmTone || 'primary',
          onConfirm: () => {
            form.dataset.confirmed = 'true';
            const btn = form.querySelector('button[type="submit"]');
            if (btn) btn.classList.add('is-loading');
            form.submit();
          },
        });
      });
    });

    const okBtn = document.getElementById('ubConfirmSubmitBtn');
    if (okBtn) {
      okBtn.addEventListener('click', () => {
        const fn = pendingConfirmAction;
        window.closeUbConfirm();
        if (typeof fn === 'function') fn();
      });
    }

    // Loading state guard on submit forms
    document.querySelectorAll('form[data-submit-loading]').forEach((form) => {
      form.addEventListener('submit', () => {
        const btn = form.querySelector('[data-loading-btn], button[type="submit"]');
        if (btn && !btn.disabled) {
          btn.classList.add('is-loading');
          setTimeout(() => { btn.disabled = true; }, 10);
        }
      });
    });

    // Auto-hide toast notifications
    document.querySelectorAll('.toast').forEach((t) => {
      setTimeout(() => t.classList.add('toast-hide'), 4200);
      setTimeout(() => t.remove(), 4800);
    });

    // ESC closes confirm dialog
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        window.closeUbConfirm();
      }
    });

    // PWA Installation & Network Status
    const installBtn = document.getElementById('pwaInstallBtn');
    const dismissBtn = document.getElementById('pwaDismissBtn');
    const banner = document.getElementById('pwaInstallBanner');
    const iosModal = document.getElementById('iosInstallModal');
    const isIos = /iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream;
    const isSafari = /^((?!chrome|android).)*safari/i.test(navigator.userAgent);
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone;

    if (isIos && isSafari && !isStandalone && !sessionStorage.getItem('pwa_prompt_dismissed')) {
      if (banner) banner.style.display = 'flex';
    }

    if (installBtn) {
      installBtn.addEventListener('click', async () => {
        if (deferredPrompt) {
          deferredPrompt.prompt();
          await deferredPrompt.userChoice;
          deferredPrompt = null;
          if (banner) banner.style.display = 'none';
        } else if (isIos && isSafari) {
          if (banner) banner.style.display = 'none';
          if (iosModal) iosModal.style.display = 'flex';
        }
      });
    }

    if (dismissBtn) {
      dismissBtn.addEventListener('click', () => {
        if (banner) banner.style.display = 'none';
        sessionStorage.setItem('pwa_prompt_dismissed', 'true');
      });
    }

    const networkBanner = document.getElementById('networkStatusBanner');
    const i18n = window.UB_I18N || {};
    window.addEventListener('offline', () => {
      if (networkBanner) {
        networkBanner.className = 'network-status-banner';
        const span = networkBanner.querySelector('span');
        if (span && i18n.offline) span.textContent = i18n.offline;
      }
    });
    window.addEventListener('online', () => {
      if (networkBanner) {
        networkBanner.className = 'network-status-banner online-restored';
        const span = networkBanner.querySelector('span');
        if (span && i18n.online) span.textContent = i18n.online;
        setTimeout(() => networkBanner.classList.add('offline-hidden'), 3200);
      }
    });
  });

  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {});
    });
  }

  let deferredPrompt = null;
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone;
    if (!isStandalone && !sessionStorage.getItem('pwa_prompt_dismissed')) {
      const banner = document.getElementById('pwaInstallBanner');
      if (banner) banner.style.display = 'flex';
    }
  });
})();
