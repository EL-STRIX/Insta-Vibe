// InstaVibe — Head-to-Head Vibe Battle View (`#/battle/:vibeA/:vibeB`)

import { api } from '../api.js';
import { haptics, sound } from '../a11y.js';
import { settingsManager } from '../settings.js';
import { showToast } from '../components/toast.js';
import { renderEdgeState } from './edge_states.js';

const escapeHtml = (s) =>
  typeof s === 'string'
    ? s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
    : '';

function buildDualRadarSvg(radarA, radarB, handleA, handleB) {
  const axes = [
    ['main_char', 'Main char'],
    ['aesthetic', 'Aesthetic'],
    ['consistency', 'Consistency'],
    ['chaos', 'Chaos'],
    ['hype', 'Hype'],
    ['mystery', 'Mystery'],
  ];
  const cx = 140, cy = 125, maxR = 82;
  const pt = (i, v) => {
    const a = (Math.PI * 2 * i) / 6 - Math.PI / 2;
    const r = (Math.max(0, Math.min(100, v || 0)) / 100) * maxR;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  };
  const rings = [25, 50, 75, 100]
    .map((p) => `<polygon points="${axes.map((_, i) => pt(i, p).map((n) => n.toFixed(1)).join(',')).join(' ')}" fill="none" stroke="var(--line)" stroke-width="1"/>`)
    .join('');
  const spokes = axes
    .map(([, lbl], i) => {
      const [x2, y2] = pt(i, 100);
      const [lx, ly] = pt(i, 122);
      return `<line x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="var(--line)" stroke-width="1"/><text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" fill="var(--muted)" font-size="10" font-family="var(--font-mono)" text-anchor="middle" dominant-baseline="middle">${lbl}</text>`;
    })
    .join('');
  const poly = (rad, fill, stroke) => {
    const pts = axes
      .map(([k], i) => {
        const val = rad?.[k] ?? (k === 'main_char' ? rad?.main_character : undefined) ?? 50;
        return pt(i, val).map((n) => n.toFixed(1)).join(',');
      })
      .join(' ');
    return `<polygon points="${pts}" fill="${fill}" stroke="${stroke}" stroke-width="2"/>`;
  };
  return `<svg viewBox="0 0 280 250" width="280" height="250" role="img" aria-label="Dual Aura Radar comparing @${escapeHtml(handleA)} and @${escapeHtml(handleB)}">${rings}${spokes}${poly(radarA, 'rgba(212,255,0,0.20)', '#D4FF00')}${poly(radarB, 'rgba(56,189,248,0.20)', '#38BDF8')}</svg>`;
}

function downloadBattleCardPng(data) {
  const { side_a: sideA, side_b: sideB, battle } = data;
  const W = 1080, H = 1920;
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
  const accentA = isPaper ? '#4C6B00' : '#D4FF00';
  const accentB = isPaper ? '#0284C7' : '#38BDF8';

  const txt = (str, x, y, font, color) => {
    ctx.fillStyle = color;
    ctx.font = font;
    ctx.fillText(str, x, y);
  };
  const box = (x, y, w, h, r) => {
    ctx.fillStyle = cardBg;
    ctx.strokeStyle = line;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    ctx.fill();
    ctx.stroke();
  };

  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);
  txt('INSTAVIBE // VIBE BATTLE', 72, 110, '600 28px monospace', muted);
  txt(`@${sideA.handle}`, 72, 220, '700 54px system-ui, sans-serif', accentA);
  txt('VS', 72, 278, '700 32px monospace', muted);
  txt(`@${sideB.handle}`, 72, 344, '700 54px system-ui, sans-serif', accentB);

  box(72, 400, W - 144, 340, 28);
  txt('AURA COMPATIBILITY', 112, 466, '600 26px monospace', muted);
  txt(`${battle.compatibility_score}%`, 112, 608, '800 132px system-ui, sans-serif', accentA);
  txt(battle.compatibility_tier, 112, 684, '700 36px system-ui, sans-serif', ink);

  box(72, 780, W - 144, 210, 24);
  txt(`@${sideA.handle}: ${sideA.vibe_score}/100`, 112, 856, '700 34px system-ui, sans-serif', ink);
  txt(sideA.archetype_title || '', 112, 898, '500 24px monospace', muted);
  txt(`@${sideB.handle}: ${sideB.vibe_score}/100`, 112, 956, '700 34px system-ui, sans-serif', accentB);

  box(72, 1030, W - 144, 420, 24);
  txt('DUO VERDICT & ROAST', 112, 1098, '600 26px monospace', muted);
  ctx.fillStyle = ink;
  ctx.font = '500 34px system-ui, sans-serif';
  let lineBuf = '', y = 1170;
  for (const w of (battle.duo_roast?.[0] || battle.duo_verdict || '').split(' ')) {
    const test = lineBuf ? `${lineBuf} ${w}` : w;
    if (ctx.measureText(test).width > W - 224) {
      ctx.fillText(lineBuf, 112, y);
      lineBuf = w;
      y += 48;
    } else lineBuf = test;
  }
  if (lineBuf) ctx.fillText(lineBuf, 112, y);
  txt(`Winner: ${battle.winner_handle}`, 112, 1400, '700 34px system-ui, sans-serif', accentA);
  txt('instavibe // by EL-STRIX', 72, 1840, '600 26px monospace', muted);

  const link = document.createElement('a');
  link.download = `instavibe-battle-${sideA.handle}-vs-${sideB.handle}.png`;
  link.href = canvas.toDataURL('image/png');
  link.click();
  showToast('VS Battle card downloaded');
}

const BATTLE_STAGES = [
  ['resolve_profile', 'Resolving public profile'],
  ['collect_posts', 'Reading posts & reels'],
  ['statistics', 'Computing grid signals'],
  ['ai_analysis', 'Writing Gen-Z vibe check'],
  ['completed', 'Finalizing dossier'],
];
const STAGE_IDX = {
  resolve_profile: 0, resolving: 0,
  collect_posts: 1, collect_comments: 1, collect_tagged: 1,
  statistics: 2, derive: 2,
  ai_analysis: 3, finalize: 3,
  analysis_complete: 4, completed: 4,
};
const BLUR_PX = [20, 12, 6, 2, 0];

function renderScanCardHtml(id, dotCls) {
  return `<div id="battle-scan-${id}" class="scan-sheet-card battle-scan-card">
    <div style="display:flex;align-items:center;gap:16px;">
      <div class="developing-frame scan-frame-compact">
        <div id="b-init-${id}" class="developing-initial" style="font-size:24px;">?</div>
        <img id="b-img-${id}" class="developing-photo" style="display:none;filter:blur(20px);" alt="Profile preview"/>
      </div>
      <div style="display:flex;flex-direction:column;gap:4px;min-width:0;flex:1;text-align:left;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <span class="mono" style="font-size:11px;color:var(--muted);display:inline-flex;align-items:center;gap:6px;"><i class="battle-dot ${dotCls}"></i>Developing</span>
          <span id="b-cnt-${id}" class="mono" style="font-size:12px;color:var(--acid);font-weight:500;">1 / 5</span>
        </div>
        <div id="b-handle-${id}" class="mono" style="font-size:17px;color:var(--ink);font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">@...</div>
        <div id="b-line-${id}" style="font-size:13px;color:var(--muted);min-height:18px;">Locating the grid</div>
      </div>
    </div>
    <div id="b-steps-${id}" class="scan-step-list">
      ${BATTLE_STAGES.map(([k, lbl], idx) => `<div class="scan-step-row ${idx === 0 ? 'running' : ''}" data-stage="${k}"><span class="scan-step-dot"></span><span class="scan-step-label">${lbl}</span><span class="scan-step-state">${idx === 0 ? 'Active' : ''}</span></div>`).join('')}
    </div>
  </div>`;
}

function updateScanCard(mainEl, id, side) {
  if (!side) return;
  const hEl = mainEl.querySelector(`#b-handle-${id}`);
  const initEl = mainEl.querySelector(`#b-init-${id}`);
  const imgEl = mainEl.querySelector(`#b-img-${id}`);
  const cntEl = mainEl.querySelector(`#b-cnt-${id}`);
  const lineEl = mainEl.querySelector(`#b-line-${id}`);
  const stepsEl = mainEl.querySelector(`#b-steps-${id}`);

  if (side.handle && hEl) {
    hEl.textContent = `@${side.handle}`;
    if (initEl) initEl.textContent = side.handle[0].toUpperCase();
  }
  const idx = side.status === 'completed' ? 4 : (STAGE_IDX[side.stage] ?? 0);
  if (cntEl) cntEl.textContent = `${idx + 1} / 5`;
  if (lineEl) lineEl.textContent = BATTLE_STAGES[idx][1];
  if (side.avatar_url && imgEl) {
    if (!imgEl.src.endsWith(side.avatar_url)) imgEl.src = side.avatar_url;
    imgEl.style.display = 'block';
    imgEl.style.filter = `blur(${BLUR_PX[idx]}px)`;
    if (initEl) initEl.style.display = 'none';
  }
  if (stepsEl) {
    stepsEl.querySelectorAll('.scan-step-row').forEach((row, rIdx) => {
      row.classList.remove('completed', 'running');
      const st = row.querySelector('.scan-step-state');
      if (rIdx < idx) { row.classList.add('completed'); if (st) st.textContent = 'Done'; }
      else if (rIdx === idx) { row.classList.add('running'); if (st) st.textContent = 'Active'; }
      else if (st) st.textContent = '';
    });
  }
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
      <div class="battle-scan-grid">
        ${renderScanCardHtml('a', 'dot-a')}
        <div class="battle-scan-vs mono">VS</div>
        ${renderScanCardHtml('b', 'dot-b')}
      </div>
    </main>
  `;

  const mainEl = container.querySelector('#battle-main');
  const backBtn = container.querySelector('#btn-battle-back');
  const themeBtn = container.querySelector('#btn-battle-theme');

  backBtn.addEventListener('click', () => router.navigate('/'));
  themeBtn.addEventListener('click', () => {
    haptics.tap();
    const next = settingsManager.toggleTheme();
    themeBtn.textContent = next === 'paper' ? 'Dark' : 'Paper';
  });

  async function poll() {
    if (stopped) return;
    try {
      const data = await api.getBattle(vibeAId, vibeBId);
      if (stopped) return;

      if (data.status === 'failed') {
        renderEdgeState(mainEl, router, data.error?.code || 'UPSTREAM_UNAVAILABLE', data.failed_handle || 'profile', data.error?.message);
        return;
      }

      if (data.status === 'developing') {
        updateScanCard(mainEl, 'a', data.side_a);
        updateScanCard(mainEl, 'b', data.side_b);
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
    const isPaper = document.documentElement.getAttribute('data-theme') === 'paper';
    const colA = isPaper ? '#4C6B00' : '#D4FF3A';
    const colB = isPaper ? '#0284C7' : '#38BDF8';

    const fighterCard = (s, dot, isWin) => {
      const init = escapeHtml((s.handle || 'U')[0].toUpperCase());
      const av = s.avatar_url
        ? `<img src="${escapeHtml(s.avatar_url)}" alt="@${escapeHtml(s.handle)}" class="b-avatar" onerror="this.style.display='none';this.nextElementSibling.style.display='flex';"/><div class="b-avatar-init" style="display:none;">${init}</div>`
        : `<div class="b-avatar-init">${init}</div>`;
      return `<div class="b-fighter-col">
        <div class="b-fighter-top">
          <div class="b-avatar-wrap">${av}<span class="battle-dot ${dot} b-avatar-dot"></span></div>
          <div class="b-score-pill">
            <span class="mono" style="font-size:10px;color:var(--muted);">VIBE</span>
            <strong style="font-size:22px;line-height:1;color:${dot === 'dot-a' ? colA : colB};">${s.vibe_score}</strong>
          </div>
        </div>
        <div class="b-fighter-meta">
          <div class="b-handle-row"><span class="mono b-handle">@${escapeHtml(s.handle)}</span>${isWin ? '<span class="b-win-pill mono">WINNER</span>' : ''}</div>
          <div class="b-arch-name">${escapeHtml(s.archetype_title)}</div>
          ${s.archetype_tagline ? `<div class="b-arch-tag">${escapeHtml(s.archetype_tagline)}</div>` : ''}
        </div>
      </div>`;
    };

    const profileBreakdown = (s, dot) => `<div class="battle-card b-profile-card">
      <div class="battle-card-head">
        <span style="display:inline-flex;align-items:center;gap:8px;"><i class="battle-dot ${dot}"></i><strong class="mono">@${escapeHtml(s.handle)}</strong></span>
        <span class="mono" style="font-size:11px;color:var(--muted);">${escapeHtml(s.profile_type || 'creator')}</span>
      </div>
      ${s.tldr ? `<div class="b-block"><div class="b-lbl mono">Vibe check</div><p class="b-copy">${escapeHtml(s.tldr)}</p></div>` : ''}
      ${s.roast_line ? `<div class="b-block"><div class="b-lbl mono">Top roast</div><p class="b-copy">${escapeHtml(s.roast_line)}</p></div>` : ''}
      ${(s.green_flag || s.red_flag) ? `<div class="b-flags">
        ${s.green_flag ? `<div class="b-flag-row"><span class="dossier-dot dossier-dot-green"></span><span>${escapeHtml(s.green_flag)}</span></div>` : ''}
        ${s.red_flag ? `<div class="b-flag-row"><span class="dossier-dot dossier-dot-red"></span><span>${escapeHtml(s.red_flag)}</span></div>` : ''}
      </div>` : ''}
      <div class="b-dna-row">
        <span class="b-dna-chip mono">${escapeHtml(s.dna?.drop_pace || 'Irregular drops')}</span>
        <span class="b-dna-chip mono">${escapeHtml(s.dna?.caption_style || 'Short & punchy')}</span>
        <span class="b-dna-chip mono">${escapeHtml(s.dna?.location_vibe || 'Off the grid')}</span>
      </div>
      <button class="theme-pill-btn spring-press b-open-solo" data-vid="${escapeHtml(s.vibe_id)}">Open full dossier →</button>
    </div>`;

    mainEl.innerHTML = `<section class="battle-dossier">
      <div class="battle-hero-card">
        <div class="b-matchup-grid">
          ${fighterCard(a, 'dot-a', battle.overall_winner === 'a')}
          <div class="b-vs-center"><span class="mono battle-vs-badge">VS</span></div>
          ${fighterCard(b, 'dot-b', battle.overall_winner === 'b')}
        </div>
        <div class="battle-compat-box">
          <div class="mono" style="font-size:11px;color:var(--muted);letter-spacing:0.06em;">AURA COMPATIBILITY</div>
          <div class="battle-compat-score">${battle.compatibility_score}%</div>
          <div class="battle-tier-title">${escapeHtml(battle.compatibility_tier)}</div>
          <p class="battle-verdict">${escapeHtml(battle.duo_verdict)}</p>
        </div>
      </div>

      <div class="battle-grid">
        <div class="battle-card">
          <div class="battle-card-head"><h3>Dual Aura Radar</h3><span class="mono" style="font-size:11px;color:var(--muted);">6 dimensions</span></div>
          <div class="battle-radar-wrap">${buildDualRadarSvg(a.radar, b.radar, a.handle, b.handle)}</div>
          <div class="battle-legend"><span><i class="battle-dot dot-a"></i> @${escapeHtml(a.handle)}</span><span><i class="battle-dot dot-b"></i> @${escapeHtml(b.handle)}</span></div>
        </div>
        <div class="battle-card">
          <div class="battle-card-head"><h3>Head-to-Head</h3><span class="mono" style="font-size:11px;color:var(--muted);">${battle.wins_a}–${battle.wins_b} axes</span></div>
          <div class="battle-axes-list">${battle.axis_battles.map((ax) => `<div class="battle-axis-row"><div class="battle-axis-meta"><span class="mono">${escapeHtml(ax.label)}</span><span class="mono"><strong style="color:${ax.winner === 'a' ? colA : 'inherit'}">${ax.score_a}</strong> vs <strong style="color:${ax.winner === 'b' ? colB : 'inherit'}">${ax.score_b}</strong></span></div><div class="battle-axis-bars"><div class="battle-bar-a" style="width:${ax.score_a}%"></div><div class="battle-bar-b" style="width:${ax.score_b}%"></div></div></div>`).join('')}</div>
        </div>
      </div>

      <div class="battle-card">
        <div class="battle-card-head"><h3>The Duo Roast</h3><span class="mono" style="font-size:11px;color:var(--muted);">Category winners &amp; verdict</span></div>
        <div class="battle-superlatives">${battle.superlatives.map((s) => `<div class="battle-sup-pill"><span class="mono" style="font-size:11px;color:var(--muted);">${escapeHtml(s.label)}</span><strong>${escapeHtml(s.winner)}</strong>${s.detail ? `<span class="mono" style="font-size:11px;color:var(--muted);">${escapeHtml(s.detail)}</span>` : ''}</div>`).join('')}</div>
        <div class="battle-roast-list">${battle.duo_roast.map((line, idx) => `<div class="battle-roast-item"><span class="mono" style="color:var(--acid);">0${idx + 1}</span><span>${escapeHtml(line)}</span></div>`).join('')}</div>
      </div>

      <div class="battle-grid">
        ${profileBreakdown(a, 'dot-a')}
        ${profileBreakdown(b, 'dot-b')}
      </div>

      <div class="battle-actions">
        <button id="btn-battle-download" class="btn-primary spring-press">Download VS Card (PNG)</button>
        <button id="btn-battle-new" class="theme-pill-btn spring-press">New Battle</button>
      </div>
    </section>`;

    mainEl.querySelectorAll('.b-open-solo').forEach((btn) => {
      btn.addEventListener('click', () => {
        haptics.tap();
        router.navigate(`/vibe/${btn.dataset.vid}`);
      });
    });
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
