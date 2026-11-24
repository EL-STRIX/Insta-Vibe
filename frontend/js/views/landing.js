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
      <div class="wordmark-badge">
        <span class="wordmark-icon">✦</span>
        <span class="wordmark">${COPY.brand}</span>
        <span class="wordmark-sub">ED. 2.1</span>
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
      <!-- Editorial Hero Block -->
      <section class="editorial-hero">
        <div class="lab-stamp">LAB N° 01 / INSTANT CONTACT ROLL</div>
        <h1 class="editorial-headline">
          ${COPY.taglineHead}<br>
          <span id="cycle-word" class="accent-word cycle-word">${COPY.cycleWords[0]}</span>
        </h1>
        <p class="editorial-subtext">
          Aesthetic radar, personality archetype, and unfiltered roast ratings developed from public Instagram grids.
        </p>
      </section>

      <!-- Exposure Controller Panel (Unified Photo-Lab Controls) -->
      <section class="photo-lab-panel">
        <!-- Handle Input Pill with fixed @ -->
        <div class="control-group">
          <label class="control-label" for="handle-input">TARGET GRID</label>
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
        <div class="control-group">
          <div class="control-label-row">
            <span class="control-label">DEVELOPER CHEMISTRY (TONE)</span>
          </div>
          <div class="tone-group" role="radiogroup" aria-label="Tone">
            <button class="tone-chip spring-press ${selectedTone === TONES.WHOLESOME ? 'active' : ''}" data-tone="${TONES.WHOLESOME}" role="radio" aria-checked="${selectedTone === TONES.WHOLESOME}">
              <span>😇</span> Soft <span class="tone-badge">GR.1</span>
            </button>
            <button class="tone-chip spring-press ${selectedTone === TONES.MEDIUM ? 'active' : ''}" data-tone="${TONES.MEDIUM}" role="radio" aria-checked="${selectedTone === TONES.MEDIUM}">
              <span>🌶️</span> Medium <span class="tone-badge">GR.3</span>
            </button>
            <button class="tone-chip spring-press ${selectedTone === TONES.UNHINGED ? 'active' : ''}" data-tone="${TONES.UNHINGED}" role="radio" aria-checked="${selectedTone === TONES.UNHINGED}">
              <span>🔥</span> Unhinged <span class="tone-badge">GR.5</span>
            </button>
          </div>
        </div>

        <!-- Depth Switch -->
        <div class="depth-control-editorial">
          <div class="depth-labels">
            <span class="control-label">EXPOSURE DEPTH</span>
            <span id="depth-helper" class="depth-spec">${selectedDepth === DEPTHS.FULL ? '100 posts · Deep scan' : '24 posts · ~15s roll'}</span>
          </div>
          <div class="depth-toggle-wrapper">
            <span id="depth-quick-label" class="depth-option ${selectedDepth === DEPTHS.QUICK ? 'active' : ''}">Quick</span>
            <div id="depth-track" class="depth-pill-track" role="switch" aria-checked="${selectedDepth === DEPTHS.FULL}" tabindex="0">
              <div id="depth-thumb" class="depth-pill-thumb ${selectedDepth === DEPTHS.FULL ? 'full' : ''}"></div>
            </div>
            <span id="depth-full-label" class="depth-option ${selectedDepth === DEPTHS.FULL ? 'active' : ''}">Full</span>
          </div>
        </div>

        <!-- Develop It Primary Action -->
        <button id="develop-btn" class="editorial-develop-btn spring-press">
          <span>⚡ <span class="btn-label">${COPY.developBtn}</span></span>
          <span class="btn-arrow">→</span>
        </button>
      </section>

      <!-- Feature Highlights / What Gets Developed (Eliminating dead space!) -->
      <section class="lab-features-row">
        <div class="lab-feature-card">
          <div class="feature-stamp">01 / RADAR</div>
          <div class="feature-title">Aesthetic Fingerprint</div>
          <div class="feature-desc">5-axis radar measuring consistency, curated aesthetic, & vibes.</div>
        </div>
        <div class="lab-feature-card">
          <div class="feature-stamp">02 / ROAST</div>
          <div class="feature-title">AI Persona Critique</div>
          <div class="feature-desc">Uncensored commentary or loving hype tailored to your habits.</div>
        </div>
        <div class="lab-feature-card">
          <div class="feature-stamp">03 / ROLL</div>
          <div class="feature-title">9-Frame Story</div>
          <div class="feature-desc">Archived shareable contact sheet with awards and plot twists.</div>
        </div>
      </section>

      <!-- Rolls Shelf (Contact Sheet Preview Cards) -->
      <section class="shelf-section">
        <div class="shelf-header-row">
          <div id="shelf-title" class="shelf-title">${COPY.yourRolls}</div>
          <span class="shelf-hint">CLICK TO PREVIEW</span>
        </div>
        <div id="rolls-shelf" class="rolls-shelf editorial-shelf">
          <span style="font-size:12px; color:var(--muted); font-family:var(--font-mono)">Loading darkroom files...</span>
        </div>
      </section>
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
    if (btnLabel) btnLabel.textContent = COPY.developingBtn;
    else developBtn.textContent = COPY.developingBtn;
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
      if (btnLabel) btnLabel.textContent = COPY.developBtn;
      else developBtn.textContent = COPY.developBtn;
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
      card.setAttribute('aria-label', `${isDemo ? 'Develop demo roll for' : 'View roll for'} @${username}`);

      const frameNum = String(idx + 1).padStart(2, '0');
      const gradient = getAuraGradient(archetypeKey);

      card.innerHTML = `
        <div class="contact-card-top">
          <span class="contact-card-num">EXP ${frameNum}</span>
          <span class="contact-card-dot" style="background:${gradient};"></span>
        </div>
        <div class="contact-card-handle">@${username}</div>
        <div class="contact-card-badge">${archetypeName}</div>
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
