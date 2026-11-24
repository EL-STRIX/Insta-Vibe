// InstaVibe — Settings & Privacy Sheets — UI/UX v2.1 §10.5, §10.6

import { Sheet } from '../components/sheet.js';
import { settingsManager } from '../settings.js';
import { THEMES } from '../constants.js';
import { api } from '../api.js';
import { showToast } from '../components/toast.js';

export function createSettingsSheet() {
  return new Sheet('settings', 'Settings', (container, sheet) => {
    let currentTheme = settingsManager.settings.theme || THEMES.DARK;
    let currentMotion = settingsManager.settings.reducedMotion || 'auto';
    let currentHaptics = settingsManager.settings.haptics;
    let currentSound = settingsManager.settings.sound;

    function renderUI() {
      container.innerHTML = `
        <div style="display:flex; flex-direction:column; gap:20px; font-size:15px;">
          <!-- Theme -->
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:var(--ink); font-weight:500;">Theme</span>
            <div style="display:inline-flex; background:var(--surface-2); border:1px solid var(--line); border-radius:9999px; padding:3px; gap:2px;">
              <button class="theme-btn spring-press ${currentTheme === THEMES.DARK ? 'active' : ''}" data-theme="${THEMES.DARK}" style="padding:5px 14px; border-radius:9999px; font-family:var(--font-mono); font-size:12px; border:none; cursor:pointer; transition:all 0.15s ease; ${currentTheme === THEMES.DARK ? 'background:var(--ink); color:var(--bg); font-weight:600;' : 'background:transparent; color:var(--muted-light);'}">Dark</button>
              <button class="theme-btn spring-press ${currentTheme === THEMES.PAPER ? 'active' : ''}" data-theme="${THEMES.PAPER}" style="padding:5px 14px; border-radius:9999px; font-family:var(--font-mono); font-size:12px; border:none; cursor:pointer; transition:all 0.15s ease; ${currentTheme === THEMES.PAPER ? 'background:var(--ink); color:var(--bg); font-weight:600;' : 'background:transparent; color:var(--muted-light);'}">Paper</button>
              <button class="theme-btn spring-press ${currentTheme === THEMES.AUTO ? 'active' : ''}" data-theme="${THEMES.AUTO}" style="padding:5px 14px; border-radius:9999px; font-family:var(--font-mono); font-size:12px; border:none; cursor:pointer; transition:all 0.15s ease; ${currentTheme === THEMES.AUTO ? 'background:var(--ink); color:var(--bg); font-weight:600;' : 'background:transparent; color:var(--muted-light);'}">Auto</button>
            </div>
          </div>

          <!-- Haptics -->
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:var(--ink); font-weight:500;">Haptics</span>
            <button id="toggle-haptics" class="spring-press" style="padding:5px 16px; border-radius:9999px; font-family:var(--font-mono); font-size:12px; font-weight:600; border:1px solid var(--line); cursor:pointer; transition:all 0.15s ease; ${currentHaptics ? 'background:var(--ink); color:var(--bg);' : 'background:var(--surface-2); color:var(--muted-light);'}">
              ${currentHaptics ? 'On' : 'Off'}
            </button>
          </div>

          <!-- Sound -->
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:var(--ink); font-weight:500;">Sound</span>
            <button id="toggle-sound" class="spring-press" style="padding:5px 16px; border-radius:9999px; font-family:var(--font-mono); font-size:12px; font-weight:600; border:1px solid var(--line); cursor:pointer; transition:all 0.15s ease; ${currentSound ? 'background:var(--ink); color:var(--bg);' : 'background:var(--surface-2); color:var(--muted-light);'}">
              ${currentSound ? 'On' : 'Off'}
            </button>
          </div>

          <!-- Motion -->
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="color:var(--ink); font-weight:500;">Motion</span>
            <div style="display:inline-flex; background:var(--surface-2); border:1px solid var(--line); border-radius:9999px; padding:3px; gap:2px;">
              <button class="motion-btn spring-press ${currentMotion === 'auto' ? 'active' : ''}" data-motion="auto" style="padding:5px 14px; border-radius:9999px; font-family:var(--font-mono); font-size:12px; border:none; cursor:pointer; transition:all 0.15s ease; ${currentMotion === 'auto' ? 'background:var(--ink); color:var(--bg); font-weight:600;' : 'background:transparent; color:var(--muted-light);'}">Auto</button>
              <button class="motion-btn spring-press ${currentMotion === 'reduce' ? 'active' : ''}" data-motion="reduce" style="padding:5px 14px; border-radius:9999px; font-family:var(--font-mono); font-size:12px; border:none; cursor:pointer; transition:all 0.15s ease; ${currentMotion === 'reduce' ? 'background:var(--ink); color:var(--bg); font-weight:600;' : 'background:transparent; color:var(--muted-light);'}">Reduce</button>
            </div>
          </div>

          <hr style="border:none; border-top:1px solid var(--line); margin:4px 0;" />

          <button id="btn-open-privacy" class="spring-press" style="text-align:left; color:var(--ink); font-size:14px; font-weight:500; padding:10px 14px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; display:flex; justify-content:space-between; align-items:center; cursor:pointer;">
            <span>Privacy & Data Policy</span>
            <span style="color:var(--muted-light);">→</span>
          </button>

          <button id="btn-clear-history" class="spring-press" style="text-align:center; color:#FF5A36; font-size:13px; font-weight:600; padding:10px 14px; background:rgba(255, 74, 43, 0.08); border:1px solid rgba(255, 74, 43, 0.25); border-radius:10px; cursor:pointer;">
            Clear this device's history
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
  return new Sheet('privacy', 'Privacy & Data', (container, sheet) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px; font-size:14px; line-height:1.5;">
        <p style="color:var(--ink);">1. <strong>Public data only.</strong> We never ask for your Instagram password, cookies, or credentials.</p>
        <p style="color:var(--ink);">2. <strong>No usernames stored</strong> for commenters, followers, or visitors.</p>
        <p style="color:var(--ink);">3. <strong>Everything expires.</strong> Stored collections auto-purge in 30 days.</p>

        <hr style="border:none; border-top:1px solid var(--line); margin:8px 0;" />

        <div style="display:flex; flex-direction:column; gap:8px;">
          <label for="optout-handle" style="font-size:13px; color:var(--muted-light);">Remove stored profile data:</label>
          <div style="display:flex; gap:8px;">
            <input id="optout-handle" type="text" placeholder="username to confirm" style="flex:1; height:40px; border:1px solid var(--line); border-radius:9999px; padding:0 14px; font-size:14px; color:var(--ink); background:var(--surface-2);" />
            <button id="btn-optout-submit" class="spring-press" style="padding:0 18px; height:40px; border-radius:9999px; background:var(--safelight); color:#fff; font-weight:600; font-size:13px; cursor:pointer;">Remove</button>
          </div>
          <div id="optout-status" style="font-size:12px; min-height:16px; color:var(--muted-light);"></div>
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
          optoutStatus.textContent = `Gone. (${res?.vibes_deleted || 0} vibes removed)`;
          optoutStatus.style.color = 'var(--acid)';
          showToast('Profile data purged');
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
