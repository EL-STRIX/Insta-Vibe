// InstaVibe — Past Rolls Sheet & Glow-Up Sheet — UI/UX v2.1 §10.2, §10.3

import { Sheet } from '../components/sheet.js';
import { api } from '../api.js';
import { getAuraGradient } from '../aura.js';

export function createPastRollsSheet(router, currentVibeId = null) {
  return new Sheet('past-rolls', 'Past Rolls', async (container, sheet) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:12px;">
        <div id="past-rolls-list" style="display:flex; flex-direction:column; gap:8px; max-height:50vh; overflow-y:auto;">
          <span class="mono" style="font-size:12px; color:var(--muted)">Loading past rolls...</span>
        </div>
      </div>
    `;

    const listEl = container.querySelector('#past-rolls-list');

    try {
      const data = await api.listVibes();
      const vibes = data?.vibes || [];

      if (vibes.length === 0) {
        listEl.innerHTML = `<span class="mono" style="font-size:13px; color:var(--muted)">No past rolls yet.</span>`;
        return;
      }

      listEl.innerHTML = '';
      vibes.forEach((v) => {
        const u = v.profile?.username || 'user';
        const auraKey = v.report?.archetype?.key || 'aesthetic_overthinker';
        const score = v.report?.vibe_score ?? 80;

        const row = document.createElement('div');
        row.className = 'spring-press';
        row.style.cssText = 'display:flex; align-items:center; justify-content:space-between; padding:10px 14px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; cursor:pointer;';

        row.innerHTML = `
          <div style="display:flex; align-items:center; gap:12px;">
            <div style="width:36px; height:36px; border-radius:50%; padding:2px; background:${getAuraGradient(auraKey)}; display:flex; align-items:center; justify-content:center;">
              <div style="width:100%; height:100%; border-radius:50%; background:var(--surface); display:flex; align-items:center; justify-content:center; font-family:var(--font-mono); font-size:14px; font-weight:700;">
                ${u[0].toUpperCase()}
              </div>
            </div>
            <div>
              <div style="font-size:14px; font-weight:600; color:var(--ink);">@${escapeHtml(u)}</div>
              <div style="font-family:var(--font-mono); font-size:11px; color:var(--muted);">${v.depth || 'quick'} · ${v.tone_applied || 'wholesome'}</div>
            </div>
          </div>
          <div style="display:flex; align-items:center; gap:8px;">
            <span class="mono" style="font-size:16px; font-weight:700; color:var(--acid);">${score}</span>
            ${
              currentVibeId && currentVibeId !== v.id && v.profile?.id === vibes.find((x) => x.id === currentVibeId)?.profile?.id
                ? `<button class="btn-glowup-trigger theme-pill-btn" style="font-size:11px; color:var(--stamp); padding:2px 8px;">Compare</button>`
                : ''
            }
          </div>
        `;

        row.addEventListener('click', (e) => {
          if (e.target.classList.contains('btn-glowup-trigger')) {
            e.stopPropagation();
            sheet.close();
            const glowupSheet = createGlowupSheet(currentVibeId, v.id);
            glowupSheet.open();
          } else {
            sheet.close();
            router.navigate(`/vibe/${v.id}`);
          }
        });

        listEl.appendChild(row);
      });
    } catch {
      listEl.innerHTML = `<span class="mono" style="font-size:12px; color:var(--safelight)">Failed to load rolls.</span>`;
    }
  });
}

export function createGlowupSheet(vibeId, otherId) {
  return new Sheet('glowup', 'Glow-Up Comparison', async (container) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        <div id="glowup-content" class="mono" style="font-size:12px; color:var(--muted)">Comparing rolls...</div>
      </div>
    `;

    const contentEl = container.querySelector('#glowup-content');

    try {
      const res = await api.getGlowup(vibeId, otherId);
      if (!res?.comparable) {
        contentEl.innerHTML = `
          <div style="padding:14px; background:var(--surface-2); border-radius:10px; color:var(--muted);">
            ${escapeHtml(res?.reason || 'These rolls are not comparable.')}
          </div>
        `;
        return;
      }

      const d = res.deltas || {};
      const scoreDelta = d.vibe_score || 0;
      const scoreColor = scoreDelta >= 0 ? 'var(--acid)' : 'var(--safelight)';

      contentEl.innerHTML = `
        <div style="text-align:center; padding:16px; background:var(--surface-2); border-radius:10px;">
          <div style="font-size:12px; color:var(--muted); margin-bottom:4px;">OVERALL VIBE DELTA</div>
          <div style="font-size:36px; font-weight:700; color:${scoreColor};">${scoreDelta >= 0 ? '+' : ''}${scoreDelta}</div>
        </div>

        <div style="display:flex; flex-direction:column; gap:8px;">
          <div style="font-size:12px; color:var(--muted);">METRIC DELTAS</div>
          <div style="display:flex; justify-content:space-between; padding:8px 12px; background:var(--surface-2); border-radius:6px;">
            <span>Hashtags/post</span>
            <span style="color:var(--ink)">${d.hashtags_per_post ?? '0.0'}</span>
          </div>
          <div style="display:flex; justify-content:space-between; padding:8px 12px; background:var(--surface-2); border-radius:6px;">
            <span>Posts/week</span>
            <span style="color:var(--ink)">${d.posts_per_week ?? '0.0'}</span>
          </div>
          <div style="display:flex; justify-content:space-between; padding:8px 12px; background:var(--surface-2); border-radius:6px;">
            <span>Engagement rate</span>
            <span style="color:var(--ink)">${d.engagement_rate ?? '0.0%'}</span>
          </div>
        </div>
      `;
    } catch (err) {
      contentEl.innerHTML = `<div style="color:var(--safelight)">Could not load comparison: ${escapeHtml(err.message)}</div>`;
    }
  });
}

function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
