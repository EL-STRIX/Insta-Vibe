// InstaVibe — Edge and Error State Views — UI/UX v2.1 §8

export const EDGE_STATES = {
  INVALID_PROFILE: {
    headline: 'Not a handle.',
    primary: 'Fix it',
    quiet: null,
    action: (router) => router.navigate('/'),
  },
  PROFILE_NOT_FOUND: {
    headline: 'No such account.',
    primary: 'Try another',
    quiet: 'Try a demo',
    action: (router) => router.navigate('/'),
  },
  PROFILE_PRIVATE: {
    headline: "Locked account. We don't peek.",
    primary: 'Try a public one',
    quiet: 'Try a demo',
    action: (router) => router.navigate('/'),
  },
  RATE_LIMITED: {
    headline: 'Easy. Try again in a minute.',
    primary: 'OK',
    quiet: null,
    action: (router) => router.navigate('/'),
  },
  DAILY_LIMIT_REACHED: {
    headline: "That's today's rolls. Back at midnight.",
    primary: 'See past rolls',
    quiet: 'Try a demo',
    action: (router) => router.navigate('/'),
  },
  COOLDOWN_ACTIVE: {
    headline: 'Instagram needs a breather.',
    primary: 'Open a past roll',
    quiet: 'See a demo',
    action: (router) => router.navigate('/'),
  },
  NO_DATA: {
    headline: 'Nothing to read yet.',
    primary: 'Try another',
    quiet: 'Try a demo',
    action: (router) => router.navigate('/'),
  },
  COLLECTION_FAILED: {
    headline: "Couldn't finish this one.",
    primary: 'Try again',
    quiet: 'Back to start',
    action: (router) => router.navigate('/'),
  },
  OFFLINE: {
    headline: 'No signal.',
    primary: 'Retry',
    quiet: 'Back',
    action: (router) => router.navigate('/'),
  },
  NOT_FOUND: {
    headline: 'This roll is gone.',
    primary: 'New scan',
    quiet: null,
    action: (router) => router.navigate('/'),
  },
};

export function renderEdgeState(container, router, errorCode, details = {}) {
  const state = EDGE_STATES[errorCode] || {
    headline: 'Something slipped.',
    primary: 'Try again',
    quiet: 'Back to start',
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
      <button id="btn-edge-back" class="theme-pill-btn" aria-label="Go back">← Back</button>
      <span class="wordmark">InstaVibe</span>
    </header>

    <main style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; padding:32px 24px; text-align:center; gap:24px;">
      <h2 style="font-size: clamp(26px, 6vw, 32px); line-height:1.2; letter-spacing:-0.03em;">
        ${displayHeadline}
      </h2>

      <div style="width:100%; max-width:280px; display:flex; flex-direction:column; gap:12px; margin-top:12px;">
        <button id="btn-edge-primary" class="btn-primary spring-press">
          ${state.primary}
        </button>

        ${
          state.quiet
            ? `<button id="btn-edge-quiet" class="spring-press" style="padding:10px; font-size:14px; color:var(--muted); font-family:var(--font-mono);">
                ${state.quiet}
              </button>`
            : ''
        }
      </div>
    </main>
  `;

  const backBtn = container.querySelector('#btn-edge-back');
  if (backBtn) backBtn.addEventListener('click', () => router.navigate('/'));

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
}
