// InstaVibe — Result View & Story Viewer (`#/vibe/:id`) — UI/UX v2.1 §9, §10

import { api } from '../api.js';
import { haptics, announceLiveRegion } from '../a11y.js';
import { showToast } from '../components/toast.js';
import { createUnderTheHoodSheet } from '../sheets/under_the_hood_sheet.js';
import { createFullSummarySheet } from '../sheets/full_summary_sheet.js';
import { createShareSheet } from '../share.js';
import { createMoreSheet } from '../sheets/more_sheet.js';
import {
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

  container.innerHTML = `
    <!-- Top Progress Segments -->
    <div id="story-progress" class="story-progress-group"></div>

    <!-- Header bar -->
    <div class="story-header-row">
      <div style="display:flex; align-items:center; gap:8px;">
        <button id="btn-vibe-back" class="theme-pill-btn" style="padding:2px 8px;">←</button>
        <span id="vibe-user-label" class="story-handle">@...</span>
      </div>
      <div style="display:flex; align-items:center; gap:8px;">
        <div id="vibe-stamps-container" style="display:flex; gap:4px;"></div>
        <span id="vibe-counter" class="story-counter">01 / 09</span>
      </div>
    </div>

    <!-- Tone applied notice if clamped or changed -->
    <div id="tone-notice-bar" style="display:none; padding:4px 20px; font-size:12px; font-family:var(--font-mono); color:var(--stamp); background:var(--surface-2); text-align:center;">
    </div>

    <!-- Interactive Viewport -->
    <div id="story-viewport" class="story-viewport">
      <!-- Touch Zones for tap navigation -->
      <div id="touch-left" class="touch-zone touch-zone-left" aria-label="Previous frame"></div>
      <div id="touch-right" class="touch-zone touch-zone-right" aria-label="Next frame"></div>

      <!-- Current Frame Card Slot -->
      <div id="frame-card-slot" style="width:100%; display:flex; justify-content:center;">
        <div class="frame-card" style="align-items:center; justify-content:center;">
          <span class="mono" style="color:var(--muted); font-size:13px;">Loading roll...</span>
        </div>
      </div>
    </div>

    <!-- Bottom Dock (UI/UX §9.2) -->
    <footer class="story-dock">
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
  const cardSlot = container.querySelector('#frame-card-slot');
  const touchLeft = container.querySelector('#touch-left');
  const touchRight = container.querySelector('#touch-right');
  const toneNotice = container.querySelector('#tone-notice-bar');

  const dockReact = container.querySelector('#dock-react');
  const dockShare = container.querySelector('#dock-share');
  const dockHood = container.querySelector('#dock-hood');
  const dockMore = container.querySelector('#dock-more');
  const dockMoreDot = container.querySelector('#dock-more-dot');

  backBtn.addEventListener('click', () => router.navigate('/'));

  // ---------------------------------------------------------------------------
  // Load Vibe Data & Build Valid Frames
  // ---------------------------------------------------------------------------
  async function loadData() {
    try {
      vibeData = await api.getVibe(vibeId);
      report = vibeData?.report;

      if (!report) {
        showToast('Report is still preparing...');
        router.navigate(`/scan/${vibeId}`);
        return;
      }

      setupRoll();
    } catch (err) {
      showToast('Could not load roll');
      router.navigate('/');
    }
  }

  function setupRoll() {
    const username = vibeData?.profile?.username || 'user';
    userLabel.textContent = `@${username}`;

    // Stamps: Demo data, Backup roast, Sample, Data age (UI/UX §9)
    stampsBox.innerHTML = '';
    if (vibeData.collection?.provider === 'demo') {
      stampsBox.innerHTML += `<span class="stamp-tag">Demo data</span>`;
    }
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

    // Construct valid frames list (skipping empty data per UI/UX §9.1)
    framesList = [];

    // Frame 1: Aura
    framesList.push({ name: 'Aura', render: () => renderFrame1Aura(report, vibeData) });

    // Frame 2: Roast (only if roast lines exist)
    if (report.roast_lines && report.roast_lines.length > 0) {
      framesList.push({ name: 'Roast', render: () => renderFrame2Roast(report, vibeData) });
    }

    // Frame 3: The Full Tea (only if story exists)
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

    // Frame 4: Contact Sheet
    framesList.push({ name: 'Contact Sheet', render: () => renderFrame4ContactSheet(report, vibeData) });

    // Frame 5: Dial
    framesList.push({ name: 'Dial', render: () => renderFrame5Dial(report, vibeData) });

    // Frame 6: Flags
    if ((report.red_flags && report.red_flags.length > 0) || (report.green_flags && report.green_flags.length > 0)) {
      framesList.push({ name: 'Signals', render: () => renderFrame6Flags(report, vibeData) });
    }

    // Frame 7: Plot Twist
    if (report.plot_twist?.text) {
      framesList.push({ name: 'Plot Twist', render: () => renderFrame7PlotTwist(report, vibeData) });
    }

    // Frame 8: Quests
    if (report.quests && report.quests.length > 0) {
      framesList.push({ name: 'Quests', render: () => renderFrame8Quests(report, vibeData) });
    }

    // Frame 9: Share Card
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
    cardSlot.innerHTML = '';
    const frameEl = framesList[activeFrameIdx].render();
    cardSlot.appendChild(frameEl);

    announceLiveRegion(`Frame ${activeFrameIdx + 1} of ${framesList.length}: ${framesList[activeFrameIdx].name}`);
  }

  // ---------------------------------------------------------------------------
  // Touch / Tap Zones & Keyboard Navigation (UI/UX §9, §13)
  // ---------------------------------------------------------------------------
  touchLeft.addEventListener('click', () => goToFrame(activeFrameIdx - 1));
  touchRight.addEventListener('click', () => goToFrame(activeFrameIdx + 1));

  const handleKeyDown = (e) => {
    if (e.key === 'ArrowLeft') goToFrame(activeFrameIdx - 1);
    else if (e.key === 'ArrowRight' || e.key === ' ') goToFrame(activeFrameIdx + 1);
    else if (e.key.toLowerCase() === 's') {
      const shareSheet = createShareSheet(vibeData, report);
      shareSheet.open();
    } else if (e.key.toLowerCase() === 'i') {
      const hoodSheet = createUnderTheHoodSheet(vibeId, vibeData);
      hoodSheet.open();
    }
  };
  document.addEventListener('keydown', handleKeyDown);

  // ---------------------------------------------------------------------------
  // Dock Actions (React, Share, Hood, More)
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
      document.removeEventListener('keydown', handleKeyDown);
    },
  };
}
