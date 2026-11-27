document.addEventListener('DOMContentLoaded', () => {
  // Password reveal toggle
  document.querySelectorAll('[data-toggle-password]').forEach(btn => {
    btn.addEventListener('click', () => {
      const input = document.getElementById(btn.dataset.togglePassword);
      if (!input) return;
      input.type = input.type === 'password' ? 'text' : 'password';
      btn.innerHTML = input.type === 'password' 
        ? '<i class="fa-regular fa-eye"></i>' 
        : '<i class="fa-regular fa-eye-slash"></i>';
    });
  });

  // Action confirmations
  document.querySelectorAll('form[data-confirm]').forEach(form => {
    form.addEventListener('submit', e => {
      if (!window.confirm(form.dataset.confirm)) e.preventDefault();
    });
  });

  // Mobile navbar menu toggle
  const menu = document.querySelector('.mobile-menu');
  if (menu) {
    menu.addEventListener('click', () => {
      document.querySelector('.nav-links')?.classList.toggle('nav-open');
    });
  }

  // Auto-hide toast notifications cleanly and remove pointer capture
  document.querySelectorAll('.toast').forEach(t => {
    setTimeout(() => t.classList.add('toast-hide'), 4200);
    setTimeout(() => t.remove(), 4800);
  });

  // Form styling helpers
  document.querySelectorAll('.register-form input, .register-form select').forEach(el => {
    el.classList.add('form-control');
    if (el.type === 'checkbox') el.classList.add('check-control');
  });

  // Initialize theme toggle icon based on current state (Moon in dark mode, Sun in light mode)
  const isDark = (document.documentElement.getAttribute('data-theme') || 'dark') === 'dark';
  document.querySelectorAll('.theme-toggle-icon').forEach(icon => {
    icon.className = isDark ? 'fa-solid fa-moon theme-toggle-icon' : 'fa-solid fa-sun theme-toggle-icon';
  });
});

// Global Theme Switcher
window.toggleTheme = function() {
  const current = document.documentElement.getAttribute('data-theme') || 'dark';
  const next = current === 'dark' ? 'light' : 'dark';
  
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem('uniblood_theme', next);
  localStorage.setItem('uniblood-theme', next);

  document.querySelectorAll('.theme-toggle-icon').forEach(icon => {
    icon.className = next === 'dark' ? 'fa-solid fa-moon theme-toggle-icon' : 'fa-solid fa-sun theme-toggle-icon';
  });

  if (typeof initCharts === 'function') {
    try { initCharts(); } catch(e) {}
  }
};

/* ═══════════════════════════════════════════════════════════════════════════
   PROGRESSIVE WEB APP (PWA) ENGINE & NATIVE APPS EXPERIENCES
   ═══════════════════════════════════════════════════════════════════════════ */

// 1. Service Worker Registration
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' })
      .then((registration) => {
        console.log('[UNI BLOOD PWA] Service Worker active, scope:', registration.scope);
      })
      .catch((error) => {
        console.warn('[UNI BLOOD PWA] Service Worker registration failed:', error);
      });
  });
}

// 2. PWA Installation Management (Android / Desktop Chrome / Edge & iOS Safari)
let deferredPrompt = null;

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredPrompt = e;

  const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone;
  const isDismissed = sessionStorage.getItem('pwa_prompt_dismissed');

  if (!isStandalone && !isDismissed) {
    const banner = document.getElementById('pwaInstallBanner');
    if (banner) banner.style.display = 'flex';
  }
});

window.addEventListener('appinstalled', () => {
  console.log('[UNI BLOOD PWA] Application installed successfully');
  const banner = document.getElementById('pwaInstallBanner');
  if (banner) banner.style.display = 'none';
  deferredPrompt = null;
});

document.addEventListener('DOMContentLoaded', () => {
  const installBtn = document.getElementById('pwaInstallBtn');
  const dismissBtn = document.getElementById('pwaDismissBtn');
  const banner = document.getElementById('pwaInstallBanner');
  const iosModal = document.getElementById('iosInstallModal');

  // Detect iOS Safari
  const isIos = /iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream;
  const isSafari = /^((?!chrome|android).)*safari/i.test(navigator.userAgent);
  const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone;

  // On iOS Safari, if not installed and not dismissed, show install button
  if (isIos && isSafari && !isStandalone && !sessionStorage.getItem('pwa_prompt_dismissed')) {
    if (banner) banner.style.display = 'flex';
  }

  if (installBtn) {
    installBtn.addEventListener('click', async () => {
      if (deferredPrompt) {
        deferredPrompt.prompt();
        const { outcome } = await deferredPrompt.userChoice;
        console.log('[UNI BLOOD PWA] User install choice:', outcome);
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

  // 3. Real-Time Network Online/Offline Indicators
  const networkBanner = document.getElementById('networkStatusBanner');

  window.addEventListener('offline', () => {
    if (networkBanner) {
      networkBanner.className = 'network-status-banner';
      networkBanner.innerHTML = '<i class="fa-solid fa-wifi-slash"></i> <span>أنت الآن في وضع عدم الاتصال — يمكنك الاستمرار بتصفح البيانات المحفوظة</span>';
    }
  });

  window.addEventListener('online', () => {
    if (networkBanner) {
      networkBanner.className = 'network-status-banner online-restored';
      networkBanner.innerHTML = '<i class="fa-solid fa-wifi"></i> <span>تم استعادة الاتصال بالإنترنت بنجاح!</span>';
      setTimeout(() => {
        networkBanner.classList.add('offline-hidden');
      }, 3500);
    }
  });

  // 4. Mobile Bottom Bar Active Item Sync
  const currentPath = window.location.pathname;
  document.querySelectorAll('.mobile-nav-item').forEach((link) => {
    const href = link.getAttribute('href');
    if (href && (href === currentPath || (href.length > 1 && currentPath.startsWith(href) && href !== '/'))) {
      link.classList.add('active');
    }
  });
});
