// InstaVibe — Head-to-Head Vibe Battle View (`#/battle/:vibeA/:vibeB`)

import { api } from '../api.js';
import { haptics, sound } from '../a11y.js';
import { settingsManager } from '../settings.js';
import { showToast } from '../components/toast.js';
import { renderEdgeState } from './edge_states.js';

function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function buildDualRadarSvg(radarA, radarB, handleA, handleB) {
  const axes = [
    { key: 'main_char', label: 'Main char' },
    { key: 'aesthetic', label: 'Aesthetic' },
    { key: 'consistency', label: 'Consistency' },
    { key: 'chaos', label: 'Chaos' },
    { key: 'hype', label: 'Hype' },
    { key: 'mystery', label: 'Mystery' },
  ];

  const cx = 140;
  const cy = 125;
  const maxR = 82;

  const getPt = (idx, val) => {
    const angle = (Math.PI * 2 * idx) / axes.length - Math.PI / 2;
    const r = (Math.max(0, Math.min(100, val || 0)) / 100) * maxR;
    return [cx + r * Math.cos(angle), cy + r * Math.sin(angle)];
  };

  const rings = [25, 50, 75, 100].map((pct) => {
    const pts = axes.map((_, i) => getPt(i, pct).map((v) => v.toFixed(1)).join(',')).join(' ');
    return `<polygon points="${pts}" fill="none" stroke="var(--line)" stroke-width="1" />`;
  });

  const spokes = axes.map((ax, i) => {
    const [x2, y2] = getPt(i, 100);
    const [lx, ly] = getPt(i, 122);
    return `
      <line x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="var(--line)" stroke-width="1" />
      <text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" fill="var(--muted)" font-size="10" font-family="var(--font-mono)" text-anchor="middle" dominant-baseline="middle">${ax.label}</text>
    `;
  });

  const ptsA = axes.map((ax, i) => getPt(i, radarA?.[ax.key] ?? 50).map((v) => v.toFixed(1)).join(',')).join(' ');
  const ptsB = axes.map((ax, i) => getPt(i, radarB?.[ax.key] ?? 50).map((v) => v.toFixed(1)).join(',')).join(' ');

  return `
    <svg viewBox="0 0 280 250" width="280" height="250" role="img" aria-label="Dual Aura Radar comparing @${escapeHtml(handleA)} and @${escapeHtml(handleB)}">
      ${rings.join('')}
      ${spokes.join('')}
      <polygon points="${ptsA}" fill="rgba(212, 255, 0, 0.20)" stroke="#D4FF00" stroke-width="2" />
      <polygon points="${ptsB}" fill="rgba(56, 189, 248, 0.20)" stroke="#38BDF8" stroke-width="2" />
    </svg>
  `;
}

function downloadBattleCardPng(data) {
  const { side_a: sideA, side_b: sideB, battle } = data;
  const W = 1080;
  const H = 1920;
  const canvas = document.createElement('canvas');
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const isPaper = document.documentElement.getAttribute('data-theme') === 'paper';
  const bg = isPaper ? '#F7F5EE' : '#0B0B0D';
  const cardBg = isPaper ? '#FFFFFF' : '#141418';
  const ink = isPaper ? '#141416' : '#F6F6F3';
  const muted = isPaper ? '#686870' : '#9696A0';
  const line = isPaper ? 'rgba(20,20,22,0.12)' : 'rgba(255,255,255,0.10)';
  const accentA = '#D4FF00';
  const accentB = '#38BDF8';

  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // Header
  ctx.fillStyle = muted;
  ctx.font = '600 28px monospace';
  ctx.fillText('INSTAVIBE // VIBE BATTLE', 72, 110);

  // Handles
  ctx.fillStyle = isPaper ? '#141416' : accentA;
  ctx.font = '700 54px system-ui, sans-serif';
  ctx.fillText(`@${sideA.handle}`, 72, 220);

  ctx.fillStyle = muted;
  ctx.font = '700 32px monospace';
  ctx.fillText('VS', 72, 278);

  ctx.fillStyle = accentB;
  ctx.font = '700 54px system-ui, sans-serif';
  ctx.fillText(`@${sideB.handle}`, 72, 344);

  // Compatibility Big Card
  ctx.fillStyle = cardBg;
  ctx.strokeStyle = line;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(72, 400, W - 144, 340, 28);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = muted;
  ctx.font = '600 26px monospace';
  ctx.fillText('AURA COMPATIBILITY', 112, 466);

  ctx.fillStyle = isPaper ? '#141416' : accentA;
  ctx.font = '800 132px system-ui, sans-serif';
  ctx.fillText(`${battle.compatibility_score}%`, 112, 608);

  ctx.fillStyle = ink;
  ctx.font = '700 36px system-ui, sans-serif';
  ctx.fillText(battle.compatibility_tier, 112, 684);

  // Scores strip
  ctx.fillStyle = cardBg;
  ctx.beginPath();
  ctx.roundRect(72, 780, W - 144, 210, 24);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = ink;
  ctx.font = '700 34px system-ui, sans-serif';
  ctx.fillText(`@${sideA.handle}: ${sideA.vibe_score}/100`, 112, 856);
  ctx.fillStyle = muted;
  ctx.font = '500 26px monospace';
  ctx.fillText(sideA.archetype_title || '', 112, 898);

  ctx.fillStyle = accentB;
  ctx.font = '700 34px system-ui, sans-serif';
  ctx.fillText(`@${sideB.handle}: ${sideB.vibe_score}/100`, 112, 956);

  // Top Roast Box
  ctx.fillStyle = cardBg;
  ctx.beginPath();
  ctx.roundRect(72, 1030, W - 144, 420, 24);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = muted;
  ctx.font = '600 26px monospace';
  ctx.fillText('DUO VERDICT & ROAST', 112, 1098);

  ctx.fillStyle = ink;
  ctx.font = '500 34px system-ui, sans-serif';
  const text = battle.duo_roast?.[0] || battle.duo_verdict || '';
  const words = text.split(' ');
  let lineBuf = '';
  let y = 1170;
  for (const w of words) {
    const test = lineBuf ? `${lineBuf} ${w}` : w;
    if (ctx.measureText(test).width > W - 224) {
      ctx.fillText(lineBuf, 112, y);
      lineBuf = w;
      y += 48;
    } else {
      lineBuf = test;
    }
  }
  if (lineBuf) ctx.fillText(lineBuf, 112, y);

  // Crown winner
  ctx.fillStyle = isPaper ? '#141416' : accentA;
  ctx.font = '700 34px system-ui, sans-serif';
  ctx.fillText(`Winner: ${battle.winner_handle}`, 112, 1400);

  // Footer with EL-STRIX sign
  ctx.fillStyle = muted;
  ctx.font = '600 26px monospace';
  ctx.fillText('instavibe // by EL-STRIX', 72, 1840);

  const link = document.createElement('a');
  link.download = `instavibe-battle-${sideA.handle}-vs-${sideB.handle}.png`;
  link.href = canvas.toDataURL('image/png');
  link.click();
  showToast('VS Battle card downloaded');
}

export function renderBattle(container, router, vibeAId, vibeBId) {
  let pollTimer = null;
  let stopped = false;

  container.innerHTML = `
    <header class="app-header">
      <button id="btn-battle-back" class="theme-pill-btn spring-press" aria-label="Back to home">← Back</button>
      <button id="btn-battle-theme" class="theme-pill-btn spring-press" aria-label="Toggle theme">
        ${settingsManager.settings.theme === 'paper' ? 'Dark' : 'Paper'}
      </button>
    </header>
    <main id="battle-main" class="battle-main">
      <div class="battle-loading-card">
        <div class="mono" style="font-size:12px; color:var(--acid);">DEVELOPING VIBE BATTLE</div>
        <h2 style="margin:6px 0 4px; font-size:22px;">Comparing both public grids...</h2>
        <p id="battle-progress-sub" style="color:var(--muted); font-size:13px;">Queued both profiles for analysis</p>
      </div>
    </main>
  `;

  const mainEl = container.querySelector('#battle-main');
  const backBtn = container.querySelector('#btn-battle-back');
  const themeBtn = container.querySelector('#btn-battle-theme');

  backBtn.addEventListener('click', () => router.navigate('/'));
  themeBtn.addEventListener('click', () => {
    haptics.tap();
    const next = settingsManager.settings.theme === 'paper' ? 'dark' : 'paper';
    settingsManager.update('theme', next);
    themeBtn.textContent = next === 'paper' ? 'Dark' : 'Paper';
  });

  async function poll() {
    if (stopped) return;
    try {
      const data = await api.getBattle(vibeAId, vibeBId);
      if (stopped) return;

      if (data.status === 'failed') {
        const failedCode = data.error?.code || 'UPSTREAM_UNAVAILABLE';
        renderEdgeState(mainEl, router, failedCode, data.failed_handle || 'profile', data.error?.message);
        return;
      }

      if (data.status === 'developing') {
        const sub = mainEl.querySelector('#battle-progress-sub');
        if (sub) {
          sub.textContent = `@${data.side_a?.handle || 'A'} (${data.side_a?.stage || data.side_a?.status}) vs @${data.side_b?.handle || 'B'} (${data.side_b?.stage || data.side_b?.status})`;
        }
        pollTimer = setTimeout(poll, data.poll_after_ms || 1500);
        return;
      }

      haptics.success();
      sound.chime();
      renderBattleResult(data);
    } catch (err) {
      if (stopped) return;
      renderEdgeState(mainEl, router, err.code || 'INTERNAL_ERROR', 'battle', err.message);
    }
  }

  function renderBattleResult(data) {
    const { side_a: a, side_b: b, battle } = data;
    mainEl.innerHTML = `
      <section class="battle-dossier">
        <div class="battle-hero-card">
          <div class="battle-vs-row">
            <div class="battle-fighter">
              <span class="battle-dot dot-a"></span>
              <div>
                <div class="mono battle-handle">@${escapeHtml(a.handle)}</div>
                <div class="battle-arch">${escapeHtml(a.archetype_title)} · ${a.vibe_score}/100</div>
              </div>
            </div>
            <span class="mono battle-vs-badge">VS</span>
            <div class="battle-fighter">
              <span class="battle-dot dot-b"></span>
              <div>
                <div class="mono battle-handle">@${escapeHtml(b.handle)}</div>
                <div class="battle-arch">${escapeHtml(b.archetype_title)} · ${b.vibe_score}/100</div>
              </div>
            </div>
          </div>

          <div class="battle-compat-box">
            <div class="mono" style="font-size:11px; color:var(--muted);">AURA COMPATIBILITY</div>
            <div class="battle-compat-score">${battle.compatibility_score}%</div>
            <div class="battle-tier-title">${escapeHtml(battle.compatibility_tier)}</div>
            <p class="battle-verdict">${escapeHtml(battle.duo_verdict)}</p>
          </div>
        </div>

        <div class="battle-grid">
          <div class="battle-card">
            <div class="battle-card-head">
              <h3>Dual Aura Radar</h3>
              <span class="mono" style="font-size:11px; color:var(--muted);">Winner: ${escapeHtml(battle.winner_handle)}</span>
            </div>
            <div class="battle-radar-wrap">
              ${buildDualRadarSvg(a.radar, b.radar, a.handle, b.handle)}
            </div>
            <div class="battle-legend">
              <span><i class="battle-dot dot-a"></i> @${escapeHtml(a.handle)}</span>
              <span><i class="battle-dot dot-b"></i> @${escapeHtml(b.handle)}</span>
            </div>
          </div>

          <div class="battle-card">
            <div class="battle-card-head">
              <h3>Head-to-Head Dimensions</h3>
              <span class="mono" style="font-size:11px; color:var(--muted);">6 axes</span>
            </div>
            <div class="battle-axes-list">
              ${battle.axis_battles
                .map(
                  (ax) => `
                  <div class="battle-axis-row">
                    <div class="battle-axis-meta">
                      <span class="mono">${escapeHtml(ax.label)}</span>
                      <span class="mono">${ax.score_a} vs ${ax.score_b}</span>
                    </div>
                    <div class="battle-axis-bars">
                      <div class="battle-bar-a" style="width:${ax.score_a}%"></div>
                      <div class="battle-bar-b" style="width:${ax.score_b}%"></div>
                    </div>
                  </div>
                `
                )
                .join('')}
            </div>
          </div>
        </div>

        <div class="battle-card">
          <div class="battle-card-head">
            <h3>The Duo Roast</h3>
            <span class="mono" style="font-size:11px; color:var(--muted);">Superlatives & verdict</span>
          </div>
          <div class="battle-superlatives">
            ${battle.superlatives
              .map(
                (s) => `
                <div class="battle-sup-pill">
                  <span class="mono" style="font-size:11px; color:var(--muted);">${escapeHtml(s.label)}</span>
                  <strong>${escapeHtml(s.winner)}</strong>
                </div>
              `
              )
              .join('')}
          </div>
          <div class="battle-roast-list">
            ${battle.duo_roast
              .map(
                (line, idx) => `
                <div class="battle-roast-item">
                  <span class="mono" style="color:var(--acid);">0${idx + 1}</span>
                  <span>${escapeHtml(line)}</span>
                </div>
              `
              )
              .join('')}
          </div>
        </div>

        <div class="battle-actions">
          <button id="btn-battle-download" class="btn-primary spring-press">Download VS Card (PNG)</button>
          <button id="btn-battle-new" class="theme-pill-btn spring-press">New Battle</button>
        </div>
      </section>
    `;

    mainEl.querySelector('#btn-battle-download')?.addEventListener('click', () => {
      haptics.tap();
      downloadBattleCardPng(data);
    });
    mainEl.querySelector('#btn-battle-new')?.addEventListener('click', () => {
      haptics.tap();
      router.navigate('/');
    });
  }

  poll();

  return {
    destroy: () => {
      stopped = true;
      if (pollTimer) {
        clearTimeout(pollTimer);
        pollTimer = null;
      }
    },
  };
}
