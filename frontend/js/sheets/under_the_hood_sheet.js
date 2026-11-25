// InstaVibe — Under the Hood Sheet — UI/UX v2.1 §10.1, API §6

import { Sheet } from '../components/sheet.js';
import { api } from '../api.js';

export function createUnderTheHoodSheet(vibeId, vibeData) {
  return new Sheet('under-the-hood', 'Under the Hood', async (container) => {
    container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        <!-- Top metadata -->
        <div style="font-size:13px; color:var(--muted); font-family:var(--font-mono);">
          Provider: <span style="color:var(--ink)">${vibeData.collection?.provider || 'instaloader'}</span> · 
          Mode: <span style="color:var(--ink)">${vibeData.depth || 'quick'}</span>
        </div>

        <!-- Filter chips -->
        <div style="display:flex; gap:6px; overflow-x:auto; padding-bottom:4px;">
          <button class="hood-filter-btn active" data-filter="all">All (22)</button>
          <button class="hood-filter-btn" data-filter="completed">Completed</button>
          <button class="hood-filter-btn" data-filter="restricted">Locked</button>
          <button class="hood-filter-btn" data-filter="unsupported">Unsupported</button>
        </div>

        <!-- Module List -->
        <div id="hood-modules-list" style="display:flex; flex-direction:column; gap:6px; max-height:42vh; overflow-y:auto; padding-right:4px;">
          <span class="mono" style="font-size:12px; color:var(--muted)">Loading modules...</span>
        </div>

        <!-- Footer with Model info (Only place AI details appear) -->
        <div style="border-top:1px solid var(--line); padding-top:10px; font-family:var(--font-mono); font-size:11px; color:var(--muted); display:flex; justify-content:space-between;">
          <span>Model: ${vibeData.report?.meta?.model || 'llama-3.3-70b-versatile'}</span>
          <span>Prompt v${vibeData.report?.meta?.prompt_version || 2}</span>
        </div>
      </div>
    `;

    // Filter styling & actions
    const filterBtns = container.querySelectorAll('.hood-filter-btn');
    const modulesList = container.querySelector('#hood-modules-list');
    let allModules = [];

    filterBtns.forEach((btn) => {
      btn.style.cssText = 'padding:4px 10px; border-radius:9999px; background:var(--surface-2); font-family:var(--font-mono); font-size:11px; color:var(--muted); flex-shrink:0;';
    });

    try {
      const res = await api.getModules(vibeId);
      allModules = res || [];
      renderModuleItems('all');
    } catch {
      modulesList.innerHTML = `<span class="mono" style="font-size:12px; color:var(--safelight)">Failed to load modules</span>`;
    }

    function renderModuleItems(filter) {
      modulesList.innerHTML = '';
      const filtered = allModules.filter((m) => {
        if (filter === 'all') return true;
        if (filter === 'completed') return m.status === 'completed' || m.status === 'sampled';
        if (filter === 'restricted') return m.status === 'restricted' || m.status === 'failed';
        if (filter === 'unsupported') return m.status === 'unsupported' || m.status === 'skipped';
        return true;
      });

      if (filtered.length === 0) {
        modulesList.innerHTML = `<span class="mono" style="font-size:12px; color:var(--muted)">No modules in this category.</span>`;
        return;
      }

      filtered.forEach((mod) => {
        const item = document.createElement('div');
        item.style.cssText =
          'display:flex; justify-content:space-between; align-items:flex-start; padding:10px 12px; background:var(--surface-2); border-radius:var(--radius-sm); border:1px solid var(--line); font-size:13px;';

        const statusColor =
          mod.status === 'completed' || mod.status === 'sampled'
            ? 'var(--acid)'
            : mod.status === 'restricted' || mod.status === 'failed'
            ? 'var(--safelight)'
            : 'var(--muted)';

        const modNum = String(mod.number || mod.module_number || 0).padStart(2, '0');
        const modName = mod.name || (mod.key ? mod.key.replace(/-/g, ' ') : 'Module');
        const countBadge =
          mod.records_collected > 0
            ? `<span class="mono" style="font-size:11px; color:var(--muted); margin-left:6px;">(${mod.records_collected} ${mod.records_collected === 1 ? 'item' : 'items'})</span>`
            : '';

        const explanation = mod.message
          ? `<div class="mono" style="font-size:10px; color:var(--muted); margin-top:2px;">${escapeHtml(mod.message)}</div>`
          : '';

        item.innerHTML = `
          <div style="flex:1; padding-right:12px;">
            <div style="display:flex; align-items:center;">
              <span class="mono" style="color:var(--muted); font-size:11px; margin-right:6px;">#${modNum}</span>
              <span style="font-weight:500; text-transform:capitalize;">${escapeHtml(modName)}</span>
              ${countBadge}
            </div>
            ${explanation}
          </div>
          <span class="mono" style="font-size:11px; color:${statusColor}; text-transform:capitalize; flex-shrink:0; margin-top:2px;">${escapeHtml(mod.status)}</span>
        `;

        modulesList.appendChild(item);
      });
    }

    filterBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        filterBtns.forEach((b) => (b.style.color = 'var(--muted)'));
        btn.style.color = 'var(--ink)';
        const filter = btn.getAttribute('data-filter');
        renderModuleItems(filter);
      });
    });
  });
}

function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
