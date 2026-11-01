/**
 * Project Mnemosyne v2 - Frontend Controller
 * High-speed batch-logging, click-and-drag selection, mobile select mode,
 * instant onblur auto-save, and debounced heatmap synchronization.
 */

(function () {
  'use strict';

  // --- Canonical Color & Category Fallback Palette ---
  const MNEMOSYNE_PALETTE = {
    '-1': { name: 'Unmatched', color: '#ff0000' },
    '0': { name: 'Sleep', color: '#1a237e' },
    '1': { name: 'Study', color: '#e65100' },
    '2': { name: 'School', color: '#fbc02d' },
    '3': { name: 'Projects', color: '#4a148c' },
    '4': { name: 'Exercise', color: '#1b5e20' },
    '5': { name: 'Social', color: '#e91e63' },
    '6': { name: 'Rest & Recuperation', color: '#03a9f4' },
    '7': { name: 'Chores', color: '#795548' },
    '8': { name: 'Travel', color: '#009688' },
    '9': { name: 'Miscellaneous', color: '#9e9e9e' }
  };

  // --- State ---
  let currentDate = '';
  let dayBlocks = [];
  let categoryInfo = { ...MNEMOSYNE_PALETTE };
  let selectedIndices = new Set();
  let isDragging = false;
  let dragStartIndex = null;
  let isSelectModeActive = false;
  let originalValues = new Map(); // block_index -> entry
  let heatmapRefreshTimer = null;
  let gitStatusPollInterval = null;

  // --- DOM Elements ---
  const dateInput = document.getElementById('date-input');
  const weekdayLabel = document.getElementById('date-weekday-label');
  const btnPrevDay = document.getElementById('btn-prev-day');
  const btnNextDay = document.getElementById('btn-next-day');
  const btnToday = document.getElementById('btn-today');
  const btnToggleSelectMode = document.getElementById('btn-toggle-select-mode');
  const btnOpenAnalytics = document.getElementById('btn-open-analytics');
  const saveStatusPill = document.getElementById('save-status-pill');
  const saveStatusText = document.getElementById('save-status-text');
  const gitStatusPill = document.getElementById('git-status-pill');
  const gitStatusText = document.getElementById('git-status-text');

  const blocksList = document.getElementById('blocks-list');
  const timelineSummary = document.getElementById('timeline-summary');

  const batchActionBar = document.getElementById('batch-action-bar');
  const batchCount = document.getElementById('batch-count');
  const batchRangeLabel = document.getElementById('batch-range-label');
  const batchEntryInput = document.getElementById('batch-entry-input');
  const btnBatchApply = document.getElementById('btn-batch-apply');
  const btnBatchCancel = document.getElementById('btn-batch-cancel');

  const categoriesLegend = document.getElementById('categories-legend');
  const heatmapImage = document.getElementById('heatmap-image');
  const heatmapViewport = document.getElementById('heatmap-viewport');
  const btnRefreshHeatmap = document.getElementById('btn-refresh-heatmap');
  const btnScrollBottom = document.getElementById('btn-scroll-bottom');

  const analyticsModal = document.getElementById('analytics-modal');
  const btnCloseAnalytics = document.getElementById('btn-close-analytics');
  const analyticsForm = document.getElementById('analytics-form');
  const filterTag = document.getElementById('filter-tag');
  const filterCategory = document.getElementById('filter-category');
  const filterStartDate = document.getElementById('filter-start-date');
  const filterEndDate = document.getElementById('filter-end-date');
  const filterQuery = document.getElementById('filter-query');
  const btnResetAnalytics = document.getElementById('btn-reset-analytics');
  const statTotalHours = document.getElementById('stat-total-hours');
  const statTotalBlocks = document.getElementById('stat-total-blocks');
  const statUniqueDays = document.getElementById('stat-unique-days');
  const analyticsResults = document.getElementById('analytics-results');

  // --- Helper Functions ---
  function getLocalDateString(d = new Date()) {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }

  function getWeekdayName(dateStr) {
    const [y, m, d] = dateStr.split('-').map(Number);
    const dateObj = new Date(y, m - 1, d);
    return dateObj.toLocaleDateString('en-US', { weekday: 'long' });
  }

  function setSaveStatus(state, msg = '') {
    saveStatusPill.className = `status-pill status-${state}`;
    if (state === 'saved') {
      saveStatusText.textContent = msg || 'Saved';
    } else if (state === 'saving') {
      saveStatusText.textContent = msg || 'Saving...';
    } else if (state === 'error') {
      saveStatusText.textContent = msg || 'Save Error';
    }
  }

  // --- Data Fetching ---
  async function loadCategories() {
    try {
      const res = await fetch('/api/categories');
      if (res.ok) {
        const data = await res.json();
        if (data.categories) {
          categoryInfo = data.categories;
        }
      }
    } catch (e) {
      console.warn('Using default category palette:', e);
    }
    renderLegend();
    populateCategoryDropdown();
  }

  function renderLegend() {
    categoriesLegend.innerHTML = '';
    const sortedKeys = Object.keys(categoryInfo).map(Number).sort((a, b) => a - b);
    sortedKeys.forEach(code => {
      const info = categoryInfo[code] || MNEMOSYNE_PALETTE[code];
      const item = document.createElement('div');
      item.className = 'legend-item';
      item.innerHTML = `
        <span class="legend-swatch" style="background-color: ${info.color}"></span>
        <span>${info.name}</span>
      `;
      categoriesLegend.appendChild(item);
    });
  }

  function populateCategoryDropdown() {
    const sortedKeys = Object.keys(categoryInfo).map(Number).sort((a, b) => a - b);
    sortedKeys.forEach(code => {
      const info = categoryInfo[code] || MNEMOSYNE_PALETTE[code];
      const opt = document.createElement('option');
      opt.value = code;
      opt.textContent = `${code}: ${info.name}`;
      filterCategory.appendChild(opt);
    });
  }

  async function loadBlocksForDate(dateStr) {
    currentDate = dateStr;
    dateInput.value = dateStr;
    weekdayLabel.textContent = getWeekdayName(dateStr);
    clearSelection();

    blocksList.innerHTML = '<div class="loading-placeholder">Loading 48 time blocks...</div>';

    try {
      const res = await fetch(`/api/blocks?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      dayBlocks = data.blocks || [];
      renderBlocks();
    } catch (err) {
      console.error('Error loading blocks:', err);
      blocksList.innerHTML = `<div class="loading-placeholder" style="color: var(--accent-red)">Failed to load blocks for ${dateStr}</div>`;
    }
  }

  function renderBlocks() {
    blocksList.innerHTML = '';
    originalValues.clear();

    let filledCount = 0;

    dayBlocks.forEach((block, idx) => {
      originalValues.set(idx, block.entry || '');
      if (block.entry && block.entry.trim()) filledCount++;

      const cat = categoryInfo[block.primary_category_code] || MNEMOSYNE_PALETTE[block.primary_category_code] || MNEMOSYNE_PALETTE['-1'];

      const row = document.createElement('div');
      row.className = 'block-row';
      row.id = `block-row-${idx}`;
      row.dataset.index = idx;

      // Drag Handle
      const dragHandle = document.createElement('div');
      dragHandle.className = 'block-drag-handle';
      dragHandle.innerHTML = '⋮⋮';
      dragHandle.title = 'Drag to select blocks';

      // Time badge
      const timeBadge = document.createElement('div');
      timeBadge.className = 'block-time';
      timeBadge.textContent = block.time_label;

      // Category color swatch
      const catIndicator = document.createElement('div');
      catIndicator.className = 'block-cat-indicator';
      catIndicator.id = `block-cat-${idx}`;
      catIndicator.style.backgroundColor = cat.color;
      catIndicator.title = `${cat.name} (Code ${block.primary_category_code})`;

      // Input wrap
      const inputWrap = document.createElement('div');
      inputWrap.className = 'block-input-wrap';

      const input = document.createElement('input');
      input.type = 'text';
      input.className = 'block-input';
      input.id = `block-input-${idx}`;
      input.value = block.entry || '';
      input.placeholder = 'Type activity or #tag...';
      input.autocomplete = 'off';

      // Extracted tag chips
      const tagsWrap = document.createElement('div');
      tagsWrap.className = 'block-tags-wrap';
      tagsWrap.id = `block-tags-${idx}`;
      renderTagChips(tagsWrap, block.all_tags || []);

      inputWrap.appendChild(input);
      inputWrap.appendChild(tagsWrap);

      row.appendChild(dragHandle);
      row.appendChild(timeBadge);
      row.appendChild(catIndicator);
      row.appendChild(inputWrap);

      // Event Listeners for Input
      input.addEventListener('focus', () => {
        if (!isSelectModeActive && selectedIndices.size <= 1) {
          clearSelection();
        }
      });

      input.addEventListener('blur', () => {
        handleBlockBlur(idx, input.value);
      });

      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          input.blur();
          // Focus next block
          const nextInput = document.getElementById(`block-input-${idx + 1}`);
          if (nextInput) nextInput.focus();
        } else if (e.key === 'ArrowDown' && (e.altKey || e.ctrlKey)) {
          e.preventDefault();
          const nextInput = document.getElementById(`block-input-${idx + 1}`);
          if (nextInput) nextInput.focus();
        } else if (e.key === 'ArrowUp' && (e.altKey || e.ctrlKey)) {
          e.preventDefault();
          const prevInput = document.getElementById(`block-input-${idx - 1}`);
          if (prevInput) prevInput.focus();
        }
      });

      // Desktop Click & Drag Selection Listeners on Row
      row.addEventListener('mousedown', (e) => {
        // If clicking inside input directly while not in select mode, allow normal typing
        if (e.target === input && !isSelectModeActive && selectedIndices.size <= 1) {
          return;
        }

        if (isSelectModeActive) {
          e.preventDefault();
          toggleBlockSelection(idx);
          return;
        }

        // Desktop mouse drag initiation
        isDragging = true;
        dragStartIndex = idx;
        selectedIndices.clear();
        selectedIndices.add(idx);
        updateSelectionUI();
      });

      row.addEventListener('mouseenter', () => {
        if (isDragging && dragStartIndex !== null) {
          const start = Math.min(dragStartIndex, idx);
          const end = Math.max(dragStartIndex, idx);
          selectedIndices.clear();
          for (let i = start; i <= end; i++) {
            selectedIndices.add(i);
          }
          updateSelectionUI();
        }
      });

      // Mobile Touch Handling in Select Mode
      row.addEventListener('touchstart', (e) => {
        if (isSelectModeActive) {
          e.preventDefault();
          toggleBlockSelection(idx);
        }
      }, { passive: false });

      blocksList.appendChild(row);
    });

    timelineSummary.textContent = `${filledCount}/48 Tracked · ${(filledCount * 0.5).toFixed(1)}h logged`;
  }

  function renderTagChips(container, tags) {
    container.innerHTML = '';
    tags.forEach(tag => {
      const chip = document.createElement('span');
      chip.className = 'tag-chip';
      chip.textContent = `#${tag}`;
      container.appendChild(chip);
    });
  }

  // --- Auto-Save on Blur ---
  async function handleBlockBlur(idx, newValue) {
    const trimmed = newValue.trim();
    const oldVal = originalValues.get(idx) || '';

    if (trimmed === oldVal.trim()) {
      return; // No change
    }

    setSaveStatus('saving');

    try {
      const payload = {
        date: currentDate,
        updates: [
          { block_index: idx, entry: trimmed }
        ]
      };

      const res = await fetch('/api/blocks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      if (data.blocks && data.blocks.length > 0) {
        const updated = data.blocks[0];
        originalValues.set(idx, updated.entry);
        dayBlocks[idx] = updated;

        // Update block UI
        const cat = categoryInfo[updated.primary_category_code] || MNEMOSYNE_PALETTE[updated.primary_category_code] || MNEMOSYNE_PALETTE['-1'];
        const catEl = document.getElementById(`block-cat-${idx}`);
        if (catEl) {
          catEl.style.backgroundColor = cat.color;
          catEl.title = `${cat.name} (Code ${updated.primary_category_code})`;
        }

        const tagsEl = document.getElementById(`block-tags-${idx}`);
        if (tagsEl) {
          renderTagChips(tagsEl, updated.all_tags || []);
        }

        // Update summary count
        let filledCount = dayBlocks.filter(b => b.entry && b.entry.trim()).length;
        timelineSummary.textContent = `${filledCount}/48 Tracked · ${(filledCount * 0.5).toFixed(1)}h logged`;

        setSaveStatus('saved');
        scheduleHeatmapRefresh();
      }
    } catch (err) {
      console.error('Auto-save failed:', err);
      setSaveStatus('error', 'Save Failed');
    }
  }

  // --- Selection Management ---
  function toggleBlockSelection(idx) {
    if (selectedIndices.has(idx)) {
      selectedIndices.delete(idx);
    } else {
      selectedIndices.add(idx);
    }
    updateSelectionUI();
  }

  function clearSelection() {
    selectedIndices.clear();
    isDragging = false;
    dragStartIndex = null;
    updateSelectionUI();
  }

  function updateSelectionUI() {
    const rows = blocksList.querySelectorAll('.block-row');
    rows.forEach(r => {
      const idx = Number(r.dataset.index);
      if (selectedIndices.has(idx)) {
        r.classList.add('selected');
      } else {
        r.classList.remove('selected');
      }
    });

    if (selectedIndices.size > 0) {
      const sorted = Array.from(selectedIndices).sort((a, b) => a - b);
      const firstBlock = dayBlocks[sorted[0]];
      const lastBlock = dayBlocks[sorted[sorted.length - 1]];
      
      const timeRangeStr = firstBlock && lastBlock
        ? `(${firstBlock.time_label.split(' - ')[0]} → ${lastBlock.time_label.split(' - ')[1]})`
        : '';

      batchCount.textContent = selectedIndices.size;
      batchRangeLabel.textContent = timeRangeStr;
      batchActionBar.classList.remove('hidden');
    } else {
      batchActionBar.classList.add('hidden');
      batchEntryInput.value = '';
    }
  }

  // --- Batch Apply ---
  async function applyBatchSelection() {
    const text = batchEntryInput.value.trim();
    if (!text || selectedIndices.size === 0) return;

    setSaveStatus('saving', 'Batch Saving...');

    const sortedIndices = Array.from(selectedIndices).sort((a, b) => a - b);
    const updates = sortedIndices.map(idx => ({
      block_index: idx,
      entry: text
    }));

    try {
      const res = await fetch('/api/blocks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: currentDate, updates })
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      (data.blocks || []).forEach(b => {
        const idx = b.block_index;
        dayBlocks[idx] = b;
        originalValues.set(idx, b.entry);

        const input = document.getElementById(`block-input-${idx}`);
        if (input) input.value = b.entry;

        const cat = categoryInfo[b.primary_category_code] || MNEMOSYNE_PALETTE[b.primary_category_code] || MNEMOSYNE_PALETTE['-1'];
        const catEl = document.getElementById(`block-cat-${idx}`);
        if (catEl) {
          catEl.style.backgroundColor = cat.color;
          catEl.title = `${cat.name} (Code ${b.primary_category_code})`;
        }

        const tagsEl = document.getElementById(`block-tags-${idx}`);
        if (tagsEl) {
          renderTagChips(tagsEl, b.all_tags || []);
        }
      });

      let filledCount = dayBlocks.filter(b => b.entry && b.entry.trim()).length;
      timelineSummary.textContent = `${filledCount}/48 Tracked · ${(filledCount * 0.5).toFixed(1)}h logged`;

      setSaveStatus('saved', 'Batch Applied');
      clearSelection();
      scheduleHeatmapRefresh();
    } catch (err) {
      console.error('Batch apply error:', err);
      setSaveStatus('error', 'Batch Failed');
    }
  }

  // --- Heatmap Refresh & Scroll ---
  function scheduleHeatmapRefresh() {
    if (heatmapRefreshTimer) clearTimeout(heatmapRefreshTimer);
    heatmapRefreshTimer = setTimeout(() => {
      refreshHeatmapImage();
    }, 2200);
  }

  function refreshHeatmapImage() {
    const cacheBuster = Date.now();
    heatmapImage.src = `/api/heatmap?t=${cacheBuster}`;
  }

  function scrollHeatmapToBottom() {
    heatmapViewport.scrollTo({
      top: heatmapViewport.scrollHeight,
      behavior: 'smooth'
    });
  }

  // --- Background Git Status Poller ---
  async function pollGitStatus() {
    try {
      const res = await fetch('/api/git/status');
      if (res.ok) {
        const data = await res.json();
        updateGitStatusUI(data);
      }
    } catch (e) {
      // Ignore polling errors
    }
  }

  let lastGitError = '';

  function updateGitStatusUI(data) {
    const status = data.status || 'idle';
    lastGitError = data.last_error || '';
    gitStatusPill.className = `status-pill status-git status-git-${status}`;

    if (status === 'syncing') {
      gitStatusText.textContent = 'Git Syncing...';
      gitStatusPill.title = 'Pushing commits to remote repository...';
    } else if (status === 'synced') {
      gitStatusText.textContent = 'Git Synced';
      gitStatusPill.title = data.last_sync_time ? `Last synced: ${data.last_sync_time}` : 'Repository in sync';
    } else if (status === 'pending') {
      gitStatusText.textContent = 'Git Pending (5s)';
      gitStatusPill.title = 'Waiting for typing idle debounce before committing';
    } else if (status === 'error') {
      gitStatusText.textContent = 'Git Sync Failed (Click to retry)';
      gitStatusPill.title = lastGitError ? `Error: ${lastGitError} (Click to retry)` : 'Click to retry Git push';
    } else {
      gitStatusText.textContent = 'Git Idle';
      gitStatusPill.title = 'No pending unpushed changes';
    }
  }

  // --- Analytics Search ---
  async function runAnalyticsSearch(e) {
    if (e) e.preventDefault();

    const tag = filterTag.value.trim();
    const category = filterCategory.value;
    const start = filterStartDate.value;
    const end = filterEndDate.value;
    const q = filterQuery.value.trim();

    const params = new URLSearchParams();
    if (tag) params.append('tag', tag);
    if (category !== '') params.append('category', category);
    if (start) params.append('start_date', start);
    if (end) params.append('end_date', end);
    if (q) params.append('q', q);

    analyticsResults.innerHTML = '<div class="empty-results-msg">Searching records...</div>';

    try {
      const res = await fetch(`/analytics/search?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      statTotalHours.textContent = Number(data.total_hours || 0).toFixed(1);
      statTotalBlocks.textContent = data.total_blocks || 0;

      const records = data.results || [];
      const uniqueDays = new Set(records.map(r => r.date));
      statUniqueDays.textContent = uniqueDays.size;

      if (records.length === 0) {
        analyticsResults.innerHTML = '<div class="empty-results-msg">No matching records found for this query.</div>';
        return;
      }

      analyticsResults.innerHTML = '';
      records.slice(0, 200).forEach(r => {
        const row = document.createElement('div');
        row.className = 'result-row';

        const cat = categoryInfo[r.primary_category_code] || MNEMOSYNE_PALETTE[r.primary_category_code] || MNEMOSYNE_PALETTE['-1'];

        row.innerHTML = `
          <span class="result-meta" style="color: ${cat.color}">${r.date} ${r.time_label}</span>
          <span class="result-text">${escapeHtml(r.entry || '')}</span>
          <span class="tag-chip">${cat.name}</span>
        `;

        row.style.cursor = 'pointer';
        row.title = `Click to jump to ${r.date}`;
        row.addEventListener('click', () => {
          loadBlocksForDate(r.date);
          analyticsModal.classList.add('hidden');
        });

        analyticsResults.appendChild(row);
      });

      if (records.length > 200) {
        const moreNote = document.createElement('div');
        moreNote.className = 'empty-results-msg';
        moreNote.textContent = `Showing first 200 of ${records.length} matches.`;
        analyticsResults.appendChild(moreNote);
      }
    } catch (err) {
      console.error('Analytics error:', err);
      analyticsResults.innerHTML = '<div class="empty-results-msg" style="color: var(--accent-red)">Search failed. Please try again.</div>';
    }
  }

  function escapeHtml(str) {
    return str.replace(/[&<>'"]/g, 
      tag => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[tag] || tag)
    );
  }

  // --- Global Event Bindings ---
  function initEvents() {
    // Desktop mouse up clears drag state
    document.addEventListener('mouseup', () => {
      if (isDragging) {
        isDragging = false;
        if (selectedIndices.size > 1) {
          batchEntryInput.focus();
        }
      }
    });

    // Date Navigation Buttons
    btnPrevDay.addEventListener('click', () => {
      const [y, m, d] = currentDate.split('-').map(Number);
      const prev = new Date(y, m - 1, d - 1);
      loadBlocksForDate(getLocalDateString(prev));
    });

    btnNextDay.addEventListener('click', () => {
      const [y, m, d] = currentDate.split('-').map(Number);
      const next = new Date(y, m - 1, d + 1);
      loadBlocksForDate(getLocalDateString(next));
    });

    btnToday.addEventListener('click', () => {
      loadBlocksForDate(getLocalDateString());
    });

    dateInput.addEventListener('change', (e) => {
      if (e.target.value) {
        loadBlocksForDate(e.target.value);
      }
    });

    // Mobile Select Mode Toggle
    btnToggleSelectMode.addEventListener('click', () => {
      isSelectModeActive = !isSelectModeActive;
      btnToggleSelectMode.classList.toggle('active', isSelectModeActive);
      if (!isSelectModeActive) {
        clearSelection();
      }
    });

    // Batch Actions
    btnBatchApply.addEventListener('click', applyBatchSelection);
    btnBatchCancel.addEventListener('click', clearSelection);
    batchEntryInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        applyBatchSelection();
      } else if (e.key === 'Escape') {
        clearSelection();
      }
    });

    // Heatmap Buttons
    btnRefreshHeatmap.addEventListener('click', refreshHeatmapImage);
    btnScrollBottom.addEventListener('click', scrollHeatmapToBottom);

    // Git Status Pill Click to Retry
    gitStatusPill.addEventListener('click', async () => {
      if (gitStatusPill.classList.contains('status-git-error')) {
        const retry = confirm(
          `Git Auto-Push encountered an issue:\n\n${lastGitError || 'Unknown push error'}\n\nWould you like to retry pushing now?`
        );
        if (retry) {
          gitStatusText.textContent = 'Retrying Push...';
          try {
            const res = await fetch('/api/git/sync', { method: 'POST' });
            const data = await res.json();
            updateGitStatusUI(data);
          } catch (e) {
            console.error('Git sync retry error:', e);
          }
        }
      }
    });

    // Analytics Modal
    btnOpenAnalytics.addEventListener('click', () => {
      analyticsModal.classList.remove('hidden');
    });

    btnCloseAnalytics.addEventListener('click', () => {
      analyticsModal.classList.add('hidden');
    });

    analyticsModal.addEventListener('click', (e) => {
      if (e.target === analyticsModal) {
        analyticsModal.classList.add('hidden');
      }
    });

    analyticsForm.addEventListener('submit', runAnalyticsSearch);
    btnResetAnalytics.addEventListener('click', () => {
      analyticsForm.reset();
      statTotalHours.textContent = '0.0';
      statTotalBlocks.textContent = '0';
      statUniqueDays.textContent = '0';
      analyticsResults.innerHTML = '<div class="empty-results-msg">Run a search to see matched historical entries</div>';
    });

    // Keyboard Shortcuts
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !analyticsModal.classList.contains('hidden')) {
        analyticsModal.classList.add('hidden');
      }
    });
  }

  // --- Initializer ---
  async function init() {
    initEvents();
    await loadCategories();

    // Default to today or query param ?date=YYYY-MM-DD
    const urlParams = new URLSearchParams(window.location.search);
    const dateParam = urlParams.get('date');
    const initialDate = (dateParam && /^\d{4}-\d{2}-\d{2}$/.test(dateParam))
      ? dateParam
      : getLocalDateString();

    await loadBlocksForDate(initialDate);

    // Initial heatmap scroll to bottom once image is loaded
    heatmapImage.addEventListener('load', () => {
      scrollHeatmapToBottom();
    }, { once: true });

    // Background git status poller every 3.5s
    pollGitStatus();
    gitStatusPollInterval = setInterval(pollGitStatus, 3500);
  }

  // Start app
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();

