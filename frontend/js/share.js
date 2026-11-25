// InstaVibe — Client-Side Share Cards (1080x1920 Story & 1080x1080 Post) — UI/UX v2.1 §10.7, §14

import { Sheet } from './components/sheet.js';
import { showToast } from './components/toast.js';
import { AURA_MAP } from './aura.js';
import { copyToClipboard } from './copy.js';

export function createShareSheet(vibeData, report) {
  const username = vibeData?.profile?.username || 'user';
  let currentFormat = 'story'; // 'story' (1080x1920) or 'post' (1080x1080)
  let showPhoto = false; // Safe default: Show photo is OFF
  let showHandle = true; // Safe default: Show @handle is ON

  return new Sheet('share', 'Share Card', (container, sheet) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        <!-- Format Selector & Safe Defaults Toggles -->
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <!-- Format toggle -->
          <div style="display:flex; gap:4px; background:var(--surface-2); padding:3px; border-radius:9999px;">
            <button id="fmt-story" class="theme-pill-btn active" style="padding:4px 12px; font-size:12px; background:var(--surface); color:var(--ink);">Story (9:16)</button>
            <button id="fmt-post" class="theme-pill-btn" style="padding:4px 12px; font-size:12px; background:transparent; color:var(--muted);">Post (1:1)</button>
          </div>

          <!-- Safe default toggles -->
          <div style="display:flex; gap:10px; font-size:12px; color:var(--muted);">
            <label style="display:flex; align-items:center; gap:4px; cursor:pointer;">
              <input type="checkbox" id="toggle-photo" ${showPhoto ? 'checked' : ''} />
              Photo
            </label>
            <label style="display:flex; align-items:center; gap:4px; cursor:pointer;">
              <input type="checkbox" id="toggle-handle" ${showHandle ? 'checked' : ''} />
              @handle
            </label>
          </div>
        </div>

        <!-- Responsive Card Canvas Preview Slot -->
        <div style="display:flex; justify-content:center; align-items:center; background:var(--surface-2); border-radius:12px; padding:12px; border:1px solid var(--line); min-height:260px; max-height:46vh;">
          <canvas id="share-canvas" style="max-height:42vh; max-width:100%; border-radius:8px; box-shadow:0 10px 30px rgba(0,0,0,0.5); object-fit:contain;"></canvas>
        </div>

        <!-- Actions -->
        <div style="display:flex; flex-direction:column; gap:8px;">
          <div style="display:flex; gap:8px;">
            <button id="btn-save-image" class="btn-primary spring-press" style="flex:1; height:42px; font-size:14px;">Save image</button>
            <button id="btn-web-share" class="theme-pill-btn spring-press" style="flex:1; height:42px; font-size:14px; border:1px solid var(--line);">Share</button>
          </div>
          <button id="btn-copy-friend-link" class="theme-pill-btn spring-press" style="height:38px; font-size:12px; color:var(--muted);">
            Copy "Roast a friend" link
          </button>
        </div>
      </div>
    `;

    const canvas = container.querySelector('#share-canvas');
    const fmtStoryBtn = container.querySelector('#fmt-story');
    const fmtPostBtn = container.querySelector('#fmt-post');
    const togglePhoto = container.querySelector('#toggle-photo');
    const toggleHandle = container.querySelector('#toggle-handle');
    const saveBtn = container.querySelector('#btn-save-image');
    const shareBtn = container.querySelector('#btn-web-share');
    const copyLinkBtn = container.querySelector('#btn-copy-friend-link');

    // Profile photo cache image element if requested
    let avatarImg = null;
    const avatarPic = vibeData?.profile?.avatar_url || vibeData?.profile?.profile_pic_url;
    if (avatarPic) {
      avatarImg = new Image();
      avatarImg.crossOrigin = 'anonymous';
      avatarImg.src = avatarPic;
    }

    function renderCanvas() {
      const isStory = currentFormat === 'story';
      const width = 1080;
      const height = isStory ? 1920 : 1080;
      canvas.width = width;
      canvas.height = height;

      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      // 1. Darkroom background
      ctx.fillStyle = '#0b0b0e';
      ctx.fillRect(0, 0, width, height);

      // 2. Aura radial glow
      const archetypeKey = report?.archetype?.key || 'aesthetic_overthinker';
      const auraColors = AURA_MAP[archetypeKey]?.colors || ['#b8ff00', '#00f0ff', '#ff3b30'];
      
      const glowGrad = ctx.createRadialGradient(
        width / 2,
        height * 0.38,
        50,
        width / 2,
        height * 0.38,
        width * 0.55
      );
      glowGrad.addColorStop(0, hexToRgba(auraColors[0], 0.45));
      glowGrad.addColorStop(0.5, hexToRgba(auraColors[1] || auraColors[0], 0.22));
      glowGrad.addColorStop(1, 'rgba(11, 11, 14, 0)');

      ctx.fillStyle = glowGrad;
      ctx.fillRect(0, 0, width, height);

      // 3. Subtle Film Border & Darkroom Frame
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.08)';
      ctx.lineWidth = 4;
      ctx.strokeRect(40, 40, width - 80, height - 80);

      // 4. Handle (Top)
      let curY = isStory ? 180 : 130;
      if (showHandle) {
        ctx.fillStyle = 'rgba(255, 255, 255, 0.8)';
        ctx.font = '600 38px "DM Sans", sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(`@${username}`, width / 2, curY);
        curY += 50;
      }

      // 5. Profile Avatar (if toggled on and available)
      if (showPhoto && avatarImg && avatarImg.complete && avatarImg.naturalWidth > 0) {
        const avatarSize = 130;
        const ax = (width - avatarSize) / 2;
        const ay = curY;
        ctx.save();
        ctx.beginPath();
        ctx.arc(width / 2, ay + avatarSize / 2, avatarSize / 2, 0, Math.PI * 2);
        ctx.closePath();
        ctx.clip();
        ctx.drawImage(avatarImg, ax, ay, avatarSize, avatarSize);
        ctx.restore();

        // Avatar ring
        ctx.strokeStyle = auraColors[0];
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.arc(width / 2, ay + avatarSize / 2, avatarSize / 2, 0, Math.PI * 2);
        ctx.stroke();

        curY += avatarSize + 60;
      } else {
        curY += isStory ? 100 : 40;
      }

      // 6. Archetype Label & Name
      ctx.fillStyle = hexToRgba(auraColors[0], 0.9);
      ctx.font = '700 24px "Space Mono", monospace';
      ctx.textAlign = 'center';
      ctx.letterSpacing = '3px';
      ctx.fillText('ARCHETYPE', width / 2, curY);
      curY += 56;

      ctx.fillStyle = '#ffffff';
      ctx.font = '800 64px "Syne", sans-serif';
      ctx.letterSpacing = '0px';
      const archetypeName = (report?.archetype?.name || 'Aesthetic Overthinker').toUpperCase();
      ctx.fillText(archetypeName, width / 2, curY);
      curY += isStory ? 140 : 90;

      // 7. Vibe Score Dial Center
      ctx.fillStyle = auraColors[0];
      ctx.font = '800 130px "Space Mono", monospace';
      ctx.fillText(String(report?.vibe_score ?? 80), width / 2, curY);
      curY += 46;

      ctx.fillStyle = 'rgba(255, 255, 255, 0.5)';
      ctx.font = '500 26px "Space Mono", monospace';
      ctx.fillText('OVERALL VIBE SCORE', width / 2, curY);
      curY += isStory ? 130 : 80;

      // 8. Best Roast Line
      const bestRoast = report?.roast_lines?.[0] || report?.tldr || 'Too pure to roast.';
      ctx.fillStyle = '#ffffff';
      ctx.font = 'italic 500 36px "DM Sans", sans-serif';
      wrapText(ctx, `"${bestRoast}"`, width / 2, curY, width - 260, 50);

      // 9. Bottom Wordmark & Deep Link notice
      const bottomY = height - 100;
      ctx.fillStyle = 'rgba(255, 255, 255, 0.4)';
      ctx.font = '600 22px "Space Mono", monospace';
      ctx.letterSpacing = '2px';
      ctx.fillText('INSTAVIBE · THE DARKROOM VIBE CHECK', width / 2, bottomY);
    }

    function updateFormat(fmt) {
      currentFormat = fmt;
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

    // Listeners
    fmtStoryBtn.addEventListener('click', () => updateFormat('story'));
    fmtPostBtn.addEventListener('click', () => updateFormat('post'));

    togglePhoto.addEventListener('change', (e) => {
      showPhoto = e.target.checked;
      renderCanvas();
    });

    toggleHandle.addEventListener('change', (e) => {
      showHandle = e.target.checked;
      renderCanvas();
    });

    // Save image action
    saveBtn.addEventListener('click', () => {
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

    // Web Share action
    shareBtn.addEventListener('click', async () => {
      if (navigator.share) {
        try {
          canvas.toBlob(async (blob) => {
            if (!blob) return;
            const file = new File([blob], `instavibe-${username}.png`, { type: 'image/png' });
            if (navigator.canShare && navigator.canShare({ files: [file] })) {
              await navigator.share({
                title: `@${username} on InstaVibe`,
                text: `Checked @${username}'s vibe on InstaVibe: ${report?.archetype?.name || 'Vibe Check'} (${report?.vibe_score ?? 80})`,
                files: [file],
              });
              showToast('Shared successfully');
            } else {
              await navigator.share({
                title: `@${username} on InstaVibe`,
                url: `${window.location.origin}/#/?u=${encodeURIComponent(username)}`,
              });
            }
          });
        } catch {
          // Share was cancelled or rejected
        }
      } else {
        // Fallback to saving image
        saveBtn.click();
      }
    });

    // Copy friend roast deep link
    copyLinkBtn.addEventListener('click', async () => {
      const link = `${window.location.origin}/#/?u=${encodeURIComponent(username)}`;
      const ok = await copyToClipboard(link);
      if (ok) {
        showToast('Roast-a-friend link copied!');
      } else {
        showToast('Could not copy link');
      }
    });

    // Initial render
    setTimeout(renderCanvas, 50);
  });
}

function hexToRgba(hex, alpha = 1) {
  if (!hex || !hex.startsWith('#')) return `rgba(184, 255, 0, ${alpha})`;
  let c = hex.slice(1);
  if (c.length === 3) c = c.split('').map((x) => x + x).join('');
  const num = parseInt(c, 16);
  const r = (num >> 16) & 255;
  const g = (num >> 8) & 255;
  const b = num & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function wrapText(ctx, text, x, y, maxWidth, lineHeight) {
  const words = text.split(' ');
  let line = '';
  let lineCount = 0;

  for (let n = 0; n < words.length; n++) {
    const testLine = line + words[n] + ' ';
    const metrics = ctx.measureText(testLine);
    if (metrics.width > maxWidth && n > 0) {
      ctx.fillText(line.trim(), x, y);
      line = words[n] + ' ';
      y += lineHeight;
      lineCount++;
      if (lineCount >= 3) {
        line += '...';
        break;
      }
    } else {
      line = testLine;
    }
  }
  ctx.fillText(line.trim(), x, y);
}
