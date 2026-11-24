// InstaVibe — Scan Developing View (`#/scan/:id`) — UI/UX v2.1 §7

import { api } from '../api.js';
import { COPY } from '../copy.js';
import { haptics, sound, announceLiveRegion } from '../a11y.js';
import { settingsManager } from '../settings.js';
import { GuessGame } from '../guess.js';
import { runConfetti } from '../components/confetti.js';
import { renderEdgeState } from './edge_states.js';

const ORDERED_STAGES = [
  'resolve_profile',
  'collect_posts',
  'collect_comments',
  'collect_tagged',
  'derive',
  'statistics',
  'ai_analysis',
];

// Blur levels in px from stage 0 (unresolved) to 7 (completed)
const BLUR_STEPS = [24, 18, 14, 10, 6, 3, 1, 0];

export function renderScan(container, router, vibeId) {
  let isPolling = true;
  let pollTimeout = null;
  let currentStageIdx = 0;
  let maxStageReached = 0;
  let currentUsername = 'user';
  let pollCount = 0;
  const maxPolls = 60; // 60 polls maximum (~2-3 minutes) before long-wait state

  const isReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Render initial layout fitting mobile frame
  container.innerHTML = `
    <header class="app-header">
      <button id="btn-scan-back" class="theme-pill-btn" aria-label="Cancel and return">← Back</button>
      <button id="btn-scan-skip" class="theme-pill-btn" style="display:none; color:var(--acid);" aria-label="Skip waiting">Skip ▸</button>
    </header>

    <main style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:space-between; padding:10px 20px 24px; text-align:center;">
      <!-- Developing Photo Frame (Sharpening photo, never backward) -->
      <div id="developing-frame" class="developing-frame">
        <div id="developing-initial" class="developing-initial">?</div>
        <img id="developing-img" class="developing-photo" style="display:none; filter:blur(${BLUR_STEPS[0]}px);" alt="Profile preview developing" />
      </div>

      <!-- Handle & Stage Info -->
      <div style="display:flex; flex-direction:column; align-items:center; gap:8px; width:100%;">
        <div id="scan-handle" class="mono" style="font-size:16px; color:var(--ink); font-weight:600;">@...</div>
        <div id="scan-stage-line" style="font-size:18px; color:var(--muted); min-height:26px;">Locating the grid...</div>

        <!-- Stage dots & Mono counter (only discrete stages, no ratio calculations) -->
        <div style="display:flex; align-items:center; gap:16px; margin-top:8px;">
          <div id="stage-dots" class="stage-dots-group" role="progressbar" aria-valuenow="1" aria-valuemin="1" aria-valuemax="7">
            ${ORDERED_STAGES.map((s, idx) => `<div class="stage-dot ${idx === 0 ? 'running' : ''}" data-stage="${s}"></div>`).join('')}
          </div>
          <span id="stage-counter" class="mono" style="font-size:13px; color:var(--stamp);">1 / 7</span>
        </div>
      </div>

      <!-- Guess Game Slot (local only) -->
      <div id="guess-game-slot" style="width:100%; min-height:160px;"></div>

      <!-- Long wait helper (shown if polling exceeds max duration) -->
      <div id="long-wait-card" style="display:none; font-size:13px; color:var(--muted); font-family:var(--font-mono);">
        Taking longer than usual.
        <div style="display:flex; gap:10px; justify-content:center; margin-top:8px;">
          <button id="btn-retry-poll" class="theme-pill-btn">Retry</button>
          <button id="btn-abort-poll" class="theme-pill-btn">Back</button>
        </div>
      </div>
    </main>
  `;

  const backBtn = container.querySelector('#btn-scan-back');
  const skipBtn = container.querySelector('#btn-scan-skip');
  const scanHandle = container.querySelector('#scan-handle');
  const scanStageLine = container.querySelector('#scan-stage-line');
  const stageCounter = container.querySelector('#stage-counter');
  const stageDots = container.querySelectorAll('.stage-dot');
  const devImg = container.querySelector('#developing-img');
  const devInitial = container.querySelector('#developing-initial');
  const guessSlot = container.querySelector('#guess-game-slot');
  const longWaitCard = container.querySelector('#long-wait-card');
  const retryPollBtn = container.querySelector('#btn-retry-poll');
  const abortPollBtn = container.querySelector('#btn-abort-poll');

  // Initialize local guess game
  const guessGame = new GuessGame(vibeId);
  guessGame.render(guessSlot);

  backBtn.addEventListener('click', () => {
    stopPolling();
    router.navigate('/');
  });

  skipBtn.addEventListener('click', () => {
    // Jump to vibe result directly if ready, or toast
    router.navigate(`/vibe/${vibeId}`);
  });

  if (retryPollBtn) retryPollBtn.addEventListener('click', () => pollCycle());
  if (abortPollBtn) abortPollBtn.addEventListener('click', () => router.navigate('/'));

  // ---------------------------------------------------------------------------
  // Polling Mechanism with Pause on Hidden Tab (UI/UX §7.1, TRD §10)
  // ---------------------------------------------------------------------------
  function stopPolling() {
    isPolling = false;
    if (pollTimeout) {
      clearTimeout(pollTimeout);
      pollTimeout = null;
    }
  }

  const handleVisibilityChange = () => {
    if (document.hidden) {
      if (pollTimeout) {
        clearTimeout(pollTimeout);
        pollTimeout = null;
      }
    } else {
      if (isPolling) {
        pollCycle();
      }
    }
  };
  document.addEventListener('visibilitychange', handleVisibilityChange);

  async function pollCycle() {
    if (!isPolling) return;
    pollCount++;

    if (pollCount > maxPolls && longWaitCard) {
      longWaitCard.style.display = 'block';
    }

    try {
      const data = await api.getVibe(vibeId);
      if (!isPolling) return;

      updateUI(data);

      const status = data?.status;
      if (status === 'completed' || status === 'partial') {
        stopPolling();
        handleSuccess(data);
        return;
      } else if (status === 'failed') {
        stopPolling();
        const errCode = data?.error?.code || 'COLLECTION_FAILED';
        renderEdgeState(container, router, errCode, data?.error?.details || {});
        return;
      }

      // Schedule next poll by poll_after_ms (defaults 1500ms -> 5000ms)
      const nextDelay = data?.poll_after_ms || 2000;
      pollTimeout = setTimeout(pollCycle, nextDelay);
    } catch (err) {
      if (!isPolling) return;
      if (err.status === 404) {
        stopPolling();
        renderEdgeState(container, router, 'NOT_FOUND');
        return;
      }
      // On temporary network hiccup, retry after 3s
      pollTimeout = setTimeout(pollCycle, 3000);
    }
  }

  // ---------------------------------------------------------------------------
  // UI Stage Updates & Sharpening
  // ---------------------------------------------------------------------------
  function getStageDisplayLine(stageKey, username) {
    const list = COPY.stages[stageKey] || ['Developing the grid...'];
    const text = list[Math.floor(Math.random() * list.length)];
    return text.replace('{user}', username || 'user');
  }

  function updateUI(vibeData) {
    if (!vibeData) return;

    if (vibeData.profile?.username) {
      currentUsername = vibeData.profile.username;
      scanHandle.textContent = `@${currentUsername}`;
      devInitial.textContent = currentUsername[0].toUpperCase();
    }

    if (vibeData.profile?.avatar_url && !devImg.src) {
      devImg.src = vibeData.profile.avatar_url;
      devImg.style.display = 'block';
      devInitial.style.display = 'none';
    }

    // Determine current active stage index
    const activeStageKey = vibeData.stage || 'resolve_profile';
    const foundIdx = ORDERED_STAGES.indexOf(activeStageKey);
    const activeIdx = foundIdx !== -1 ? foundIdx : 0;

    // Stage progression is strictly monotonic (NEVER BACKWARD)
    if (activeIdx > maxStageReached) {
      maxStageReached = activeIdx;
    }
    currentStageIdx = maxStageReached;

    // Show Skip button after stage 1 has completed
    if (currentStageIdx >= 1 && skipBtn) {
      skipBtn.style.display = 'block';
    }

    // Update photo sharpening blur step
    const blurPx = isReducedMotion ? 0 : BLUR_STEPS[Math.min(currentStageIdx, BLUR_STEPS.length - 1)];
    devImg.style.filter = `blur(${blurPx}px)`;

    // Update stage text line
    const stageLine = getStageDisplayLine(activeStageKey, currentUsername);
    scanStageLine.textContent = stageLine;
    announceLiveRegion(stageLine);

    // Update stage counter (1 / 7 format, no percentages)
    stageCounter.textContent = `${Math.min(currentStageIdx + 1, 7)} / 7`;

    // Update stage dots
    stageDots.forEach((dot, idx) => {
      dot.className = 'stage-dot';
      if (idx < currentStageIdx) {
        dot.classList.add('completed');
      } else if (idx === currentStageIdx) {
        dot.classList.add('running');
      }
    });
  }

  function handleSuccess(vibeData) {
    haptics.success();
    sound.chime();
    // Confetti runs on completed only (not on partial per UI/UX §7.1, disabled under reduced motion)
    if (vibeData.status === 'completed' && !settingsManager.isReducedMotion()) {
      runConfetti(1600);
    }
    // Eject transition into Frame 1 Result
    setTimeout(() => {
      router.navigate(`/vibe/${vibeId}`);
    }, 800);
  }

  // Start polling cycle
  pollCycle();

  return {
    destroy: () => {
      stopPolling();
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    },
  };
}
