// InstaVibe — Settings & Privacy Sheets — UI/UX v2.1 §10.5, §10.6

import { Sheet } from '../components/sheet.js';
import { settingsManager } from '../settings.js';
import { THEMES } from '../constants.js';
import { api } from '../api.js';
import { showToast } from '../components/toast.js';
import { sound } from '../a11y.js';

export function createSettingsSheet() {
  return new Sheet('settings', 'Settings', (container, sheet) => {
    let currentTheme = settingsManager.settings.theme || THEMES.DARK;
    let currentMotion = settingsManager.settings.reducedMotion || 'auto';
    let currentHaptics = settingsManager.settings.haptics;
    let currentSound = settingsManager.settings.sound;

    function renderUI() {
      const segGroupStyle =
        'display:inline-flex; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; padding:2px; gap:2px;';
      const segBtnStyle = (active) =>
        `height:30px; padding:0 12px; border-radius:8px; font-family:var(--font-mono); font-size:12px; border:none; cursor:pointer; transition:background-color 150ms ease, color 150ms ease; ${
          active
            ? 'background:var(--ink); color:var(--bg); font-weight:500;'
            : 'background:transparent; color:var(--muted);'
        }`;
      const toggleBtnStyle = (active) =>
        `height:32px; min-width:56px; padding:0 14px; border-radius:8px; font-family:var(--font-mono); font-size:12px; font-weight:500; border:1px solid var(--line); cursor:pointer; transition:background-color 150ms ease, color 150ms ease; ${
          active
            ? 'background:var(--ink); color:var(--bg);'
            : 'background:var(--surface-2); color:var(--muted);'
        }`;

      container.innerHTML = `
        <div style="display:flex; flex-direction:column; gap:16px; font-size:14px;">
          <!-- Theme -->
          <div style="display:flex; justify-content:space-between; align-items:center; min-height:36px;">
            <span style="color:var(--ink); font-weight:500;">Theme</span>
            <div style="${segGroupStyle}">
              <button class="theme-btn spring-press ${currentTheme === THEMES.DARK ? 'active' : ''}" data-theme="${THEMES.DARK}" style="${segBtnStyle(currentTheme === THEMES.DARK)}">Dark</button>
              <button class="theme-btn spring-press ${currentTheme === THEMES.PAPER ? 'active' : ''}" data-theme="${THEMES.PAPER}" style="${segBtnStyle(currentTheme === THEMES.PAPER)}">Paper</button>
              <button class="theme-btn spring-press ${currentTheme === THEMES.AUTO ? 'active' : ''}" data-theme="${THEMES.AUTO}" style="${segBtnStyle(currentTheme === THEMES.AUTO)}">Auto</button>
            </div>
          </div>

          <!-- Haptics -->
          <div style="display:flex; justify-content:space-between; align-items:center; min-height:36px;">
            <span style="color:var(--ink); font-weight:500;">Haptics</span>
            <button id="toggle-haptics" class="spring-press" style="${toggleBtnStyle(currentHaptics)}">
              ${currentHaptics ? 'On' : 'Off'}
            </button>
          </div>

          <!-- Sound -->
          <div style="display:flex; justify-content:space-between; align-items:center; min-height:36px;">
            <span style="color:var(--ink); font-weight:500;">Sound</span>
            <button id="toggle-sound" class="spring-press" style="${toggleBtnStyle(currentSound)}">
              ${currentSound ? 'On' : 'Off'}
            </button>
          </div>

          <!-- Motion -->
          <div style="display:flex; justify-content:space-between; align-items:center; min-height:36px;">
            <span style="color:var(--ink); font-weight:500;">Motion</span>
            <div style="${segGroupStyle}">
              <button class="motion-btn spring-press ${currentMotion === 'auto' ? 'active' : ''}" data-motion="auto" style="${segBtnStyle(currentMotion === 'auto')}">Auto</button>
              <button class="motion-btn spring-press ${currentMotion === 'reduce' ? 'active' : ''}" data-motion="reduce" style="${segBtnStyle(currentMotion === 'reduce')}">Reduce</button>
            </div>
          </div>

          <hr style="border:none; border-top:1px solid var(--line); margin:4px 0;" />

          <button id="btn-open-privacy" class="spring-press" style="text-align:left; color:var(--ink); font-size:14px; font-weight:500; padding:12px 14px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; display:flex; justify-content:space-between; align-items:center; cursor:pointer;">
            <span>Privacy &amp; data policy</span>
            <span style="color:var(--muted);">→</span>
          </button>

          <button id="btn-clear-history" class="spring-press" style="text-align:center; color:#FF5A36; font-size:13px; font-weight:500; padding:12px 14px; background:rgba(255, 74, 43, 0.08); border:1px solid rgba(255, 74, 43, 0.24); border-radius:10px; cursor:pointer;">
            Clear device history
          </button>
        </div>
      `;

      bindEvents();
    }

    function bindEvents() {
      // Theme selector buttons
      container.querySelectorAll('.theme-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          const theme = btn.getAttribute('data-theme');
          currentTheme = theme;
          settingsManager.save({ theme });
          renderUI();
          showToast(`Theme: ${theme}`);
        });
      });

      // Haptics toggle
      const hapticsBtn = container.querySelector('#toggle-haptics');
      if (hapticsBtn) {
        hapticsBtn.addEventListener('click', () => {
          currentHaptics = !currentHaptics;
          settingsManager.save({ haptics: currentHaptics });
          renderUI();
        });
      }

      // Sound toggle
      const soundBtn = container.querySelector('#toggle-sound');
      if (soundBtn) {
        soundBtn.addEventListener('click', () => {
          currentSound = !currentSound;
          settingsManager.save({ sound: currentSound });
          if (currentSound) sound.tick();
          renderUI();
          showToast(`Sound: ${currentSound ? 'On' : 'Off'}`);
        });
      }

      // Reduced motion toggle
      container.querySelectorAll('.motion-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          const motion = btn.getAttribute('data-motion');
          currentMotion = motion;
          settingsManager.save({ reducedMotion: motion });
          renderUI();
          showToast(`Motion: ${motion === 'reduce' ? 'Reduced' : 'Auto'}`);
        });
      });

      // Open privacy sheet
      const openPrivacyBtn = container.querySelector('#btn-open-privacy');
      if (openPrivacyBtn) {
        openPrivacyBtn.addEventListener('click', () => {
          sheet.close();
          const pSheet = createPrivacySheet();
          pSheet.open();
        });
      }

      // Clear local storage history
      const clearHistBtn = container.querySelector('#btn-clear-history');
      if (clearHistBtn) {
        clearHistBtn.addEventListener('click', () => {
          localStorage.clear();
          showToast('Device history cleared');
          sheet.close();
          window.location.reload();
        });
      }
    }

    renderUI();
  });
}

export function createPrivacySheet() {
  return new Sheet('privacy', 'Privacy & data', (container, sheet) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px; font-size:14px; line-height:1.5;">
        <div style="display:flex; flex-direction:column; gap:12px; padding:16px; background:var(--surface-2); border:1px solid var(--line); border-radius:12px;">
          <p style="margin:0; color:var(--ink);"><strong style="font-weight:500;">Public data only.</strong> We never ask for your Instagram password, cookies, or login.</p>
          <p style="margin:0; color:var(--ink);"><strong style="font-weight:500;">Zero private tracking.</strong> Only public profile counts, posts, captions, and bio links are analyzed.</p>
          <p style="margin:0; color:var(--ink);"><strong style="font-weight:500;">24-hour auto-delete.</strong> All stored profile details and reports are automatically purged from the database after 24 hours.</p>
        </div>

        <div style="display:flex; flex-direction:column; gap:8px;">
          <label for="optout-handle" style="font-size:13px; color:var(--muted);">Remove stored profile data</label>
          <div style="display:flex; gap:8px;">
            <input id="optout-handle" type="text" placeholder="username to remove" style="flex:1; height:38px; border:1px solid var(--line); border-radius:10px; padding:0 12px; font-size:14px; color:var(--ink); background:var(--surface-2);" />
            <button id="btn-optout-submit" class="spring-press" style="padding:0 16px; height:38px; border-radius:10px; background:var(--safelight); color:#fff; font-weight:500; font-size:13px; border:none; cursor:pointer;">Remove</button>
          </div>
          <div id="optout-status" style="font-size:12px; min-height:16px; color:var(--muted);"></div>
        </div>
      </div>
    `;

    const optoutInput = container.querySelector('#optout-handle');
    const optoutBtn = container.querySelector('#btn-optout-submit');
    const optoutStatus = container.querySelector('#optout-status');

    if (optoutBtn && optoutInput) {
      optoutBtn.addEventListener('click', async () => {
        const u = optoutInput.value.trim().replace(/^@/, '');
        if (!u) {
          optoutStatus.textContent = 'Type a username to confirm';
          optoutStatus.style.color = 'var(--safelight)';
          return;
        }

        optoutBtn.disabled = true;
        optoutStatus.textContent = 'Removing...';
        optoutStatus.style.color = 'var(--muted)';

        try {
          const res = await api.deleteProfileData(u);
          const vibesRemoved = res?.vibes_deleted || 0;
          const collsRemoved = res?.collections_deleted || 0;
          if (vibesRemoved === 0 && collsRemoved === 0) {
            optoutStatus.textContent = `No stored data found for @${res?.username || u}`;
            optoutStatus.style.color = 'var(--muted)';
          } else {
            optoutStatus.textContent = `Removed @${res?.username || u} (${vibesRemoved} vibe${vibesRemoved === 1 ? '' : 's'} cleared)`;
            optoutStatus.style.color = 'var(--acid)';
            optoutInput.value = '';
            window.dispatchEvent(new CustomEvent('instavibe:profile-purged'));
            showToast('Profile data purged');
          }
        } catch (err) {
          optoutStatus.textContent = err.message || 'Failed to remove data';
          optoutStatus.style.color = 'var(--safelight)';
        } finally {
          optoutBtn.disabled = false;
        }
      });
    }
  });
}
