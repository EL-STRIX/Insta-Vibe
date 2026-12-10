// InstaVibe — Result View: Responsive Vibe Dossier & Interactive Story Slides
// UI/UX v2.1 §9, §10

import { api } from '../api.js';
import { settingsManager } from '../settings.js';
import { haptics, sound, announceLiveRegion } from '../a11y.js';
import { showToast } from '../components/toast.js';
import { createUnderTheHoodSheet } from '../sheets/under_the_hood_sheet.js';
import { createFullSummarySheet } from '../sheets/full_summary_sheet.js';
import { createShareSheet } from '../share.js';
import { createMoreSheet } from '../sheets/more_sheet.js';
import { getAuraGradient } from '../aura.js';
import {
  escapeHtml,
  renderFrame1Aura,
  renderFrame2Roast,
  renderFrame3TheFullTea,
  renderFrame4ContactSheet,
  renderFrame5Dial,
  renderFrame6Flags,
  renderFrame7PlotTwist,
  renderFrame8Quests,
  renderFrame9Share,
} from './frames.js';

export function renderVibe(container, router, vibeId) {
  let activeFrameIdx = 0;
  let framesList = [];
  let vibeData = null;
  let report = null;
  // Default to full responsive dossier layout
  let currentMode = 'dossier';

  container.innerHTML = `
    <!-- Top Progress Segments (for story mode) -->
    <div id="story-progress" class="story-progress-group" style="display:none;"></div>

    <!-- Header bar -->
    <div class="story-header-row" style="width:100%; max-width:1040px; margin:0 auto 20px; padding:0;">
      <div style="display:flex; align-items:center; gap:10px;">
        <button id="btn-vibe-back" class="theme-pill-btn" style="padding:4px 10px;" aria-label="Back to home">← New</button>
        <span id="vibe-user-label" class="story-handle">@...</span>
      </div>

      <!-- Mode Switcher -->
      <div class="view-mode-toggle" role="tablist" aria-label="Report View Mode">
        <button id="mode-btn-dossier" class="view-mode-btn active" role="tab" aria-selected="true">Dossier</button>
        <button id="mode-btn-story" class="view-mode-btn" role="tab" aria-selected="false">Slides</button>
      </div>

      <div style="display:flex; align-items:center; gap:8px;">
        <div id="vibe-stamps-container" style="display:flex; gap:4px;"></div>
        <span id="vibe-counter" class="story-counter" style="display:none;">01 / 09</span>
        <button id="btn-vibe-theme" class="theme-pill-btn spring-press" style="padding:5px 12px; font-size:12px;" aria-label="Toggle Dark or Paper theme">
          ${settingsManager.settings.theme === 'paper' ? 'Dark' : 'Paper'}
        </button>
      </div>
    </div>

    <!-- Tone applied notice if clamped or changed -->
    <div id="tone-notice-bar" style="display:none; padding:4px 20px; font-size:12px; font-family:var(--font-mono); color:var(--stamp); background:var(--surface-2); text-align:center; border-radius:var(--radius-sm); margin-bottom:12px;">
    </div>

    <!-- Container for either Dossier View or Story Viewer -->
    <div id="vibe-main-content" style="width:100%; display:flex; flex-direction:column; align-items:center;">
      <div style="padding:48px; color:var(--muted); font-family:var(--font-mono); font-size:14px;">
        Developing vibe report...
      </div>
    </div>

    <!-- Story Bottom Dock (Visible in story mode) -->
    <footer id="vibe-story-dock" class="story-dock" style="display:none;">
      <button id="dock-react" class="dock-btn spring-press" aria-label="React to roll">♡</button>
      <button id="dock-share" class="dock-btn spring-press" aria-label="Share card">↗</button>
      <button id="dock-hood" class="dock-btn spring-press" aria-label="Under the hood">ⓘ</button>
      <button id="dock-more" class="dock-btn spring-press" aria-label="More options" style="position:relative;">
        ⋯
        <span id="dock-more-dot" style="display:none; position:absolute; top:8px; right:8px; width:7px; height:7px; border-radius:50%; background:var(--acid);"></span>
      </button>
    </footer>
  `;

  const backBtn = container.querySelector('#btn-vibe-back');
  const themeToggleBtn = container.querySelector('#btn-vibe-theme');
  const userLabel = container.querySelector('#vibe-user-label');
  const stampsBox = container.querySelector('#vibe-stamps-container');
  const counterLabel = container.querySelector('#vibe-counter');
  const progressBox = container.querySelector('#story-progress');
  const mainContent = container.querySelector('#vibe-main-content');
  const toneNotice = container.querySelector('#tone-notice-bar');
  const storyDock = container.querySelector('#vibe-story-dock');

  const modeBtnDossier = container.querySelector('#mode-btn-dossier');
  const modeBtnStory = container.querySelector('#mode-btn-story');

  const dockReact = container.querySelector('#dock-react');
  const dockShare = container.querySelector('#dock-share');
  const dockHood = container.querySelector('#dock-hood');
  const dockMore = container.querySelector('#dock-more');
  const dockMoreDot = container.querySelector('#dock-more-dot');

  backBtn.addEventListener('click', () => router.navigate('/'));
  if (themeToggleBtn) {
    themeToggleBtn.addEventListener('click', () => {
      haptics.tap();
      const next = settingsManager.toggleTheme();
      themeToggleBtn.textContent = next === 'paper' ? 'Dark' : 'Paper';
    });
  }

  modeBtnDossier.addEventListener('click', () => {
    if (currentMode === 'dossier') return;
    currentMode = 'dossier';
    haptics.tap();
    sound.tick();
    updateViewMode();
  });

  modeBtnStory.addEventListener('click', () => {
    if (currentMode === 'story') return;
    currentMode = 'story';
    haptics.tap();
    sound.tick();
    updateViewMode();
  });

  function updateViewMode() {
    if (currentMode === 'dossier') {
      modeBtnDossier.classList.add('active');
      modeBtnDossier.setAttribute('aria-selected', 'true');
      modeBtnStory.classList.remove('active');
      modeBtnStory.setAttribute('aria-selected', 'false');

      progressBox.style.display = 'none';
      counterLabel.style.display = 'none';
      storyDock.style.display = 'none';

      renderDossier();
    } else {
      modeBtnStory.classList.add('active');
      modeBtnStory.setAttribute('aria-selected', 'true');
      modeBtnDossier.classList.remove('active');
      modeBtnDossier.setAttribute('aria-selected', 'false');

      progressBox.style.display = 'flex';
      counterLabel.style.display = 'inline-block';
      storyDock.style.display = 'none';

      renderStoryViewer();
    }
  }

  let pollTimer = null;

  // ---------------------------------------------------------------------------
  // Load Vibe Data & Initialize
  // ---------------------------------------------------------------------------
  async function loadData() {
    try {
      vibeData = await api.getVibe(vibeId);
      if (vibeData?.profile?.username) {
        userLabel.textContent = `@${vibeData.profile.username}`;
      }

      if (vibeData?.status === 'failed') {
        showToast('Scan could not be completed');
        router.navigate(`/scan/${vibeId}`);
        return;
      }

      report = vibeData?.report;

      if (!report) {
        // Report still developing in background: show friendly status and poll
        mainContent.innerHTML = `
          <div style="display:flex; flex-direction:column; align-items:center; justify-content:center; padding:72px 20px; gap:20px; text-align:center;">
            <div style="width:40px; height:40px; border-radius:50%; border:3px solid var(--line); border-top-color:var(--acid); animation:spin 1s linear infinite;"></div>
            <div style="display:flex; flex-direction:column; gap:6px;">
              <div style="font-family:var(--font-mono); font-size:16px; font-weight:700; color:var(--ink);">
                Developing vibe report${vibeData?.profile?.username ? ` for @${vibeData.profile.username}` : ''}...
              </div>
              <div style="font-size:13px; color:var(--muted);">
                Analyzing grid patterns and synthesizing dossier. Almost ready.
              </div>
            </div>
          </div>
        `;
        pollTimer = setTimeout(loadData, vibeData?.poll_after_ms || 2000);
        return;
      }

      if (pollTimer) {
        clearTimeout(pollTimer);
        pollTimer = null;
      }

      setupRoll();
    } catch (err) {
      if (pollTimer) clearTimeout(pollTimer);
      showToast('Could not load roll');
      router.navigate('/');
    }
  }

  function setupRoll() {
    const username = vibeData?.profile?.username || 'user';
    userLabel.textContent = `@${username}`;

    // Stamps: Backup roast
    stampsBox.innerHTML = '';
    if (report.meta?.fallback) {
      stampsBox.innerHTML += `<span class="stamp-tag safelight">Backup roast</span>`;
    }

    // Tone applied clamp check
    if (vibeData.tone_applied && vibeData.tone_requested && vibeData.tone_applied !== vibeData.tone_requested) {
      toneNotice.style.display = 'block';
      toneNotice.textContent = `Applied ${vibeData.tone_applied} tone (requested ${vibeData.tone_requested}).`;
    } else {
      toneNotice.style.display = 'none';
    }

    // Check review state for dock more dot
    if (vibeData.review_state === 'ready') {
      dockMoreDot.style.display = 'block';
    }

    // Build Story Frames List (matching main Dossier order)
    framesList = [];
    framesList.push({ name: 'Aura', render: () => renderFrame1Aura(report, vibeData) });

    if (report.roast_lines && report.roast_lines.length > 0) {
      framesList.push({ name: 'Roast', render: () => renderFrame2Roast(report, vibeData) });
    }

    framesList.push({ name: 'Aura Radar', render: () => renderFrame5Dial(report, vibeData) });

    framesList.push({ name: 'Vibe DNA', render: () => renderFrame4ContactSheet(report, vibeData) });

    if ((report.red_flags && report.red_flags.length > 0) || (report.green_flags && report.green_flags.length > 0)) {
      framesList.push({ name: 'Signals', render: () => renderFrame6Flags(report, vibeData) });
    }

    if (report.quests && report.quests.length > 0) {
      framesList.push({ name: 'Quests', render: () => renderFrame8Quests(report, vibeData) });
    }

    if (report.full_summary || (report.profile_story && report.profile_story.length > 0)) {
      framesList.push({
        name: 'The Full Story',
        render: () =>
          renderFrame3TheFullTea(report, vibeData, {
            openFullSummary: () => {
              const summarySheet = createFullSummarySheet(vibeData, report);
              summarySheet.open();
            },
          }),
      });
    }

    framesList.push({
      name: 'Share',
      render: () =>
        renderFrame9Share(report, vibeData, {
          openShare: () => {
            const shareSheet = createShareSheet(vibeData, report);
            shareSheet.open();
          },
        }),
    });

    buildProgressBars();
    updateViewMode();
  }

  // ---------------------------------------------------------------------------
  // Responsive Vibe Dossier View (Clean Bento Grid)
  // ---------------------------------------------------------------------------
  function renderDossier() {
    const username = vibeData?.profile?.username || 'user';
    const fullName = vibeData?.profile?.full_name || '';
    const avatarUrl = vibeData?.profile?.avatar_url;
    const isVerified = Boolean(vibeData?.profile?.is_verified);

    const archetype = report?.archetype || {
      name: 'The Curated Storyteller',
      tagline: 'Curated visuals, authentic cadence.',
      key: 'curator',
    };
    const vibeScore = report?.vibe_score ?? 60;
    const radar = report?.radar || {
      main_character: 70,
      chaos: 40,
      aesthetic: 85,
      consistency: 60,
      hype: 50,
      mystery: 40,
    };
    const roasts = report?.roast_lines || [];
    const redFlags = report?.red_flags || [];
    const greenFlags = report?.green_flags || [];
    const quests = report?.quests || [];
    const facts = vibeData?.facts || {};
    const activeTone = (vibeData?.tone_applied || 'medium').toLowerCase();

    const fmtNum = (n) => (typeof n === 'number' && !Number.isNaN(n) ? n.toLocaleString() : '—');
    const fixHandle = (s, fixLeadHandle = false) => {
      if (!s) return s;
      let out = String(s)
        .replace(/@user\b/gi, `@${username}`)
        .replace(/(#[A-Za-z0-9_]{12})[A-Za-z0-9_]{10,}/g, '$1...');
      if (fixLeadHandle) {
        out = out
          .replace(/^@[A-Za-z0-9_.]+/, `@${username}`)
          .replace(
            /^[A-Za-z0-9_.]+(?=\s+(?:curates|operates|runs|brings|keeps|posts|drops|blends|is|has|creates|shares)\b)/,
            `@${username}`
          );
      }
      return out;
    };
    const tldrText = fixHandle(report?.tldr || report?.full_summary || 'Grid analyzed.', true);
    const fullStoryText = fixHandle(report?.full_summary || '', true);

    // Human-friendly Vibe DNA derived from real profile report & facts
    const radarAxes = [
      { key: 'main_character', label: 'Main character' },
      { key: 'aesthetic', label: 'Aesthetic' },
      { key: 'consistency', label: 'Consistency' },
      { key: 'chaos', label: 'Chaos' },
      { key: 'hype', label: 'Hype' },
      { key: 'mystery', label: 'Mystery' },
    ];
    const topAxis = radarAxes.reduce(
      (best, cur) => ((radar[cur.key] ?? 0) > (radar[best.key] ?? 0) ? cur : best),
      radarAxes[0]
    );
    const topAuraVal = `${topAxis.label} · ${Math.round(radar[topAxis.key] ?? 50)}`;

    const gapDays = typeof facts.gap_median_days === 'number' && !Number.isNaN(facts.gap_median_days)
      ? Math.round(facts.gap_median_days)
      : null;
    const dropPaceVal = gapDays === null
      ? 'Irregular drops'
      : gapDays >= 21
        ? `Rare eclipse (~${gapDays}d)`
        : gapDays >= 7
          ? `Slow burn (~${gapDays}d)`
          : gapDays >= 2
            ? `Steady drip (~${gapDays}d)`
            : 'Daily dropper';

    const capLen = facts.avg_caption_len ?? 0;
    const captionStyleVal = capLen <= 5
      ? 'No-caption purist'
      : capLen < 30
        ? 'Cryptic one-liner'
        : capLen < 110
          ? 'Short & punchy'
          : 'Storyteller essays';

    const emojiRate = facts.emoji_per_caption ?? 0;
    const emojiEnergyVal = emojiRate <= 0.1
      ? 'Text-only purist'
      : emojiRate < 1.0
        ? 'Subtle accents'
        : emojiRate < 2.5
          ? 'Expressive mood'
          : 'Emoji fluent';

    const locShare = facts.location_share ?? 0;
    const locationVibeVal = locShare <= 0.01
      ? 'Off the grid'
      : locShare < 0.35
        ? 'Selective spots'
        : 'Map pin dropper';

    const avgTags = facts.hashtags_per_post ?? 0;
    const tagEnergyVal = avgTags <= 0.2
      ? 'No-tag purist'
      : avgTags <= 4
        ? 'Lowkey & minimal'
        : avgTags <= 10
          ? 'Balanced discovery'
          : 'Tag maxxing';

    const nicheLabel = report?.profile_type?.niche || report?.profile_type?.nische || '';
    const fixChipTypo = (c) =>
      String(c)
        .trim()
        .replace(/\bfashio\b/gi, 'fashion')
        .replace(/\bcinemtic\b/gi, 'cinematic');
    const rawChips = [
      ...(Array.isArray(report?.profile_type?.secondary) ? report.profile_type.secondary : []),
      ...(Array.isArray(report?.profile_story) ? report.profile_story.flatMap((s) => s.chips || []) : []),
    ];
    const vibeChips = [...new Set(rawChips.map(fixChipTypo).filter(Boolean))].slice(0, 4);

    const avatarHtml = avatarUrl
      ? `<img src="${avatarUrl}" alt="${escapeHtml(username)}" style="width:100%; height:100%; border-radius:50%; object-fit:cover;" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
         <div class="dossier-avatar-inner" style="display:none;">${(username[0] || 'I').toUpperCase()}</div>`
      : `<div class="dossier-avatar-inner">${(username[0] || 'I').toUpperCase()}</div>`;

    // Build custom 6-axis SVG Radar Polygon (the primary visual moment)
    const cx = 140;
    const cy = 120;
    const maxR = 76;
    const labelR = 96;
    const nAxes = radarAxes.length;
    const getPt = (idx, r) => {
      const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / nAxes;
      return [cx + r * Math.cos(angle), cy + r * Math.sin(angle)];
    };
    const ringLevels = [0.25, 0.5, 0.75, 1.0];
    const ringsSvg = ringLevels
      .map((lvl) => {
        const pts = radarAxes
          .map((_, i) => getPt(i, maxR * lvl).map((v) => v.toFixed(1)).join(','))
          .join(' ');
        return `<polygon points="${pts}" fill="none" stroke="var(--line)" stroke-width="1" />`;
      })
      .join('');
    const spokesSvg = radarAxes
      .map((_, i) => {
        const [x2, y2] = getPt(i, maxR);
        return `<line x1="${cx}" y1="${cy}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="var(--line)" stroke-width="1" />`;
      })
      .join('');
    const dataPts = radarAxes.map((ax, i) => {
      const val = Math.max(8, Math.min(100, Number(radar[ax.key] ?? 50)));
      return getPt(i, (val / 100) * maxR);
    });
    const polyPts = dataPts.map((p) => p.map((v) => v.toFixed(1)).join(',')).join(' ');
    const dotsSvg = dataPts
      .map(
        ([px, py]) =>
          `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3.5" fill="var(--acid)" stroke="var(--surface)" stroke-width="1.5" />`
      )
      .join('');
    const labelsSvg = radarAxes
      .map((ax, i) => {
        const [lx, ly] = getPt(i, labelR);
        const anchor = Math.abs(lx - cx) < 12 ? 'middle' : lx > cx ? 'start' : 'end';
        const shortLabel = ax.key === 'main_character' ? 'Main char' : ax.label;
        return `<text x="${lx.toFixed(1)}" y="${(ly + 4).toFixed(1)}" text-anchor="${anchor}" fill="var(--muted)" font-family="var(--font-mono)" font-size="10.5">${escapeHtml(shortLabel)}</text>`;
      })
      .join('');

    const radarSvg = `
      <svg viewBox="0 0 280 240" style="width:100%; max-width:290px; height:auto; overflow:visible;" aria-label="Aura radar chart">
        ${ringsSvg}
        ${spokesSvg}
        <polygon points="${polyPts}" fill="var(--acid)" fill-opacity="0.14" stroke="var(--acid)" stroke-width="1.75" stroke-linejoin="round" />
        ${dotsSvg}
        ${labelsSvg}
      </svg>
    `;

    mainContent.innerHTML = `
      <div class="vibe-dossier">
        <!-- Editorial Hero + Integrated Vibe Check -->
        <div class="dossier-hero">
          <div class="dossier-hero-top">
            <div class="dossier-avatar-wrap">
              ${avatarHtml}
            </div>

            <div style="display:flex; flex-direction:column; gap:6px; min-width:0;">
              <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                <span class="dossier-type-pill">
                  <span class="dossier-dot dossier-dot-green"></span>
                  ${escapeHtml(report?.profile_type?.label || 'Creator')}
                </span>
                ${isVerified ? '<span style="color:var(--run); font-size:13px;" title="Verified">✓</span>' : ''}
                <span style="font-family:var(--font-mono); font-size:12px; color:var(--muted);">@${escapeHtml(username)}</span>
                ${fullName ? `<span style="font-size:12px; color:var(--muted);">· ${escapeHtml(fullName)}</span>` : ''}
              </div>

              <h1 style="font-family:var(--font-display); font-size:clamp(26px, 4vw, 34px); font-weight:600; letter-spacing:-0.025em; line-height:1.15; margin-top:2px;">
                ${escapeHtml(archetype.name)}
              </h1>

              <div style="font-size:14px; color:var(--muted-light); line-height:1.5;">
                ${escapeHtml(String(archetype.tagline || '').replace(/\b(?:in a |with |over )?\d[\d,]*[- ]?(?:post|posts|follower|followers|following|slide|slides)\b/gi, '').replace(/\s{2,}/g, ' ').trim())}
              </div>

              <div style="display:flex; gap:16px; margin-top:4px; font-family:var(--font-mono); font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums;">
                <span><strong style="color:var(--ink); font-weight:500;">${fmtNum(facts.follower_count)}</strong> followers</span>
                <span><strong style="color:var(--ink); font-weight:500;">${fmtNum(facts.following_count)}</strong> following</span>
                <span><strong style="color:var(--ink); font-weight:500;">${fmtNum(facts.total_posts ?? vibeData?.collection?.posts_collected)}</strong> posts</span>
              </div>
            </div>

            <!-- Vibe Score Dial -->
            <div class="dossier-score-badge">
              <span style="font-family:var(--font-mono); font-size:11px; color:var(--muted);">Vibe score</span>
              <span style="font-family:var(--font-mono); font-size:44px; font-weight:600; color:var(--acid); line-height:1.0; margin:4px 0; font-variant-numeric:tabular-nums;">${vibeScore}</span>
              <div style="width:100%; height:4px; background:var(--surface); border-radius:999px; overflow:hidden; margin-top:4px;">
                <div style="width:${Math.max(4, Math.min(100, vibeScore))}%; height:100%; background:var(--acid); border-radius:999px;"></div>
              </div>
              <span style="font-family:var(--font-mono); font-size:11px; color:var(--muted); margin-top:4px; font-variant-numeric:tabular-nums;">out of 100</span>
            </div>
          </div>

          <div class="dossier-tldr">
            <div class="dossier-section-label">Vibe check</div>
            <p style="margin:0; font-size:16px; line-height:1.55; color:var(--ink); font-weight:400;">
              ${escapeHtml(tldrText)}
            </p>
          </div>
        </div>

        <!-- Primary Bento Row (Aura Radar Moment + Editorial Roasts) -->
        <div class="dossier-grid">
          <!-- Aura Radar Chart -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">Aura radar</span>
              <span class="dossier-card-meta">6 dimensions</span>
            </div>
            <div class="dossier-radar-wrap">
              ${radarSvg}
              <div class="dossier-radar-legend">
                ${radarAxes
                  .map((ax) => {
                    const score = Math.round(radar[ax.key] ?? 50);
                    return `
                      <div class="dossier-radar-row">
                        <span>${escapeHtml(ax.label)}</span>
                        <span class="mono" style="color:${score >= 70 ? 'var(--acid)' : 'var(--ink)'}; font-weight:500; font-variant-numeric:tabular-nums;">${score}</span>
                      </div>
                    `;
                  })
                  .join('')}
              </div>
            </div>
          </div>

          <!-- The Roast (Editorial Numbered Feed) -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">The roast</span>
              <span class="dossier-card-meta">${activeTone === 'wholesome' ? 'Soft tone' : activeTone === 'unhinged' ? 'Unhinged tone' : 'Medium tone'}</span>
            </div>
            <div class="dossier-roast-list">
              ${
                roasts.length > 0
                  ? roasts
                      .slice(0, 3)
                      .map(
                        (r, idx) => `
                    <div class="dossier-roast-item">
                      <span class="dossier-roast-idx">0${idx + 1}</span>
                      <span>${escapeHtml(fixHandle(typeof r === 'string' ? r : r?.text || ''))}</span>
                    </div>
                  `
                      )
                      .join('')
                  : '<div style="color:var(--muted); font-size:13px;">No roast lines available.</div>'
              }
            </div>
          </div>
        </div>

        <!-- Secondary Bento Row (Flipped Asymmetry: Vibe DNA + Signals & Flags) -->
        <div class="dossier-grid dossier-grid-flipped">
          <!-- Vibe DNA -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">Vibe DNA</span>
              <span class="dossier-card-meta">${escapeHtml(nicheLabel || 'Feed signature')}</span>
            </div>
            ${
              vibeChips.length > 0
                ? `<div style="display:flex; flex-wrap:wrap; gap:6px;">
                    ${vibeChips
                      .map(
                        (chip) =>
                          `<span style="font-size:12px; padding:4px 10px; border-radius:8px; background:var(--surface-2); border:1px solid var(--line); color:var(--muted-light);">${escapeHtml(chip)}</span>`
                      )
                      .join('')}
                  </div>`
                : ''
            }
            <div class="stat-tile-grid" style="flex:1; margin-top:2px;">
              <div class="stat-tile">
                <div class="dossier-stat-label">Top aura</div>
                <div class="dossier-stat-value">${escapeHtml(topAuraVal)}</div>
              </div>
              <div class="stat-tile">
                <div class="dossier-stat-label">Drop pace</div>
                <div class="dossier-stat-value">${escapeHtml(dropPaceVal)}</div>
              </div>
              <div class="stat-tile">
                <div class="dossier-stat-label">Caption style</div>
                <div class="dossier-stat-value">${escapeHtml(captionStyleVal)}</div>
              </div>
              <div class="stat-tile">
                <div class="dossier-stat-label">Tag energy</div>
                <div class="dossier-stat-value">${escapeHtml(tagEnergyVal)}</div>
              </div>
              <div class="stat-tile">
                <div class="dossier-stat-label">Emoji energy</div>
                <div class="dossier-stat-value">${escapeHtml(emojiEnergyVal)}</div>
              </div>
              <div class="stat-tile">
                <div class="dossier-stat-label">Location vibe</div>
                <div class="dossier-stat-value">${escapeHtml(locationVibeVal)}</div>
              </div>
            </div>
          </div>

          <!-- Signals & Flags (Clean Status Dots) -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">Signals &amp; flags</span>
              <span class="dossier-card-meta">Observed patterns</span>
            </div>
            <div style="display:flex; flex-direction:column; flex:1; gap:12px;">
              ${greenFlags
                .slice(0, 1)
                .map(
                  (f) => `
                <div class="dossier-flag">
                  <div class="dossier-flag-head">
                    <span class="dossier-dot dossier-dot-green"></span>
                    <span>Green flag</span>
                  </div>
                  <div style="color:var(--ink);">${escapeHtml(fixHandle(typeof f === 'string' ? f : f?.text || ''))}</div>
                </div>
              `
                )
                .join('')}
              ${redFlags
                .slice(0, 1)
                .map(
                  (f) => `
                <div class="dossier-flag">
                  <div class="dossier-flag-head">
                    <span class="dossier-dot dossier-dot-red"></span>
                    <span>Red flag</span>
                  </div>
                  <div style="color:var(--ink);">${escapeHtml(fixHandle(typeof f === 'string' ? f : f?.text || ''))}</div>
                </div>
              `
                )
                .join('')}
              ${greenFlags.length === 0 && redFlags.length === 0 ? '<div style="color:var(--muted); font-size:13px;">No flag anomalies noted.</div>' : ''}
            </div>
          </div>
        </div>

        <!-- Side Quests -->
        ${
          quests.length > 0
            ? (() => {
                const topQuests = quests.slice(0, 3);
                const questStorageKey = `quests-done:${vibeId}`;
                let doneSet = new Set();
                try {
                  const raw = localStorage.getItem(questStorageKey);
                  doneSet = new Set(raw ? JSON.parse(raw) : []);
                } catch {}
                const totalXp = topQuests.reduce((sum, q) => sum + (Number(q.xp) || 50), 0);
                const earnedXp = topQuests.reduce(
                  (sum, q, idx) => sum + (doneSet.has(idx) ? Number(q.xp) || 50 : 0),
                  0
                );
                const pct = totalXp > 0 ? Math.round((earnedXp / totalXp) * 100) : 0;
                return `
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">Side quests</span>
              <span id="quests-xp-label" class="mono dossier-card-meta" style="color:var(--acid);">${earnedXp} / ${totalXp} XP</span>
            </div>
            <div class="quest-xp-track" aria-hidden="true">
              <div id="quests-xp-fill" class="quest-xp-fill" style="width:${pct}%;"></div>
            </div>
            <div class="dossier-quests-grid">
              ${topQuests
                .map((q, idx) => {
                  const isDone = doneSet.has(idx);
                  const xp = Number(q.xp) || 50;
                  return `
                <div class="dossier-quest-item interactive ${isDone ? 'completed' : ''}" data-quest-idx="${idx}" data-quest-xp="${xp}" role="checkbox" aria-checked="${isDone}" tabindex="0">
                  <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
                    <span class="mono" style="font-size:11px; color:var(--muted);">0${idx + 1}</span>
                    <span class="mono quest-xp-pill" style="font-size:11px; color:var(--acid); font-variant-numeric:tabular-nums;">${isDone ? '✓ ' : '+'}${xp} XP</span>
                  </div>
                  <div style="font-size:14px; font-weight:500; color:var(--ink);">${escapeHtml(fixHandle(q.title || ''))}</div>
                  <div style="font-size:13px; color:var(--muted); line-height:1.45;">${escapeHtml(fixHandle(q.why || ''))}</div>
                </div>
              `;
                })
                .join('')}
            </div>
          </div>
        `;
              })()
            : ''
        }

        <!-- The Receipts (Standout Post Proof Strip) -->
        <div id="dossier-receipts-card" class="dossier-card" style="display:none;">
          <div class="dossier-card-header">
            <span class="dossier-card-title">The receipts</span>
            <span class="dossier-card-meta">Standout grid drops</span>
          </div>
          <div id="dossier-receipts-grid" class="receipts-grid"></div>
        </div>

        <!-- The Full Story (Narrative Profile Portrait) -->
        ${
          fullStoryText
            ? `
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">The full story</span>
              <span class="dossier-card-meta">About @${escapeHtml(username)}</span>
            </div>
            <p style="margin:0; font-size:15px; line-height:1.75; color:var(--muted-light); max-width:74ch;">
              ${escapeHtml(fullStoryText)}
            </p>
          </div>
        `
            : ''
        }

        <!-- Action Row -->
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-top:4px; padding-top:20px; border-top:1px solid var(--line);">
          <div style="display:flex; gap:8px;">
            <button id="dossier-share-btn" class="theme-pill-btn spring-press" style="padding:9px 18px; font-size:13px; font-weight:500; background:var(--accent); color:var(--accent-ink); border-color:var(--accent);">
              Share card
            </button>
            <button id="dossier-hood-btn" class="theme-pill-btn spring-press" style="padding:9px 16px; font-size:13px;">
              Under the hood
            </button>
          </div>
          <button id="dossier-new-btn" class="theme-pill-btn spring-press" style="padding:9px 16px; font-size:13px;">
            Analyze another profile →
          </button>
        </div>
      </div>
    `;

    // Hook up Dossier action buttons
    const shareBtn = mainContent.querySelector('#dossier-share-btn');
    if (shareBtn) {
      shareBtn.addEventListener('click', () => {
        haptics.tap();
        const shareSheet = createShareSheet(vibeData, report);
        shareSheet.open();
      });
    }

    const hoodBtn = mainContent.querySelector('#dossier-hood-btn');
    if (hoodBtn) {
      hoodBtn.addEventListener('click', () => {
        haptics.tap();
        const hoodSheet = createUnderTheHoodSheet(vibeId, vibeData);
        hoodSheet.open();
      });
    }

    const newBtn = mainContent.querySelector('#dossier-new-btn');
    if (newBtn) {
      newBtn.addEventListener('click', () => {
        router.navigate('/');
      });
    }

    // Hook up Interactive Side Quests & Live XP Bar
    const questItems = mainContent.querySelectorAll('.dossier-quest-item.interactive');
    const xpLabel = mainContent.querySelector('#quests-xp-label');
    const xpFill = mainContent.querySelector('#quests-xp-fill');
    if (questItems.length > 0) {
      const questStorageKey = `quests-done:${vibeId}`;
      const getDone = () => {
        try {
          const raw = localStorage.getItem(questStorageKey);
          return new Set(raw ? JSON.parse(raw) : []);
        } catch {
          return new Set();
        }
      };

      const toggleQuest = (el) => {
        const idx = Number(el.dataset.questIdx);
        const set = getDone();
        const willComplete = !set.has(idx);
        if (willComplete) set.add(idx);
        else set.delete(idx);
        try {
          localStorage.setItem(questStorageKey, JSON.stringify([...set]));
        } catch {}

        el.classList.toggle('completed', willComplete);
        el.setAttribute('aria-checked', String(willComplete));
        const pill = el.querySelector('.quest-xp-pill');
        const xp = Number(el.dataset.questXp) || 50;
        if (pill) pill.textContent = `${willComplete ? '✓ ' : '+'}${xp} XP`;

        let earned = 0;
        let total = 0;
        questItems.forEach((item) => {
          const qIdx = Number(item.dataset.questIdx);
          const qXp = Number(item.dataset.questXp) || 50;
          total += qXp;
          if (set.has(qIdx)) earned += qXp;
        });

        if (xpLabel) xpLabel.textContent = `${earned} / ${total} XP`;
        if (xpFill) xpFill.style.width = `${total > 0 ? Math.round((earned / total) * 100) : 0}%`;

        if (willComplete && earned === total && total > 0) {
          haptics.success();
          sound.chime();
          showToast(`All side quests cleared! +${total} XP`);
        } else {
          haptics.tap();
          sound.tick();
        }
      };

      questItems.forEach((el) => {
        el.addEventListener('click', () => toggleQuest(el));
        el.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            toggleQuest(el);
          }
        });
      });
    }

    // Load The Receipts post strip asynchronously
    const receiptsCard = mainContent.querySelector('#dossier-receipts-card');
    const receiptsGrid = mainContent.querySelector('#dossier-receipts-grid');
    if (receiptsCard && receiptsGrid) {
      api
        .getReceipts(vibeId)
        .then((res) => {
          const items = res?.items || [];
          if (!items.length) return;
          receiptsCard.style.display = 'flex';
          receiptsGrid.innerHTML = items
            .map(
              (item) => `
              <div class="receipt-card">
                <div class="receipt-thumb-wrap">
                  ${
                    item.thumbnail_url
                      ? `<img class="receipt-thumb" src="${escapeHtml(item.thumbnail_url)}" alt="${escapeHtml(item.badge)}" loading="lazy" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />`
                      : ''
                  }
                  <div class="receipt-thumb-fallback" style="display:${item.thumbnail_url ? 'none' : 'flex'};">
                    <span class="mono">${escapeHtml((item.post_type || 'post').toUpperCase())}</span>
                  </div>
                  <span class="receipt-badge mono">${escapeHtml(item.badge)}</span>
                </div>
                <div class="receipt-caption">${escapeHtml(item.caption_preview || 'No caption')}</div>
              </div>
            `
            )
            .join('');
        })
        .catch(() => {});
    }
  }

  // ---------------------------------------------------------------------------
  // Interactive Story Carousel View (for mobile or slide users)
  // ---------------------------------------------------------------------------
  function renderStoryViewer() {
    mainContent.innerHTML = `
      <div id="story-viewport" class="story-viewport">
        <!-- Desktop Nav Buttons -->
        <button id="desktop-prev-btn" class="story-arrow-btn story-arrow-left" aria-label="Previous slide">←</button>
        <button id="desktop-next-btn" class="story-arrow-btn story-arrow-right" aria-label="Next slide">→</button>

        <!-- Touch Zones for mobile tap navigation -->
        <div id="touch-left" class="touch-zone touch-zone-left" aria-label="Previous frame"></div>
        <div id="touch-right" class="touch-zone touch-zone-right" aria-label="Next frame"></div>

        <!-- Current Frame Card Slot -->
        <div id="frame-card-slot" style="width:100%; display:flex; justify-content:center;"></div>
      </div>
    `;

    const cardSlot = mainContent.querySelector('#frame-card-slot');
    const touchLeft = mainContent.querySelector('#touch-left');
    const touchRight = mainContent.querySelector('#touch-right');
    const prevArrow = mainContent.querySelector('#desktop-prev-btn');
    const nextArrow = mainContent.querySelector('#desktop-next-btn');

    touchLeft.addEventListener('click', () => goToFrame(activeFrameIdx - 1));
    touchRight.addEventListener('click', () => goToFrame(activeFrameIdx + 1));

    if (prevArrow) {
      prevArrow.addEventListener('click', (e) => {
        e.stopPropagation();
        goToFrame(activeFrameIdx - 1);
      });
    }
    if (nextArrow) {
      nextArrow.addEventListener('click', (e) => {
        e.stopPropagation();
        goToFrame(activeFrameIdx + 1);
      });
    }

    goToFrame(activeFrameIdx < framesList.length ? activeFrameIdx : 0);
  }

  function buildProgressBars() {
    progressBox.innerHTML = '';
    framesList.forEach((_, idx) => {
      const seg = document.createElement('div');
      seg.className = `story-progress-seg ${idx === 0 ? 'active' : ''}`;
      seg.innerHTML = '<div class="story-progress-fill"></div>';
      progressBox.appendChild(seg);
    });
  }

  function goToFrame(newIdx) {
    if (newIdx < 0 || newIdx >= framesList.length) return;
    activeFrameIdx = newIdx;
    haptics.tap();

    // Update Counter
    counterLabel.textContent = `${String(activeFrameIdx + 1).padStart(2, '0')} / ${String(framesList.length).padStart(2, '0')}`;

    // Update Progress Bars
    const segs = progressBox.querySelectorAll('.story-progress-seg');
    segs.forEach((seg, i) => {
      seg.className = 'story-progress-seg';
      if (i < activeFrameIdx) seg.classList.add('completed');
      else if (i === activeFrameIdx) seg.classList.add('active');
    });

    // Render Active Frame Card
    const cardSlot = mainContent.querySelector('#frame-card-slot');
    if (cardSlot && framesList[activeFrameIdx]) {
      cardSlot.innerHTML = '';
      const frameEl = framesList[activeFrameIdx].render();
      cardSlot.appendChild(frameEl);
      announceLiveRegion(`Frame ${activeFrameIdx + 1} of ${framesList.length}: ${framesList[activeFrameIdx].name}`);
    }
  }

  // ---------------------------------------------------------------------------
  // Keyboard Navigation
  // ---------------------------------------------------------------------------
  const handleKeyDown = (e) => {
    if (currentMode === 'story') {
      if (e.key === 'ArrowLeft') goToFrame(activeFrameIdx - 1);
      else if (e.key === 'ArrowRight' || e.key === ' ') goToFrame(activeFrameIdx + 1);
    }
    if (e.key.toLowerCase() === 's') {
      const shareSheet = createShareSheet(vibeData, report);
      shareSheet.open();
    } else if (e.key.toLowerCase() === 'i') {
      const hoodSheet = createUnderTheHoodSheet(vibeId, vibeData);
      hoodSheet.open();
    }
  };
  document.addEventListener('keydown', handleKeyDown);

  // ---------------------------------------------------------------------------
  // Dock Actions (Story mode)
  // ---------------------------------------------------------------------------
  dockReact.addEventListener('click', () => {
    haptics.tap();
    dockReact.classList.toggle('active');
    dockReact.textContent = dockReact.classList.contains('active') ? '♥' : '♡';
    showToast(dockReact.classList.contains('active') ? 'Liked this roll' : 'Unliked');
  });

  dockShare.addEventListener('click', () => {
    haptics.tap();
    const shareSheet = createShareSheet(vibeData, report);
    shareSheet.open();
  });

  dockHood.addEventListener('click', () => {
    haptics.tap();
    const hoodSheet = createUnderTheHoodSheet(vibeId, vibeData);
    hoodSheet.open();
  });

  dockMore.addEventListener('click', () => {
    haptics.tap();
    const moreSheet = createMoreSheet(router, vibeId, vibeData, (updatedReport) => {
      if (updatedReport) {
        report = updatedReport;
        vibeData.report = updatedReport;
        setupRoll();
      } else {
        loadData();
      }
    });
    moreSheet.open();
  });

  loadData();

  return {
    destroy: () => {
      if (pollTimer) clearTimeout(pollTimer);
      document.removeEventListener('keydown', handleKeyDown);
    },
  };
}
