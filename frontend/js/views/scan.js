// InstaVibe — Scan Developing View (`#/scan/:id`) — UI/UX v2.1 §7

import { api } from '../api.js';
import { COPY } from '../copy.js';
import { haptics, sound, announceLiveRegion } from '../a11y.js';
import { settingsManager } from '../settings.js';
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

const STAGE_ORDER_MAP = {
  resolve_profile: 1,
  resolving: 1,
  collect_posts: 2,
  collect_comments: 3,
  collect_tagged: 4,
  statistics: 5,
  derive: 5,
  ai_analysis: 6,
  finalize: 6,
  analysis_complete: 7,
  completed: 7,
};

// Blur levels in px from stage 0 (unresolved) to 7 (completed)
const BLUR_STEPS = [24, 18, 14, 10, 6, 3, 1, 0];

export function renderScan(container, router, vibeId) {
  let isPolling = true;
  let pollTimeout = null;
  let currentStageIdx = 0;
  let maxStageReached = 0;
  let currentUsername = 'user';
  let pollCount = 0;
  const maxPolls = 150; // 150 polls (~5 minutes) before long-wait state — AI analysis can take time

  const isReducedMotion = settingsManager.isReducedMotion();

  // Ensure any leftover canvas from previous runs is cleaned
  const existingConfetti = document.getElementById('confetti-canvas');
  if (existingConfetti && existingConfetti.parentNode) {
    existingConfetti.parentNode.removeChild(existingConfetti);
  }

  // Render centered, clean layout without guess card or particle distraction
  container.innerHTML = `
    <header class="app-header">
      <button id="btn-scan-back" class="theme-pill-btn spring-press" aria-label="Cancel and return">← Back</button>
      <button id="btn-scan-skip" class="theme-pill-btn spring-press" style="display:none; color:var(--acid);" aria-label="Skip waiting">Skip ▸</button>
    </header>

    <main style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:28px; padding:24px 20px; text-align:center; max-width:480px; margin:auto;">
      <!-- Developing Photo Frame (Sharpening photo, never backward) -->
      <div id="developing-frame" class="developing-frame">
        <div id="developing-initial" class="developing-initial">?</div>
        <img id="developing-img" class="developing-photo" style="display:none; filter:blur(${BLUR_STEPS[0]}px);" alt="Profile preview developing" />
      </div>

      <!-- Handle & Stage Info -->
      <div style="display:flex; flex-direction:column; align-items:center; gap:10px; width:100%;">
        <div id="scan-handle" class="mono" style="font-size:18px; color:var(--ink); font-weight:700;">@...</div>
        <div id="scan-stage-line" style="font-size:16px; color:var(--muted-light); min-height:24px;">Locating the grid...</div>

        <!-- Stage dots & Mono counter (only discrete stages, no ratio calculations) -->
        <div style="display:flex; align-items:center; gap:16px; margin-top:8px;">
          <div id="stage-dots" class="stage-dots-group" role="progressbar" aria-valuenow="1" aria-valuemin="1" aria-valuemax="7">
            ${ORDERED_STAGES.map((s, idx) => `<div class="stage-dot ${idx === 0 ? 'running' : ''}" data-stage="${s}"></div>`).join('')}
          </div>
          <span id="stage-counter" class="mono" style="font-size:13px; color:var(--stamp); font-weight:600;">1 / 7</span>
        </div>
      </div>

      <!-- Long wait helper (shown if polling exceeds max duration) -->
      <div id="long-wait-card" style="display:none; font-size:13px; color:var(--muted-light); font-family:var(--font-mono); margin-top:12px;">
        Taking a little longer than usual.
        <div style="display:flex; gap:10px; justify-content:center; margin-top:10px;">
          <button id="btn-retry-poll" class="theme-pill-btn spring-press">Retry</button>
          <button id="btn-abort-poll" class="theme-pill-btn spring-press">Back</button>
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
  const longWaitCard = container.querySelector('#long-wait-card');
  const retryPollBtn = container.querySelector('#btn-retry-poll');
  const abortPollBtn = container.querySelector('#btn-abort-poll');

  backBtn.addEventListener('click', () => {
    stopPolling();
    router.navigate('/');
  });

  skipBtn.addEventListener('click', () => {
    router.navigate(`/vibe/${vibeId}`);
  });

  if (retryPollBtn) retryPollBtn.addEventListener('click', () => {
    pollCount = 0; // Reset counter so the long-wait card hides on next successful poll
    if (longWaitCard) longWaitCard.style.display = 'none';
    pollCycle();
  });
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
      if (data?.report) {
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

    if (vibeData.profile?.avatar_url) {
      const targetUrl = vibeData.profile.avatar_url;
      if (devImg.getAttribute('data-loaded-url') !== targetUrl) {
        devImg.setAttribute('data-loaded-url', targetUrl);
        devImg.onload = () => {
          devImg.style.display = 'block';
          devInitial.style.display = 'none';
        };
        devImg.onerror = () => {
          devImg.style.display = 'none';
          devInitial.style.display = 'flex';
        };
        devImg.src = targetUrl;
        if (devImg.complete && devImg.naturalWidth > 0) {
          devImg.style.display = 'block';
          devInitial.style.display = 'none';
        }
      }
    }

    // Determine current active stage index
    let activeStageKey = vibeData.stage || 'resolve_profile';
    if (!vibeData.report && (vibeData.status === 'completed' || vibeData.status === 'partial')) {
      // Collection finished, AI report still generating
      activeStageKey = 'ai_analysis';
    }
    let stepNum = STAGE_ORDER_MAP[activeStageKey] || 1;
    if (vibeData.report) {
      stepNum = 7;
    }
    const activeIdx = Math.max(0, Math.min(stepNum - 1, 6));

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
    // Direct transition to Frame 1 / Dossier Result without delays or confetti
    router.navigate(`/vibe/${vibeId}`);
  }

  // Start polling cycle
  pollCycle();

  return {
    destroy: () => {
      stopPolling();
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      const c = document.getElementById('confetti-canvas');
      if (c && c.parentNode) c.parentNode.removeChild(c);
    },
  };
}
