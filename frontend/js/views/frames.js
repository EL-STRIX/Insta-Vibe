// InstaVibe — The Nine Frames Renderers — UI/UX v2.1 §9.1 (Unslopped)

import { getAuraGradient } from '../aura.js';
import { haptics } from '../a11y.js';
import { settingsManager } from '../settings.js';

function cleanSlideCopy(s, username, fixLeadHandle = false) {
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
}

export function renderFrame1Aura(report, vibeData, actions) {
  const archetype = report.archetype || {
    name: 'The Curated Storyteller',
    tagline: 'Curated visuals, authentic cadence.',
    alt_taglines: [],
    key: 'curator',
  };
  const profileType = report.profile_type?.label || 'Creator';
  const vibeScore = report.vibe_score ?? 60;
  const username = vibeData.profile?.username || 'user';
  const fullName = vibeData.profile?.full_name || '';
  const isVerified = Boolean(vibeData.profile?.is_verified);
  const facts = vibeData.facts || {};
  const fmtNum = (n) => (typeof n === 'number' && !Number.isNaN(n) ? n.toLocaleString() : '—');

  const taglines = [archetype.tagline, ...(archetype.alt_taglines || [])].filter(Boolean);
  let taglineIdx = 0;

  const avatarUrl = vibeData.profile?.avatar_url;
  const fallbackInitial = (username[0] || 'I').toUpperCase();
  const avatarHtml = avatarUrl
    ? `<img src="${avatarUrl}" alt="${escapeHtml(username)}" style="width:100%; height:100%; border-radius:50%; object-fit:cover;" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
       <div class="dossier-avatar-inner" style="display:none; font-size:32px; font-weight:600;">${fallbackInitial}</div>`
    : `<div class="dossier-avatar-inner" style="font-size:32px; font-weight:600;">${fallbackInitial}</div>`;

  const tldrText = cleanSlideCopy(report.tldr || 'Grid analyzed.', username, true);

  const card = document.createElement('div');
  card.className = 'frame-card';
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

  card.innerHTML = `
    <!-- Top Header -->
    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
      <span class="dossier-type-pill">
        <span class="dossier-dot dossier-dot-green"></span>
        ${escapeHtml(profileType)}
      </span>
      <span class="mono" style="font-size:11px; color:var(--muted);">01 · Aura</span>
    </div>

    <!-- Center Avatar, Identity & Vibe Score -->
    <div style="display:flex; flex-direction:column; align-items:center; text-align:center; margin:14px 0; gap:12px;">
      <div style="width:88px; height:88px; border-radius:50%; padding:2px; border:1px solid var(--line); background:var(--surface-2); display:flex; align-items:center; justify-content:center;">
        ${avatarHtml}
      </div>

      <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap; justify-content:center; font-size:12px; color:var(--muted);">
        <span class="mono">@${escapeHtml(username)}</span>
        ${isVerified ? '<span style="color:var(--run);" title="Verified">✓</span>' : ''}
        ${fullName ? `<span>· ${escapeHtml(fullName)}</span>` : ''}
      </div>

      <h2 style="font-family:var(--font-display); font-size:clamp(24px, 5vw, 30px); font-weight:600; line-height:1.15; letter-spacing:-0.025em; color:var(--ink);">
        ${escapeHtml(archetype.name)}
      </h2>

      <!-- Tagline (Tap to cycle variants if available) -->
      <div id="tagline-box" class="spring-press" style="font-size:14px; color:var(--muted-light); line-height:1.45; padding:2px 8px; cursor:${taglines.length > 1 ? 'pointer' : 'default'};" ${taglines.length > 1 ? 'tabindex="0" role="button" aria-label="Tap to view alternate tagline"' : ''}>
        ${escapeHtml(archetype.tagline)}
      </div>

      <!-- Quiet Profile Counts -->
      <div style="display:flex; gap:14px; font-family:var(--font-mono); font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums;">
        <span><strong style="color:var(--ink); font-weight:500;">${fmtNum(facts.follower_count)}</strong> followers</span>
        <span><strong style="color:var(--ink); font-weight:500;">${fmtNum(facts.following_count)}</strong> following</span>
        <span><strong style="color:var(--ink); font-weight:500;">${fmtNum(facts.total_posts ?? vibeData?.collection?.posts_collected)}</strong> posts</span>
      </div>

      <!-- Clean Vibe Score Readout -->
      <div class="dossier-score-badge" style="width:100%; max-width:200px; padding:12px 18px;">
        <span style="font-family:var(--font-mono); font-size:11px; color:var(--muted);">Vibe score</span>
        <span style="font-family:var(--font-mono); font-size:36px; font-weight:600; color:var(--acid); line-height:1.05; margin:2px 0; font-variant-numeric:tabular-nums;">${vibeScore}</span>
        <div style="width:100%; height:4px; background:var(--surface); border-radius:999px; overflow:hidden; margin-top:4px;">
          <div style="width:${Math.max(4, Math.min(100, vibeScore))}%; height:100%; background:var(--acid); border-radius:999px;"></div>
        </div>
        <span style="font-family:var(--font-mono); font-size:11px; color:var(--muted); margin-top:4px;">out of 100</span>
      </div>
    </div>

    <!-- Vibe Check Summary -->
    <div style="padding-top:14px; border-top:1px solid var(--line); display:flex; flex-direction:column; gap:4px;">
      <span class="dossier-section-label">Vibe check</span>
      <p style="margin:0; font-size:14px; line-height:1.55; color:var(--ink);">
        ${escapeHtml(tldrText)}
      </p>
    </div>
  `;

  const taglineBox = card.querySelector('#tagline-box');
  if (taglineBox && taglines.length > 1) {
    taglineBox.addEventListener('click', (e) => {
      e.stopPropagation();
      haptics.tap();
      taglineIdx = (taglineIdx + 1) % taglines.length;
      taglineBox.textContent = taglines[taglineIdx];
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
  const username = vibeData.profile?.username || 'user';
  const activeTone = (vibeData?.tone_applied || 'medium').toLowerCase();
  const toneLabel =
    activeTone === 'wholesome' ? 'Soft tone' : activeTone === 'unhinged' ? 'Unhinged tone' : 'Medium tone';

  const card = document.createElement('div');
  card.className = 'frame-card';
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; gap:8px;">
      <span style="font-family:var(--font-display); font-size:16px; font-weight:600; color:var(--ink);">The roast</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">${toneLabel} · 02</span>
    </div>

    <div class="dossier-roast-list" style="flex:1;">
      ${
        roasts.length > 0
          ? roasts
              .slice(0, 3)
              .map(
                (r, idx) => `
            <div class="dossier-roast-item">
              <span class="dossier-roast-idx">0${idx + 1}</span>
              <span>${escapeHtml(cleanSlideCopy(typeof r === 'string' ? r : r?.text || '', username))}</span>
            </div>
          `
              )
              .join('')
          : '<div style="color:var(--muted); font-size:13px;">No roast lines available.</div>'
      }
    </div>

    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:12px; padding-top:10px; border-top:1px solid var(--line);">
      <span class="mono" style="font-size:11px; color:var(--muted);">@${escapeHtml(username)}</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">3 roast lines</span>
    </div>
    <div class="scratch-overlay revealed" style="display:none;" aria-hidden="true"></div>
    <button id="btn-reveal-all" style="display:none;" aria-hidden="true"></button>
  `;

  return card;
}

export function renderFrame3TheFullTea(report, vibeData, actions) {
  const username = vibeData.profile?.username || 'user';
  const story = report.profile_story || [];
  const fullStory = cleanSlideCopy(report.full_summary || '', username, true);
  const nicheLabel = report?.profile_type?.niche || report?.profile_type?.nische || '';
  const fixChip = (c) =>
    String(c)
      .trim()
      .replace(/\bfashio\b/gi, 'fashion')
      .replace(/\bcinemtic\b/gi, 'cinematic');
  const rawChips = [
    ...(Array.isArray(report?.profile_type?.secondary) ? report.profile_type.secondary : []),
    ...story.flatMap((s) => s.chips || []),
  ];
  const chips = [...new Set(rawChips.map(fixChip).filter(Boolean))].slice(0, 4);

  const card = document.createElement('div');
  card.className = 'frame-card';
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

  const bodyText =
    fullStory ||
    (story[0] ? cleanSlideCopy(story[0].text || '', username, true) : 'No story summary available.');

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:12px;">
      <span style="font-family:var(--font-display); font-size:16px; font-weight:600; color:var(--ink);">The full story</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">@${escapeHtml(username)} · 03</span>
    </div>

    <div style="flex:1; display:flex; flex-direction:column; justify-content:center; gap:14px;">
      ${
        nicheLabel
          ? `<div class="dossier-type-pill" style="width:fit-content;">
               <span class="dossier-dot dossier-dot-green"></span>
               ${escapeHtml(nicheLabel)}
             </div>`
          : ''
      }
      <p style="margin:0; font-size:14.5px; color:var(--ink); line-height:1.7; overflow-wrap:anywhere; word-break:break-word;">
        ${escapeHtml(bodyText)}
      </p>
      ${
        chips.length > 0
          ? `<div style="display:flex; gap:6px; flex-wrap:wrap;">
               ${chips
                 .map(
                   (c) =>
                     `<span style="font-size:11.5px; padding:4px 10px; border-radius:8px; background:var(--surface-2); border:1px solid var(--line); color:var(--muted-light);">${escapeHtml(c)}</span>`
                 )
                 .join('')}
             </div>`
          : ''
      }
    </div>

    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:12px; padding-top:10px; border-top:1px solid var(--line);">
      <span class="mono" style="font-size:11px; color:var(--muted);">Profile narrative</span>
      <button id="btn-open-full-summary" class="theme-pill-btn spring-press" style="padding:4px 12px; font-size:12px; color:var(--acid);">
        Deep dive →
      </button>
    </div>
  `;

  const fullBtn = card.querySelector('#btn-open-full-summary');
  if (fullBtn) {
    fullBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      haptics.tap();
      if (actions && typeof actions.openFullSummary === 'function') {
        actions.openFullSummary();
      }
    });
  }

  return card;
}

export function renderFrame4ContactSheet(report, vibeData) {
  const facts = vibeData.facts || {};
  const radar = report?.radar || {
    main_character: 50,
    aesthetic: 50,
    consistency: 50,
    chaos: 50,
    hype: 50,
    mystery: 50,
  };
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

  const gapDays =
    typeof facts.gap_median_days === 'number' && !Number.isNaN(facts.gap_median_days)
      ? Math.round(facts.gap_median_days)
      : null;
  const dropPaceVal =
    gapDays === null
      ? 'Irregular drops'
      : gapDays >= 21
        ? `Rare eclipse (~${gapDays}d)`
        : gapDays >= 7
          ? `Slow burn (~${gapDays}d)`
          : gapDays >= 2
            ? `Steady drip (~${gapDays}d)`
            : 'Daily dropper';

  const capLen = facts.avg_caption_len ?? 0;
  const captionStyleVal =
    capLen <= 5
      ? 'No-caption purist'
      : capLen < 30
        ? 'Cryptic one-liner'
        : capLen < 110
          ? 'Short & punchy'
          : 'Storyteller essays';

  const avgTags = facts.hashtags_per_post ?? 0;
  const tagEnergyVal =
    avgTags <= 0.2
      ? 'No-tag purist'
      : avgTags <= 4
        ? 'Lowkey & minimal'
        : avgTags <= 10
          ? 'Balanced discovery'
          : 'Tag maxxing';

  const emojiRate = facts.emoji_per_caption ?? 0;
  const emojiEnergyVal =
    emojiRate <= 0.1
      ? 'Text-only purist'
      : emojiRate < 1.0
        ? 'Subtle accents'
        : emojiRate < 2.5
          ? 'Expressive mood'
          : 'Emoji fluent';

  const locShare = facts.location_share ?? 0;
  const locationVibeVal =
    locShare <= 0.01 ? 'Off the grid' : locShare < 0.35 ? 'Selective spots' : 'Map pin dropper';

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

  const dnaTiles = [
    { label: 'Top aura', val: topAuraVal },
    { label: 'Drop pace', val: dropPaceVal },
    { label: 'Caption style', val: captionStyleVal },
    { label: 'Tag energy', val: tagEnergyVal },
    { label: 'Emoji energy', val: emojiEnergyVal },
    { label: 'Location vibe', val: locationVibeVal },
  ];

  const card = document.createElement('div');
  card.className = 'frame-card';
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:12px;">
      <span style="font-family:var(--font-display); font-size:16px; font-weight:600; color:var(--ink);">Vibe DNA</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">${escapeHtml(nicheLabel || 'Feed signature')} · 04</span>
    </div>

    ${
      vibeChips.length > 0
        ? `<div style="display:flex; flex-wrap:wrap; gap:6px; margin-bottom:12px;">
            ${vibeChips
              .map(
                (chip) =>
                  `<span style="font-size:11.5px; padding:4px 10px; border-radius:8px; background:var(--surface-2); border:1px solid var(--line); color:var(--muted-light);">${escapeHtml(chip)}</span>`
              )
              .join('')}
          </div>`
        : ''
    }

    <div class="stat-tile-grid" style="flex:1; gap:10px; margin-top:0;">
      ${dnaTiles
        .map(
          (t) => `
        <div class="stat-tile" style="padding:12px 14px; border-radius:12px; cursor:default;">
          <div class="dossier-stat-label">${escapeHtml(t.label)}</div>
          <div class="dossier-stat-value">${escapeHtml(t.val)}</div>
        </div>
      `
        )
        .join('')}
    </div>
  `;

  return card;
}

export function renderFrame5Dial(report, vibeData) {
  const radar = report.radar || {
    main_character: 50,
    aesthetic: 50,
    consistency: 50,
    chaos: 50,
    hype: 50,
    mystery: 50,
  };
  const radarAxes = [
    { key: 'main_character', label: 'Main character' },
    { key: 'aesthetic', label: 'Aesthetic' },
    { key: 'consistency', label: 'Consistency' },
    { key: 'chaos', label: 'Chaos' },
    { key: 'hype', label: 'Hype' },
    { key: 'mystery', label: 'Mystery' },
  ];

  const cx = 140;
  const cy = 115;
  const maxR = 72;
  const labelR = 92;
  const nAxes = radarAxes.length;
  const getPt = (idx, r) => {
    const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / nAxes;
    return [cx + r * Math.cos(angle), cy + r * Math.sin(angle)];
  };
  const ringsSvg = [0.25, 0.5, 0.75, 1.0]
    .map((lvl) => {
      const pts = radarAxes.map((_, i) => getPt(i, maxR * lvl).map((v) => v.toFixed(1)).join(',')).join(' ');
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
    <svg viewBox="0 0 280 230" style="width:100%; max-width:268px; height:auto; overflow:visible;" aria-label="Aura radar chart">
      ${ringsSvg}
      ${spokesSvg}
      <polygon points="${polyPts}" fill="var(--acid)" fill-opacity="0.14" stroke="var(--acid)" stroke-width="1.75" stroke-linejoin="round" />
      ${dotsSvg}
      ${labelsSvg}
    </svg>
  `;

  const card = document.createElement('div');
  card.className = 'frame-card';
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

  card.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; gap:8px;">
      <span style="font-family:var(--font-display); font-size:16px; font-weight:600; color:var(--ink);">Aura radar</span>
      <span class="mono" style="font-size:11px; color:var(--muted);">6 dimensions · 03</span>
    </div>

    <!-- Screen reader accessible table equivalent (UI/UX §13) -->
    <div class="sr-only">
      <table>
        <caption>Radar Scores</caption>
        <thead><tr><th>Axis</th><th>Score</th></tr></thead>
        <tbody>
          ${radarAxes.map((ax) => `<tr><td>${escapeHtml(ax.label)}</td><td>${Math.round(radar[ax.key] ?? 50)}</td></tr>`).join('')}
        </tbody>
      </table>
    </div>

    <div class="dossier-radar-wrap" style="flex:1; justify-content:center;">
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
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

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
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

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
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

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
  if (settingsManager.isReducedMotion()) {
    card.dataset.reducedMotion = 'true';
  }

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
