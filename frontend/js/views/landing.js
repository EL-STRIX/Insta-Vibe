// InstaVibe — Landing View (`#/`) — UI/UX v2.1 §6

import { COPY } from '../copy.js';
import { TONES, DEPTHS } from '../constants.js';
import { api } from '../api.js';
import { settingsManager } from '../settings.js';
import { haptics, sound, announceLiveRegion } from '../a11y.js';
import { showToast } from '../components/toast.js';
import { createSettingsSheet, createPrivacySheet } from '../sheets/settings_sheet.js';
import { getAuraGradient } from '../aura.js';

export function renderLanding(container, router) {
  let selectedTone = settingsManager.settings.tone || TONES.WHOLESOME;
  let selectedDepth = DEPTHS.QUICK;
  let inFlight = false;
  let cycleInterval = null;

  // Root view layout fitting 390x700 without scroll (UI/UX §6)
  container.innerHTML = `
    <!-- Shutter flash element -->
    <div id="shutter-flash" class="shutter-flash"></div>

    <!-- Header bar -->
    <header class="app-header">
      <div class="wordmark">${COPY.brand}</div>
      <div class="header-actions">
        <button id="theme-toggle-btn" class="theme-pill-btn" aria-label="Toggle theme">
          ${settingsManager.settings.theme === 'paper' ? 'Dark' : 'Paper'}
        </button>
        <button id="settings-btn" class="settings-btn" aria-label="Open settings">⚙</button>
      </div>
    </header>

    <!-- Main Content -->
    <main style="flex:1; display:flex; flex-direction:column; justify-content:center; padding:0 20px; gap:22px;">
      <!-- Headline with cycling word (UI/UX §6: at most 12 visible words on landing) -->
      <div>
        <h1 style="font-size: clamp(34px, 8vw, 42px); line-height: 1.1; letter-spacing: -0.04em;">
          ${COPY.taglineHead}<br>
          <span id="cycle-word" class="accent-word cycle-word">${COPY.cycleWords[0]}</span>
        </h1>
      </div>

      <!-- Handle Input Pill with fixed @ -->
      <div>
        <div id="input-pill" class="input-pill">
          <span class="input-prefix">@</span>
          <input
            id="handle-input"
            class="handle-field"
            type="text"
            autocomplete="off"
            autocorrect="off"
            autocapitalize="off"
            spellcheck="false"
            placeholder="${COPY.inputPlaceholder}"
            aria-label="Instagram username or profile URL"
          />
        </div>
        <div id="input-feedback" class="input-feedback" role="alert"></div>
      </div>

      <!-- Tone Chips -->
      <div class="tone-group" role="radiogroup" aria-label="Tone">
        <button class="tone-chip spring-press ${selectedTone === TONES.WHOLESOME ? 'active' : ''}" data-tone="${TONES.WHOLESOME}" role="radio" aria-checked="${selectedTone === TONES.WHOLESOME}">
          <span>😇</span> Soft
        </button>
        <button class="tone-chip spring-press ${selectedTone === TONES.MEDIUM ? 'active' : ''}" data-tone="${TONES.MEDIUM}" role="radio" aria-checked="${selectedTone === TONES.MEDIUM}">
          <span>🌶️</span> Medium
        </button>
        <button class="tone-chip spring-press ${selectedTone === TONES.UNHINGED ? 'active' : ''}" data-tone="${TONES.UNHINGED}" role="radio" aria-checked="${selectedTone === TONES.UNHINGED}">
          <span>🔥</span> Unhinged
        </button>
      </div>

      <!-- Depth Switch -->
      <div class="depth-control">
        <div class="depth-toggle-wrapper">
          <span id="depth-quick-label" class="depth-option ${selectedDepth === DEPTHS.QUICK ? 'active' : ''}">Quick</span>
          <div id="depth-track" class="depth-pill-track" role="switch" aria-checked="${selectedDepth === DEPTHS.FULL}" tabindex="0">
            <div id="depth-thumb" class="depth-pill-thumb ${selectedDepth === DEPTHS.FULL ? 'full' : ''}"></div>
          </div>
          <span id="depth-full-label" class="depth-option ${selectedDepth === DEPTHS.FULL ? 'active' : ''}">Full</span>
        </div>
        <div id="depth-helper" class="depth-helper"></div>
      </div>

      <!-- Develop It Primary Action -->
      <button id="develop-btn" class="btn-primary spring-press">
        ${COPY.developBtn}
      </button>

      <!-- Rolls Shelf (sideways scroll of past or demo rolls) -->
      <div class="shelf-section">
        <div id="shelf-title" class="shelf-title">${COPY.yourRolls}</div>
        <div id="rolls-shelf" class="rolls-shelf">
          <span style="font-size:12px; color:var(--muted); font-family:var(--font-mono)">Loading...</span>
        </div>
      </div>
    </main>

    <!-- Footer Line -->
    <footer class="landing-footer">
      <span>${COPY.publicInfoNotice}</span>
      <button id="privacy-link" class="footer-link" aria-label="View privacy information">Privacy (i)</button>
    </footer>
  `;

  // ---------------------------------------------------------------------------
  // Headline Word Cycling (stops under reduced motion or when input is focused)
  // ---------------------------------------------------------------------------
  const cycleEl = container.querySelector('#cycle-word');
  const handleInput = container.querySelector('#handle-input');
  const inputPill = container.querySelector('#input-pill');
  const feedbackEl = container.querySelector('#input-feedback');
  let cycleIdx = 0;

  const isReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!isReducedMotion) {
    cycleInterval = setInterval(() => {
      if (document.activeElement !== handleInput) {
        cycleIdx = (cycleIdx + 1) % COPY.cycleWords.length;
        if (cycleEl) cycleEl.textContent = COPY.cycleWords[cycleIdx];
      }
    }, 2800);
  }

  // ---------------------------------------------------------------------------
  // Tone Chips Handling
  // ---------------------------------------------------------------------------
  const toneChips = container.querySelectorAll('.tone-chip');
  toneChips.forEach((chip) => {
    chip.addEventListener('click', () => {
      haptics.tap();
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
      depthHelper.textContent = 'Slower. Deeper.';
      depthTrack.setAttribute('aria-checked', 'true');
    } else {
      depthThumb.classList.remove('full');
      depthQuickLabel.classList.add('active');
      depthFullLabel.classList.remove('active');
      depthHelper.textContent = '';
      depthTrack.setAttribute('aria-checked', 'false');
    }
  }

  depthTrack.addEventListener('click', () => {
    haptics.tap();
    updateDepth(selectedDepth === DEPTHS.QUICK ? DEPTHS.FULL : DEPTHS.QUICK);
  });
  depthQuickLabel.addEventListener('click', () => updateDepth(DEPTHS.QUICK));
  depthFullLabel.addEventListener('click', () => updateDepth(DEPTHS.FULL));

  // ---------------------------------------------------------------------------
  // Input Validation and Normalization
  // ---------------------------------------------------------------------------
  function cleanHandle(raw) {
    let s = raw.trim();
    // Strip URL prefixes: https://instagram.com/username or instagram.com/username
    s = s.replace(/^(?:https?:\/\/)?(?:www\.)?instagram\.com\//i, '');
    s = s.replace(/[?#].*$/, '');
    s = s.replace(/^\/+|\/+$/g, '');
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

  // ---------------------------------------------------------------------------
  // Submit Action ("Develop It")
  // ---------------------------------------------------------------------------
  const developBtn = container.querySelector('#develop-btn');
  const shutterFlash = container.querySelector('#shutter-flash');

  async function submitForm() {
    if (inFlight) return;

    const { valid, error, handle } = validateInput(handleInput.value);
    if (!valid) {
      haptics.error();
      inputPill.classList.add('shake', 'error');
      feedbackEl.textContent = error;
      announceLiveRegion(error, true);
      setTimeout(() => inputPill.classList.remove('shake'), 400);
      return;
    }

    inFlight = true;
    developBtn.disabled = true;
    developBtn.textContent = COPY.developingBtn;
    haptics.tap();
    sound.shutter();

    // Trigger visual shutter flash if reduced motion is false
    if (!settingsManager.isReducedMotion() && shutterFlash) {
      shutterFlash.classList.add('active');
      setTimeout(() => shutterFlash.classList.remove('active'), 100);
    }

    try {
      const res = await api.createVibe(handle, selectedDepth, selectedTone);

      // Handle existing scan or newly created scan
      if (res && res.vibe_id) {
        if (res.cached && res.report_id) {
          // Cached report ready -> directly jump to result
          router.navigate(`/vibe/${res.vibe_id}`);
        } else {
          // In-flight or fresh scan -> jump to scan developing view
          router.navigate(`/scan/${res.vibe_id}`);
        }
      }
    } catch (err) {
      haptics.error();
      inputPill.classList.add('shake', 'error');
      feedbackEl.textContent = err.message || COPY.errors.generic;
      announceLiveRegion(feedbackEl.textContent, true);
      setTimeout(() => inputPill.classList.remove('shake'), 400);
    } finally {
      inFlight = false;
      developBtn.disabled = false;
      developBtn.textContent = COPY.developBtn;
    }
  }

  developBtn.addEventListener('click', submitForm);

  // ---------------------------------------------------------------------------
  // Load Rolls Shelf (History from GET /vibes or Demos from GET /meta)
  // ---------------------------------------------------------------------------
  const shelfTitle = container.querySelector('#shelf-title');
  const rollsShelf = container.querySelector('#rolls-shelf');

  async function loadRollsShelf() {
    try {
      const history = await api.listVibes();
      const vibes = history?.vibes || [];

      if (vibes.length > 0) {
        shelfTitle.textContent = COPY.yourRolls;
        renderShelfItems(vibes, false);
      } else {
        // Empty state: load demo rolls from meta
        const meta = await api.getMeta();
        const demos = meta?.demo_profiles || [];
        shelfTitle.textContent = COPY.tryDemo;
        renderShelfItems(demos, true);
      }
    } catch {
      // Fallback on offline/empty
      shelfTitle.textContent = COPY.tryDemo;
      rollsShelf.innerHTML = `<span style="font-size:12px; color:var(--muted); font-family:var(--font-mono)">No rolls yet.</span>`;
    }
  }

  function renderShelfItems(items, isDemo) {
    rollsShelf.innerHTML = '';
    items.forEach((item) => {
      const username = isDemo ? (typeof item === 'string' ? item : item.username || 'demo') : item.profile?.username || 'user';
      const initial = (username[0] || 'U').toUpperCase();
      const vibeId = isDemo ? null : item.id;
      const archetypeKey = isDemo ? (item.archetype_key || 'the_curator') : item.report?.archetype?.key;

      const itemEl = document.createElement('div');
      itemEl.className = 'roll-item spring-press';
      itemEl.setAttribute('tabindex', '0');
      itemEl.setAttribute('role', 'button');
      itemEl.setAttribute('aria-label', `${isDemo ? 'Try demo for' : 'View roll for'} @${username}`);

      const ringEl = document.createElement('div');
      ringEl.className = 'roll-avatar-ring';
      if (archetypeKey) {
        ringEl.style.background = getAuraGradient(archetypeKey);
      }

      const avatarEl = document.createElement('div');
      avatarEl.className = 'roll-avatar';
      avatarEl.textContent = initial;

      ringEl.appendChild(avatarEl);
      itemEl.appendChild(ringEl);

      const labelEl = document.createElement('span');
      labelEl.className = 'roll-label';
      labelEl.textContent = `@${username}`;
      itemEl.appendChild(labelEl);

      itemEl.addEventListener('click', () => {
        haptics.tap();
        if (isDemo) {
          handleInput.value = username;
          submitForm();
        } else if (vibeId) {
          router.navigate(`/vibe/${vibeId}`);
        }
      });

      rollsShelf.appendChild(itemEl);
    });
  }

  loadRollsShelf();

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
      settingsSheet.destroy();
      privacySheet.destroy();
    },
  };
}
