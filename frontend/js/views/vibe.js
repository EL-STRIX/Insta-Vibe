// InstaVibe — Result View: Responsive Vibe Dossier & Interactive Story Slides
// UI/UX v2.1 §9, §10

import { api } from '../api.js';
import { haptics, announceLiveRegion } from '../a11y.js';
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
    <div class="story-header-row" style="margin-bottom:18px;">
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

  modeBtnDossier.addEventListener('click', () => {
    if (currentMode === 'dossier') return;
    currentMode = 'dossier';
    haptics.tap();
    updateViewMode();
  });

  modeBtnStory.addEventListener('click', () => {
    if (currentMode === 'story') return;
    currentMode = 'story';
    haptics.tap();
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
      storyDock.style.display = 'flex';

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

    // Build Story Frames List
    framesList = [];
    framesList.push({ name: 'Aura', render: () => renderFrame1Aura(report, vibeData) });

    if (report.roast_lines && report.roast_lines.length > 0) {
      framesList.push({ name: 'Roast', render: () => renderFrame2Roast(report, vibeData) });
    }

    if (report.profile_story && report.profile_story.length > 0) {
      framesList.push({
        name: 'The Full Tea',
        render: () =>
          renderFrame3TheFullTea(report, vibeData, {
            openFullSummary: () => {
              const summarySheet = createFullSummarySheet(vibeData, report);
              summarySheet.open();
            },
          }),
      });
    }

    framesList.push({ name: 'Contact Sheet', render: () => renderFrame4ContactSheet(report, vibeData) });
    framesList.push({ name: 'Dial', render: () => renderFrame5Dial(report, vibeData) });

    if ((report.red_flags && report.red_flags.length > 0) || (report.green_flags && report.green_flags.length > 0)) {
      framesList.push({ name: 'Signals', render: () => renderFrame6Flags(report, vibeData) });
    }

    if (report.plot_twist?.text) {
      framesList.push({ name: 'Plot Twist', render: () => renderFrame7PlotTwist(report, vibeData) });
    }

    if (report.quests && report.quests.length > 0) {
      framesList.push({ name: 'Quests', render: () => renderFrame8Quests(report, vibeData) });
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
    const facts = vibeData?.facts || {};
    const twist = typeof report?.plot_twist === 'string' ? report.plot_twist : report?.plot_twist?.text;

    const avatarHtml = avatarUrl
      ? `<img src="${avatarUrl}" alt="${escapeHtml(username)}" style="width:100%; height:100%; border-radius:50%; object-fit:cover;" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
         <div class="dossier-avatar-inner" style="display:none;">${(username[0] || '✦').toUpperCase()}</div>`
      : `<div class="dossier-avatar-inner">${(username[0] || '✦').toUpperCase()}</div>`;

    mainContent.innerHTML = `
      <div class="vibe-dossier">
        <!-- Hero Dossier Card -->
        <div class="dossier-hero">
          <div class="dossier-avatar-wrap" style="background:${getAuraGradient(archetype.key)};">
            ${avatarHtml}
          </div>

          <div style="display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
              <span class="stamp-tag">${escapeHtml(report?.profile_type?.label || 'Profile')}</span>
              ${isVerified ? '<span style="color:#0095F6; font-size:14px;" title="Verified">✓</span>' : ''}
              <span style="font-family:var(--font-mono); font-size:12px; color:var(--muted);">Grid Dossier</span>
            </div>

            <h1 style="font-size:clamp(24px, 4vw, 32px); font-weight:700; letter-spacing:-0.03em; line-height:1.15; margin-top:2px;">
              ${escapeHtml(archetype.name)}
            </h1>

            <div style="font-size:14px; color:var(--muted); line-height:1.4;">
              "${escapeHtml(archetype.tagline)}"
            </div>

            <div style="font-size:14px; font-weight:600; color:var(--ink); margin-top:4px;">
              @${escapeHtml(username)} ${fullName ? `<span style="font-weight:400; color:var(--muted); margin-left:6px;">(${escapeHtml(fullName)})</span>` : ''}
            </div>
          </div>

          <!-- Score Badge -->
          <div class="dossier-score-badge">
            <span style="font-family:var(--font-mono); font-size:11px; text-transform:uppercase; letter-spacing:0.08em; color:var(--muted);">Vibe Score</span>
            <span style="font-family:var(--font-mono); font-size:42px; font-weight:700; color:var(--acid); line-height:1.05; margin:4px 0;">${vibeScore}</span>
            <span style="font-family:var(--font-mono); font-size:11px; color:var(--muted);">/ 100</span>
          </div>
        </div>

        <!-- Executive TL;DR Callout -->
        <div style="background:var(--surface); border:1px solid var(--line); border-left:4px solid var(--acid); border-radius:12px; padding:18px 22px; font-size:14.5px; line-height:1.5; color:var(--ink);">
          <div style="font-family:var(--font-mono); font-size:11px; text-transform:uppercase; letter-spacing:0.08em; color:var(--acid); margin-bottom:4px;">Executive Read</div>
          ${escapeHtml(report?.tldr || report?.full_summary || 'Grid analyzed.')}
        </div>

        <!-- Bento Grid Sections -->
        <div class="dossier-grid">
          <!-- The Dial / Radar Axes -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">Radar Dimensions</span>
              <span style="font-family:var(--font-mono); font-size:11px; color:var(--muted);">Public Baselines</span>
            </div>
            <div style="display:flex; flex-direction:column; gap:10px; margin-top:6px;">
              ${[
                { key: 'main_character', label: 'Main Character' },
                { key: 'aesthetic', label: 'Aesthetic' },
                { key: 'consistency', label: 'Consistency' },
                { key: 'chaos', label: 'Chaos' },
                { key: 'hype', label: 'Hype' },
                { key: 'mystery', label: 'Mystery' },
              ]
                .map((ax) => {
                  const score = radar[ax.key] ?? 50;
                  return `
                    <div style="display:flex; align-items:center; gap:12px;">
                      <span style="width:115px; font-size:13px; color:var(--ink);">${escapeHtml(ax.label)}</span>
                      <div class="dial-meter-bar" style="margin:0;">
                        <div class="dial-meter-fill" style="width:${score}%;"></div>
                      </div>
                      <span class="mono" style="width:28px; text-align:right; font-size:13px; color:var(--acid); font-weight:600;">${score}</span>
                    </div>
                  `;
                })
                .join('')}
            </div>
          </div>

          <!-- Roast Callouts -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">The Roast</span>
              <span style="font-family:var(--font-mono); font-size:11px; color:var(--stamp);">${vibeData?.tone_applied || 'medium'} tone</span>
            </div>
            <div style="display:flex; flex-direction:column; gap:12px;">
              ${
                roasts.length > 0
                  ? roasts
                      .slice(0, 3)
                      .map(
                        (r) => `
                    <div style="padding:14px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; font-size:14px; line-height:1.45; color:var(--ink);">
                      "${escapeHtml(typeof r === 'string' ? r : r?.text || '')}"
                    </div>
                  `
                      )
                      .join('')
                  : '<div style="color:var(--muted); font-size:13px;">No roast lines available.</div>'
              }
            </div>
          </div>

          <!-- Signals (Green & Red Flags) -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">Signals & Flags</span>
            </div>
            <div style="display:flex; flex-direction:column; gap:10px;">
              ${greenFlags
                .slice(0, 2)
                .map(
                  (f) => `
                <div style="padding:12px 14px; background:var(--surface-2); border-left:3px solid var(--acid); border-radius:8px; font-size:13px; line-height:1.4;">
                  <span style="font-family:var(--font-mono); font-size:10px; text-transform:uppercase; color:var(--acid); font-weight:700;">Green Flag</span>
                  <div style="color:var(--ink); margin-top:2px;">${escapeHtml(typeof f === 'string' ? f : f?.text || '')}</div>
                </div>
              `
                )
                .join('')}
              ${redFlags
                .slice(0, 2)
                .map(
                  (f) => `
                <div style="padding:12px 14px; background:var(--surface-2); border-left:3px solid var(--safelight); border-radius:8px; font-size:13px; line-height:1.4;">
                  <span style="font-family:var(--font-mono); font-size:10px; text-transform:uppercase; color:var(--safelight); font-weight:700;">Red Flag</span>
                  <div style="color:var(--ink); margin-top:2px;">${escapeHtml(typeof f === 'string' ? f : f?.text || '')}</div>
                </div>
              `
                )
                .join('')}
              ${greenFlags.length === 0 && redFlags.length === 0 ? '<div style="color:var(--muted); font-size:13px;">No flag anomalies noted.</div>' : ''}
            </div>
          </div>

          <!-- Grid Rhythm & Stats -->
          <div class="dossier-card">
            <div class="dossier-card-header">
              <span class="dossier-card-title">Grid Rhythm</span>
              <span style="font-family:var(--font-mono); font-size:11px; color:var(--muted);">Metrics</span>
            </div>
            <div class="stat-tile-grid" style="margin-top:2px;">
              <div class="stat-tile">
                <div style="font-size:11px; color:var(--muted);">Weekly rhythm</div>
                <div style="font-family:var(--font-mono); font-size:15px; font-weight:700; color:var(--ink);">${facts.posts_per_week || 3.1} / wk</div>
              </div>
              <div class="stat-tile">
                <div style="font-size:11px; color:var(--muted);">Hashtag stack</div>
                <div style="font-family:var(--font-mono); font-size:15px; font-weight:700; color:var(--ink);">${facts.hashtags_per_post || 11.4} tags</div>
              </div>
              <div class="stat-tile">
                <div style="font-size:11px; color:var(--muted);">Caption length</div>
                <div style="font-family:var(--font-mono); font-size:15px; font-weight:700; color:var(--ink);">${facts.avg_caption_len || 85} chars</div>
              </div>
              <div class="stat-tile">
                <div style="font-size:11px; color:var(--muted);">Peak hour</div>
                <div style="font-family:var(--font-mono); font-size:15px; font-weight:700; color:var(--ink);">${facts.top_hour || 21}:00</div>
              </div>
            </div>
          </div>

          <!-- Plot Twist (if present) -->
          ${
            twist
              ? `
            <div class="dossier-card dossier-card-full" style="background:var(--surface-2); border-style:dashed;">
              <div class="dossier-card-header">
                <span class="dossier-card-title">Plot Twist</span>
              </div>
              <div style="font-size:16px; font-style:italic; line-height:1.45; color:var(--ink); padding:6px 0;">
                "${escapeHtml(twist)}"
              </div>
            </div>
          `
              : ''
          }
        </div>

        <!-- Action Row -->
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-top:12px; padding-top:16px; border-top:1px solid var(--line);">
          <div style="display:flex; gap:8px;">
            <button id="dossier-share-btn" class="theme-pill-btn spring-press" style="padding:8px 16px; font-size:13px; color:var(--acid);">
              ↗ Share Card
            </button>
            <button id="dossier-hood-btn" class="theme-pill-btn spring-press" style="padding:8px 16px; font-size:13px;">
              ⓘ Under the Hood
            </button>
          </div>
          <button id="dossier-new-btn" class="theme-pill-btn spring-press" style="padding:8px 16px; font-size:13px;">
            Analyze Another Profile →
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
