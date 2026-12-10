// InstaVibe — Landing View (`#/`) — Modern Minimalist & Fully Responsive

import { COPY } from '../copy.js';
import { TONES, DEPTHS } from '../constants.js';
import { api } from '../api.js';
import { settingsManager } from '../settings.js';
import { haptics, sound, announceLiveRegion } from '../a11y.js';
import { showToast } from '../components/toast.js';
import { createSettingsSheet, createPrivacySheet } from '../sheets/settings_sheet.js';
import { getAuraGradient } from '../aura.js';

export function renderLanding(container, router) {
  let selectedTone = settingsManager.settings.tone || TONES.MEDIUM;
  let selectedDepth = DEPTHS.QUICK;
  let selectedMode = 'solo'; // 'solo' | 'battle'
  let inFlight = false;
  let cycleInterval = null;
  let cooldownInterval = null;
  let latestCachedVibeId = null;

  // Ultra-clean, responsive, non-"AI-slop" layout
  container.innerHTML = `
    <!-- Shutter flash element -->
    <div id="shutter-flash" class="shutter-flash"></div>

    <!-- Header bar -->
    <header class="app-header">
      <div class="wordmark-badge">
        <svg class="wordmark-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="3" y="3" width="18" height="18" rx="4"></rect>
          <circle cx="12" cy="12" r="4"></circle>
          <line x1="17.5" y1="6.5" x2="17.51" y2="6.5"></line>
        </svg>
        <span class="wordmark">${COPY.brand}</span>
      </div>
      <div class="header-actions">
        <button id="theme-toggle-btn" class="theme-pill-btn" aria-label="Toggle theme">
          ${settingsManager.settings.theme === 'paper' ? 'Dark' : 'Paper'}
        </button>
        <button id="settings-btn" class="settings-btn" aria-label="Open settings" style="display:inline-flex;align-items:center;justify-content:center;">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="3"></circle>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
          </svg>
        </button>
      </div>
    </header>

    <!-- Main Content -->
    <main class="landing-main">
      <!-- Minimal Hero Headline -->
      <section class="landing-hero">
        <h1 class="landing-headline" style="font-weight:600;">Instagram vibe check</h1>
        <p class="landing-subhead">Public grid analysis, radar scores, and a Gen-Z roast with zero login</p>
        <span id="cycle-word" class="sr-only">${COPY.cycleWords[0]}</span>
      </section>

      <!-- Clean Command Card -->
      <section class="scan-card">
        <!-- Mode Switcher: Solo Scan vs Vibe Battle -->
        <div class="battle-mode-row" role="tablist" aria-label="Analysis mode">
          <button id="mode-solo-btn" class="battle-mode-chip active spring-press" role="tab" aria-selected="true">Solo Scan</button>
          <button id="mode-battle-btn" class="battle-mode-chip spring-press" role="tab" aria-selected="false">Vibe Battle (1v1)</button>
        </div>

        <!-- Integrated Search Bar -->
        <div id="input-pill" class="search-bar">
          <div class="search-input-wrapper">
            <span class="input-prefix">@</span>
            <input
              id="handle-input"
              class="handle-field"
              type="text"
              autocomplete="off"
              autocorrect="off"
              autocapitalize="off"
              spellcheck="false"
              placeholder="username or profile link"
              aria-label="Instagram username or profile URL"
            />
          </div>
          <button id="develop-btn" class="develop-btn spring-press" aria-label="Analyze profile">
            <span class="btn-label">Analyze</span>
            <span class="btn-arrow">→</span>
          </button>
        </div>
        <div id="battle-second-pill" class="search-bar battle-second-bar" style="display:none; margin-top:10px;">
          <div class="search-input-wrapper">
            <span class="input-prefix">VS @</span>
            <input
              id="handle-b-input"
              class="handle-field"
              type="text"
              autocomplete="off"
              autocorrect="off"
              autocapitalize="off"
              spellcheck="false"
              placeholder="challenger username"
              aria-label="Second Instagram username for Vibe Battle"
            />
          </div>
        </div>
        <button id="battle-submit-btn" class="develop-btn battle-submit-btn spring-press" style="display:none;" aria-label="Start Vibe Battle">
          <span class="btn-label">Battle</span>
          <span class="btn-arrow">→</span>
        </button>
        <div id="input-feedback" class="input-feedback" role="alert"></div>

        <!-- Live Instagram Cooldown Banner (shown only when cooldown_until is active) -->
        <div id="cooldown-banner" class="cooldown-banner" style="display:none;" role="status" aria-live="polite">
          <div class="cooldown-banner-text">
            <span class="mono" style="color:var(--safelight); font-weight:600;">IG COOLDOWN</span>
            <span id="cooldown-timer-text" class="mono">00:00</span>
            <span style="color:var(--muted); font-size:12px;">Instagram is resting — cached rolls still work instantly.</span>
          </div>
          <button id="cooldown-cached-btn" class="theme-pill-btn spring-press" style="display:none; font-size:12px;">Try cached roll →</button>
        </div>

        <!-- Options Row: Segmented Tone Control & Depth Toggle -->
        <div class="scan-options-row">
          <!-- Tone Segmented Pills (Clean, no emojis) -->
          <div class="tone-group" role="radiogroup" aria-label="Tone">
            <button class="tone-chip spring-press ${selectedTone === TONES.WHOLESOME ? 'active' : ''}" data-tone="${TONES.WHOLESOME}" role="radio" aria-checked="${selectedTone === TONES.WHOLESOME}">
              Soft
            </button>
            <button class="tone-chip spring-press ${selectedTone === TONES.MEDIUM ? 'active' : ''}" data-tone="${TONES.MEDIUM}" role="radio" aria-checked="${selectedTone === TONES.MEDIUM}">
              Medium
            </button>
            <button class="tone-chip spring-press ${selectedTone === TONES.UNHINGED ? 'active' : ''}" data-tone="${TONES.UNHINGED}" role="radio" aria-checked="${selectedTone === TONES.UNHINGED}">
              Unhinged
            </button>
          </div>

          <!-- Depth Switch -->
          <div class="depth-row">
            <div class="depth-toggle-wrapper">
              <span id="depth-quick-label" class="depth-option ${selectedDepth === DEPTHS.QUICK ? 'active' : ''}">Quick</span>
              <div id="depth-track" class="depth-pill-track" role="switch" aria-checked="${selectedDepth === DEPTHS.FULL}" tabindex="0" title="Toggle scan depth">
                <div id="depth-thumb" class="depth-pill-thumb ${selectedDepth === DEPTHS.FULL ? 'full' : ''}"></div>
              </div>
              <span id="depth-full-label" class="depth-option ${selectedDepth === DEPTHS.FULL ? 'active' : ''}">Deep</span>
            </div>
            <span id="depth-helper" class="depth-spec">${selectedDepth === DEPTHS.FULL ? '50 posts' : '24 posts'}</span>
          </div>
        </div>
      </section>

      <!-- Rolls Shelf (Past Rolls) -->
      <section id="shelf-section" class="shelf-section" style="display: none;">
        <div class="shelf-header-row">
          <span id="shelf-title" class="shelf-title" style="text-transform:none; letter-spacing:0; font-size:13px;">Recent analyses</span>
        </div>
        <div id="rolls-shelf" class="rolls-shelf"></div>
      </section>
    </main>

    <!-- Footer Line -->
    <footer class="landing-footer">
      <span>Public profiles only · Auto-deleted after 24 hours</span>
      <button id="privacy-link" class="footer-link" aria-label="View privacy information">Privacy</button>
    </footer>
  `;

  // ---------------------------------------------------------------------------
  // Subtitle/Cycle word helper
  // ---------------------------------------------------------------------------
  const cycleEl = container.querySelector('#cycle-word');
  const handleInput = container.querySelector('#handle-input');
  const handleBInput = container.querySelector('#handle-b-input');
  const battleSecondPill = container.querySelector('#battle-second-pill');
  const modeSoloBtn = container.querySelector('#mode-solo-btn');
  const modeBattleBtn = container.querySelector('#mode-battle-btn');
  const inputPill = container.querySelector('#input-pill');
  const feedbackEl = container.querySelector('#input-feedback');

  const prefill = sessionStorage.getItem('prefill_handle');
  if (prefill) {
    handleInput.value = prefill;
    sessionStorage.removeItem('prefill_handle');
    setTimeout(() => handleInput.focus(), 150);
  }

  // ---------------------------------------------------------------------------
  // Tone Chips Handling
  // ---------------------------------------------------------------------------
  const toneChips = container.querySelectorAll('.tone-chip');
  toneChips.forEach((chip) => {
    chip.addEventListener('click', () => {
      haptics.tap();
      sound.tick();
      toneChips.forEach((c) => {
        c.classList.remove('active');
        c.setAttribute('aria-checked', 'false');
      });
      chip.classList.add('active');
      chip.setAttribute('aria-checked', 'true');
      selectedTone = chip.getAttribute('data-tone');
      settingsManager.save({ tone: selectedTone });
    });
  });

  // ---------------------------------------------------------------------------
  // Depth Switch Handling
  // ---------------------------------------------------------------------------
  const depthTrack = container.querySelector('#depth-track');
  const depthThumb = container.querySelector('#depth-thumb');
  const depthQuickLabel = container.querySelector('#depth-quick-label');
  const depthFullLabel = container.querySelector('#depth-full-label');
  const depthHelper = container.querySelector('#depth-helper');

  function updateDepth(depth) {
    selectedDepth = depth;
    if (selectedDepth === DEPTHS.FULL) {
      depthThumb.classList.add('full');
      depthFullLabel.classList.add('active');
      depthQuickLabel.classList.remove('active');
      depthHelper.textContent = '50 posts';
      depthTrack.setAttribute('aria-checked', 'true');
    } else {
      depthThumb.classList.remove('full');
      depthQuickLabel.classList.add('active');
      depthFullLabel.classList.remove('active');
      depthHelper.textContent = '24 posts';
      depthTrack.setAttribute('aria-checked', 'false');
    }
  }

  depthTrack.addEventListener('click', () => {
    haptics.tap();
    sound.tick();
    updateDepth(selectedDepth === DEPTHS.QUICK ? DEPTHS.FULL : DEPTHS.QUICK);
  });
  depthTrack.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      haptics.tap();
      updateDepth(selectedDepth === DEPTHS.QUICK ? DEPTHS.FULL : DEPTHS.QUICK);
    }
  });
  depthQuickLabel.addEventListener('click', () => {
    haptics.tap();
    sound.tick();
    updateDepth(DEPTHS.QUICK);
  });
  depthFullLabel.addEventListener('click', () => {
    haptics.tap();
    sound.tick();
    updateDepth(DEPTHS.FULL);
  });

  // ---------------------------------------------------------------------------
  // Input Validation and Normalization
  // ---------------------------------------------------------------------------
  function cleanHandle(raw) {
    let s = raw.trim();
    // Strip URL prefixes: https://instagram.com/username or instagram.com/username/reels
    s = s.replace(/^(?:https?:\/\/)?(?:www\.)?instagram\.com\//i, '');
    s = s.replace(/[?#].*$/, '');
    s = s.replace(/^\/+|\/+$/g, '');
    if (s.includes('/')) {
      s = s.split('/')[0];
    }
    s = s.replace(/^@+/, '');
    return s.toLowerCase();
  }

  function validateInput(raw) {
    const val = cleanHandle(raw);
    if (!val) {
      return { valid: false, error: COPY.errors.emptyHandle, handle: '' };
    }
    // Instagram handle regex: 1-30 chars, letters, numbers, periods, underscores
    if (!/^[a-zA-Z0-9._]{1,30}$/.test(val)) {
      return { valid: false, error: COPY.errors.invalidHandle, handle: val };
    }
    return { valid: true, error: '', handle: val };
  }

  handleInput.addEventListener('input', () => {
    inputPill.classList.remove('error');
    feedbackEl.textContent = '';
  });

  handleInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      submitForm();
    }
  });

  handleBInput.addEventListener('input', () => {
    battleSecondPill.classList.remove('error');
    feedbackEl.textContent = '';
  });

  handleBInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      submitForm();
    }
  });

  function setMode(mode) {
    selectedMode = mode;
    const isBattle = mode === 'battle';
    modeSoloBtn.classList.toggle('active', !isBattle);
    modeSoloBtn.setAttribute('aria-selected', String(!isBattle));
    modeBattleBtn.classList.toggle('active', isBattle);
    modeBattleBtn.setAttribute('aria-selected', String(isBattle));
    battleSecondPill.style.display = isBattle ? 'flex' : 'none';
    developBtn.style.display = isBattle ? 'none' : 'inline-flex';
    if (battleSubmitBtn) battleSubmitBtn.style.display = isBattle ? 'inline-flex' : 'none';
    feedbackEl.textContent = '';
    inputPill.classList.remove('error');
    battleSecondPill.classList.remove('error');
    haptics.tap();
  }

  modeSoloBtn.addEventListener('click', () => setMode('solo'));
  modeBattleBtn.addEventListener('click', () => setMode('battle'));

  // ---------------------------------------------------------------------------
  // Submit Action ("Analyze" / "Battle")
  // ---------------------------------------------------------------------------
  const developBtn = container.querySelector('#develop-btn');
  const battleSubmitBtn = container.querySelector('#battle-submit-btn');
  const shutterFlash = container.querySelector('#shutter-flash');

  async function submitForm() {
    if (inFlight) return;

    const first = validateInput(handleInput.value);
    if (!first.valid) {
      haptics.error();
      inputPill.classList.add('shake', 'error');
      feedbackEl.textContent = first.error;
      announceLiveRegion(first.error, true);
      setTimeout(() => inputPill.classList.remove('shake'), 400);
      return;
    }

    let second = null;
    if (selectedMode === 'battle') {
      second = validateInput(handleBInput.value);
      if (!second.valid) {
        haptics.error();
        battleSecondPill.classList.add('shake', 'error');
        feedbackEl.textContent = second.error;
        announceLiveRegion(second.error, true);
        setTimeout(() => battleSecondPill.classList.remove('shake'), 400);
        return;
      }
      if (first.handle === second.handle) {
        haptics.error();
        battleSecondPill.classList.add('shake', 'error');
        feedbackEl.textContent = 'Pick two different handles to start a Vibe Battle.';
        setTimeout(() => battleSecondPill.classList.remove('shake'), 400);
        return;
      }
    }

    inFlight = true;
    developBtn.disabled = true;
    if (battleSubmitBtn) battleSubmitBtn.disabled = true;
    const activeBtn = selectedMode === 'battle' && battleSubmitBtn ? battleSubmitBtn : developBtn;
    const btnLabel = activeBtn.querySelector('.btn-label');
    if (btnLabel) btnLabel.textContent = selectedMode === 'battle' ? 'Matching...' : 'Analyzing...';
    haptics.tap();
    sound.shutter();

    // Trigger visual shutter flash if reduced motion is false
    if (!settingsManager.isReducedMotion() && shutterFlash) {
      shutterFlash.classList.add('active');
      setTimeout(() => shutterFlash.classList.remove('active'), 100);
    }

    try {
      if (selectedMode === 'battle') {
        const battleRes = await api.createBattle(first.handle, second.handle, selectedDepth, selectedTone);
        if (battleRes && battleRes.vibe_a_id && battleRes.vibe_b_id) {
          router.navigate(`/battle/${battleRes.vibe_a_id}/${battleRes.vibe_b_id}`);
        }
      } else {
        const res = await api.createVibe(first.handle, selectedDepth, selectedTone);
        if (res && res.vibe_id) {
          if (res.cached && res.status === 'completed') {
            router.navigate(`/vibe/${res.vibe_id}`);
          } else {
            router.navigate(`/scan/${res.vibe_id}`);
          }
        }
      }
    } catch (err) {
      haptics.error();
      inputPill.classList.add('shake', 'error');
      feedbackEl.textContent = err.message || COPY.errors.generic;
      announceLiveRegion(feedbackEl.textContent, true);
      setTimeout(() => inputPill.classList.remove('shake'), 400);
      if (err.code === 'COOLDOWN_ACTIVE' || err.code === 'RATE_LIMITED') {
        loadCooldownStatus();
      }
    } finally {
      inFlight = false;
      developBtn.disabled = false;
      if (battleSubmitBtn) battleSubmitBtn.disabled = false;
      if (btnLabel) btnLabel.textContent = selectedMode === 'battle' ? 'Battle' : 'Analyze';
    }
  }

  developBtn.addEventListener('click', submitForm);
  if (battleSubmitBtn) battleSubmitBtn.addEventListener('click', submitForm);

  // ---------------------------------------------------------------------------
  // Load Rolls Shelf (Recent analyses from GET /vibes)
  // ---------------------------------------------------------------------------
  const shelfSection = container.querySelector('#shelf-section');
  const shelfTitle = container.querySelector('#shelf-title');
  const rollsShelf = container.querySelector('#rolls-shelf');

  async function loadRollsShelf() {
    try {
      const history = await api.listVibes();
      const vibes = history?.items || history?.vibes || [];

      if (vibes.length > 0) {
        const completed = vibes.find((v) => v.status === 'completed');
        latestCachedVibeId = completed?.vibe_id || vibes[0]?.vibe_id || null;
        const cachedBtn = container.querySelector('#cooldown-cached-btn');
        if (cachedBtn && latestCachedVibeId) {
          cachedBtn.style.display = 'inline-flex';
        }
        shelfSection.style.display = 'block';
        shelfTitle.textContent = 'Recent analyses';
        renderShelfItems(vibes.slice(0, 8));
      } else {
        shelfSection.style.display = 'none';
      }
    } catch {
      shelfSection.style.display = 'none';
    }
  }

  window.addEventListener('instavibe:profile-purged', loadRollsShelf);

  const esc = (str) =>
    String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');

  function renderShelfItems(items) {
    rollsShelf.innerHTML = '';
    items.forEach((item) => {
      const username = item.username || item.profile?.username || 'user';
      const vibeId = item.vibe_id || item.id;
      const archetypeKey = item.aura || item.report?.archetype?.key || 'the_curator';
      const archetypeName = item.archetype || item.report?.archetype?.name || 'Vibe check';

      const card = document.createElement('div');
      card.className = 'contact-card spring-press';
      card.setAttribute('tabindex', '0');
      card.setAttribute('role', 'button');
      card.setAttribute('aria-label', `View report for @${username}`);

      const gradient = getAuraGradient(archetypeKey);

      card.innerHTML = `
        <div class="contact-card-top">
          <span class="contact-card-dot" style="background:${gradient};"></span>
          <span class="contact-card-badge">${esc(archetypeName)}</span>
        </div>
        <div class="contact-card-handle">@${esc(username)}</div>
      `;

      const openCard = () => {
        haptics.tap();
        if (vibeId) {
          router.navigate(`/vibe/${vibeId}`);
        }
      };
      card.addEventListener('click', openCard);
      card.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          openCard();
        }
      });

      rollsShelf.appendChild(card);
    });
  }

  loadRollsShelf();

  // ---------------------------------------------------------------------------
  // Live Instagram Cooldown Countdown
  // ---------------------------------------------------------------------------
  const cooldownBanner = container.querySelector('#cooldown-banner');
  const cooldownTimerText = container.querySelector('#cooldown-timer-text');
  const cooldownCachedBtn = container.querySelector('#cooldown-cached-btn');

  if (cooldownCachedBtn) {
    cooldownCachedBtn.addEventListener('click', () => {
      if (latestCachedVibeId) {
        haptics.tap();
        router.navigate(`/vibe/${latestCachedVibeId}`);
      }
    });
  }

  async function loadCooldownStatus() {
    if (cooldownInterval) {
      clearInterval(cooldownInterval);
      cooldownInterval = null;
    }
    try {
      const meta = await api.getMeta();
      const targetMs = meta?.cooldown_until ? Date.parse(meta.cooldown_until) : 0;
      if (!targetMs || Number.isNaN(targetMs) || targetMs <= Date.now()) {
        if (cooldownBanner) cooldownBanner.style.display = 'none';
        return;
      }

      const tick = () => {
        const diffSec = Math.max(0, Math.ceil((targetMs - Date.now()) / 1000));
        if (diffSec <= 0) {
          clearInterval(cooldownInterval);
          cooldownInterval = null;
          if (cooldownBanner) cooldownBanner.style.display = 'none';
          return;
        }
        const mins = String(Math.floor(diffSec / 60)).padStart(2, '0');
        const secs = String(diffSec % 60).padStart(2, '0');
        if (cooldownTimerText) cooldownTimerText.textContent = `${mins}:${secs}`;
      };

      if (cooldownBanner) cooldownBanner.style.display = 'flex';
      if (cooldownCachedBtn && latestCachedVibeId) {
        cooldownCachedBtn.style.display = 'inline-flex';
      }
      tick();
      cooldownInterval = setInterval(tick, 1000);
    } catch {
      // Ignore meta errors silently
    }
  }

  loadCooldownStatus();

  // ---------------------------------------------------------------------------
  // Header Buttons & Sheets
  // ---------------------------------------------------------------------------
  const themeToggleBtn = container.querySelector('#theme-toggle-btn');
  themeToggleBtn.addEventListener('click', () => {
    const next = settingsManager.toggleTheme();
    themeToggleBtn.textContent = next === 'paper' ? 'Dark' : 'Paper';
    showToast(`Theme: ${next}`);
  });

  const settingsBtn = container.querySelector('#settings-btn');
  const settingsSheet = createSettingsSheet();
  settingsBtn.addEventListener('click', () => settingsSheet.open());

  const privacyLink = container.querySelector('#privacy-link');
  const privacySheet = createPrivacySheet();
  privacyLink.addEventListener('click', () => privacySheet.open());

  return {
    destroy: () => {
      if (cycleInterval) clearInterval(cycleInterval);
      if (cooldownInterval) clearInterval(cooldownInterval);
      window.removeEventListener('instavibe:profile-purged', loadRollsShelf);
      settingsSheet.destroy();
      privacySheet.destroy();
    },
  };
}
