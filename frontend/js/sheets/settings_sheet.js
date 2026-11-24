// InstaVibe — Settings & Privacy Sheets — UI/UX v2.1 §10.5, §10.6

import { Sheet } from '../components/sheet.js';
import { settingsManager } from '../settings.js';
import { THEMES, TONES } from '../constants.js';
import { api } from '../api.js';
import { showToast } from '../components/toast.js';

export function createSettingsSheet() {
  return new Sheet('settings', 'Settings', (container, sheet) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:20px; font-size:15px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span style="color:var(--muted)">Theme</span>
          <div style="display:flex; gap:6px;">
            <button class="theme-btn" data-theme="${THEMES.DARK}" style="padding:4px 10px; border-radius:9999px; background:var(--surface-2); font-family:var(--font-mono); font-size:12px;">Dark</button>
            <button class="theme-btn" data-theme="${THEMES.PAPER}" style="padding:4px 10px; border-radius:9999px; background:var(--surface-2); font-family:var(--font-mono); font-size:12px;">Paper</button>
            <button class="theme-btn" data-theme="${THEMES.AUTO}" style="padding:4px 10px; border-radius:9999px; background:var(--surface-2); font-family:var(--font-mono); font-size:12px;">Auto</button>
          </div>
        </div>

        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span style="color:var(--muted)">Haptics</span>
          <button id="toggle-haptics" style="font-family:var(--font-mono); font-size:13px; color:var(--ink); min-height:44px; min-width:44px; display:flex; align-items:center; justify-content:flex-end;">
            ${settingsManager.settings.haptics ? 'On' : 'Off'}
          </button>
        </div>

        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span style="color:var(--muted)">Sound</span>
          <button id="toggle-sound" style="font-family:var(--font-mono); font-size:13px; color:var(--ink); min-height:44px; min-width:44px; display:flex; align-items:center; justify-content:flex-end;">
            ${settingsManager.settings.sound ? 'On' : 'Off'}
          </button>
        </div>

        <div style="display:flex; justify-content:space-between; align-items:center;">
          <span style="color:var(--muted)">Motion</span>
          <div style="display:flex; gap:6px;">
            <button class="motion-btn" data-motion="auto" style="padding:4px 10px; border-radius:9999px; background:var(--surface-2); font-family:var(--font-mono); font-size:12px; min-height:36px;">Auto</button>
            <button class="motion-btn" data-motion="reduce" style="padding:4px 10px; border-radius:9999px; background:var(--surface-2); font-family:var(--font-mono); font-size:12px; min-height:36px;">Reduce</button>
          </div>
        </div>

        <hr style="border:none; border-top:1px solid var(--line); margin:4px 0;" />

        <button id="btn-open-privacy" style="text-align:left; color:var(--muted); font-size:14px; padding:6px 0;">
          Privacy & Data Policy →
        </button>

        <button id="btn-clear-history" style="text-align:left; color:var(--safelight); font-size:14px; padding:6px 0;">
          Clear this device's history
        </button>
      </div>
    `;

    // Theme selector buttons
    container.querySelectorAll('.theme-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const theme = btn.getAttribute('data-theme');
        settingsManager.save({ theme });
        showToast(`Theme: ${theme}`);
      });
    });

    // Haptics toggle
    const hapticsBtn = container.querySelector('#toggle-haptics');
    if (hapticsBtn) {
      hapticsBtn.addEventListener('click', () => {
        const next = !settingsManager.settings.haptics;
        settingsManager.save({ haptics: next });
        hapticsBtn.textContent = next ? 'On' : 'Off';
      });
    }

    // Sound toggle (Off by default per UI/UX §5)
    const soundBtn = container.querySelector('#toggle-sound');
    if (soundBtn) {
      soundBtn.addEventListener('click', () => {
        const next = !settingsManager.settings.sound;
        settingsManager.save({ sound: next });
        soundBtn.textContent = next ? 'On' : 'Off';
        showToast(`Sound: ${next ? 'On' : 'Off'}`);
      });
    }

    // Reduced motion toggle
    container.querySelectorAll('.motion-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const motion = btn.getAttribute('data-motion');
        settingsManager.save({ reducedMotion: motion });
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
          <label for="optout-handle" style="font-size:13px; color:var(--muted);">Remove stored profile data:</label>
          <div style="display:flex; gap:8px;">
            <input id="optout-handle" type="text" placeholder="username to confirm" style="flex:1; height:40px; border:1px solid var(--line); border-radius:9999px; padding:0 14px; font-size:14px; color:var(--ink);" />
            <button id="btn-optout-submit" style="padding:0 16px; height:40px; border-radius:9999px; background:var(--safelight); color:#fff; font-weight:600; font-size:13px;">Remove</button>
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
