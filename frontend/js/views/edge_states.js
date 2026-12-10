// InstaVibe — Edge and Error State Views — UI/UX v2.1 §8

import { settingsManager } from '../settings.js';
import { showToast } from '../components/toast.js';
import { api } from '../api.js';

export const EDGE_STATES = {
  INVALID_PROFILE: {
    tag: 'Invalid Handle',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>`,
    headline: 'Not a valid handle.',
    desc: 'Instagram handles must be between 1 and 30 characters and can only contain letters, numbers, periods, and underscores.',
    primary: 'Fix handle',
    quiet: 'Back to home',
    glow: 'rgba(255, 74, 43, 0.16)',
    action: (router) => router.navigate('/'),
  },
  PROFILE_NOT_FOUND: {
    tag: 'Ghost Account',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line><line x1="8" y1="11" x2="14" y2="11"></line></svg>`,
    headline: 'Bestie, that @ doesn’t exist.',
    desc: 'Checked the grid and came back empty—either there’s a typo in the handle or this account deleted itself into the void.',
    primary: 'Try another @',
    quiet: 'Back to home',
    glow: 'rgba(255, 159, 28, 0.16)',
    samples: ['creators', 'natgeo', 'nasa'],
    action: (router) => router.navigate('/'),
  },
  PROFILE_PRIVATE: {
    tag: 'Locked Grid',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path></svg>`,
    headline: 'Locked up tight. Respecting the gate.',
    desc: 'This account is private, and we don’t do creepy workarounds or ask for logins. Drop a public @ instead and let’s read the vibe.',
    primary: 'Scan a public @',
    quiet: 'Back to home',
    glow: 'rgba(212, 255, 58, 0.18)',
    samples: ['creators', 'natgeo', 'spotify'],
    action: (router) => router.navigate('/'),
  },
  RATE_LIMITED: {
    tag: 'Pacing Check',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>`,
    headline: 'Easy. Try again in a minute.',
    desc: 'Instagram is temporarily rate-limiting requests from this network. Take a brief pause while the cooldown window clears.',
    primary: 'Got it',
    quiet: 'Back to home',
    glow: 'rgba(255, 159, 28, 0.16)',
    action: (router) => router.navigate('/'),
  },
  DAILY_LIMIT_REACHED: {
    tag: 'Daily Quota',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`,
    headline: "That's today's rolls. Back at midnight.",
    desc: "You've reached the maximum number of scans allowed per day. Daily limits reset at midnight, or you can browse your recent reports.",
    primary: 'Browse past rolls',
    quiet: 'Back to home',
    glow: 'rgba(46, 196, 182, 0.16)',
    action: (router) => router.navigate('/'),
  },
  COOLDOWN_ACTIVE: {
    tag: 'Cooldown Active',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8h1a4 4 0 0 1 0 8h-1"></path><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z"></path><line x1="6" y1="1" x2="6" y2="4"></line><line x1="10" y1="1" x2="10" y2="4"></line><line x1="14" y1="1" x2="14" y2="4"></line></svg>`,
    headline: 'Instagram needs a breather.',
    desc: 'The Instagram collection engine is resting to avoid bot-detection checkpoints. Please check back in a few minutes.',
    primary: 'Open recent rolls',
    quiet: 'Back to home',
    glow: 'rgba(255, 159, 28, 0.16)',
    action: (router) => router.navigate('/'),
  },
  NO_DATA: {
    tag: 'Empty Grid',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><circle cx="8.5" cy="8.5" r="1.5"></circle><polyline points="21 15 16 10 5 21"></polyline></svg>`,
    headline: 'Zero posts, maximum mystery.',
    desc: 'This public account hasn’t dropped any posts or reels yet, so there’s nothing for the vibe check to read.',
    primary: 'Try another @',
    quiet: 'Back to home',
    glow: 'rgba(255, 255, 255, 0.1)',
    samples: ['creators', 'natgeo'],
    action: (router) => router.navigate('/'),
  },
  COLLECTION_FAILED: {
    tag: 'Sync Failed',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>`,
    headline: "Couldn't finish this one.",
    desc: 'A temporary network interruption prevented us from completing the scan. No data was lost, feel free to retry.',
    primary: 'Try again',
    quiet: 'Back to home',
    glow: 'rgba(255, 74, 43, 0.16)',
    action: (router) => router.navigate('/'),
  },
  OFFLINE: {
    tag: 'No Connection',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="1" y1="1" x2="23" y2="23"></line><path d="M16.72 11.06A10.94 10.94 0 0 1 19 12.55"></path><path d="M5 12.55a10.94 10.94 0 0 1 5.17-2.39"></path><path d="M10.71 5.05A16 16 0 0 1 22.58 9"></path><path d="M1.42 9a15.91 15.91 0 0 1 4.7-2.88"></path><path d="M8.53 16.11a6 6 0 0 1 6.95 0"></path><line x1="12" y1="20" x2="12.01" y2="20"></line></svg>`,
    headline: 'No internet connection.',
    desc: 'You seem to be offline. Reconnect to Wi-Fi or cellular data and give it another spin.',
    primary: 'Retry connection',
    quiet: 'Back to home',
    glow: 'rgba(255, 74, 43, 0.16)',
    action: (router) => router.navigate('/'),
  },
  NOT_FOUND: {
    tag: 'Roll Expired',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="15" y1="9" x2="9" y2="15"></line><line x1="9" y1="9" x2="15" y2="15"></line></svg>`,
    headline: 'Cleared after 24 hours.',
    desc: 'We wipe all stored profile data every 24 hours to keep things private and fresh. Run a quick re-scan anytime.',
    primary: 'Scan again',
    quiet: 'Back to home',
    glow: 'rgba(212, 255, 58, 0.16)',
    action: (router) => router.navigate('/'),
  },
};

export function renderEdgeState(container, router, errorCode, details = {}) {
  const state = EDGE_STATES[errorCode] || {
    tag: 'Notice',
    icon: `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>`,
    headline: 'Something slipped.',
    desc: 'An unexpected state occurred while processing this request. Please head back to home to try again.',
    primary: 'Try again',
    quiet: 'Back to home',
    glow: 'rgba(255, 255, 255, 0.1)',
    action: (r) => r.navigate('/'),
  };

  let displayHeadline = state.headline;
  if (errorCode === 'RATE_LIMITED' && details.retry_after) {
    displayHeadline = `Easy. Try again in ${details.retry_after}s.`;
  } else if (errorCode === 'DAILY_LIMIT_REACHED' && details.resets_at) {
    try {
      const resetTime = new Date(details.resets_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      displayHeadline = `That's today's rolls. Back at ${resetTime}.`;
    } catch {}
  } else if (errorCode === 'COOLDOWN_ACTIVE' && details.cooldown_until) {
    try {
      const cdTime = new Date(details.cooldown_until).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      displayHeadline = `Instagram needs a breather until ${cdTime}.`;
    } catch {}
  }

  container.innerHTML = `
    <header class="app-header">
      <button id="btn-edge-back" class="theme-pill-btn spring-press" aria-label="Go back">
        ← Back
      </button>
      <div class="wordmark-badge">
        <svg class="wordmark-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="3" y="3" width="18" height="18" rx="4"></rect>
          <circle cx="12" cy="12" r="4"></circle>
          <line x1="17.5" y1="6.5" x2="17.51" y2="6.5"></line>
        </svg>
        <span class="wordmark">InstaVibe</span>
      </div>
      <div class="header-actions">
        <button id="edge-theme-toggle" class="theme-pill-btn spring-press" aria-label="Toggle theme">
          ${settingsManager.settings.theme === 'paper' ? 'Dark' : 'Paper'}
        </button>
      </div>
    </header>

    <main class="edge-container">
      <div class="edge-card">
        <div class="edge-ambient-glow" style="background: radial-gradient(circle, ${state.glow || 'rgba(212,255,58,0.14)'} 0%, transparent 70%);"></div>

        <div class="edge-icon-pill">
          ${state.icon}
        </div>

        <span class="edge-badge-tag">${state.tag || 'Notice'}</span>

        <h2 class="edge-title">${displayHeadline}</h2>
        <p class="edge-desc">${state.desc || ''}</p>

        <div class="edge-action-group">
          <button id="btn-edge-primary" class="edge-btn-primary spring-press">
            <span>${state.primary}</span>
            <span style="font-size: 18px; line-height: 1;">→</span>
          </button>

          ${
            state.quiet
              ? `<button id="btn-edge-quiet" class="edge-btn-secondary spring-press">
                  ${state.quiet}
                </button>`
              : ''
          }
        </div>
      </div>
    </main>
  `;

  // Attach event handlers
  const backBtn = container.querySelector('#btn-edge-back');
  if (backBtn) backBtn.addEventListener('click', () => router.navigate('/'));

  const themeToggle = container.querySelector('#edge-theme-toggle');
  if (themeToggle) {
    themeToggle.addEventListener('click', () => {
      const next = settingsManager.toggleTheme();
      themeToggle.textContent = next === 'paper' ? 'Dark' : 'Paper';
      showToast(`Theme: ${next}`);
    });
  }

  const primaryBtn = container.querySelector('#btn-edge-primary');
  if (primaryBtn) {
    primaryBtn.addEventListener('click', () => {
      if (typeof state.action === 'function') state.action(router);
      else router.navigate('/');
    });
  }

  const quietBtn = container.querySelector('#btn-edge-quiet');
  if (quietBtn) {
    quietBtn.addEventListener('click', () => router.navigate('/'));
  }

  // Enrich COOLDOWN_ACTIVE / RATE_LIMITED with live countdown + cached roll jump
  if (errorCode === 'COOLDOWN_ACTIVE' || errorCode === 'RATE_LIMITED') {
    const descEl = container.querySelector('.edge-desc');
    Promise.all([api.getMeta().catch(() => null), api.listVibes().catch(() => null)]).then(
      ([meta, history]) => {
        const targetMs = meta?.cooldown_until ? Date.parse(meta.cooldown_until) : 0;
        if (descEl && targetMs && !Number.isNaN(targetMs) && targetMs > Date.now()) {
          const mins = Math.max(1, Math.ceil((targetMs - Date.now()) / 60000));
          descEl.textContent = `Instagram is resting for ~${mins} min to avoid checkpoints. You can still open any cached roll instantly.`;
        }
        const vibes = history?.items || history?.vibes || [];
        const cached = vibes.find((v) => v.status === 'completed');
        if (cached?.vibe_id && primaryBtn) {
          const labelSpan = primaryBtn.querySelector('span');
          if (labelSpan) labelSpan.textContent = `Open cached @${cached.profile?.username || 'roll'}`;
          primaryBtn.onclick = (e) => {
            e.preventDefault();
            router.navigate(`/vibe/${cached.vibe_id}`);
          };
        }
      }
    );
  }
}
