// InstaVibe — Client-Side Share Cards (1080x1920 Portrait Story & 1080x1080 Square Post)

import { Sheet } from './components/sheet.js';
import { showToast } from './components/toast.js';
import { copyToClipboard } from './copy.js';
import { sound, haptics } from './a11y.js';

function cleanShareCopy(s, username, fixLeadHandle = false) {
  if (!s) return '';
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

function cleanTagline(s) {
  return String(s || '')
    .replace(/\b(?:in a |with |over )?\d[\d,]*[- ]?(?:post|posts|follower|followers|following|slide|slides)\b/gi, '')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

export function createShareSheet(vibeData, report) {
  const username = vibeData?.profile?.username || 'user';
  let currentFormat = 'story'; // 'story' (1080x1920) or 'post' (1080x1080)
  let showPhoto = false;
  let showHandle = true;
  let selectedRoastIdx = 0;
  let cardTheme = document.documentElement.getAttribute('data-theme') === 'paper' ? 'paper' : 'dark';

  const rawRoasts = Array.isArray(report?.roast_lines) ? report.roast_lines : [];
  const roastCandidates = rawRoasts
    .slice(0, 3)
    .map((r) => cleanShareCopy(typeof r === 'string' ? r : r?.text || '', username, false))
    .filter(Boolean);
  if (roastCandidates.length === 0) {
    roastCandidates.push(cleanShareCopy(report?.tldr || '', username, true) || 'Vibe analyzed.');
  }

  return new Sheet('share', 'Share card', (container) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        <!-- Format Selector & Privacy Toggles -->
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
          <div style="display:inline-flex; gap:2px; background:var(--surface-2); padding:3px; border-radius:10px; border:1px solid var(--line);">
            <button id="fmt-story" class="theme-pill-btn" style="padding:5px 12px; font-size:12px; border:none; border-radius:7px; background:var(--surface); color:var(--ink); font-weight:500;">Story (9:16)</button>
            <button id="fmt-post" class="theme-pill-btn" style="padding:5px 12px; font-size:12px; border:none; border-radius:7px; background:transparent; color:var(--muted); font-weight:500;">Post (1:1)</button>
          </div>

          <div style="display:inline-flex; gap:2px; background:var(--surface-2); padding:3px; border-radius:10px; border:1px solid var(--line);">
            <button id="card-theme-dark" class="theme-pill-btn" style="padding:5px 10px; font-size:11px; border:none; border-radius:7px; background:${cardTheme === 'dark' ? 'var(--surface)' : 'transparent'}; color:${cardTheme === 'dark' ? 'var(--ink)' : 'var(--muted)'}; font-weight:500;">Darkroom</button>
            <button id="card-theme-paper" class="theme-pill-btn" style="padding:5px 10px; font-size:11px; border:none; border-radius:7px; background:${cardTheme === 'paper' ? 'var(--surface)' : 'transparent'}; color:${cardTheme === 'paper' ? 'var(--ink)' : 'var(--muted)'}; font-weight:500;">Paper</button>
          </div>

          <div style="display:flex; gap:12px; font-size:12px; color:var(--muted);">
            <label style="display:flex; align-items:center; gap:5px; cursor:pointer;">
              <input type="checkbox" id="toggle-photo" ${showPhoto ? 'checked' : ''} style="accent-color:var(--acid);" />
              Photo
            </label>
            <label style="display:flex; align-items:center; gap:5px; cursor:pointer;">
              <input type="checkbox" id="toggle-handle" ${showHandle ? 'checked' : ''} style="accent-color:var(--acid);" />
              @handle
            </label>
          </div>
        </div>

        ${
          roastCandidates.length > 1
            ? `
          <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;">
            <span class="mono" style="font-size:11px; color:var(--muted);">Featured roast</span>
            <div id="roast-picker-group" style="display:inline-flex; gap:4px; background:var(--surface-2); padding:3px; border-radius:10px; border:1px solid var(--line);">
              ${roastCandidates
                .map(
                  (_, idx) => `
                <button class="roast-pick-btn theme-pill-btn" data-roast-idx="${idx}" style="padding:4px 10px; font-size:11px; border:none; border-radius:7px; background:${idx === 0 ? 'var(--surface)' : 'transparent'}; color:${idx === 0 ? 'var(--ink)' : 'var(--muted)'}; font-weight:500;">
                  0${idx + 1}
                </button>
              `
                )
                .join('')}
            </div>
          </div>
        `
            : ''
        }

        <!-- Card Canvas Preview Slot -->
        <div style="display:flex; justify-content:center; align-items:center; background:var(--surface-2); border-radius:14px; padding:12px; border:1px solid var(--line); min-height:260px; max-height:46vh;">
          <canvas id="share-canvas" style="max-height:42vh; max-width:100%; border-radius:10px; object-fit:contain;"></canvas>
        </div>

        <!-- Actions -->
        <div style="display:flex; flex-direction:column; gap:8px;">
          <div style="display:flex; gap:8px;">
            <button id="btn-save-image" class="theme-pill-btn spring-press" style="flex:1; height:42px; font-size:14px; font-weight:500; background:var(--accent); color:var(--accent-ink); border-color:var(--accent);">Save image</button>
            <button id="btn-web-share" class="theme-pill-btn spring-press" style="flex:1; height:42px; font-size:14px; border:1px solid var(--line);">Share</button>
          </div>
          <button id="btn-copy-friend-link" class="theme-pill-btn spring-press" style="height:38px; font-size:12px; color:var(--muted);">
            Copy link
          </button>
        </div>
      </div>
    `;

    const canvas = container.querySelector('#share-canvas');
    const fmtStoryBtn = container.querySelector('#fmt-story');
    const fmtPostBtn = container.querySelector('#fmt-post');
    const cardThemeDarkBtn = container.querySelector('#card-theme-dark');
    const cardThemePaperBtn = container.querySelector('#card-theme-paper');
    const roastPickBtns = container.querySelectorAll('.roast-pick-btn');
    const togglePhoto = container.querySelector('#toggle-photo');
    const toggleHandle = container.querySelector('#toggle-handle');
    const saveBtn = container.querySelector('#btn-save-image');
    const shareBtn = container.querySelector('#btn-web-share');
    const copyLinkBtn = container.querySelector('#btn-copy-friend-link');

    let avatarImg = null;
    const avatarPic = vibeData?.profile?.avatar_url || vibeData?.profile?.profile_pic_url;
    if (avatarPic) {
      avatarImg = new Image();
      avatarImg.crossOrigin = 'anonymous';
      avatarImg.onload = () => {
        if (showPhoto) renderCanvas();
      };
      avatarImg.src = avatarPic;
    }

    const facts = vibeData?.facts || {};
    const radar = report?.radar || {
      main_character: 50,
      aesthetic: 50,
      consistency: 50,
      chaos: 50,
      hype: 50,
      mystery: 50,
    };
    const radarAxes = [
      { key: 'main_character', label: 'Main char', fullLabel: 'Main character' },
      { key: 'aesthetic', label: 'Aesthetic', fullLabel: 'Aesthetic' },
      { key: 'consistency', label: 'Consistency', fullLabel: 'Consistency' },
      { key: 'chaos', label: 'Chaos', fullLabel: 'Chaos' },
      { key: 'hype', label: 'Hype', fullLabel: 'Hype' },
      { key: 'mystery', label: 'Mystery', fullLabel: 'Mystery' },
    ];
    const topAxis = radarAxes.reduce(
      (best, cur) => ((radar[cur.key] ?? 0) > (radar[best.key] ?? 0) ? cur : best),
      radarAxes[0]
    );

    const gapDays =
      typeof facts.gap_median_days === 'number' && !Number.isNaN(facts.gap_median_days)
        ? Math.round(facts.gap_median_days)
        : null;
    const dropPace =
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
    const captionStyle =
      capLen <= 5
        ? 'No-caption purist'
        : capLen < 30
          ? 'Cryptic one-liner'
          : capLen < 110
            ? 'Short & punchy'
            : 'Storyteller essays';
    const emojiRate = facts.emoji_per_caption ?? 0;
    const emojiEnergy =
      emojiRate <= 0.1
        ? 'Text-only'
        : emojiRate < 1.0
          ? 'Subtle accents'
          : emojiRate < 2.5
            ? 'Expressive mood'
            : 'Emoji fluent';

    let highlightQuote = roastCandidates[selectedRoastIdx] || 'Vibe analyzed.';

    const archetypeName = report?.archetype?.name || 'The Curated Storyteller';
    const archetypeTagline = cleanTagline(report?.archetype?.tagline || '');
    const profileType = report?.profile_type?.label || 'creator';
    const nicheLabel = report?.profile_type?.niche || report?.profile_type?.nische || 'Feed signature';
    const vibeScore = Math.round(report?.vibe_score ?? 60);

    function renderCanvas() {
      const isStory = currentFormat === 'story';
      const W = 1080;
      const H = isStory ? 1920 : 1080;
      canvas.width = W;
      canvas.height = H;

      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      // Obsidian Darkroom vs Editorial Paper tokens
      const C =
        cardTheme === 'paper'
          ? {
              bg: '#ECE7DC',
              surface: '#FAF8F3',
              surface2: '#F1EDE3',
              line: '#D8D1C3',
              ink: '#161618',
              muted: '#6E6A62',
              mutedLight: '#3B3832',
              acid: '#4C6B00',
              radarFill: 'rgba(76, 107, 0, 0.14)',
            }
          : {
              bg: '#0A0A0B',
              surface: '#141416',
              surface2: '#1C1C20',
              line: '#2A2A2E',
              ink: '#F4F1EA',
              muted: '#A09C94',
              mutedLight: '#D4D0C7',
              acid: '#D4FF3A',
              radarFill: 'rgba(212, 255, 58, 0.16)',
            };

      // 1. Matte darkroom backdrop + crisp editorial outer frame
      ctx.fillStyle = C.bg;
      ctx.fillRect(0, 0, W, H);

      const pad = 48;
      drawRoundRect(ctx, pad, pad, W - pad * 2, H - pad * 2, 36, C.surface, C.line, 2);

      // Inner content margins
      const innerX = pad + 48;
      const innerW = W - (pad + 48) * 2;
      let y = pad + 56;

      // 2. Top Header Strip: dot + creator type on left, @handle on right
      ctx.fillStyle = C.acid;
      ctx.beginPath();
      ctx.arc(innerX + 7, y - 6, 6, 0, Math.PI * 2);
      ctx.fill();

      ctx.textAlign = 'left';
      ctx.fillStyle = C.acid;
      ctx.font = '500 22px "DM Mono", ui-monospace, monospace';
      ctx.fillText(profileType, innerX + 24, y);

      if (showHandle) {
        ctx.textAlign = 'right';
        ctx.fillStyle = C.mutedLight;
        ctx.font = '500 24px "DM Mono", ui-monospace, monospace';
        ctx.fillText(`@${username}`, innerX + innerW, y);
      }

      y += 28;
      drawDivider(ctx, innerX, y, innerW, C.line);
      y += isStory ? 44 : 32;

      // 3. Hero Row: Optional Avatar + Archetype Title + Vibe Score Dial
      const scoreBoxW = 190;
      const scoreBoxH = isStory ? 168 : 148;
      const avatarSize = isStory ? 124 : 104;
      const hasAvatar = showPhoto && avatarImg && avatarImg.complete && avatarImg.naturalWidth > 0;

      let textX = innerX;
      let textMaxW = innerW - scoreBoxW - 28;
      if (hasAvatar) {
        const ax = innerX;
        const ay = y + 4;
        ctx.save();
        ctx.beginPath();
        ctx.arc(ax + avatarSize / 2, ay + avatarSize / 2, avatarSize / 2, 0, Math.PI * 2);
        ctx.closePath();
        ctx.clip();
        ctx.drawImage(avatarImg, ax, ay, avatarSize, avatarSize);
        ctx.restore();

        ctx.strokeStyle = C.line;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(ax + avatarSize / 2, ay + avatarSize / 2, avatarSize / 2, 0, Math.PI * 2);
        ctx.stroke();

        textX += avatarSize + 28;
        textMaxW -= avatarSize + 28;
      }

      // Archetype Title + Custom Tagline
      ctx.textAlign = 'left';
      ctx.fillStyle = C.ink;
      const titleFontSize = isStory ? 50 : 42;
      ctx.font = `600 ${titleFontSize}px "Inter Tight", system-ui, sans-serif`;
      const titleEndY = drawWrappedText(
        ctx,
        archetypeName,
        textX,
        y + (isStory ? 48 : 40),
        textMaxW,
        titleFontSize * 1.15,
        2
      );

      let subEndY = titleEndY;
      if (archetypeTagline) {
        ctx.fillStyle = C.mutedLight;
        ctx.font = `400 ${isStory ? 24 : 21}px "Inter Tight", system-ui, sans-serif`;
        subEndY = drawWrappedText(
          ctx,
          archetypeTagline,
          textX,
          titleEndY + (isStory ? 34 : 28),
          textMaxW,
          isStory ? 32 : 28,
          2
        );
      }

      // Vibe Score Dial Box (Right)
      const sx = innerX + innerW - scoreBoxW;
      const sy = y;
      drawRoundRect(ctx, sx, sy, scoreBoxW, scoreBoxH, 24, C.surface2, C.line, 1.5);

      ctx.textAlign = 'center';
      ctx.fillStyle = C.muted;
      ctx.font = '500 18px "DM Mono", ui-monospace, monospace';
      ctx.fillText('Vibe score', sx + scoreBoxW / 2, sy + 36);

      ctx.fillStyle = C.acid;
      ctx.font = `600 ${isStory ? 72 : 62}px "DM Mono", ui-monospace, monospace`;
      ctx.fillText(String(vibeScore), sx + scoreBoxW / 2, sy + (isStory ? 110 : 98));

      // Score progress bar
      const barW = scoreBoxW - 48;
      const barX = sx + 24;
      const barY = sy + (isStory ? 126 : 112);
      drawRoundRect(ctx, barX, barY, barW, 6, 3, C.surface, null, 0);
      drawRoundRect(
        ctx,
        barX,
        barY,
        Math.max(8, (barW * Math.max(4, Math.min(100, vibeScore))) / 100),
        6,
        3,
        C.acid,
        null,
        0
      );

      ctx.fillStyle = C.muted;
      ctx.font = '400 16px "DM Mono", ui-monospace, monospace';
      ctx.fillText('out of 100', sx + scoreBoxW / 2, sy + (isStory ? 152 : 136));

      y = Math.max(subEndY + 20, sy + scoreBoxH) + (isStory ? 36 : 26);

      if (isStory) {
        // =====================================================================
        // PORTRAIT STORY (1080x1920): Stacked Editorial Bento
        // =====================================================================
        // 4. Aura Radar Moment Card
        const radarCardH = 560;
        drawRoundRect(ctx, innerX, y, innerW, radarCardH, 28, C.surface2, C.line, 1.5);

        ctx.textAlign = 'left';
        ctx.fillStyle = C.ink;
        ctx.font = '600 26px "Inter Tight", system-ui, sans-serif';
        ctx.fillText('Aura radar', innerX + 32, y + 48);

        ctx.textAlign = 'right';
        ctx.fillStyle = C.muted;
        ctx.font = '400 20px "DM Mono", ui-monospace, monospace';
        ctx.fillText('6 dimensions', innerX + innerW - 32, y + 48);

        drawRadarChart(ctx, radar, radarAxes, innerX + innerW / 2, y + 258, 152, C);

        // 2x3 Compact Score Legend below radar
        const legY = y + 454;
        const colW = (innerW - 64) / 3;
        radarAxes.forEach((ax, i) => {
          const col = i % 3;
          const row = Math.floor(i / 3);
          const lx = innerX + 32 + col * colW;
          const ly = legY + row * 40;
          const val = Math.round(radar[ax.key] ?? 50);

          ctx.textAlign = 'left';
          ctx.fillStyle = C.mutedLight;
          ctx.font = '400 20px "Inter Tight", system-ui, sans-serif';
          ctx.fillText(ax.label, lx, ly);

          ctx.textAlign = 'right';
          ctx.fillStyle = val >= 70 ? C.acid : C.ink;
          ctx.font = '600 20px "DM Mono", ui-monospace, monospace';
          ctx.fillText(String(val), lx + colW - 24, ly);
        });

        y += radarCardH + 24;

        // 5. Vibe DNA 2x2 Signal Grid
        const dnaH = 260;
        drawRoundRect(ctx, innerX, y, innerW, dnaH, 28, C.surface2, C.line, 1.5);

        ctx.textAlign = 'left';
        ctx.fillStyle = C.ink;
        ctx.font = '600 26px "Inter Tight", system-ui, sans-serif';
        ctx.fillText('Vibe DNA', innerX + 32, y + 48);

        ctx.textAlign = 'right';
        ctx.fillStyle = C.muted;
        ctx.font = '400 18px "DM Mono", ui-monospace, monospace';
        ctx.fillText(nicheLabel.slice(0, 34), innerX + innerW - 32, y + 48);

        const dnaItems = [
          { label: 'Top aura', val: `${topAxis.fullLabel} · ${Math.round(radar[topAxis.key] ?? 50)}` },
          { label: 'Drop pace', val: dropPace },
          { label: 'Caption style', val: captionStyle },
          { label: 'Emoji energy', val: emojiEnergy },
        ];
        const tileW = (innerW - 64 - 16) / 2;
        const tileH = 78;
        dnaItems.forEach((item, idx) => {
          const cIdx = idx % 2;
          const rIdx = Math.floor(idx / 2);
          const tx = innerX + 32 + cIdx * (tileW + 16);
          const ty = y + 74 + rIdx * (tileH + 14);
          drawRoundRect(ctx, tx, ty, tileW, tileH, 16, C.surface, C.line, 1);
          ctx.textAlign = 'left';
          ctx.fillStyle = C.muted;
          ctx.font = '400 17px "Inter Tight", system-ui, sans-serif';
          ctx.fillText(item.label, tx + 18, ty + 28);
          ctx.fillStyle = C.ink;
          ctx.font = '500 22px "Inter Tight", system-ui, sans-serif';
          ctx.fillText(item.val, tx + 18, ty + 58);
        });

        y += dnaH + 24;

        // 6. Highlight Roast Card (fills remaining space cleanly above footer)
        const footerSpace = 110;
        const roastH = Math.max(220, H - pad - footerSpace - y);
        drawRoundRect(ctx, innerX, y, innerW, roastH, 28, C.surface2, C.line, 1.5);

        ctx.textAlign = 'left';
        ctx.fillStyle = C.ink;
        ctx.font = '600 26px "Inter Tight", system-ui, sans-serif';
        ctx.fillText('The highlight roast', innerX + 32, y + 48);

        ctx.textAlign = 'right';
        ctx.fillStyle = C.acid;
        ctx.font = '500 18px "DM Mono", ui-monospace, monospace';
        ctx.fillText('01', innerX + innerW - 32, y + 48);

        ctx.textAlign = 'left';
        ctx.fillStyle = C.ink;
        ctx.font = '400 30px "Inter Tight", system-ui, sans-serif';
        drawWrappedText(ctx, highlightQuote, innerX + 32, y + 108, innerW - 64, 42, 4);
      } else {
        // =====================================================================
        // SQUARE POST (1080x1080): Clean 2-Column Editorial Bento
        // =====================================================================
        const footerSpace = 92;
        const midH = H - pad - footerSpace - y;
        const gap = 24;
        const leftW = Math.round(innerW * 0.48);
        const rightW = innerW - leftW - gap;

        // Left Card: Aura Radar
        drawRoundRect(ctx, innerX, y, leftW, midH, 24, C.surface2, C.line, 1.5);
        ctx.textAlign = 'left';
        ctx.fillStyle = C.ink;
        ctx.font = '600 22px "Inter Tight", system-ui, sans-serif';
        ctx.fillText('Aura radar', innerX + 24, y + 40);

        drawRadarChart(ctx, radar, radarAxes, innerX + leftW / 2, y + midH * 0.56, 128, C);

        // Right Column Top: Vibe DNA (3 key traits)
        const dnaH = Math.round(midH * 0.50);
        const rx = innerX + leftW + gap;
        drawRoundRect(ctx, rx, y, rightW, dnaH, 24, C.surface2, C.line, 1.5);

        ctx.textAlign = 'left';
        ctx.fillStyle = C.ink;
        ctx.font = '600 22px "Inter Tight", system-ui, sans-serif';
        ctx.fillText('Vibe DNA', rx + 24, y + 40);

        const sqRows = [
          { k: 'Top aura', v: `${topAxis.label} · ${Math.round(radar[topAxis.key] ?? 50)}` },
          { k: 'Drop pace', v: dropPace },
          { k: 'Caption style', v: captionStyle },
        ];
        sqRows.forEach((row, idx) => {
          const ry = y + 84 + idx * 54;
          ctx.textAlign = 'left';
          ctx.fillStyle = C.muted;
          ctx.font = '400 18px "Inter Tight", system-ui, sans-serif';
          ctx.fillText(row.k, rx + 24, ry);

          ctx.textAlign = 'right';
          ctx.fillStyle = idx === 0 ? C.acid : C.ink;
          ctx.font = '500 19px "Inter Tight", system-ui, sans-serif';
          ctx.fillText(row.v, rx + rightW - 24, ry);

          if (idx < sqRows.length - 1) {
            drawDivider(ctx, rx + 24, ry + 18, rightW - 48, C.line);
          }
        });

        // Right Column Bottom: Highlight Roast
        const roastY = y + dnaH + 18;
        const roastH = midH - dnaH - 18;
        drawRoundRect(ctx, rx, roastY, rightW, roastH, 24, C.surface2, C.line, 1.5);

        ctx.textAlign = 'left';
        ctx.fillStyle = C.ink;
        ctx.font = '600 22px "Inter Tight", system-ui, sans-serif';
        ctx.fillText('The roast', rx + 24, roastY + 38);

        ctx.fillStyle = C.mutedLight;
        ctx.font = '400 22px "Inter Tight", system-ui, sans-serif';
        drawWrappedText(ctx, highlightQuote, rx + 24, roastY + 80, rightW - 48, 30, 4);
      }

      // 7. Bottom Footer Strip
      const footY = H - pad - 36;
      ctx.textAlign = 'left';
      ctx.fillStyle = C.ink;
      ctx.font = '600 20px "Inter Tight", system-ui, sans-serif';
      ctx.fillText('InstaVibe', innerX, footY);

      ctx.textAlign = 'right';
      ctx.fillStyle = C.muted;
      ctx.font = '400 18px "DM Mono", ui-monospace, monospace';
      ctx.fillText('by EL-STRIX', innerX + innerW, footY);
    }

    function updateFormat(fmt) {
      currentFormat = fmt;
      haptics.tap();
      sound.tick();
      if (fmt === 'story') {
        fmtStoryBtn.style.background = 'var(--surface)';
        fmtStoryBtn.style.color = 'var(--ink)';
        fmtPostBtn.style.background = 'transparent';
        fmtPostBtn.style.color = 'var(--muted)';
      } else {
        fmtPostBtn.style.background = 'var(--surface)';
        fmtPostBtn.style.color = 'var(--ink)';
        fmtStoryBtn.style.background = 'transparent';
        fmtStoryBtn.style.color = 'var(--muted)';
      }
      renderCanvas();
    }

    fmtStoryBtn.addEventListener('click', () => updateFormat('story'));
    fmtPostBtn.addEventListener('click', () => updateFormat('post'));

    function updateCardTheme(nextTheme) {
      cardTheme = nextTheme;
      haptics.tap();
      sound.tick();
      if (cardThemeDarkBtn && cardThemePaperBtn) {
        const isDark = nextTheme === 'dark';
        cardThemeDarkBtn.style.background = isDark ? 'var(--surface)' : 'transparent';
        cardThemeDarkBtn.style.color = isDark ? 'var(--ink)' : 'var(--muted)';
        cardThemePaperBtn.style.background = !isDark ? 'var(--surface)' : 'transparent';
        cardThemePaperBtn.style.color = !isDark ? 'var(--ink)' : 'var(--muted)';
      }
      renderCanvas();
    }

    cardThemeDarkBtn?.addEventListener('click', () => updateCardTheme('dark'));
    cardThemePaperBtn?.addEventListener('click', () => updateCardTheme('paper'));

    roastPickBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const idx = Number(btn.dataset.roastIdx || 0);
        selectedRoastIdx = idx;
        highlightQuote = roastCandidates[idx] || roastCandidates[0] || 'Vibe analyzed.';
        haptics.tap();
        sound.tick();
        roastPickBtns.forEach((b) => {
          const active = Number(b.dataset.roastIdx) === idx;
          b.style.background = active ? 'var(--surface)' : 'transparent';
          b.style.color = active ? 'var(--ink)' : 'var(--muted)';
        });
        renderCanvas();
      });
    });

    togglePhoto.addEventListener('change', (e) => {
      haptics.tap();
      showPhoto = e.target.checked;
      renderCanvas();
    });

    toggleHandle.addEventListener('change', (e) => {
      haptics.tap();
      showHandle = e.target.checked;
      renderCanvas();
    });

    saveBtn.addEventListener('click', () => {
      haptics.tap();
      try {
        const link = document.createElement('a');
        link.download = `instavibe-${username}-${currentFormat}.png`;
        link.href = canvas.toDataURL('image/png');
        link.click();
        showToast('Card saved');
      } catch {
        showToast('Failed to save image');
      }
    });

    const sharePageUrl = vibeData?.vibe_id
      ? `${window.location.origin}/share/${encodeURIComponent(vibeData.vibe_id)}`
      : `${window.location.origin}/#/?u=${encodeURIComponent(username)}`;

    shareBtn.addEventListener('click', async () => {
      haptics.tap();
      if (navigator.share) {
        try {
          canvas.toBlob(async (blob) => {
            if (!blob) return;
            const file = new File([blob], `instavibe-${username}-${currentFormat}.png`, { type: 'image/png' });
            if (navigator.canShare && navigator.canShare({ files: [file] })) {
              await navigator.share({
                title: `@${username} on InstaVibe`,
                text: `@${username}: ${archetypeName} (${vibeScore}/100)`,
                files: [file],
              });
              showToast('Shared');
            } else {
              await navigator.share({
                title: `@${username} on InstaVibe`,
                url: sharePageUrl,
              });
            }
          });
        } catch {
          // User cancelled share sheet
        }
      } else {
        saveBtn.click();
      }
    });

    copyLinkBtn.addEventListener('click', async () => {
      haptics.tap();
      const ok = await copyToClipboard(sharePageUrl);
      showToast(ok ? 'Link copied' : 'Could not copy link');
    });

    setTimeout(renderCanvas, 50);
  });
}

function drawRoundRect(ctx, x, y, w, h, r, fill, stroke, lineWidth = 1) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }
}

function drawDivider(ctx, x, y, w, color) {
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x + w, y);
  ctx.stroke();
}

function drawRadarChart(ctx, radar, axes, cx, cy, maxR, C) {
  const n = axes.length;
  const pt = (idx, r) => {
    const a = -Math.PI / 2 + (idx * 2 * Math.PI) / n;
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  };

  // Concentric rings
  [0.25, 0.5, 0.75, 1.0].forEach((lvl) => {
    ctx.beginPath();
    axes.forEach((_, i) => {
      const [px, py] = pt(i, maxR * lvl);
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    });
    ctx.closePath();
    ctx.strokeStyle = C.line;
    ctx.lineWidth = 1.25;
    ctx.stroke();
  });

  // Spokes & Axis labels
  axes.forEach((ax, i) => {
    const [sx, sy] = pt(i, maxR);
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(sx, sy);
    ctx.strokeStyle = C.line;
    ctx.lineWidth = 1.25;
    ctx.stroke();

    const [lx, ly] = pt(i, maxR + 28);
    ctx.textAlign = Math.abs(lx - cx) < 18 ? 'center' : lx > cx ? 'left' : 'right';
    ctx.fillStyle = C.muted;
    ctx.font = '500 17px "DM Mono", ui-monospace, monospace';
    ctx.fillText(ax.label, lx, ly + 6);
  });

  // Data polygon
  const pts = axes.map((ax, i) => {
    const val = Math.max(8, Math.min(100, Number(radar[ax.key] ?? 50)));
    return pt(i, (val / 100) * maxR);
  });

  ctx.beginPath();
  pts.forEach(([px, py], i) => {
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  });
  ctx.closePath();
  ctx.fillStyle = C.radarFill || 'rgba(212, 255, 58, 0.16)';
  ctx.fill();
  ctx.strokeStyle = C.acid;
  ctx.lineWidth = 3;
  ctx.stroke();

  // Vertex dots
  pts.forEach(([px, py]) => {
    ctx.beginPath();
    ctx.arc(px, py, 6, 0, Math.PI * 2);
    ctx.fillStyle = C.acid;
    ctx.fill();
    ctx.strokeStyle = C.surface2;
    ctx.lineWidth = 2.5;
    ctx.stroke();
  });
}

function drawWrappedText(ctx, text, x, y, maxWidth, lineHeight, maxLines = 4) {
  const words = String(text || '').split(/\s+/);
  let line = '';
  let lineIdx = 0;

  for (let n = 0; n < words.length; n++) {
    const testLine = line ? `${line} ${words[n]}` : words[n];
    if (ctx.measureText(testLine).width > maxWidth && line) {
      ctx.fillText(line, x, y);
      line = words[n];
      y += lineHeight;
      lineIdx++;
      if (lineIdx >= maxLines - 1) {
        // Fill remaining words into last line with ellipsis if needed
        const rest = words.slice(n).join(' ');
        let clipped = rest;
        while (ctx.measureText(`${clipped}...`).width > maxWidth && clipped.length > 4) {
          clipped = clipped.slice(0, -1).trimEnd();
        }
        ctx.fillText(clipped.length < rest.length ? `${clipped}...` : clipped, x, y);
        return y;
      }
    } else {
      line = testLine;
    }
  }
  if (line) {
    ctx.fillText(line, x, y);
  }
  return y;
}
