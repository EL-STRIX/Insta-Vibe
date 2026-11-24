// InstaVibe — More Sheet (Full Review, Change Tone, Try Again, Remove Data) — UI/UX v2.1 §10, API §4.4–4.5

import { Sheet } from '../components/sheet.js';
import { api } from '../api.js';
import { showToast } from '../components/toast.js';
import { haptics } from '../a11y.js';
import { createReviewSheet } from './review_sheet.js';
import { createPastRollsSheet } from './past_rolls_sheet.js';
import { createSettingsSheet, createPrivacySheet } from './settings_sheet.js';

export function createMoreSheet(router, vibeId, vibeData, onToneChanged = null) {
  const username = vibeData?.profile?.username || 'user';

  return new Sheet('more', 'More Options', async (container, sheet) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        <!-- 1. Full Review Button (First Entry) -->
        <button id="btn-more-review" class="spring-press" style="display:flex; align-items:center; justify-content:space-between; padding:12px 14px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; cursor:pointer;">
          <div style="display:flex; align-items:center; gap:10px;">
            <span style="font-size:16px;">◎</span>
            <div style="text-align:left;">
              <div style="font-size:14px; font-weight:600; color:var(--ink);">Full Review</div>
              <div style="font-size:11px; color:var(--muted); font-family:var(--font-mono);">Rating gauge & 4-week coach plan</div>
            </div>
          </div>
          <div style="display:flex; align-items:center; gap:6px;">
            <span id="review-dot" style="display:none; width:8px; height:8px; border-radius:50%; background:var(--acid);"></span>
            <span style="color:var(--muted); font-size:14px;">→</span>
          </div>
        </button>

        <!-- 2. Change Tone Section (Report Versions) -->
        <div style="padding:12px 14px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; display:flex; flex-direction:column; gap:10px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase;">Change Tone</span>
            <span id="tone-applied-tag" class="mono" style="font-size:11px; color:var(--acid);">${escapeHtml(vibeData?.tone_applied || 'wholesome')}</span>
          </div>

          <!-- Tone Selection Chips -->
          <div style="display:flex; gap:6px;">
            <button class="tone-select-btn theme-pill-btn spring-press" data-tone="wholesome" style="flex:1; padding:6px 0; font-size:12px;">Wholesome</button>
            <button class="tone-select-btn theme-pill-btn spring-press" data-tone="medium" style="flex:1; padding:6px 0; font-size:12px;">Spicy</button>
            <button class="tone-select-btn theme-pill-btn spring-press" data-tone="unhinged" style="flex:1; padding:6px 0; font-size:12px;">Roast Me</button>
          </div>

          <!-- Existing Report Versions Tabs -->
          <div id="tone-versions-container" style="display:none; flex-direction:column; gap:4px; margin-top:4px;">
            <span style="font-size:11px; color:var(--muted); font-family:var(--font-mono);">Saved versions:</span>
            <div id="tone-versions-list" style="display:flex; gap:4px; flex-wrap:wrap;"></div>
          </div>

          <!-- Notice if tone was clamped -->
          <div id="tone-clamp-notice" style="display:none; font-size:11px; color:var(--stamp); font-family:var(--font-mono);">
            Kept it wholesome for this one.
          </div>
        </div>

        <!-- 3. Navigation Actions (Past Rolls, Try Again) -->
        <div style="display:flex; flex-direction:column; gap:6px;">
          <button id="btn-more-past-rolls" class="theme-pill-btn spring-press" style="height:42px; text-align:left; padding:0 14px; font-size:14px; justify-content:flex-start; border:1px solid var(--line);">
            Past Rolls on this device →
          </button>
          
          <button id="btn-more-retry" class="theme-pill-btn spring-press" style="height:42px; text-align:left; padding:0 14px; font-size:14px; justify-content:flex-start; border:1px solid var(--line);">
            Try again (re-scan) ↺
          </button>

          <button id="btn-more-settings" class="theme-pill-btn spring-press" style="height:42px; text-align:left; padding:0 14px; font-size:14px; justify-content:flex-start; border:1px solid var(--line);">
            Settings & Themes ⚙
          </button>
        </div>

        <!-- 4. Remove My Data (Type-to-Confirm) -->
        <div style="padding:12px 14px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; display:flex; flex-direction:column; gap:8px;">
          <span style="font-size:12px; font-family:var(--font-mono); color:var(--safelight); text-transform:uppercase;">Remove My Data</span>
          <div style="font-size:12px; color:var(--muted);">
            Delete all stored analysis for @${escapeHtml(username)}. Type username to confirm:
          </div>
          <div style="display:flex; gap:6px;">
            <input id="more-remove-input" type="text" placeholder="${escapeHtml(username)}" style="flex:1; height:36px; border:1px solid var(--line); border-radius:9999px; padding:0 12px; font-size:13px; color:var(--ink); background:var(--surface);" />
            <button id="btn-more-remove-submit" class="spring-press" style="padding:0 14px; height:36px; border-radius:9999px; background:var(--safelight); color:#fff; font-size:12px; font-weight:600;">Purge</button>
          </div>
          <div id="more-remove-status" style="font-size:11px; min-height:14px; color:var(--muted); font-family:var(--font-mono);"></div>
        </div>
      </div>
    `;

    const reviewBtn = container.querySelector('#btn-more-review');
    const reviewDot = container.querySelector('#review-dot');
    const clampNotice = container.querySelector('#tone-clamp-notice');
    const versionsContainer = container.querySelector('#tone-versions-container');
    const versionsList = container.querySelector('#tone-versions-list');
    const pastRollsBtn = container.querySelector('#btn-more-past-rolls');
    const retryBtn = container.querySelector('#btn-more-retry');
    const settingsBtn = container.querySelector('#btn-more-settings');
    const removeInput = container.querySelector('#more-remove-input');
    const removeBtn = container.querySelector('#btn-more-remove-submit');
    const removeStatus = container.querySelector('#more-remove-status');

    // 1. Check if review is ready to display dot
    try {
      const revData = await api.getReview(vibeId);
      if (revData?.review_state === 'ready' || revData?.review_state === 'fallback') {
        reviewDot.style.display = 'inline-block';
      }
    } catch {}

    reviewBtn.addEventListener('click', () => {
      sheet.close();
      const revSheet = createReviewSheet(vibeId, vibeData, () => {
        reviewDot.style.display = 'inline-block';
      });
      revSheet.open();
    });

    // 2. Load report versions
    async function loadVersions() {
      try {
        const res = await api.listReportVersions(vibeId);
        const versions = Array.isArray(res) ? res : res?.versions || [];
        if (versions.length > 1) {
          versionsContainer.style.display = 'flex';
          versionsList.innerHTML = '';
          versions.forEach((v) => {
            const btn = document.createElement('button');
            btn.className = 'theme-pill-btn';
            btn.style.cssText = 'padding:2px 8px; font-size:11px; font-family:var(--font-mono);';
            btn.textContent = `v${v.version} (${v.tone})`;
            btn.addEventListener('click', () => {
              sheet.close();
              if (typeof onToneChanged === 'function') {
                onToneChanged(v.report);
              }
            });
            versionsList.appendChild(btn);
          });
        }
      } catch {}
    }
    loadVersions();

    // 3. Change Tone Buttons
    container.querySelectorAll('.tone-select-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const tone = btn.getAttribute('data-tone');
        haptics.tap();
        showToast('Developing again...');

        try {
          const res = await api.createReportVersion(vibeId, tone);
          if (res?.tone_applied !== tone) {
            clampNotice.style.display = 'block';
            clampNotice.textContent = 'Kept it wholesome for this one.';
          } else {
            clampNotice.style.display = 'none';
          }

          sheet.close();
          showToast(`Applied ${res?.tone_applied || tone} tone`);

          if (typeof onToneChanged === 'function') {
            onToneChanged(res?.report);
          }
        } catch (err) {
          showToast(`Tone update failed: ${err.message}`);
        }
      });
    });

    // 4. Past Rolls
    pastRollsBtn.addEventListener('click', () => {
      sheet.close();
      const prSheet = createPastRollsSheet(router, vibeId);
      prSheet.open();
    });

    // 5. Retry Vibe
    retryBtn.addEventListener('click', async () => {
      haptics.tap();
      try {
        await api.retryVibe(vibeId);
        sheet.close();
        router.navigate(`/scan/${vibeId}`);
      } catch (err) {
        showToast(err.message || 'Retry failed');
      }
    });

    // 6. Settings
    settingsBtn.addEventListener('click', () => {
      sheet.close();
      const sSheet = createSettingsSheet();
      sSheet.open();
    });

    // 7. Remove My Data
    removeBtn.addEventListener('click', async () => {
      const val = removeInput.value.trim().replace(/^@/, '');
      if (val.toLowerCase() !== username.toLowerCase()) {
        removeStatus.textContent = `Type "${username}" to confirm`;
        removeStatus.style.color = 'var(--safelight)';
        return;
      }

      removeBtn.disabled = true;
      removeStatus.textContent = 'Purging...';
      removeStatus.style.color = 'var(--muted)';

      try {
        const res = await api.deleteProfileData(username);
        removeStatus.textContent = `Gone. (${res?.vibes_deleted || 0} vibes removed)`;
        removeStatus.style.color = 'var(--acid)';
        showToast('Profile data purged');
        setTimeout(() => {
          sheet.close();
          router.navigate('/');
        }, 1200);
      } catch (err) {
        removeStatus.textContent = err.message || 'Purge failed';
        removeStatus.style.color = 'var(--safelight)';
      } finally {
        removeBtn.disabled = false;
      }
    });
  });
}

function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
