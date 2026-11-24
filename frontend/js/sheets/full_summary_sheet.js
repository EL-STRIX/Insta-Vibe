// InstaVibe — Full Summary Sheet — UI/UX v2.1 §10.4

import { Sheet } from '../components/sheet.js';
import { showToast } from '../components/toast.js';
import { copyToClipboard } from '../copy.js';

export function createFullSummarySheet(vibeData, report) {
  const username = vibeData?.profile?.username || 'user';
  const picUrl = vibeData?.profile?.profile_pic_url;
  const summaryText = report?.full_summary || report?.tldr || 'No full summary available.';

  return new Sheet('full-summary', 'Full Summary', (container, sheet) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        <!-- Top Profile Print -->
        <div style="display:flex; align-items:center; gap:12px; padding:10px 14px; background:var(--surface-2); border-radius:10px; border:1px solid var(--line);">
          <div style="width:40px; height:40px; border-radius:50%; overflow:hidden; background:var(--surface); display:flex; align-items:center; justify-content:center; border:1px solid var(--line); flex-shrink:0;">
            ${
              picUrl
                ? `<img src="${picUrl}" alt="${escapeHtml(username)}" style="width:100%; height:100%; object-fit:cover;" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" /><span style="display:none; font-family:var(--font-mono); font-weight:700;">${username[0].toUpperCase()}</span>`
                : `<span style="font-family:var(--font-mono); font-weight:700;">${username[0].toUpperCase()}</span>`
            }
          </div>
          <div>
            <div style="font-size:14px; font-weight:600; color:var(--ink);">@${escapeHtml(username)}</div>
            <div style="font-family:var(--font-mono); font-size:11px; color:var(--muted);">${escapeHtml(report?.archetype?.name || 'Vibe Check')}</div>
          </div>
        </div>

        <!-- Summary Paragraph (Comfortable reading width, one scroll) -->
        <div style="font-size:15px; line-height:1.65; color:var(--ink); padding:6px 2px; white-space:pre-line;">
          ${escapeHtml(summaryText)}
        </div>

        <!-- Copy Action Button -->
        <button id="btn-copy-summary" class="btn-primary spring-press" style="height:42px; font-size:14px; margin-top:8px;">
          Copy summary
        </button>
      </div>
    `;

    const copyBtn = container.querySelector('#btn-copy-summary');
    if (copyBtn) {
      copyBtn.addEventListener('click', async () => {
        const ok = await copyToClipboard(summaryText);
        if (ok) {
          showToast('Summary copied');
          copyBtn.textContent = 'Copied!';
          setTimeout(() => {
            copyBtn.textContent = 'Copy summary';
          }, 2000);
        } else {
          showToast('Failed to copy');
        }
      });
    }
  });
}

function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
