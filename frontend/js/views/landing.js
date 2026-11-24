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
  let selectedTone = settingsManager.settings.tone || TONES.WHOLESOME;
  let selectedDepth = DEPTHS.QUICK;
  let inFlight = false;
  let cycleInterval = null;

  // Ultra-clean, responsive, non-"AI-slop" layout
  container.innerHTML = `
    <!-- Shutter flash element -->
    <div id="shutter-flash" class="shutter-flash"></div>

    <!-- Header bar -->
    <header class="app-header">
      <div class="wordmark-badge">
        <span class="wordmark-icon">✦</span>
        <span class="wordmark">${COPY.brand}</span>
      </div>
      <div class="header-actions">
        <button id="theme-toggle-btn" class="theme-pill-btn" aria-label="Toggle theme">
          ${settingsManager.settings.theme === 'paper' ? 'Dark' : 'Paper'}
        </button>
        <button id="settings-btn" class="settings-btn" aria-label="Open settings">⚙</button>
      </div>
    </header>

    <!-- Main Content -->
    <main class="landing-main">
      <!-- Minimal Hero Headline -->
      <section class="landing-hero">
        <h1 class="landing-headline">Instagram vibe check.</h1>
        <p class="landing-subhead">Visual aesthetic, tone breakdown, and aura benchmarking for any public profile.</p>
        <span id="cycle-word" class="sr-only">${COPY.cycleWords[0]}</span>
      </section>

      <!-- Clean Command Card -->
      <section class="scan-card">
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
        <div id="input-feedback" class="input-feedback" role="alert"></div>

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
            <span id="depth-helper" class="depth-spec">${selectedDepth === DEPTHS.FULL ? '100 posts' : '24 posts'}</span>
          </div>
        </div>
      </section>

      <!-- Rolls Shelf (Past Rolls / Demos) -->
      <section class="shelf-section">
        <div class="shelf-header-row">
          <span id="shelf-title" class="shelf-title">SAMPLE PROFILES</span>
        </div>
        <div id="rolls-shelf" class="rolls-shelf">
          <span class="shelf-loading">Loading samples...</span>
        </div>
      </section>
    </main>

    <!-- Footer Line -->
    <footer class="landing-footer">
      <span>Public profiles only · No login needed</span>
      <button id="privacy-link" class="footer-link" aria-label="View privacy information">Privacy</button>
    </footer>
  `;

  // ---------------------------------------------------------------------------
  // Subtitle/Cycle word helper
  // ---------------------------------------------------------------------------
  const cycleEl = container.querySelector('#cycle-word');
  const handleInput = container.querySelector('#handle-input');
  const inputPill = container.querySelector('#input-pill');
  const feedbackEl = container.querySelector('#input-feedback');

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
      depthHelper.textContent = '100 posts';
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
  // Submit Action ("Analyze")
  // ---------------------------------------------------------------------------
  const developBtn = container.querySelector('#develop-btn');
  const shutterFlash = container.querySelector('#shutter-flash');

  const DEMO_ARCHETYPES = {
    business_account: { name: 'Main Character', key: 'main_character' },
    cozy_corner: { name: 'Aesthetic Overthinker', key: 'aesthetic_overthinker' },
    cringe_king: { name: 'Chaos Gremlin', key: 'chaos_gremlin' },
    emoji_heavy: { name: 'One-Emoji Philosopher', key: 'one_emoji_philosopher' },
    empty_bio: { name: 'Mystery Box', key: 'mystery_box' },
    hidden_likes: { name: 'Lurker with Receipts', key: 'lurker_with_receipts' },
    injection_user: { name: 'Chaos Gremlin', key: 'chaos_gremlin' },
    large_account: { name: 'Consistency Machine', key: 'consistency_machine' },
    luna_frames: { name: 'Photo Dump Poet', key: 'photo_dump_poet' },
    meme_page: { name: 'Chaos Gremlin', key: 'chaos_gremlin' },
    minor_account: { name: 'Reel Addict', key: 'reel_addict' },
    multilingual: { name: 'Caption Novelist', key: 'caption_novelist' },
    no_captions: { name: 'One-Emoji Philosopher', key: 'one_emoji_philosopher' },
    pixel_craft: { name: 'Aesthetic Overthinker', key: 'aesthetic_overthinker' },
    private_user: { name: 'Mystery Box', key: 'mystery_box' },
    tiny_sample: { name: 'Wholesome Menace', key: 'wholesome_menace' },
  };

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
    const btnLabel = developBtn.querySelector('.btn-label');
    if (btnLabel) btnLabel.textContent = 'Analyzing...';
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
      if (btnLabel) btnLabel.textContent = 'Analyze';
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
        shelfTitle.textContent = 'RECENT ANALYSES';
        renderShelfItems(vibes, false);
      } else {
        // Empty state: load demo rolls from meta
        const meta = await api.getMeta();
        const rawDemos = meta?.demo_profiles || [];
        const demos = rawDemos.slice(0, 8);
        shelfTitle.textContent = 'SAMPLE PROFILES';
        renderShelfItems(demos, true);
      }
    } catch {
      // Fallback on offline/empty
      shelfTitle.textContent = 'SAMPLE PROFILES';
      rollsShelf.innerHTML = `<span class="shelf-loading">No rolls yet.</span>`;
    }
  }

  function renderShelfItems(items, isDemo) {
    rollsShelf.innerHTML = '';
    items.forEach((item, idx) => {
      const username = isDemo ? (typeof item === 'string' ? item : item.username || 'demo') : item.profile?.username || 'user';
      const vibeId = isDemo ? null : item.id;
      const meta = DEMO_ARCHETYPES[username] || { name: 'Vibe Check', key: 'the_curator' };
      const archetypeKey = isDemo ? meta.key : (item.report?.archetype?.key || 'the_curator');
      const archetypeName = isDemo ? meta.name : (item.report?.archetype?.name || 'Vibe Check');

      const card = document.createElement('div');
      card.className = 'contact-card spring-press';
      card.setAttribute('tabindex', '0');
      card.setAttribute('role', 'button');
      card.setAttribute('aria-label', `${isDemo ? 'Analyze sample for' : 'View report for'} @${username}`);

      const gradient = getAuraGradient(archetypeKey);

      card.innerHTML = `
        <div class="contact-card-top">
          <span class="contact-card-dot" style="background:${gradient};"></span>
          <span class="contact-card-badge">${archetypeName}</span>
        </div>
        <div class="contact-card-handle">@${username}</div>
      `;

      card.addEventListener('click', () => {
        haptics.tap();
        if (isDemo) {
          handleInput.value = username;
          submitForm();
        } else if (vibeId) {
          router.navigate(`/vibe/${vibeId}`);
        }
      });

      rollsShelf.appendChild(card);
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
