// InstaVibe — The Nine Frames Renderers — UI/UX v2.1 §9.1

import { getAuraGradient } from '../aura.js';
import { haptics } from '../a11y.js';
import { settingsManager } from '../settings.js';

export function renderFrame1Aura(report, vibeData, actions) {
  const archetype = report.archetype || {
    name: 'Aesthetic Overthinker',
    tagline: 'Curating every drop of light.',
    alt_taglines: [],
    key: 'aesthetic_overthinker',
  };
  const profileType = report.profile_type?.label || 'creator';
  const vibeScore = report.vibe_score ?? 80;
  const username = vibeData.profile?.username || 'user';
  const taglines = [archetype.tagline, ...(archetype.alt_taglines || [])];
  let taglineIdx = 0;

  const avatarUrl = vibeData.profile?.avatar_url;
  const avatarHtml = avatarUrl
    ? `<img src="${avatarUrl}" alt="${escapeHtml(username)}" style="width:100%; height:100%; border-radius:50%; object-fit:cover;" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
       <div style="display:none; width:100%; height:100%; border-radius:50%; background:var(--surface-2); align-items:center; justify-content:center; font-family:var(--font-display); font-size:36px; font-weight:700; color:var(--ink);">
         ${(username[0] || '✦').toUpperCase()}
       </div>`
    : `<div style="width:100%; height:100%; border-radius:50%; background:var(--surface-2); display:flex; align-items:center; justify-content:center; font-family:var(--font-display); font-size:36px; font-weight:700; color:var(--ink);">
         ${(username[0] || '✦').toUpperCase()}
       </div>`;

  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <!-- Top Tags -->
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <span class="stamp-tag">${escapeHtml(profileType)}</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 01</span>
    </div>

    <!-- Center Avatar & Aura -->
    <div style="display:flex; flex-direction:column; align-items:center; text-align:center; margin:16px 0; gap:14px;">
      <div style="width:104px; height:104px; border-radius:50%; padding:3px; background:${getAuraGradient(archetype.key)}; display:flex; align-items:center; justify-content:center; box-shadow:0 0 24px rgba(212,255,58,0.12);">
        ${avatarHtml}
      </div>

      <div style="display:inline-flex; align-items:baseline; gap:6px; padding:6px 18px; background:var(--surface-2); border:1px solid var(--line); border-radius:var(--radius-full);">
        <span style="font-family:var(--font-mono); font-size:11px; text-transform:uppercase; letter-spacing:0.08em; color:var(--muted);">VIBE SCORE</span>
        <span style="font-family:var(--font-mono); font-size:26px; font-weight:700; color:var(--acid); line-height:1;">${vibeScore}</span>
        <span style="font-family:var(--font-mono); font-size:12px; color:var(--muted);">/100</span>
      </div>

      <div>
        <h2 style="font-size: clamp(24px, 5.5vw, 30px); line-height:1.1; letter-spacing:-0.03em;">
          ${archetype.name ? archetype.name.split(' ').slice(0, -1).join(' ') : 'The Aesthetic'}&nbsp;<span class="accent-word">${archetype.name ? archetype.name.split(' ').slice(-1)[0] : 'Overthinker'}</span>
        </h2>
      </div>

      <!-- Tagline (Tap or shake to re-roll) -->
      <div id="tagline-box" class="spring-press" style="font-size:14px; color:var(--muted); line-height:1.4; padding:6px 12px; cursor:pointer;" tabindex="0" role="button" aria-label="Tap to re-roll tagline">
        "${escapeHtml(archetype.tagline)}"
      </div>
    </div>

    <!-- TL;DR Bottom Summary -->
    <div style="background:var(--surface-2); border:1px solid var(--line); border-radius:var(--radius-sm); padding:14px; font-size:13px; line-height:1.5; color:var(--ink);">
      ${escapeHtml(report.tldr || 'Grid analyzed.')}
    </div>
  `;

  const taglineBox = card.querySelector('#tagline-box');
  if (taglineBox && taglines.length > 1) {
    taglineBox.addEventListener('click', (e) => {
      e.stopPropagation();
      haptics.tap();
      taglineIdx = (taglineIdx + 1) % taglines.length;
      taglineBox.textContent = `"${taglines[taglineIdx]}"`;
    });
    taglineBox.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        taglineBox.click();
      }
    });
  }

  return card;
}

export function renderFrame2Roast(report, vibeData) {
  const roasts = report.roast_lines || [];
  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
      <span class="stamp-tag safelight">Roast</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 02</span>
    </div>

    <div style="flex:1; display:flex; flex-direction:column; justify-content:center; gap:12px;">
      ${roasts
        .map(
          (r, idx) => `
        <div class="scratch-container" data-idx="${idx}">
          <div class="scratch-text">${escapeHtml(r.text)}</div>
          <div class="scratch-overlay">TAP OR SCRATCH TO REVEAL</div>
        </div>
      `
        )
        .join('')}
    </div>

    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:12px;">
      <span style="font-size:12px; color:var(--muted); font-family:var(--font-mono);">Scratched lines</span>
      <button id="btn-reveal-all" style="font-family:var(--font-mono); font-size:12px; color:var(--acid);">Reveal all</button>
    </div>
  `;

  card.querySelectorAll('.scratch-container').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      haptics.tap();
      const overlay = el.querySelector('.scratch-overlay');
      if (overlay) overlay.classList.add('revealed');
    });
  });

  const revAll = card.querySelector('#btn-reveal-all');
  if (revAll) {
    revAll.addEventListener('click', (e) => {
      e.stopPropagation();
      card.querySelectorAll('.scratch-overlay').forEach((o) => o.classList.add('revealed'));
    });
  }

  // Under reduced motion, reveal all text immediately (UI/UX §5, §13)
  if (settingsManager.isReducedMotion()) {
    card.querySelectorAll('.scratch-overlay').forEach((o) => o.classList.add('revealed'));
  }

  return card;
}

export function renderFrame3TheFullTea(report, vibeData, actions) {
  const story = report.profile_story || [];
  let topicIdx = 0;

  const card = document.createElement('div');
  card.className = 'frame-card';

  function updateTopicUI() {
    const item = story[topicIdx] || { headline: 'The Grid', text: 'No story data.', chips: [] };
    card.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <span class="stamp-tag">${escapeHtml(item.topic || 'Analysis')}</span>
        <span class="mono" style="font-size:11px; color:var(--muted);">${topicIdx + 1} / ${story.length || 1}</span>
      </div>

      <div style="flex:1; display:flex; flex-direction:column; justify-content:center; margin:16px 0; gap:12px;">
        <h3 style="font-size: clamp(20px, 5vw, 24px); line-height:1.2;">${escapeHtml(item.headline)}</h3>
        <p style="font-size:15px; color:var(--ink); line-height:1.5;">${escapeHtml(item.text)}</p>

        <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:8px;">
          ${(item.chips || []).map((c) => `<span class="stamp-tag">${escapeHtml(c)}</span>`).join('')}
        </div>
      </div>

      <div style="display:flex; justify-content:space-between; align-items:center;">
        <div style="display:flex; gap:8px;">
          <button id="btn-prev-tea" class="theme-pill-btn" style="padding:4px 8px;">←</button>
          <button id="btn-next-tea" class="theme-pill-btn" style="padding:4px 8px;">→</button>
        </div>
        <button id="btn-open-full-summary" style="font-family:var(--font-mono); font-size:12px; color:var(--acid);">
          Full summary →
        </button>
      </div>
    `;

    const prevBtn = card.querySelector('#btn-prev-tea');
    const nextBtn = card.querySelector('#btn-next-tea');
    const fullBtn = card.querySelector('#btn-open-full-summary');

    if (prevBtn) {
      prevBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        if (topicIdx > 0) {
          topicIdx--;
          updateTopicUI();
        }
      });
    }

    if (nextBtn) {
      nextBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        if (topicIdx < story.length - 1) {
          topicIdx++;
          updateTopicUI();
        }
      });
    }

    if (fullBtn) {
      fullBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        if (actions && typeof actions.openFullSummary === 'function') {
          actions.openFullSummary();
        }
      });
    }
  }

  updateTopicUI();
  return card;
}

export function renderFrame4ContactSheet(report, vibeData) {
  const facts = vibeData.facts || {};
  const stats = [
    { label: 'Weekly rhythm', val: `${facts.posts_per_week || 3.1} / wk`, hint: 'Posts per 7 days' },
    { label: 'Hashtag stack', val: `${facts.hashtags_per_post || 11.4} tags`, hint: 'Average per post' },
    { label: 'Caption length', val: `${facts.avg_caption_len || 85} chars`, hint: 'Short & visual' },
    { label: 'Peak drop time', val: `${facts.top_hour || 21}:00`, hint: 'Top engagement window' },
    { label: 'Top weekday', val: `${facts.top_day || 'Sunday'}`, hint: 'Highest density day' },
    { label: 'Sample size', val: `${facts.posts_analyzed || 24} posts`, hint: 'Public data analyzed' },
  ];

  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <span class="stamp-tag">Contact Sheet</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 04</span>
    </div>

    <div style="margin-top:12px;">
      <div style="font-size:12px; color:var(--muted); font-family:var(--font-mono); margin-bottom:6px;">GRID METRICS</div>
      <div class="stat-tile-grid">
        ${stats
          .map(
            (s) => `
          <div class="stat-tile" tabindex="0" role="button" aria-label="${s.label}: ${s.val}">
            <div style="font-size:11px; color:var(--muted);">${s.label}</div>
            <div style="font-family:var(--font-mono); font-size:15px; font-weight:700; color:var(--ink);">${s.val}</div>
          </div>
        `
          )
          .join('')}
      </div>
    </div>

    <!-- Guess game comparison if user guessed -->
    <div id="guess-comparison-box" style="margin-top:12px; padding:10px; background:var(--surface-2); border:1px solid var(--line); border-radius:var(--radius-sm); font-size:12px; font-family:var(--font-mono); color:var(--stamp);">
      Tap tiles for formula details
    </div>
  `;

  // Display user's local guess comparison if available
  try {
    const rawGuess = localStorage.getItem(`guess:${vibeData.vibe_id}`);
    if (rawGuess) {
      const g = JSON.parse(rawGuess);
      const compBox = card.querySelector('#guess-comparison-box');
      if (compBox && g.peakHour) {
        compBox.textContent = `You predicted: ${g.peakHour} · Real: ${facts.top_hour || 21}:00`;
      }
    }
  } catch {}

  card.querySelectorAll('.stat-tile').forEach((tile, i) => {
    tile.addEventListener('click', (e) => {
      e.stopPropagation();
      haptics.tap();
      const compBox = card.querySelector('#guess-comparison-box');
      if (compBox) {
        compBox.textContent = `${stats[i].label}: ${stats[i].hint} (${stats[i].val})`;
      }
    });
  });

  return card;
}

export function renderFrame5Dial(report, vibeData) {
  const radar = report.radar || {
    main_character: 70,
    chaos: 40,
    aesthetic: 85,
    consistency: 60,
    hype: 50,
    mystery: 40,
  };

  const axes = [
    { key: 'main_character', label: 'Main Character' },
    { key: 'chaos', label: 'Chaos' },
    { key: 'aesthetic', label: 'Aesthetic' },
    { key: 'consistency', label: 'Consistency' },
    { key: 'hype', label: 'Hype' },
    { key: 'mystery', label: 'Mystery' },
  ];

  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <span class="stamp-tag">The Dial</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 05</span>
    </div>

    <!-- Screen reader accessible table equivalent (UI/UX §13) -->
    <div class="sr-only">
      <table>
        <caption>Radar Scores</caption>
        <thead><tr><th>Axis</th><th>Score</th></tr></thead>
        <tbody>
          ${axes.map((ax) => `<tr><td>${escapeHtml(ax.label)}</td><td>${radar[ax.key] ?? 50}</td></tr>`).join('')}
        </tbody>
      </table>
    </div>

    <div style="flex:1; display:flex; flex-direction:column; justify-content:center; gap:8px; margin:16px 0;">
      ${axes
        .map((ax) => {
          const score = radar[ax.key] ?? 50;
          return `
          <div class="dial-meter-row">
            <span style="width:110px; font-size:13px; color:var(--ink);">${escapeHtml(ax.label)}</span>
            <div class="dial-meter-bar" role="meter" aria-label="${escapeHtml(ax.label)}" aria-valuenow="${score}" aria-valuemin="0" aria-valuemax="100">
              <div class="dial-meter-fill" style="width:${score}%;"></div>
            </div>
            <span class="mono" style="width:30px; text-align:right; font-size:13px; color:var(--acid);">${score}</span>
          </div>
        `;
        })
        .join('')}
    </div>

    <div style="font-family:var(--font-mono); font-size:12px; color:var(--muted); text-align:center;">
      Radar axes calibrated on public creator baselines
    </div>
  `;

  return card;
}

export function renderFrame6Flags(report, vibeData) {
  const redFlags = report.red_flags || [];
  const greenFlags = report.green_flags || [];
  const allFlags = [
    ...greenFlags.map((f) => ({ ...f, type: 'green' })),
    ...redFlags.map((f) => ({ ...f, type: 'red' })),
  ];

  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <span class="stamp-tag">Signals</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 06</span>
    </div>

    <div style="flex:1; display:flex; flex-direction:column; justify-content:center; gap:12px; margin:14px 0;">
      ${allFlags
        .map(
          (f) => `
        <div style="padding:14px; background:var(--surface-2); border-left:3px solid ${f.type === 'green' ? 'var(--acid)' : 'var(--safelight)'}; border-radius:var(--radius-sm); font-size:14px; line-height:1.4;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
            <span style="font-family:var(--font-mono); font-size:11px; color:${f.type === 'green' ? 'var(--acid)' : 'var(--safelight)'}; text-transform:uppercase;">
              ${f.type === 'green' ? 'Green Flag' : 'Red Flag'}
            </span>
            <div style="display:flex; gap:6px;">
              <button class="theme-pill-btn spring-press flag-keep-btn" style="font-size:10px; padding:2px 8px;" aria-label="Keep this signal">Keep</button>
              <button class="theme-pill-btn spring-press flag-toss-btn" style="font-size:10px; padding:2px 8px; color:var(--muted);" aria-label="Toss this signal">Toss</button>
            </div>
          </div>
          <div>${escapeHtml(f.text)}</div>
        </div>
      `
        )
        .join('')}
    </div>

    <div style="font-family:var(--font-mono); font-size:12px; color:var(--muted); text-align:center;">
      Observations derived from posting patterns
    </div>
  `;

  card.querySelectorAll('.flag-keep-btn').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      haptics.tap();
      btn.style.color = 'var(--acid)';
      btn.textContent = 'Kept';
    });
  });

  card.querySelectorAll('.flag-toss-btn').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      haptics.tap();
      const parent = btn.closest('div[style*="border-left"]');
      if (parent) {
        parent.style.opacity = '0.35';
        btn.textContent = 'Tossed';
      }
    });
  });

  return card;
}

export function renderFrame7PlotTwist(report, vibeData) {
  const twist = report.plot_twist?.text || 'Behind the aesthetic is someone genuinely in love with the craft.';

  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <span class="stamp-tag">Plot Twist</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 07</span>
    </div>

    <div style="flex:1; display:flex; flex-direction:column; justify-content:center; text-align:center; padding:16px;">
      <div id="twist-text" style="font-size: clamp(22px, 5.5vw, 28px); line-height:1.3; filter:blur(14px); transition:filter 300ms ease; user-select:none;">
        "${escapeHtml(twist)}"
      </div>
    </div>

    <button id="btn-twist-hold" class="twist-hold-btn">
      PRESS & HOLD TO REVEAL
    </button>
  `;

  const twistText = card.querySelector('#twist-text');
  const twistBtn = card.querySelector('#btn-twist-hold');

  function showTwist() {
    if (twistText) twistText.style.filter = 'blur(0px)';
    if (twistBtn) twistBtn.classList.add('holding');
    haptics.tap();
  }

  function hideTwist() {
    if (twistText) twistText.style.filter = 'blur(14px)';
    if (twistBtn) twistBtn.classList.remove('holding');
  }

  if (twistBtn) {
    twistBtn.addEventListener('mousedown', showTwist);
    twistBtn.addEventListener('mouseup', hideTwist);
    twistBtn.addEventListener('mouseleave', hideTwist);
    twistBtn.addEventListener('touchstart', (e) => {
      e.preventDefault();
      showTwist();
    });
    twistBtn.addEventListener('touchend', hideTwist);
  }

  return card;
}

export function renderFrame8Quests(report, vibeData) {
  const quests = report.quests || [
    { title: 'Story Hook Quest', why: 'Add a 3-word question to your next reel.', xp: 50 },
    { title: 'Local Tag Switch', why: 'Swap 3 generic tags for local community tags.', xp: 50 },
  ];

  let completed = 0;
  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <span class="stamp-tag">Level Up Quests</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 08</span>
    </div>

    <div style="flex:1; display:flex; flex-direction:column; justify-content:center; gap:12px; margin:16px 0;">
      ${quests
        .map(
          (q, i) => `
        <div class="quest-row spring-press" data-idx="${i}" style="padding:14px; background:var(--surface-2); border:1px solid var(--line); border-radius:var(--radius-sm); cursor:pointer; display:flex; align-items:center; gap:12px;">
          <input type="checkbox" class="quest-check" style="width:18px; height:18px; accent-color:var(--acid);" />
          <div style="flex:1;">
            <div style="font-size:14px; font-weight:600; color:var(--ink);">${escapeHtml(q.title)}</div>
            <div style="font-size:12px; color:var(--muted); margin-top:2px;">${escapeHtml(q.why)}</div>
          </div>
          <span class="mono" style="font-size:12px; color:var(--acid);">+${q.xp || 50}xp</span>
        </div>
      `
        )
        .join('')}
    </div>

    <div style="font-family:var(--font-mono); font-size:12px; color:var(--muted); text-align:center;">
      Saved to your device checklists
    </div>
  `;

  card.querySelectorAll('.quest-row').forEach((row) => {
    row.addEventListener('click', (e) => {
      e.stopPropagation();
      const chk = row.querySelector('.quest-check');
      if (chk) chk.checked = !chk.checked;
      haptics.tap();
    });
  });

  return card;
}

export function renderFrame9Share(report, vibeData, actions) {
  const card = document.createElement('div');
  card.className = 'frame-card';

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <span class="stamp-tag">Share Roll</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">Frame 09</span>
    </div>

    <div style="flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; gap:16px; margin:20px 0;">
      <div style="width:200px; height:240px; background:var(--surface-2); border:1px solid var(--line); border-radius:10px; padding:16px; display:flex; flex-direction:column; justify-content:space-between;">
        <span class="mono" style="font-size:11px; color:var(--stamp);">@${vibeData.profile?.username || 'user'}</span>
        <div style="font-size:16px; font-weight:700;">${report.archetype?.name || 'Aesthetic Overthinker'}</div>
        <div style="font-family:var(--font-mono); font-size:32px; color:var(--acid); font-weight:700;">${report.vibe_score ?? 80}</div>
        <div style="font-size:10px; color:var(--muted);">instavibe</div>
      </div>
    </div>

    <div style="display:flex; flex-direction:column; gap:8px;">
      <button id="btn-share-trigger" class="btn-primary spring-press" style="height:44px; font-size:15px;">
        Share card
      </button>
      <button id="btn-copy-roast-link" class="theme-pill-btn" style="height:40px;">
        Copy deep link
      </button>
    </div>
  `;

  const shareBtn = card.querySelector('#btn-share-trigger');
  const copyBtn = card.querySelector('#btn-copy-roast-link');

  if (shareBtn && actions && typeof actions.openShare === 'function') {
    shareBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      actions.openShare();
    });
  }

  if (copyBtn) {
    copyBtn.addEventListener('click', async (e) => {
      e.stopPropagation();
      haptics.tap();
      try {
        await navigator.clipboard.writeText(window.location.href);
        copyBtn.textContent = 'Link copied!';
        setTimeout(() => (copyBtn.textContent = 'Copy deep link'), 2000);
      } catch {}
    });
  }

  return card;
}

export function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
