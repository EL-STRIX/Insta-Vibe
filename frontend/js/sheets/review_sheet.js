// InstaVibe — Full Review Sheet (The Coach Sheet) — UI/UX v2.1 §10.8, API §4.6

import { Sheet } from '../components/sheet.js';
import { api, ApiError } from '../api.js';
import { showToast } from '../components/toast.js';
import { copyToClipboard } from '../copy.js';
import { haptics } from '../a11y.js';

export function createReviewSheet(vibeId, vibeData, onReviewReady = null) {
  let pollTimer = null;
  let textInterval = null;
  let activeWeek = 1;

  function clearTimers() {
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
    if (textInterval) {
      clearInterval(textInterval);
      textInterval = null;
    }
  }

  // Local checklist storage helpers
  const storageKey = `review-done:${vibeId}`;
  function getDoneSet() {
    try {
      const raw = localStorage.getItem(storageKey);
      return new Set(raw ? JSON.parse(raw) : []);
    } catch {
      return new Set();
    }
  }

  function toggleDone(itemId) {
    const set = getDoneSet();
    if (set.has(itemId)) {
      set.delete(itemId);
    } else {
      set.add(itemId);
    }
    try {
      localStorage.setItem(storageKey, JSON.stringify([...set]));
    } catch {}
    return set.has(itemId);
  }

  return new Sheet('review', 'Full Review', async (container, sheet) => {
    container.innerHTML = `
      <div id="review-root" style="display:flex; flex-direction:column; gap:16px; min-height:220px;">
        <span class="mono" style="font-size:12px; color:var(--muted)">Checking review status...</span>
      </div>
    `;

    sheet.onClose = clearTimers;

    const root = container.querySelector('#review-root');

    async function loadReview() {
      try {
        const res = await api.getReview(vibeId);
        renderState(res?.review_state || 'none', res?.review, res?.poll_after_ms);
      } catch (err) {
        if (err instanceof ApiError && err.code === 'DAILY_LIMIT_REACHED') {
          renderLimitReached();
        } else if (err instanceof ApiError && err.code === 'VIBE_NOT_READY') {
          renderNotReady();
        } else {
          renderFailed(err.message);
        }
      }
    }

    function renderState(state, reviewData, pollAfterMs = 1500) {
      clearTimers();

      if (state === 'none') {
        renderNone();
      } else if (state === 'pending') {
        renderPending(pollAfterMs);
      } else if (state === 'ready' || state === 'fallback') {
        if (typeof onReviewReady === 'function') {
          onReviewReady();
        }
        renderReady(reviewData, state === 'fallback');
      } else {
        renderFailed();
      }
    }

    function renderNone() {
      root.innerHTML = `
        <div style="display:flex; flex-direction:column; align-items:center; text-align:center; gap:14px; padding:24px 8px;">
          <div style="width:48px; height:48px; border-radius:50%; background:var(--surface-2); border:1px solid var(--line); display:flex; align-items:center; justify-content:center; font-size:20px;">
            ◎
          </div>
          <div>
            <div style="font-size:16px; font-weight:700; color:var(--ink); margin-bottom:4px;">Profile Review</div>
            <div style="font-size:14px; color:var(--muted);">A proper rating and a plan.</div>
          </div>
          <button id="btn-request-review" class="btn-primary spring-press" style="width:100%; max-width:280px; height:44px; margin-top:8px;">
            Get my review
          </button>
        </div>
      `;

      root.querySelector('#btn-request-review')?.addEventListener('click', async () => {
        haptics.tap();
        try {
          const res = await api.createReview(vibeId);
          renderState(res?.review_state || 'pending', res?.review, res?.poll_after_ms);
        } catch (err) {
          if (err instanceof ApiError && err.code === 'DAILY_LIMIT_REACHED') {
            renderLimitReached();
          } else {
            renderFailed(err.message);
          }
        }
      });
    }

    function renderPending(pollAfterMs) {
      const lines = [
        'Reading everything...',
        'Scoring profile categories...',
        'Drafting your 4-week plan...',
      ];
      let lineIdx = 0;

      root.innerHTML = `
        <div style="display:flex; flex-direction:column; align-items:center; text-align:center; gap:16px; padding:32px 8px;">
          <div class="shutter-iris" style="width:40px; height:40px; border-radius:50%; border:2px dashed var(--acid); animation:spin 3s linear infinite;"></div>
          <div id="pending-rotating-line" class="mono" style="font-size:13px; color:var(--ink);">
            ${lines[0]}
          </div>
          <div style="font-size:11px; color:var(--muted); font-family:var(--font-mono);">
            You can close this sheet; it will keep developing.
          </div>
        </div>
      `;

      const lineEl = root.querySelector('#pending-rotating-line');
      textInterval = setInterval(() => {
        lineIdx = (lineIdx + 1) % lines.length;
        if (lineEl) lineEl.textContent = lines[lineIdx];
      }, 2500);

      pollTimer = setTimeout(async () => {
        clearTimers();
        await loadReview();
      }, pollAfterMs || 1500);
    }

    function renderLimitReached() {
      root.innerHTML = `
        <div style="text-align:center; padding:24px 12px; color:var(--muted); font-size:14px; display:flex; flex-direction:column; gap:8px;">
          <div style="font-size:18px; color:var(--safelight); font-weight:600;">Daily limit reached</div>
          <div>Daily review limit reached for this device. Come back tomorrow.</div>
        </div>
      `;
    }

    function renderNotReady() {
      root.innerHTML = `
        <div style="text-align:center; padding:24px 12px; color:var(--muted); font-size:14px; display:flex; flex-direction:column; gap:8px;">
          <div>Vibe is still developing. Check back in a moment.</div>
        </div>
      `;
    }

    function renderFailed(msg) {
      root.innerHTML = `
        <div style="text-align:center; padding:24px 12px; display:flex; flex-direction:column; gap:12px; align-items:center;">
          <div style="color:var(--safelight); font-size:14px;">Couldn't finish this one.</div>
          ${msg ? `<div class="mono" style="font-size:11px; color:var(--muted);">${escapeHtml(msg)}</div>` : ''}
          <button id="btn-review-retry" class="btn-primary spring-press" style="height:40px; padding:0 24px;">Try again</button>
        </div>
      `;

      root.querySelector('#btn-review-retry')?.addEventListener('click', async () => {
        haptics.tap();
        try {
          const res = await api.createReview(vibeId);
          renderState(res?.review_state || 'pending', res?.review, res?.poll_after_ms);
        } catch (e) {
          renderFailed(e.message);
        }
      });
    }

    function renderReady(r, isFallback) {
      if (!r) {
        renderFailed('Empty review data');
        return;
      }

      const doneSet = getDoneSet();
      const profileType = r.profile_type || 'Creator';
      const niche = r.niche || 'General';
      const confidence = r.confidence || 'high';
      const rating = r.overall_rating || { score: 70, label: 'Solid' };
      const categories = r.categories || {};
      const quickWins = r.quick_wins || [];
      const actionPlan = r.action_plan || {};
      const postingTimes = r.posting_times;
      const hashtags = r.hashtags || {};
      const captionTips = r.caption_tips || [];
      const contentIdeas = r.content_ideas || [];
      const bioRewrites = r.bio_rewrite || [];

      root.innerHTML = `
        <div style="display:flex; flex-direction:column; gap:22px; padding-bottom:24px;">
          <!-- 1. Header Chips -->
          <div style="display:flex; justify-content:space-between; align-items:flex-start;">
            <div style="display:flex; flex-wrap:wrap; gap:6px;">
              <span class="mono" style="padding:3px 10px; background:var(--surface-2); border-radius:9999px; font-size:11px; color:var(--ink);">${escapeHtml(profileType)}</span>
              <span class="mono" style="padding:3px 10px; background:var(--surface-2); border-radius:9999px; font-size:11px; color:var(--muted);">${escapeHtml(niche)}</span>
              ${
                confidence !== 'high'
                  ? `<span class="mono" style="padding:3px 10px; background:var(--surface-2); border-radius:9999px; font-size:11px; color:var(--stamp);">${escapeHtml(confidence)} confidence</span>`
                  : ''
              }
            </div>
            ${isFallback ? `<span class="stamp-tag safelight" style="flex-shrink:0;">Backup review</span>` : ''}
          </div>

          <!-- 2. Rating Gauge (Half-Circle SVG) -->
          <div style="display:flex; flex-direction:column; align-items:center; text-align:center; padding:12px 0 6px;">
            <div style="position:relative; width:180px; height:90px; overflow:hidden;">
              <svg viewBox="0 0 100 50" style="width:100%; height:100%;">
                <!-- Track -->
                <path d="M 10 50 A 40 40 0 0 1 90 50" fill="none" stroke="var(--surface-2)" stroke-width="8" stroke-linecap="round" />
                <!-- Meter Arc -->
                <path id="gauge-arc" d="M 10 50 A 40 40 0 0 1 90 50" fill="none" stroke="var(--acid)" stroke-width="8" stroke-linecap="round"
                  stroke-dasharray="126" stroke-dashoffset="${126 - (126 * (rating.score || 70)) / 100}" />
              </svg>
              <div style="position:absolute; bottom:0; left:0; width:100%; text-align:center;">
                <span id="gauge-score-val" class="mono" style="font-size:36px; font-weight:800; color:var(--ink);">${rating.score || 70}</span>
              </div>
            </div>
            <div style="font-size:14px; font-weight:600; color:var(--ink); margin-top:8px;">
              ${escapeHtml(rating.label || 'Solid')}
            </div>
            <div class="sr-only" role="status">Profile Rating: ${rating.score} out of 100, ${rating.label}</div>
          </div>

          <!-- 3. Seven Category Bars -->
          <div style="display:flex; flex-direction:column; gap:8px;">
            <div style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase; letter-spacing:1px;">Category Scores</div>
            <div id="review-categories-list" style="display:flex; flex-direction:column; gap:8px;"></div>
          </div>

          <!-- 4. Quick Wins Checklist -->
          ${
            quickWins.length > 0
              ? `
            <div style="display:flex; flex-direction:column; gap:10px;">
              <div style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase; letter-spacing:1px;">Quick Wins</div>
              <div id="quick-wins-list" style="display:flex; flex-direction:column; gap:8px;"></div>
            </div>
          `
              : ''
          }

          <!-- 5. 4-Week Plan Pager -->
          ${
            Object.keys(actionPlan).length > 0
              ? `
            <div style="display:flex; flex-direction:column; gap:10px;">
              <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase; letter-spacing:1px;">4-Week Action Plan</span>
                <div style="display:flex; gap:4px;">
                  ${[1, 2, 3, 4]
                    .map(
                      (w) =>
                        `<button class="plan-week-tab ${w === activeWeek ? 'active' : ''}" data-week="${w}" style="padding:2px 8px; border-radius:9999px; font-size:11px; font-family:var(--font-mono); background:${w === activeWeek ? 'var(--ink)' : 'var(--surface-2)'}; color:${w === activeWeek ? 'var(--surface)' : 'var(--muted)'};">W${w}</button>`
                    )
                    .join('')}
                </div>
              </div>
              <div id="plan-items-list" style="display:flex; flex-direction:column; gap:8px;"></div>
            </div>
          `
              : ''
          }

          <!-- 6. Best Posting Times -->
          <div style="display:flex; flex-direction:column; gap:8px;">
            <div style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase; letter-spacing:1px;">Best Posting Times</div>
            ${
              postingTimes && postingTimes.best_days && postingTimes.best_days.length > 0
                ? `
              <div style="padding:10px 14px; background:var(--surface-2); border-radius:8px; border:1px solid var(--line); font-size:13px; display:flex; justify-content:space-between; align-items:center;">
                <div>
                  <span style="color:var(--ink); font-weight:600;">${escapeHtml(postingTimes.best_days.join(', '))}</span>
                  <div style="font-size:11px; color:var(--muted); font-family:var(--font-mono);">
                    Hours (UTC): ${escapeHtml((postingTimes.best_hours_utc || []).map((h) => `${h}:00`).join(', '))}
                  </div>
                </div>
                <span class="stamp-tag" style="font-size:10px;">Estimate</span>
              </div>
            `
                : `
              <div style="padding:10px 14px; background:var(--surface-2); border-radius:8px; border:1px solid var(--line); font-size:12px; color:var(--muted); font-family:var(--font-mono);">
                Not enough data for posting times.
              </div>
            `
            }
          </div>

          <!-- 7. Hashtag Suggestions -->
          ${
            hashtags.keep || hashtags.drop || hashtags.try
              ? `
            <div style="display:flex; flex-direction:column; gap:8px;">
              <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase; letter-spacing:1px;">Hashtags</span>
                <button id="btn-copy-hashtags" class="theme-pill-btn" style="font-size:11px; padding:2px 8px;">Copy Tags</button>
              </div>
              <div style="display:flex; flex-direction:column; gap:6px; font-size:13px;">
                ${
                  hashtags.keep && hashtags.keep.length > 0
                    ? `<div style="padding:8px 12px; background:var(--surface-2); border-radius:6px;"><span class="mono" style="color:var(--acid); font-weight:600; margin-right:8px;">KEEP:</span> ${escapeHtml(hashtags.keep.join(' '))}</div>`
                    : ''
                }
                ${
                  hashtags.try && hashtags.try.length > 0
                    ? `<div style="padding:8px 12px; background:var(--surface-2); border-radius:6px;"><span class="mono" style="color:var(--ink); font-weight:600; margin-right:8px;">TRY:</span> ${escapeHtml(hashtags.try.join(' '))}</div>`
                    : ''
                }
                ${
                  hashtags.drop && hashtags.drop.length > 0
                    ? `<div style="padding:8px 12px; background:var(--surface-2); border-radius:6px;"><span class="mono" style="color:var(--safelight); font-weight:600; margin-right:8px;">DROP:</span> ${escapeHtml(hashtags.drop.join(' '))}</div>`
                    : ''
                }
              </div>
            </div>
          `
              : ''
          }

          <!-- 8. Caption Tips & Content Ideas -->
          ${
            captionTips.length > 0 || contentIdeas.length > 0
              ? `
            <div style="display:flex; flex-direction:column; gap:8px;">
              <div style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase; letter-spacing:1px;">Content Guidance</div>
              <div style="display:flex; flex-direction:column; gap:6px;">
                ${captionTips
                  .map(
                    (tip) =>
                      `<div style="padding:8px 12px; background:var(--surface-2); border-radius:6px; font-size:13px; line-height:1.4;">${escapeHtml(tip)}</div>`
                  )
                  .join('')}
                ${contentIdeas
                  .map(
                    (idea) =>
                      `<div style="padding:8px 12px; background:var(--surface-2); border-radius:6px; font-size:13px; line-height:1.4;"><span class="mono" style="color:var(--acid); font-weight:600; margin-right:6px;">IDEA:</span> ${escapeHtml(idea)}</div>`
                  )
                  .join('')}
              </div>
            </div>
          `
              : ''
          }

          <!-- 9. Bio Rewrite -->
          ${
            bioRewrites.length > 0
              ? `
            <div style="display:flex; flex-direction:column; gap:8px;">
              <div style="font-size:12px; font-family:var(--font-mono); color:var(--muted); text-transform:uppercase; letter-spacing:1px;">Bio Rewrite</div>
              <div style="display:flex; flex-direction:column; gap:10px;">
                ${bioRewrites
                  .map(
                    (b, idx) => `
                  <div style="padding:12px; background:var(--surface-2); border-radius:8px; border:1px solid var(--line); display:flex; flex-direction:column; gap:8px;">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                      <span class="mono" style="font-size:11px; color:var(--muted);">${escapeHtml(b.variant || `Option ${idx + 1}`)}</span>
                      <span class="mono" style="font-size:11px; color:var(--muted);">${b.character_count || b.bio?.length || 0}/150 chars</span>
                    </div>
                    <div style="font-size:14px; color:var(--ink); white-space:pre-line; line-height:1.4;">${escapeHtml(b.bio || '')}</div>
                    ${b.why ? `<div style="font-size:11px; color:var(--muted);">${escapeHtml(b.why)}</div>` : ''}
                    <button class="btn-copy-bio theme-pill-btn spring-press" data-text="${escapeHtml(b.bio || '')}" style="align-self:flex-start; font-size:12px; padding:3px 12px; margin-top:2px;">
                      Copy Bio
                    </button>
                  </div>
                `
                  )
                  .join('')}
              </div>
            </div>
          `
              : ''
          }
        </div>
      `;

      // -----------------------------------------------------------------------
      // Render Category Bars with Baseline Notches & Tap-to-Expand
      // -----------------------------------------------------------------------
      const catListEl = root.querySelector('#review-categories-list');
      const catOrder = ['bio', 'content', 'consistency', 'engagement', 'hashtags', 'audience', 'branding'];
      const catLabels = {
        bio: 'Bio',
        content: 'Content',
        consistency: 'Consistency',
        engagement: 'Engagement',
        hashtags: 'Hashtags',
        audience: 'Interaction',
        branding: 'Branding',
      };

      catOrder.forEach((k) => {
        const cat = categories[k] || { score: 65, baseline: 65 };
        const label = catLabels[k] || k;
        const score = cat.score ?? 65;
        const baseline = cat.baseline ?? score;
        const showNotch = baseline !== score;

        const row = document.createElement('div');
        row.style.cssText = 'padding:10px 12px; background:var(--surface-2); border-radius:8px; border:1px solid var(--line); cursor:pointer;';
        row.innerHTML = `
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <span style="font-size:13px; font-weight:600; color:var(--ink);">${escapeHtml(label)}</span>
            <span class="mono" style="font-size:13px; font-weight:700; color:var(--acid);">${score}</span>
          </div>
          <!-- Bar with baseline notch -->
          <div style="position:relative; width:100%; height:6px; background:var(--surface); border-radius:3px; overflow:hidden;" role="meter" aria-label="${escapeHtml(label)}" aria-valuenow="${score}" aria-valuemin="0" aria-valuemax="100">
            <div style="width:${score}%; height:100%; background:var(--acid); border-radius:3px;"></div>
            ${
              showNotch
                ? `<div style="position:absolute; left:${baseline}%; top:0; width:2px; height:100%; background:var(--muted); z-index:2;" title="Baseline: ${baseline}"></div>`
                : ''
            }
          </div>
          <div class="sr-only">${escapeHtml(label)} score: ${score}</div>
          <!-- Detail panel (collapsible) -->
          <div class="cat-detail-panel" style="display:none; margin-top:8px; padding-top:8px; border-top:1px solid var(--line); font-size:12px; color:var(--muted);">
            <div>${escapeHtml(cat.reason || 'Calculated from category baseline and verified metrics.')}</div>
            ${
              cat.evidence && cat.evidence.length > 0
                ? `<div style="display:flex; gap:4px; flex-wrap:wrap; margin-top:6px;">
                     ${cat.evidence.map((e) => `<span class="mono" style="padding:1px 6px; background:var(--surface); border-radius:4px; font-size:10px;">${escapeHtml(e)}</span>`).join('')}
                   </div>`
                : ''
            }
          </div>
        `;

        row.addEventListener('click', () => {
          const detail = row.querySelector('.cat-detail-panel');
          if (detail) {
            const isShown = detail.style.display !== 'none';
            detail.style.display = isShown ? 'none' : 'block';
          }
        });

        catListEl.appendChild(row);
      });

      // -----------------------------------------------------------------------
      // Render Quick Wins with Persistent Checkbox
      // -----------------------------------------------------------------------
      const qwListEl = root.querySelector('#quick-wins-list');
      if (qwListEl) {
        quickWins.forEach((qw, idx) => {
          const itemId = `qw-${idx}-${qw.title.slice(0, 15).replace(/\s+/g, '_')}`;
          const isDone = doneSet.has(itemId);

          const item = document.createElement('div');
          item.style.cssText = 'padding:10px 12px; background:var(--surface-2); border-radius:8px; border:1px solid var(--line); display:flex; gap:10px; align-items:flex-start;';
          item.innerHTML = `
            <input type="checkbox" class="spring-press" ${isDone ? 'checked' : ''} style="margin-top:3px; accent-color:var(--acid); width:16px; height:16px; cursor:pointer;" />
            <div style="flex:1;">
              <div style="font-size:13px; font-weight:600; color:${isDone ? 'var(--muted)' : 'var(--ink)'}; text-decoration:${isDone ? 'line-through' : 'none'};">${escapeHtml(qw.title)}</div>
              <div style="font-size:12px; color:var(--muted); margin-top:2px;">${escapeHtml(qw.how || '')}</div>
              <div style="display:flex; gap:6px; margin-top:6px;">
                <span class="mono" style="font-size:10px; padding:1px 6px; background:var(--surface); border-radius:4px; color:var(--stamp);">${escapeHtml(qw.impact || 'high')} impact</span>
                <span class="mono" style="font-size:10px; padding:1px 6px; background:var(--surface); border-radius:4px; color:var(--muted);">${escapeHtml(qw.effort || 'low')} effort</span>
              </div>
            </div>
          `;

          const cb = item.querySelector('input[type="checkbox"]');
          cb.addEventListener('change', () => {
            haptics.tap();
            const checked = toggleDone(itemId);
            const titleEl = item.querySelector('div > div:first-child');
            if (titleEl) {
              titleEl.style.color = checked ? 'var(--muted)' : 'var(--ink)';
              titleEl.style.textDecoration = checked ? 'line-through' : 'none';
            }
          });

          qwListEl.appendChild(item);
        });
      }

      // -----------------------------------------------------------------------
      // Render 4-Week Plan Pager & Persistent Tasks
      // -----------------------------------------------------------------------
      const planListEl = root.querySelector('#plan-items-list');
      const weekTabs = root.querySelectorAll('.plan-week-tab');

      function renderWeekItems(weekNum) {
        if (!planListEl) return;
        planListEl.innerHTML = '';
        const currentSet = getDoneSet();
        const weekKey = `week_${weekNum}`;
        const items = actionPlan[weekKey] || [];

        if (items.length === 0) {
          planListEl.innerHTML = `<span class="mono" style="font-size:12px; color:var(--muted)">No specific tasks for Week ${weekNum}.</span>`;
          return;
        }

        items.forEach((task, idx) => {
          const itemId = `plan-w${weekNum}-${idx}-${(typeof task === 'string' ? task : task.task || '').slice(0, 15).replace(/\s+/g, '_')}`;
          const isDone = currentSet.has(itemId);
          const taskText = typeof task === 'string' ? task : task.task || task.title || '';
          const taskDetail = typeof task === 'object' ? task.how || '' : '';

          const row = document.createElement('div');
          row.style.cssText = 'padding:10px 12px; background:var(--surface-2); border-radius:8px; border:1px solid var(--line); display:flex; gap:10px; align-items:flex-start;';
          row.innerHTML = `
            <input type="checkbox" class="spring-press" ${isDone ? 'checked' : ''} style="margin-top:3px; accent-color:var(--acid); width:16px; height:16px; cursor:pointer;" />
            <div style="flex:1;">
              <div style="font-size:13px; font-weight:600; color:${isDone ? 'var(--muted)' : 'var(--ink)'}; text-decoration:${isDone ? 'line-through' : 'none'};">${escapeHtml(taskText)}</div>
              ${taskDetail ? `<div style="font-size:12px; color:var(--muted); margin-top:2px;">${escapeHtml(taskDetail)}</div>` : ''}
            </div>
          `;

          const cb = row.querySelector('input[type="checkbox"]');
          cb.addEventListener('change', () => {
            haptics.tap();
            const checked = toggleDone(itemId);
            const titleEl = row.querySelector('div > div:first-child');
            if (titleEl) {
              titleEl.style.color = checked ? 'var(--muted)' : 'var(--ink)';
              titleEl.style.textDecoration = checked ? 'line-through' : 'none';
            }
          });

          planListEl.appendChild(row);
        });
      }

      weekTabs.forEach((tab) => {
        tab.addEventListener('click', () => {
          activeWeek = parseInt(tab.getAttribute('data-week'), 10);
          weekTabs.forEach((t) => {
            t.style.background = 'var(--surface-2)';
            t.style.color = 'var(--muted)';
          });
          tab.style.background = 'var(--ink)';
          tab.style.color = 'var(--surface)';
          renderWeekItems(activeWeek);
        });
      });

      renderWeekItems(activeWeek);

      // -----------------------------------------------------------------------
      // Copy Buttons Wireup (Hashtags, Bios)
      // -----------------------------------------------------------------------
      root.querySelector('#btn-copy-hashtags')?.addEventListener('click', async () => {
        const allTags = [...(hashtags.keep || []), ...(hashtags.try || [])].join(' ');
        if (!allTags) return;
        const ok = await copyToClipboard(allTags);
        if (ok) showToast('Hashtags copied');
      });

      root.querySelectorAll('.btn-copy-bio').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const text = btn.getAttribute('data-text');
          if (!text) return;
          const ok = await copyToClipboard(text);
          if (ok) {
            showToast('Bio copied');
            btn.textContent = 'Copied!';
            setTimeout(() => (btn.textContent = 'Copy Bio'), 2000);
          }
        });
      });
    }

    // Start initial load
    await loadReview();
  });
}

function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
