/**
 * Project Mnemosyne v2 - Frontend Controller
 * Multi-pane workspace (Weekly Grid, Scoped Heatmap, Last Week Recurrence, Breakdown),
 * Smart Autocomplete, desktop drag-selection, mobile select mode, and instant auto-save.
 */

(function () {
  'use strict';

  // --- Canonical Color & Category Fallback Palette ---
  const MNEMOSYNE_PALETTE = {
    '-1': { name: 'Unmatched', color: '#ff4d6d' },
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

  // --- Curated Heatmap Palettes (Tokyo Midnight, Catppuccin Pastel, Nordic Frost, etc.) ---
  const HEATMAP_PALETTES = {
    'tokyo-night': {
      '-1': '#565f89',
      '0': '#3d59a1',
      '1': '#ff9e64',
      '2': '#e0af68',
      '3': '#bb9af7',
      '4': '#9ece6a',
      '5': '#f7768e',
      '6': '#7dcfff',
      '7': '#cfc9c2',
      '8': '#2ac3de',
      '9': '#7aa2f7'
    },
    'catppuccin': {
      '-1': '#6c7086',
      '0': '#89b4fa',
      '1': '#fab387',
      '2': '#f9e2af',
      '3': '#cba6f7',
      '4': '#a6e3a1',
      '5': '#f38ba8',
      '6': '#89dceb',
      '7': '#eba0ac',
      '8': '#94e2d5',
      '9': '#b4befe'
    },
    'nordic-frost': {
      '-1': '#4c566a',
      '0': '#5e81ac',
      '1': '#d08770',
      '2': '#ebcb8b',
      '3': '#b48ead',
      '4': '#a3be8c',
      '5': '#bf616a',
      '6': '#88c0d0',
      '7': '#81a1c1',
      '8': '#8fbcbb',
      '9': '#e5e9f0'
    },
    'cyberpunk': {
      '-1': '#414868',
      '0': '#2e1065',
      '1': '#ff6b00',
      '2': '#ffd600',
      '3': '#a855f7',
      '4': '#00e676',
      '5': '#ff007f',
      '6': '#00e5ff',
      '7': '#ff5252',
      '8': '#05ffa1',
      '9': '#7000ff'
    },
    'warm-earth': {
      '-1': '#5c4d44',
      '0': '#3c4858',
      '1': '#dd6b20',
      '2': '#d69e2e',
      '3': '#805ad5',
      '4': '#38a169',
      '5': '#c53030',
      '6': '#319795',
      '7': '#b7791f',
      '8': '#4fd1c5',
      '9': '#a0aec0'
    },
    'monochrome': {
      '-1': '#333333',
      '0': '#27272a',
      '1': '#e2e8f0',
      '2': '#cbd5e1',
      '3': '#94a3b8',
      '4': '#64748b',
      '5': '#ffffff',
      '6': '#475569',
      '7': '#3f3f46',
      '8': '#78716c',
      '9': '#52525b'
    },
    'abyss-ocean': {
      '-1': '#1f385c',
      '0': '#0f2b48',
      '1': '#ff9f43',
      '2': '#fed330',
      '3': '#8854d0',
      '4': '#20bf6b',
      '5': '#eb3b5a',
      '6': '#0fb9b1',
      '7': '#4b6584',
      '8': '#45aaf2',
      '9': '#778ca3'
    },
    'ayu-dark': {
      '-1': '#5c6773',
      '0': '#364f6b',
      '1': '#ff8f40',
      '2': '#ffb454',
      '3': '#d2a6ff',
      '4': '#aad94c',
      '5': '#f07178',
      '6': '#59c2ff',
      '7': '#c2b092',
      '8': '#95e6cb',
      '9': '#b8cfe6'
    },
    'github-dark': {
      '-1': '#484f58',
      '0': '#1f6feb',
      '1': '#db6d28',
      '2': '#d29922',
      '3': '#bc8cff',
      '4': '#2ea043',
      '5': '#f85149',
      '6': '#58a6ff',
      '7': '#8b949e',
      '8': '#39c5bb',
      '9': '#a5d6ff'
    }
  };

  // --- Global State ---
  let currentDate = '';
  let dayBlocks = [];
  let categoryInfo = { ...MNEMOSYNE_PALETTE };
  let selectedIndices = new Set();
  let isDragging = false;
  let dragStartIndex = null;
  let isSelectModeActive = false;
  let originalValues = new Map(); // block_index -> entry

  // Workspace Panes State
  let activePaneId = 'pane-weekly';
  let weeklyTargetDate = '';
  let weeklyData = null;
  let gridHorizonView = localStorage.getItem('mnemosyne_grid_view') || 'calendar';
  let heatmapRange = '30d';
  let heatmapCategoryFilter = null;
  let activeStatRange = 'week';

  // Theme State
  let currentTheme = localStorage.getItem('mnemosyne_theme') || 'tokyo-night';
  let currentHeatmapTheme = localStorage.getItem('mnemosyne_heatmap_theme') || 'tokyo-night';

  // Navigation & Analytics State
  let activeNavBlockIndex = null;
  let topTagsCache = [];
  let currentStatsData = null;
  let nowTickerTimer = null;
  let toastTimer = null;

  // Autocomplete State
  let activeInputEl = null;
  let activeInputIndex = null;
  let activeInputDate = null;
  let acItems = [];
  let selectedAcIndex = -1;
  let acDebounceTimer = null;
  let activeInputOptions = {};

  // Background Timers
  let heatmapRefreshTimer = null;
  let gitStatusPollInterval = null;
  let lastGitError = '';

  // --- DOM Elements ---
  const dateInput = document.getElementById('date-input');
  const weekdayLabel = document.getElementById('date-weekday-label');
  const btnPrevDay = document.getElementById('btn-prev-day');
  const btnNextDay = document.getElementById('btn-next-day');
  const btnToday = document.getElementById('btn-today');
  const btnNow = document.getElementById('btn-now');
  const btnToggleSelectMode = document.getElementById('btn-toggle-select-mode');
  const btnOpenAnalytics = document.getElementById('btn-open-analytics');
  const btnOpenShortcuts = document.getElementById('btn-open-shortcuts');
  const shortcutsModal = document.getElementById('shortcuts-modal');
  const btnCloseShortcuts = document.getElementById('btn-close-shortcuts');
  const quickTagsList = document.getElementById('quick-tags-list');
  const themeSelect = document.getElementById('theme-select');
  const btnQuickFillLastWeek = document.getElementById('btn-quick-fill-lastweek');
  const btnCopyMarkdownRecap = document.getElementById('btn-copy-markdown-recap');
  const btnDownloadMarkdownRecap = document.getElementById('btn-download-markdown-recap');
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

  const autocompleteDropdown = document.getElementById('autocomplete-dropdown');

  // Workspace Elements
  const wsTabs = document.querySelectorAll('.ws-tab');
  const wsPanes = document.querySelectorAll('.workspace-pane');

  // Weekly Grid Elements
  const btnPrevWeek = document.getElementById('btn-prev-week');
  const btnNextWeek = document.getElementById('btn-next-week');
  const btnCurrentWeek = document.getElementById('btn-current-week');
  const btnRefreshWeek = document.getElementById('btn-refresh-week');
  const weeklyRangeLabel = document.getElementById('weekly-range-label');
  const weeklyTableHeaderRow = document.getElementById('weekly-table-header-row');
  const weeklyTableBody = document.getElementById('weekly-table-body');

  // Heatmap Elements
  const heatmapImage = document.getElementById('heatmap-image');
  const heatmapViewport = document.getElementById('heatmap-viewport');
  const btnRefreshHeatmap = document.getElementById('btn-refresh-heatmap');
  const btnClearCategoryFilter = document.getElementById('btn-clear-category-filter');
  const categoriesLegend = document.getElementById('categories-legend');
  const scopeBtns = document.querySelectorAll('.scope-btn');

  // Last Week Elements
  const lwTodayName = document.getElementById('lw-today-name');
  const lwPastName = document.getElementById('lw-past-name');
  const lwHeadToday = document.getElementById('lw-head-today');
  const lwHeadPast = document.getElementById('lw-head-past');
  const btnCopyEntireDay = document.getElementById('btn-copy-entire-day');
  const lastweekRowsContainer = document.getElementById('lastweek-rows-container');

  // Stats Breakdown Elements
  const statRangeBtns = document.querySelectorAll('.stat-range-btn');
  const statsTitleLabel = document.getElementById('stats-title-label');
  const statTotalTracked = document.getElementById('stat-total-tracked');
  const statTrackingRate = document.getElementById('stat-tracking-rate');
  const statTopCat = document.getElementById('stat-top-cat');
  const categoryBarsList = document.getElementById('category-bars-list');
  const topTagsCloud = document.getElementById('top-tags-cloud');

  // Analytics Search Modal Elements
  const analyticsModal = document.getElementById('analytics-modal');
  const btnCloseAnalytics = document.getElementById('btn-close-analytics');
  const analyticsForm = document.getElementById('analytics-form');
  const filterTag = document.getElementById('filter-tag');
  const filterCategory = document.getElementById('filter-category');
  const filterStartDate = document.getElementById('filter-start-date');
  const filterEndDate = document.getElementById('filter-end-date');
  const filterQuery = document.getElementById('filter-query');
  const btnResetAnalytics = document.getElementById('btn-reset-analytics');
  const statSearchHours = document.getElementById('stat-search-hours');
  const statSearchBlocks = document.getElementById('stat-search-blocks');
  const statSearchDays = document.getElementById('stat-search-days');
  const analyticsResults = document.getElementById('analytics-results');

  // Wallpaper & Glass Modal Elements
  const btnOpenWallpaper = document.getElementById('btn-open-wallpaper');
  const wallpaperModal = document.getElementById('wallpaper-modal');
  const btnCloseWallpaper = document.getElementById('btn-close-wallpaper');
  const wallpaperFileInput = document.getElementById('wallpaper-file-input');
  const wallpaperDropzoneTitle = document.getElementById('wallpaper-dropzone-title');
  const wallpaperControls = document.getElementById('wallpaper-controls');
  const wallpaperBlurSlider = document.getElementById('wallpaper-blur-slider');
  const blurVal = document.getElementById('blur-val');
  const wallpaperOpacitySlider = document.getElementById('wallpaper-opacity-slider');
  const opacityVal = document.getElementById('opacity-val');
  const btnRemoveWallpaper = document.getElementById('btn-remove-wallpaper');

  // Tag Directory Modal Elements
  const btnOpenTagDirectory = document.getElementById('btn-open-tag-directory');
  const btnQuickOpenDirectory = document.getElementById('btn-quick-open-directory');
  const tagDirectoryModal = document.getElementById('tag-directory-modal');
  const btnCloseTagDirectory = document.getElementById('btn-close-tag-directory');
  const tagDirectorySearchInput = document.getElementById('tag-directory-search-input');
  const btnClearTagSearch = document.getElementById('btn-clear-tag-search');
  const tagDirectoryGrid = document.getElementById('tag-directory-grid');
  const tagDirectorySummary = document.getElementById('tag-directory-summary');
  let tagDirectoryData = null;

  // Daily Headline Elements
  const dailyHeadlineInput = document.getElementById('daily-headline-input');
  const headlineSaveIndicator = document.getElementById('headline-save-indicator');

  // Timetable & Ghost Elements
  const btnOpenTimetable = document.getElementById('btn-open-timetable');
  const timetableModal = document.getElementById('timetable-modal');
  const btnCloseTimetable = document.getElementById('btn-close-timetable');
  const btnCancelTimetable = document.getElementById('btn-cancel-timetable');
  const btnSaveTimetable = document.getElementById('btn-save-timetable');
  const btnAddTimetableSlot = document.getElementById('btn-add-timetable-slot');
  const ttActiveDayHeading = document.getElementById('tt-active-day-heading');
  const timetableSlotsList = document.getElementById('timetable-slots-list');
  let currentTimetableTemplate = {};
  let activeTimetableDay = 'Monday';

  // Course Targets & Pacing Elements
  const coursePacingList = document.getElementById('course-pacing-list');
  const btnEditCourseTargets = document.getElementById('btn-edit-course-targets');
  const courseTargetsModal = document.getElementById('course-targets-modal');
  const btnCloseCourseTargets = document.getElementById('btn-close-course-targets');
  const btnCancelCourseTargets = document.getElementById('btn-cancel-course-targets');
  const btnSaveCourseTargets = document.getElementById('btn-save-course-targets');
  const courseTargetsForm = document.getElementById('course-targets-form');

  // Chronobiology & Circadian Elements
  const chronotypeBadge = document.getElementById('chronotype-badge');
  const chronoSleepAvg = document.getElementById('chrono-sleep-avg');
  const chronoMidpointWeekday = document.getElementById('chrono-midpoint-weekday');
  const chronoSocialJetlag = document.getElementById('chrono-social-jetlag');
  const chronoPeakWindow = document.getElementById('chrono-peak-window');
  const diurnalBarContainer = document.getElementById('diurnal-bar-container');

  // Obsidian Sync Elements
  const btnSyncObsidian = document.getElementById('btn-sync-obsidian');
  const btnSyncObsidianPane = document.getElementById('btn-sync-obsidian-pane');
  const obsidianSyncMsg = document.getElementById('obsidian-sync-msg');

  // Vim Navigation Elements & State
  const vimStatusPill = document.getElementById('vim-status-pill');
  const vimStatusText = document.getElementById('vim-status-text');
  let vimModeEnabled = localStorage.getItem('mnemosyne_vim') !== 'false';
  let vimMode = 'NORMAL';
  let vimYankBuffer = '';
  let vimVisualStartIndex = null;

  // --- Helper Date & UI Utilities ---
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

  function escapeHtml(str) {
    return str.replace(/[&<>'"]/g, 
      tag => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[tag] || tag)
    );
  }

  // --- Universal Rich Hover Tooltip ---
  const appTooltip = document.getElementById('app-tooltip');

  function showAppTooltip(clientX, clientY, html) {
    if (!appTooltip) return;
    appTooltip.innerHTML = html;
    appTooltip.classList.remove('hidden');
    moveAppTooltip(clientX, clientY);
  }

  function moveAppTooltip(clientX, clientY) {
    if (!appTooltip || appTooltip.classList.contains('hidden')) return;
    const offset = 14;
    let x = clientX + offset;
    let y = clientY + offset;

    const tipRect = appTooltip.getBoundingClientRect();
    const docWidth = window.innerWidth;
    const docHeight = window.innerHeight;

    if (x + tipRect.width > docWidth - 12) {
      x = clientX - tipRect.width - offset;
    }
    if (y + tipRect.height > docHeight - 12) {
      y = clientY - tipRect.height - offset;
    }
    if (x < 10) x = 10;
    if (y < 10) y = 10;

    appTooltip.style.left = `${Math.round(x)}px`;
    appTooltip.style.top = `${Math.round(y)}px`;
  }

  function hideAppTooltip() {
    if (appTooltip) {
      appTooltip.classList.add('hidden');
    }
  }

  // --- Categories & Metadata ---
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
    const activePalette = HEATMAP_PALETTES[currentHeatmapTheme] || {};
    sortedKeys.forEach(code => {
      const info = categoryInfo[code] || MNEMOSYNE_PALETTE[code];
      const color = activePalette[code] || info.color;
      const item = document.createElement('div');
      item.className = 'legend-item';
      if (heatmapCategoryFilter === code) {
        item.classList.add('isolated-active');
      }
      item.innerHTML = `
        <span class="legend-swatch" style="background-color: ${color}"></span>
        <span>${info.name}</span>
      `;
      item.title = `Click to isolate ${info.name} on heatmap`;
      item.addEventListener('click', () => {
        toggleCategoryIsolation(code);
      });
      categoriesLegend.appendChild(item);
    });
  }

  function populateCategoryDropdown() {
    const sortedKeys = Object.keys(categoryInfo).map(Number).sort((a, b) => a - b);
    filterCategory.innerHTML = '<option value="">All Categories</option>';
    sortedKeys.forEach(code => {
      const info = categoryInfo[code] || MNEMOSYNE_PALETTE[code];
      const opt = document.createElement('option');
      opt.value = code;
      opt.textContent = `${code}: ${info.name}`;
      filterCategory.appendChild(opt);
    });
  }

  // --- Toast Notification Helper ---
  function showToast(message) {
    let toast = document.getElementById('app-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'app-toast';
      toast.className = 'app-toast';
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toast.classList.remove('show');
    }, 2400);
  }

  // --- Live 'Now' Indicator & Ticker ---
  function getCurrentBlockIndex() {
    const now = new Date();
    return Math.floor((now.getHours() * 60 + now.getMinutes()) / 30);
  }

  function updateCurrentBlockHighlight() {
    document.querySelectorAll('.block-row.is-current-block').forEach(r => {
      r.classList.remove('is-current-block');
      const badge = r.querySelector('.now-tag-badge');
      if (badge) badge.remove();
    });

    if (currentDate === getLocalDateString()) {
      const nowIdx = getCurrentBlockIndex();
      const row = document.getElementById(`block-row-${nowIdx}`);
      if (row) {
        row.classList.add('is-current-block');
        const timeEl = row.querySelector('.block-time');
        if (timeEl && !timeEl.querySelector('.now-tag-badge')) {
          const badge = document.createElement('span');
          badge.className = 'now-tag-badge';
          badge.textContent = 'NOW';
          timeEl.appendChild(badge);
        }
      }
    }
  }

  async function jumpToNow() {
    const todayStr = getLocalDateString();
    if (currentDate !== todayStr) {
      await loadBlocksForDate(todayStr);
    }
    const nowIdx = getCurrentBlockIndex();
    activeNavBlockIndex = nowIdx;
    const row = document.getElementById(`block-row-${nowIdx}`);
    if (row) {
      row.scrollIntoView({ behavior: 'smooth', block: 'center' });
      highlightNavBlock(nowIdx);
      const input = row.querySelector('.block-input');
      if (input) {
        input.focus();
        showToast(`⏱️ Jumped to Current Block (${STANDARD_TIME_LABELS[nowIdx] || ''})`);
      }
    }
  }

  function highlightNavBlock(idx) {
    document.querySelectorAll('.block-row').forEach(r => r.style.outline = 'none');
    const row = document.getElementById(`block-row-${idx}`);
    if (row) {
      row.style.outline = '2px solid var(--accent-purple)';
      row.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  // --- Quick-Tap Frequent Tags (Today - 30 Days) ---
  async function loadQuickTags() {
    if (!quickTagsList) return;
    try {
      const targetDate = currentDate || getLocalDateString();
      const res = await fetch(`/api/top-tags?limit=10&days=30&date=${encodeURIComponent(targetDate)}`);
      if (!res.ok) return;
      const data = await res.json();
      topTagsCache = data.tags || [];
      renderQuickTags();
    } catch (e) {
      console.warn('Could not load quick tags:', e);
    }
  }

  function renderQuickTags() {
    if (!quickTagsList) return;
    quickTagsList.innerHTML = '';
    if (!topTagsCache.length) {
      quickTagsList.innerHTML = '<span class="quick-tags-loading">No frequent tags yet</span>';
      return;
    }

    topTagsCache.forEach(item => {
      const btn = document.createElement('button');
      btn.className = 'quick-tag-chip';
      btn.type = 'button';
      btn.title = `${item.category_name} (${item.count} blocks) - Click to append #${item.tag}`;
      btn.innerHTML = `<span class="quick-tag-dot" style="background:${item.color}"></span>#${item.tag}`;
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        insertQuickTag(item.tag);
      });
      quickTagsList.appendChild(btn);
    });
  }

  function insertQuickTag(tag) {
    const tagText = `#${tag} `;

    // 1. If an input is currently active
    if (activeInputEl && document.activeElement === activeInputEl) {
      const cur = activeInputEl.value;
      const pos = activeInputEl.selectionStart || cur.length;
      activeInputEl.value = cur.slice(0, pos) + tagText + cur.slice(pos);
      activeInputEl.dispatchEvent(new Event('input', { bubbles: true }));
      activeInputEl.focus();
      showToast(`Added #${tag}`);
      return;
    }

    // 2. If batch bar is open
    if (!batchActionBar.classList.contains('hidden') && batchEntryInput) {
      batchEntryInput.value = (batchEntryInput.value ? batchEntryInput.value.trim() + ' ' : '') + tagText;
      batchEntryInput.focus();
      showToast(`Added #${tag} to selection`);
      return;
    }

    // 3. Fallback: targeted navigation block or current block
    const targetIdx = (activeNavBlockIndex !== null) ? activeNavBlockIndex : getCurrentBlockIndex();
    const input = document.getElementById(`block-input-${targetIdx}`);
    if (input) {
      input.value = (input.value ? input.value.trim() + ' ' : '') + tagText;
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.focus();
      handleBlockBlur(targetIdx, input.value);
      showToast(`Logged #${tag} to ${STANDARD_TIME_LABELS[targetIdx] || 'block'}`);
    }
  }

  // --- Daily Timeline Loading & Rendering ---
  async function loadBlocksForDate(dateStr) {
    currentDate = dateStr;
    dateInput.value = dateStr;
    weekdayLabel.textContent = getWeekdayName(dateStr);
    clearSelection();
    hideAutocomplete();

    blocksList.innerHTML = '<div class="loading-placeholder">Loading 48 time blocks...</div>';

    try {
      const res = await fetch(`/api/blocks?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      dayBlocks = data.blocks || [];
      renderDailyTimeline();
      loadQuickTags();
      loadHeadlineForDate(dateStr);

      // Refresh whichever pane is currently visible
      refreshActivePane();
    } catch (err) {
      console.error('Error loading blocks:', err);
      blocksList.innerHTML = `<div class="loading-placeholder" style="color: var(--accent-red)">Failed to load blocks for ${dateStr}</div>`;
    }
  }

  function renderDailyTimeline() {
    blocksList.innerHTML = '';
    originalValues.clear();

    let filledCount = 0;

    dayBlocks.forEach((block, idx) => {
      originalValues.set(idx, block.entry || '');
      const isFilled = !!(block.entry && block.entry.trim());
      if (isFilled) filledCount++;

      const cat = isFilled
        ? (categoryInfo[block.primary_category_code] || MNEMOSYNE_PALETTE[block.primary_category_code] || MNEMOSYNE_PALETTE['-1'])
        : null;

      const row = document.createElement('div');
      row.className = 'block-row';
      row.id = `block-row-${idx}`;
      row.dataset.index = idx;
      if (isFilled && block.primary_category_code === -1) {
        row.classList.add('block-row-unmatched');
      }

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
      if (isFilled && cat) {
        catIndicator.style.backgroundColor = cat.color;
      } else {
        catIndicator.classList.add('empty-indicator');
        catIndicator.style.backgroundColor = 'transparent';
      }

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

      // Attach autocomplete listeners
      bindAutocompleteToInput(input, idx, currentDate);

      // Extracted tag chips
      const tagsWrap = document.createElement('div');
      tagsWrap.className = 'block-tags-wrap';
      tagsWrap.id = `block-tags-${idx}`;
      renderTagChips(tagsWrap, block.all_tags || []);

      inputWrap.appendChild(input);
      inputWrap.appendChild(tagsWrap);

      // Tooltip on time badge and category indicator
      const attachBlockTooltip = (targetEl) => {
        targetEl.addEventListener('mouseenter', (e) => {
          const isF = !!(block.entry && block.entry.trim());
          let catHtml = '';
          if (isF && cat) {
            catHtml = `
              <div class="tooltip-cat-badge">
                <span class="tooltip-cat-dot" style="background-color: ${cat.color}"></span>
                <span>${cat.name} (Cat ${block.primary_category_code})</span>
              </div>
              <div class="tooltip-entry-body">"${escapeHtml(block.entry)}"</div>
              ${(block.all_tags || []).length > 0 ? `<div class="tooltip-tags-row">${block.all_tags.map(t => `<span class="tooltip-tag-pill">#${escapeHtml(t)}</span>`).join('')}</div>` : ''}
            `;
          } else {
            catHtml = `<div style="color: var(--text-muted); font-style: italic; margin-top: 2px;">Unfilled block (Click to log)</div>`;
          }
          const html = `
            <div class="tooltip-meta-row">
              <span>📅 ${currentDate}</span>
              <span>⏱️ ${block.time_label}</span>
            </div>
            ${catHtml}
          `;
          showAppTooltip(e.clientX, e.clientY, html);
        });
        targetEl.addEventListener('mousemove', (e) => {
          moveAppTooltip(e.clientX, e.clientY);
        });
        targetEl.addEventListener('mouseleave', hideAppTooltip);
      };
      attachBlockTooltip(timeBadge);
      attachBlockTooltip(catIndicator);

      row.appendChild(dragHandle);
      row.appendChild(timeBadge);
      row.appendChild(catIndicator);
      row.appendChild(inputWrap);

      // Listeners for Input Navigation & Auto-save
      input.addEventListener('focus', () => {
        setVimMode('INSERT');
        if (!isSelectModeActive && selectedIndices.size <= 1) {
          clearSelection();
        }
      });

      input.addEventListener('blur', () => {
        setVimMode('NORMAL');
        // Delay blur slightly so autocomplete clicks register
        setTimeout(() => {
          handleBlockBlur(idx, input.value);
        }, 150);
      });

      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          input.blur();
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
        if (e.target === input && !isSelectModeActive && selectedIndices.size <= 1) {
          return;
        }

        if (isSelectModeActive) {
          e.preventDefault();
          toggleBlockSelection(idx);
          return;
        }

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

      // Mobile Touch Handling
      row.addEventListener('touchstart', (e) => {
        if (isSelectModeActive) {
          e.preventDefault();
          toggleBlockSelection(idx);
        }
      }, { passive: false });

      blocksList.appendChild(row);
    });

    timelineSummary.textContent = `${filledCount}/48 Tracked · ${(filledCount * 0.5).toFixed(1)}h logged`;
    updateCurrentBlockHighlight();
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
    let trimmed = newValue.trim();
    if (typeof applyTagMacrosOnSave === 'function') {
      const expanded = applyTagMacrosOnSave(trimmed);
      if (expanded !== trimmed) {
        trimmed = expanded;
        const inp = document.getElementById(`block-input-${idx}`);
        if (inp) inp.value = trimmed;
      }
    }
    const oldVal = originalValues.get(idx) || '';

    if (trimmed === oldVal.trim()) {
      return;
    }

    setSaveStatus('saving');

    try {
      const payload = {
        date: currentDate,
        updates: [{ block_index: idx, entry: trimmed }]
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
        const isFilled = !!(updated.entry && updated.entry.trim());
        const cat = isFilled
          ? (categoryInfo[updated.primary_category_code] || MNEMOSYNE_PALETTE[updated.primary_category_code] || MNEMOSYNE_PALETTE['-1'])
          : null;
        const catEl = document.getElementById(`block-cat-${idx}`);
        const rowEl = document.getElementById(`block-row-${idx}`);
        if (rowEl) {
          rowEl.classList.remove('is-ghost');
          const ghostBtn = rowEl.querySelector('.ghost-accept-btn');
          if (ghostBtn) ghostBtn.remove();
          if (isFilled && updated.primary_category_code === -1) {
            rowEl.classList.add('block-row-unmatched');
          } else {
            rowEl.classList.remove('block-row-unmatched');
          }
        }
        if (catEl) {
          if (isFilled && cat) {
            catEl.classList.remove('empty-indicator');
            catEl.style.backgroundColor = cat.color;
          } else {
            catEl.classList.add('empty-indicator');
            catEl.style.backgroundColor = 'transparent';
          }
        }

        const tagsEl = document.getElementById(`block-tags-${idx}`);
        if (tagsEl) {
          renderTagChips(tagsEl, updated.all_tags || []);
        }

        let filledCount = dayBlocks.filter(b => b.entry && b.entry.trim()).length;
        timelineSummary.textContent = `${filledCount}/48 Tracked · ${(filledCount * 0.5).toFixed(1)}h logged`;

        setSaveStatus('saved');
        scheduleHeatmapRefresh();

        // Also update weekly grid if visible
        if (activePaneId === 'pane-weekly') {
          updateWeeklyGridCell(currentDate, idx, updated);
        }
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
        const rowEl = document.getElementById(`block-row-${idx}`);
        const isFilled = !!(b.entry && b.entry.trim());
        if (rowEl) {
          if (isFilled && b.primary_category_code === -1) {
            rowEl.classList.add('block-row-unmatched');
          } else {
            rowEl.classList.remove('block-row-unmatched');
          }
        }
        if (catEl) {
          if (isFilled && cat) {
            catEl.classList.remove('empty-indicator');
            catEl.style.backgroundColor = cat.color;
          } else {
            catEl.classList.add('empty-indicator');
            catEl.style.backgroundColor = 'transparent';
          }
        }

        const tagsEl = document.getElementById(`block-tags-${idx}`);
        if (tagsEl) {
          renderTagChips(tagsEl, b.all_tags || []);
        }

        if (activePaneId === 'pane-weekly') {
          updateWeeklyGridCell(currentDate, idx, b);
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

  async function appendBatchSelection() {
    const text = batchEntryInput.value.trim();
    if (!text || selectedIndices.size === 0) return;

    setSaveStatus('saving', 'Appending Tag...');

    const sortedIndices = Array.from(selectedIndices).sort((a, b) => a - b);
    const updates = sortedIndices.map(idx => {
      const existing = (dayBlocks[idx]?.entry || '').trim();
      const newEntry = existing ? `${existing} ${text}` : text;
      return {
        block_index: idx,
        entry: newEntry
      };
    });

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
        const rowEl = document.getElementById(`block-row-${idx}`);
        const isFilled = !!(b.entry && b.entry.trim());
        if (rowEl) {
          if (isFilled && b.primary_category_code === -1) {
            rowEl.classList.add('block-row-unmatched');
          } else {
            rowEl.classList.remove('block-row-unmatched');
          }
        }
        if (catEl) {
          if (isFilled && cat) {
            catEl.classList.remove('empty-indicator');
            catEl.style.backgroundColor = cat.color;
          } else {
            catEl.classList.add('empty-indicator');
            catEl.style.backgroundColor = 'transparent';
          }
        }

        const tagsEl = document.getElementById(`block-tags-${idx}`);
        if (tagsEl) {
          renderTagChips(tagsEl, b.all_tags || []);
        }

        if (activePaneId === 'pane-weekly') {
          updateWeeklyGridCell(currentDate, idx, b);
        }
      });

      let filledCount = dayBlocks.filter(b => b.entry && b.entry.trim()).length;
      timelineSummary.textContent = `${filledCount}/48 Tracked · ${(filledCount * 0.5).toFixed(1)}h logged`;

      setSaveStatus('saved', 'Batch Appended');
      clearSelection();
      scheduleHeatmapRefresh();
      loadTopTags();
      showToast(`Appended '${text}' to ${updates.length} blocks!`);
    } catch (err) {
      console.error('Batch append error:', err);
      setSaveStatus('error', 'Append Failed');
    }
  }

  // --- Smart Autocomplete System ---
  function bindAutocompleteToInput(inputEl, blockIdx = null, targetDate = null, options = {}) {
    if (!inputEl) return;

    inputEl.addEventListener('input', () => {
      activeInputEl = inputEl;
      activeInputIndex = blockIdx;
      activeInputDate = targetDate;
      activeInputOptions = options || {};
      triggerAutocomplete();
    });

    inputEl.addEventListener('keydown', (e) => {
      if (autocompleteDropdown.classList.contains('hidden')) {
        return;
      }

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        navigateAutocomplete(1);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        navigateAutocomplete(-1);
      } else if (e.key === 'Tab') {
        if (selectedAcIndex >= 0 && selectedAcIndex < acItems.length) {
          e.preventDefault();
          selectAutocompleteItem(acItems[selectedAcIndex]);
        } else if (selectedAcIndex === -1 && acItems.length > 0) {
          e.preventDefault();
          selectAutocompleteItem(acItems[0]);
        }
      } else if (e.key === 'Enter') {
        if (selectedAcIndex >= 0 && selectedAcIndex < acItems.length) {
          e.preventDefault();
          e.stopPropagation();
          selectAutocompleteItem(acItems[selectedAcIndex]);
        } else {
          hideAutocomplete();
        }
      } else if (e.key === 'Escape') {
        hideAutocomplete();
      }
    });

    inputEl.addEventListener('focus', () => {
      activeInputEl = inputEl;
      activeInputIndex = blockIdx;
      activeInputDate = targetDate;
      activeInputOptions = options || {};
      // Immediately open smart suggestions when clicking or focusing any cell
      triggerAutocomplete(0);
    });

    inputEl.addEventListener('click', () => {
      activeInputEl = inputEl;
      activeInputIndex = blockIdx;
      activeInputDate = targetDate;
      activeInputOptions = options || {};
      triggerAutocomplete(0);
    });
  }

  function triggerAutocomplete(delay = 120) {
    if (acDebounceTimer) clearTimeout(acDebounceTimer);

    const executeFetch = async () => {
      if (!activeInputEl) return;
      const val = activeInputEl.value;

      // Extract current word or tag around cursor
      const cursor = activeInputEl.selectionStart || val.length;
      const textBefore = val.slice(0, cursor);
      const tagMatch = textBefore.match(/(#[a-zA-Z0-9_&]*)$/);

      let query = '';
      if (tagMatch) {
        query = tagMatch[1]; // Includes '#' prefix so backend knows it's a tag query
      } else {
        query = val.trim();
      }

      try {
        let url = `/api/suggestions?date=${encodeURIComponent(activeInputDate || currentDate)}`;
        if (activeInputIndex !== null && activeInputIndex !== undefined) {
          url += `&block_index=${activeInputIndex}`;
        }
        if (query) {
          url += `&q=${encodeURIComponent(query)}`;
        }

        const res = await fetch(url);
        if (!res.ok) return;
        const data = await res.json();
        renderAutocomplete(data, query, !!tagMatch);
      } catch (err) {
        console.warn('Autocomplete fetch failed:', err);
      }
    };

    if (delay === 0) {
      executeFetch();
    } else {
      acDebounceTimer = setTimeout(executeFetch, delay);
    }
  }

  function renderAutocomplete(data, query, isTagTyping = false) {
    if (!activeInputEl) return;

    acItems = [];
    autocompleteDropdown.innerHTML = '';

    const isBatchMode = (activeInputIndex === null);
    const hasLastWeek = !isBatchMode && !isTagTyping && !!data.last_week_entry;
    const hasRecurrence = !isBatchMode && !isTagTyping && data.recurrence_suggestions && data.recurrence_suggestions.length > 0;
    const hasTags = data.matching_tags && data.matching_tags.length > 0;

    if (!hasLastWeek && !hasRecurrence && !hasTags) {
      hideAutocomplete();
      return;
    }

    // 1. Same time last week (7d prior)
    if (hasLastWeek) {
      const secHeader = document.createElement('div');
      secHeader.className = 'ac-section-header';
      secHeader.textContent = `💡 ${data.last_week_entry.label}`;
      autocompleteDropdown.appendChild(secHeader);

      const item = data.last_week_entry;
      item._type = 'full_entry';
      acItems.push(item);

      const itemEl = createAcItemElement(item, acItems.length - 1);
      autocompleteDropdown.appendChild(itemEl);
    }

    // 2. Frequent on this weekday
    if (hasRecurrence) {
      const secHeader = document.createElement('div');
      secHeader.className = 'ac-section-header';
      secHeader.textContent = '🔄 Recurring Routine';
      autocompleteDropdown.appendChild(secHeader);

      data.recurrence_suggestions.forEach(item => {
        item._type = 'full_entry';
        acItems.push(item);
        const itemEl = createAcItemElement(item, acItems.length - 1);
        autocompleteDropdown.appendChild(itemEl);
      });
    }

    // 3. Matching Hashtags
    if (hasTags) {
      const secHeader = document.createElement('div');
      secHeader.className = 'ac-section-header';
      secHeader.textContent = isTagTyping ? '🏷️ Tag Suggestions' : (!query ? '🏷️ Frequent Tags' : '🏷️ Matching Tags');
      autocompleteDropdown.appendChild(secHeader);

      data.matching_tags.slice(0, 10).forEach(tagItem => {
        tagItem._type = 'tag';
        acItems.push(tagItem);
        const itemEl = createAcItemElement(tagItem, acItems.length - 1);
        autocompleteDropdown.appendChild(itemEl);
      });
    }

    // Position dropdown fixed relative to viewport
    const rect = activeInputEl.getBoundingClientRect();
    const dropdownHeight = 220;
    const pad = 6;
    let top = 0;
    if (rect.bottom + dropdownHeight > window.innerHeight) {
      top = Math.max(10, rect.top - dropdownHeight - pad);
    } else {
      top = rect.bottom + pad;
    }
    const left = Math.max(10, Math.min(rect.left, window.innerWidth - 300));
    autocompleteDropdown.style.left = `${Math.round(left)}px`;
    autocompleteDropdown.style.top = `${Math.round(top)}px`;
    autocompleteDropdown.style.minWidth = `${Math.max(260, Math.min(rect.width, 420))}px`;
    autocompleteDropdown.classList.remove('hidden');

    selectedAcIndex = -1;
    highlightAcItem(selectedAcIndex);
  }

  function createAcItemElement(item, index) {
    const el = document.createElement('div');
    el.className = 'ac-item';
    el.dataset.index = index;

    if (item._type === 'full_entry') {
      el.innerHTML = `
        <span class="ac-recurrence-entry">${escapeHtml(item.entry)}</span>
        <div class="ac-meta">
          <span class="ac-badge" style="background-color: ${item.color}">${item.category_name}</span>
          <span class="ac-hint">[Tab]</span>
        </div>
      `;
    } else {
      el.innerHTML = `
        <span class="ac-tag-name">#${item.tag}</span>
        <div class="ac-meta">
          <span class="ac-badge" style="background-color: ${item.color}">${item.category_name}</span>
          <span class="ac-hint">${item.count}x</span>
        </div>
      `;
    }

    el.addEventListener('mousedown', (e) => {
      e.preventDefault();
      selectAutocompleteItem(item);
    });

    return el;
  }

  function navigateAutocomplete(dir) {
    if (acItems.length === 0) return;
    selectedAcIndex = (selectedAcIndex + dir + acItems.length) % acItems.length;
    highlightAcItem(selectedAcIndex);
  }

  function highlightAcItem(index) {
    const els = autocompleteDropdown.querySelectorAll('.ac-item');
    els.forEach((el, idx) => {
      if (idx === index) {
        el.classList.add('selected');
        el.scrollIntoView({ block: 'nearest' });
      } else {
        el.classList.remove('selected');
      }
    });
  }

  function selectAutocompleteItem(item) {
    if (!activeInputEl) return;

    const isTagOnlyInput = !!(activeInputOptions && activeInputOptions.tagOnly);

    if (item._type === 'full_entry' && !isTagOnlyInput) {
      activeInputEl.value = item.entry;
    } else {
      if (isTagOnlyInput) {
        activeInputEl.value = item.tag;
      } else {
        const cur = activeInputEl.value;
        const cursor = activeInputEl.selectionStart || cur.length;
        const textBefore = cur.slice(0, cursor);
        const textAfter = cur.slice(cursor);
        const replaced = textBefore.replace(/(?:#)?[a-zA-Z0-9_&]*$/, `#${item.tag} `);
        activeInputEl.value = replaced + textAfter;
        activeInputEl.setSelectionRange(replaced.length, replaced.length);
      }
    }
    activeInputEl.focus();
    activeInputEl.dispatchEvent(new Event('input', { bubbles: true }));

    hideAutocomplete();
  }

  function hideAutocomplete() {
    autocompleteDropdown.classList.add('hidden');
    acItems = [];
    selectedAcIndex = -1;
  }

  // --- Workspace Tabs & Panes Routing ---
  function initWorkspaceTabs() {
    wsTabs.forEach(tab => {
      tab.addEventListener('click', () => {
        const paneId = tab.dataset.pane;
        switchWorkspacePane(paneId);
      });
    });
  }

  function switchWorkspacePane(paneId) {
    activePaneId = paneId;
    wsTabs.forEach(t => t.classList.toggle('active', t.dataset.pane === paneId));
    wsPanes.forEach(p => p.classList.toggle('active', p.id === paneId));

    // Heatmap theme picker is ONLY visible when on the Heatmap tab
    const heatmapHeaderWrap = document.getElementById('heatmap-theme-header-wrap');
    if (heatmapHeaderWrap) {
      if (paneId === 'pane-heatmap') {
        heatmapHeaderWrap.classList.remove('hidden');
      } else {
        heatmapHeaderWrap.classList.add('hidden');
      }
    }

    refreshActivePane();
  }

  function refreshActivePane() {
    if (activePaneId === 'pane-weekly') {
      loadWeeklySpreadsheet(weeklyTargetDate || currentDate);
    } else if (activePaneId === 'pane-heatmap') {
      updateHeatmapImage();
    } else if (activePaneId === 'pane-lastweek') {
      loadLastWeekComparison(currentDate);
    } else if (activePaneId === 'pane-stats') {
      loadStatsBreakdown(currentDate, activeStatRange);
    } else if (activePaneId === 'pane-month') {
      if (typeof loadMonthView === 'function') loadMonthView(monthViewYear, monthViewMonth);
    } else if (activePaneId === 'pane-yaag') {
      if (typeof loadYaagView === 'function') loadYaagView(yaagViewYear);
    } else if (activePaneId === 'pane-sleep-lab') {
      if (typeof loadSleepLab === 'function') loadSleepLab(sleepLabDays);
    }
  }

  function showPaneLoader(paneId, title = 'Computing Telemetry...', subtitle = 'Processing longitudinal data') {
    const pane = document.getElementById(paneId);
    if (!pane) return;
    let overlay = pane.querySelector('.pane-loading-overlay');
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.className = 'pane-loading-overlay';
      overlay.innerHTML = `
        <div class="pane-loading-card">
          <div class="mnemosyne-spinner"></div>
          <div class="pane-loading-title"></div>
          <div class="pane-loading-sub"></div>
          <div class="pane-loading-bar"></div>
        </div>
      `;
      pane.appendChild(overlay);
    }
    const titleEl = overlay.querySelector('.pane-loading-title');
    const subEl = overlay.querySelector('.pane-loading-sub');
    if (titleEl) titleEl.textContent = title;
    if (subEl) subEl.textContent = subtitle;
    overlay.style.display = 'flex';
  }

  function hidePaneLoader(paneId) {
    const pane = document.getElementById(paneId);
    if (!pane) return;
    const overlay = pane.querySelector('.pane-loading-overlay');
    if (overlay) overlay.style.display = 'none';
  }

  // ==========================================================================
  // Pane 1: Weekly Spreadsheet Matrix Grid (The Google Sheets Experience)
  // ==========================================================================
  async function loadWeeklySpreadsheet(dateStr) {
    weeklyTargetDate = dateStr;
    try {
      const res = await fetch(`/api/week?date=${encodeURIComponent(dateStr)}&view=${encodeURIComponent(gridHorizonView)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      weeklyData = await res.json();
      renderWeeklySpreadsheet();
    } catch (err) {
      console.error('Failed to load weekly grid:', err);
    }
  }

  function renderWeeklySpreadsheet() {
    if (!weeklyData || !weeklyData.days) return;

    weeklyRangeLabel.textContent = weeklyData.range_label || `Range: ${weeklyData.week_start} → ${weeklyData.week_end}`;

    // Update dynamic Today+6 button with exact weekday range (e.g. Tue–Mon)
    const btnForward7 = document.getElementById('btn-view-forward7');
    if (btnForward7) {
      if (weeklyData.days && weeklyData.days.length >= 7 && (gridHorizonView === 'calendar' || gridHorizonView === 'forward7')) {
        const startW = weeklyData.days[0].weekday_short;
        const endW = weeklyData.days[6].weekday_short;
        btnForward7.textContent = `${startW}–${endW}`;
        btnForward7.title = `Forward 7 days starting from selected date (${weeklyData.days[0].date} → ${weeklyData.days[6].date})`;
      } else {
        const [y, m, d] = (weeklyTargetDate || currentDate).split('-').map(Number);
        const refD = new Date(y, m - 1, d);
        const endD = new Date(y, m - 1, d + 6);
        const sW = refD.toLocaleDateString('en-US', { weekday: 'short' });
        const eW = endD.toLocaleDateString('en-US', { weekday: 'short' });
        btnForward7.textContent = `${sW}–${eW}`;
      }
    }

    // 1. Build Header Row
    weeklyTableHeaderRow.innerHTML = '<th class="time-col-header">Time Block</th>';
    const dayCount = (weeklyData.days && weeklyData.days.length) ? weeklyData.days.length : 7;
    const colWidthStyle = `calc((100% - 85px) / ${dayCount})`;
    weeklyData.days.forEach(day => {
      const th = document.createElement('th');
      th.className = 'weekly-day-header';
      th.style.width = colWidthStyle;
      th.style.maxWidth = colWidthStyle;
      if (day.is_target) th.classList.add('target-day');

      const headlineBadge = day.headline
        ? `<div class="week-col-headline" title="${escapeHtml(day.headline)}">📰 ${escapeHtml(day.headline)}</div>`
        : '';
      th.innerHTML = `
        <span class="day-header-title">${day.weekday_short}</span>
        <span class="day-header-date">${day.date.slice(5)}</span>
        <span class="day-header-hours">${day.total_hours.toFixed(1)}h</span>
        ${headlineBadge}
      `;
      th.title = `Click to switch Daily Timeline to ${day.date}`;
      th.addEventListener('click', () => {
        loadBlocksForDate(day.date);
      });

      const hlElem = th.querySelector('.week-col-headline');
      if (hlElem) {
        hlElem.addEventListener('click', (e) => {
          e.stopPropagation();
        });
        hlElem.addEventListener('wheel', (e) => {
          if (e.deltaY !== 0) {
            hlElem.scrollLeft += e.deltaY;
            e.preventDefault();
            e.stopPropagation();
          }
        }, { passive: false });

        if (day.headline) {
          hlElem.addEventListener('mouseenter', (e) => {
            const activeSlots = (day.blocks || []).filter(b => b.entry && b.entry.trim()).length;
            const html = `
              <div class="tooltip-meta-row">
                <span>📰 Daily Narrative Headline</span>
                <span>📅 ${day.date} (${day.weekday_short || ''})</span>
              </div>
              <div class="tooltip-entry-body" style="font-size: 13px; font-weight: 600; color: var(--text-primary); margin: 6px 0; line-height: 1.45;">
                "${escapeHtml(day.headline)}"
              </div>
              <div style="font-size: 11px; color: var(--text-muted); display: flex; justify-content: space-between; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 5px; margin-top: 6px;">
                <span>Total Logged: <strong style="color:var(--accent-blue);">${day.total_hours.toFixed(1)}h</strong></span>
                <span>Active Slots: <strong style="color:var(--text-normal);">${activeSlots}/48</strong></span>
              </div>
            `;
            showAppTooltip(e.clientX, e.clientY, html);
          });
          hlElem.addEventListener('mousemove', (e) => moveAppTooltip(e.clientX, e.clientY));
          hlElem.addEventListener('mouseleave', hideAppTooltip);
        }
      }
      weeklyTableHeaderRow.appendChild(th);
    });

    // 2. Build 48 Rows
    weeklyTableBody.innerHTML = '';
    for (let blockIdx = 0; blockIdx < 48; blockIdx++) {
      const tr = document.createElement('tr');

      // Time Column
      const timeTd = document.createElement('td');
      timeTd.className = 'time-cell';
      const timeLabel = weeklyData.days[0].blocks[blockIdx].time_label;
      timeTd.textContent = timeLabel;
      tr.appendChild(timeTd);

      // Day Cells
      weeklyData.days.forEach(day => {
        const block = day.blocks[blockIdx];
        const td = document.createElement('td');
        const cell = document.createElement('div');
        cell.className = 'weekly-cell';
        cell.id = `weekly-cell-${day.date}-${blockIdx}`;

        const isFilled = !!(block.entry && block.entry.trim());
        const cat = isFilled
          ? (categoryInfo[block.primary_category_code] || MNEMOSYNE_PALETTE[block.primary_category_code] || MNEMOSYNE_PALETTE['-1'])
          : null;

        if (isFilled && cat) {
          cell.classList.add('filled');
          cell.style.borderLeft = `3px solid ${cat.color}`;
          if (block.primary_category_code === -1) {
            cell.classList.add('unmatched-error');
          } else {
            cell.classList.remove('unmatched-error');
          }
        } else {
          cell.classList.remove('filled');
          cell.classList.remove('unmatched-error');
          cell.style.borderLeft = 'none';
        }

        const content = document.createElement('div');
        content.className = 'weekly-cell-content';

        const dot = document.createElement('span');
        dot.className = 'weekly-cat-dot';
        if (isFilled && cat) {
          dot.style.display = '';
          dot.style.backgroundColor = cat.color;
        } else {
          dot.style.display = 'none';
        }

        const input = document.createElement('input');
        input.type = 'text';
        input.className = 'weekly-input';
        input.value = block.entry || '';
        input.placeholder = '—';

        // Bind autocomplete to weekly cell inputs as well!
        bindAutocompleteToInput(input, blockIdx, day.date);

        input.addEventListener('blur', () => {
          handleWeeklyCellBlur(day.date, blockIdx, input.value);
        });

        input.addEventListener('keydown', (e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            input.blur();
          }
        });

        content.appendChild(dot);
        content.appendChild(input);
        cell.appendChild(content);

        // Tooltip on weekly cell hover
        cell.addEventListener('mouseenter', (e) => {
          const isF = !!(block.entry && block.entry.trim());
          let catHtml = '';
          if (isF && cat) {
            catHtml = `
              <div class="tooltip-cat-badge">
                <span class="tooltip-cat-dot" style="background-color: ${cat.color}"></span>
                <span>${cat.name} (Cat ${block.primary_category_code})</span>
              </div>
              <div class="tooltip-entry-body">"${escapeHtml(block.entry)}"</div>
              ${(block.all_tags || []).length > 0 ? `<div class="tooltip-tags-row">${block.all_tags.map(t => `<span class="tooltip-tag-pill">#${escapeHtml(t)}</span>`).join('')}</div>` : ''}
            `;
          } else {
            catHtml = `<div style="color: var(--text-muted); font-style: italic; margin-top: 2px;">Empty slot (Click to edit)</div>`;
          }
          const html = `
            <div class="tooltip-meta-row">
              <span>📅 ${day.date} (${day.weekday_short || ''})</span>
              <span>⏱️ ${block.time_label}</span>
            </div>
            ${catHtml}
          `;
          showAppTooltip(e.clientX, e.clientY, html);
        });
        cell.addEventListener('mousemove', (e) => {
          moveAppTooltip(e.clientX, e.clientY);
        });
        cell.addEventListener('mouseleave', hideAppTooltip);

        cell.addEventListener('click', (e) => {
          if (e.target !== input) {
            input.focus();
          }
        });

        td.appendChild(cell);
        tr.appendChild(td);
      });

      weeklyTableBody.appendChild(tr);
    }
  }

  async function handleWeeklyCellBlur(dateStr, blockIdx, newValue) {
    let trimmed = newValue.trim();
    if (typeof applyTagMacrosOnSave === 'function') {
      trimmed = applyTagMacrosOnSave(trimmed);
    }
    setSaveStatus('saving');

    try {
      const payload = {
        date: dateStr,
        updates: [{ block_index: blockIdx, entry: trimmed }]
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
        updateWeeklyGridCell(dateStr, blockIdx, updated);
        setSaveStatus('saved');
        scheduleHeatmapRefresh();

        // If updated day is the currently viewed date on the left timeline, update left block
        if (dateStr === currentDate) {
          dayBlocks[blockIdx] = updated;
          originalValues.set(blockIdx, updated.entry);
          const leftInput = document.getElementById(`block-input-${blockIdx}`);
          if (leftInput) leftInput.value = updated.entry;
          const leftCat = document.getElementById(`block-cat-${blockIdx}`);
          const cat = categoryInfo[updated.primary_category_code] || MNEMOSYNE_PALETTE[updated.primary_category_code] || MNEMOSYNE_PALETTE['-1'];
          if (leftCat) leftCat.style.backgroundColor = cat.color;
          const leftTags = document.getElementById(`block-tags-${blockIdx}`);
          if (leftTags) renderTagChips(leftTags, updated.all_tags || []);
        }
      }
    } catch (err) {
      console.error('Weekly cell save failed:', err);
      setSaveStatus('error', 'Save Failed');
    }
  }

  function updateWeeklyGridCell(dateStr, blockIdx, updatedBlock) {
    const cell = document.getElementById(`weekly-cell-${dateStr}-${blockIdx}`);
    if (!cell) return;

    const isFilled = !!(updatedBlock.entry && updatedBlock.entry.trim());
    const cat = isFilled
      ? (categoryInfo[updatedBlock.primary_category_code] || MNEMOSYNE_PALETTE[updatedBlock.primary_category_code] || MNEMOSYNE_PALETTE['-1'])
      : null;
    const dot = cell.querySelector('.weekly-cat-dot');
    const input = cell.querySelector('.weekly-input');

    if (input) input.value = updatedBlock.entry || '';

    if (isFilled && cat) {
      cell.classList.add('filled');
      cell.style.borderLeft = `3px solid ${cat.color}`;
      if (updatedBlock.primary_category_code === -1) {
        cell.classList.add('unmatched-error');
      } else {
        cell.classList.remove('unmatched-error');
      }
      if (dot) {
        dot.style.display = '';
        dot.style.backgroundColor = cat.color;
      }
    } else {
      cell.classList.remove('filled');
      cell.classList.remove('unmatched-error');
      cell.style.borderLeft = 'none';
      if (dot) {
        dot.style.display = 'none';
      }
    }
  }

  // ==========================================================================
  // Theme Switching System
  // ==========================================================================
  function applyTheme(themeName) {
    currentTheme = themeName || 'tokyo-night';
    document.documentElement.setAttribute('data-theme', currentTheme);
    if (themeSelect) {
      themeSelect.value = currentTheme;
    }
    localStorage.setItem('mnemosyne_theme', currentTheme);
  }

  // ==========================================================================
  // Dedicated Heatmap Palette Switching System
  // ==========================================================================
  function applyHeatmapTheme(themeName) {
    currentHeatmapTheme = themeName || 'tokyo-night';
    localStorage.setItem('mnemosyne_heatmap_theme', currentHeatmapTheme);
    const headerSelect = document.getElementById('heatmap-theme-select');
    const subbarSelect = document.getElementById('heatmap-theme-subbar-select');
    if (headerSelect) headerSelect.value = currentHeatmapTheme;
    if (subbarSelect) subbarSelect.value = currentHeatmapTheme;

    renderLegend();
    updateHeatmapImage();
    const formattedName = currentHeatmapTheme.replace(/-/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
    showToast(`Heatmap Palette: ${formattedName}`);
  }

  function initHeatmapThemePickers() {
    const headerSelect = document.getElementById('heatmap-theme-select');
    const subbarSelect = document.getElementById('heatmap-theme-subbar-select');
    if (headerSelect) {
      headerSelect.value = currentHeatmapTheme;
      headerSelect.addEventListener('change', (e) => applyHeatmapTheme(e.target.value));
    }
    if (subbarSelect) {
      subbarSelect.value = currentHeatmapTheme;
      subbarSelect.addEventListener('change', (e) => applyHeatmapTheme(e.target.value));
    }

    // Ensure header picker visibility matches active pane
    const heatmapHeaderWrap = document.getElementById('heatmap-theme-header-wrap');
    if (heatmapHeaderWrap) {
      if (activePaneId === 'pane-heatmap') {
        heatmapHeaderWrap.classList.remove('hidden');
      } else {
        heatmapHeaderWrap.classList.add('hidden');
      }
    }
  }

  // ==========================================================================
  // Pane 2: Scoped Heatmap (With Range Selectors & Category Isolation)
  // ==========================================================================
  let currentHeatmapMatrix = null;
  let heatmapMatrixAbort = null;

  async function loadHeatmapMatrix() {
    try {
      if (heatmapMatrixAbort) heatmapMatrixAbort.abort();
      heatmapMatrixAbort = new AbortController();
      let url = `/api/heatmap/matrix?range=${heatmapRange}&date=${currentDate}`;
      const res = await fetch(url, { signal: heatmapMatrixAbort.signal });
      if (res.ok) {
        currentHeatmapMatrix = await res.json();
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        console.warn('Failed to load heatmap matrix:', err);
      }
    }
  }

  function updateHeatmapImage() {
    showPaneLoader('pane-heatmap', 'Rendering Seaborn Heatmap...', `Aggregating ${heatmapRange} longitudinal matrix`);
    let url = `/api/heatmap?range=${heatmapRange}&date=${currentDate}&theme=${encodeURIComponent(currentHeatmapTheme)}&t=${Date.now()}`;
    if (heatmapCategoryFilter !== null) {
      url += `&category=${heatmapCategoryFilter}`;
    }
    heatmapImage.onload = () => hidePaneLoader('pane-heatmap');
    heatmapImage.onerror = () => hidePaneLoader('pane-heatmap');
    heatmapImage.src = url;
    loadHeatmapMatrix();
  }

  function initHeatmapHover() {
    if (!heatmapImage) return;

    heatmapImage.addEventListener('mousemove', (e) => {
      if (!currentHeatmapMatrix || !currentHeatmapMatrix.dates || currentHeatmapMatrix.dates.length === 0) {
        hideAppTooltip();
        return;
      }
      const rect = heatmapImage.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;

      const mouseXFrac = (e.clientX - rect.left) / rect.width;
      const mouseYFrac = (e.clientY - rect.top) / rect.height;

      const bbox = currentHeatmapMatrix.bbox || { left: 0.08, right: 0.98, top: 0.05, bottom: 0.95 };

      if (mouseXFrac < bbox.left || mouseXFrac > bbox.right || mouseYFrac < bbox.top || mouseYFrac > bbox.bottom) {
        hideAppTooltip();
        return;
      }

      const colFrac = (mouseXFrac - bbox.left) / (bbox.right - bbox.left);
      const rowFrac = (mouseYFrac - bbox.top) / (bbox.bottom - bbox.top);

      const colIdx = Math.floor(colFrac * 48);
      const numDates = currentHeatmapMatrix.dates.length;
      const rowIdx = Math.floor(rowFrac * numDates);

      if (colIdx < 0 || colIdx >= 48 || rowIdx < 0 || rowIdx >= numDates) {
        hideAppTooltip();
        return;
      }

      const dateObj = currentHeatmapMatrix.dates[rowIdx];
      const dateStr = dateObj ? dateObj.date : null;
      const cellData = (dateStr && currentHeatmapMatrix.grid && currentHeatmapMatrix.grid[dateStr])
        ? currentHeatmapMatrix.grid[dateStr][colIdx]
        : null;

      const h = Math.floor(colIdx / 2);
      const m = (colIdx % 2) * 30;
      const nextH = Math.floor((colIdx + 1) / 2);
      const nextM = ((colIdx + 1) % 2) * 30;
      const timeLabel = `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')} - ${String(nextH).padStart(2, '0')}:${String(nextM).padStart(2, '0')}`;

      let catHtml = '';
      if (cellData && cellData.code !== -2) {
        const cat = (currentHeatmapMatrix.category_info && currentHeatmapMatrix.category_info[String(cellData.code)]) || {
          name: `Category ${cellData.code}`,
          color: '#808080'
        };
        catHtml = `
          <div class="tooltip-cat-badge">
            <span class="tooltip-cat-dot" style="background-color: ${cat.color}"></span>
            <span>${escapeHtml(cat.name)} (Cat ${cellData.code})</span>
          </div>
          ${cellData.entry ? `<div class="tooltip-entry-body">"${escapeHtml(cellData.entry)}"</div>` : ''}
          ${(cellData.tags || []).length > 0 ? `<div class="tooltip-tags-row">${cellData.tags.map(t => `<span class="tooltip-tag-pill">#${escapeHtml(t)}</span>`).join('')}</div>` : ''}
        `;
      } else {
        catHtml = `<div style="color: var(--text-muted); font-style: italic; margin-top: 2px;">Unfilled block</div>`;
      }

      const weekdayText = dateObj ? (dateObj.weekday || dateObj.weekday_short || '') : '';
      const html = `
        <div class="tooltip-meta-row">
          <span>📅 ${dateStr} ${weekdayText ? `(${weekdayText})` : ''}</span>
          <span>⏰ ${timeLabel}</span>
        </div>
        ${catHtml}
      `;
      showAppTooltip(e.clientX, e.clientY, html);
    });

    heatmapImage.addEventListener('mouseleave', hideAppTooltip);
  }

  function scheduleHeatmapRefresh() {
    if (heatmapRefreshTimer) clearTimeout(heatmapRefreshTimer);
    heatmapRefreshTimer = setTimeout(() => {
      updateHeatmapImage();
    }, 2200);
  }

  function toggleCategoryIsolation(catCode) {
    if (heatmapCategoryFilter === catCode) {
      heatmapCategoryFilter = null;
      btnClearCategoryFilter.classList.add('hidden');
    } else {
      heatmapCategoryFilter = catCode;
      btnClearCategoryFilter.classList.remove('hidden');
    }
    renderLegend();
    updateHeatmapImage();
  }

  // ==========================================================================
  // Pane 3: Last Week Recurrence Inspector (Compare & 1-Click Copy)
  // ==========================================================================
  async function loadLastWeekComparison(dateStr) {
    showPaneLoader('pane-lastweek', 'Loading Last Week Comparison...', `Comparing ${dateStr} against 7 days prior`);
    try {
      const res = await fetch(`/api/last-week?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderLastWeekComparison(data);
    } catch (err) {
      console.error('Failed to load last week comparison:', err);
    } finally {
      hidePaneLoader('pane-lastweek');
    }
  }

  function renderLastWeekComparison(data) {
    lwTodayName.textContent = `${data.target_weekday} (${data.target_date})`;
    lwPastName.textContent = `${data.target_weekday} (${data.last_week_date})`;
    lwHeadToday.textContent = data.target_date;
    lwHeadPast.textContent = data.last_week_date;

    lastweekRowsContainer.innerHTML = '';

    for (let idx = 0; idx < 48; idx++) {
      const todayBlock = data.today_blocks[idx];
      const pastBlock = data.last_week_blocks[idx];

      const row = document.createElement('div');
      row.className = 'lastweek-row';

      const catPast = categoryInfo[pastBlock.primary_category_code] || MNEMOSYNE_PALETTE[pastBlock.primary_category_code] || MNEMOSYNE_PALETTE['-1'];
      const catToday = categoryInfo[todayBlock.primary_category_code] || MNEMOSYNE_PALETTE[todayBlock.primary_category_code] || MNEMOSYNE_PALETTE['-1'];

      row.innerHTML = `
        <span class="lw-time">${todayBlock.time_label}</span>
        <div class="lw-entry-box">
          <span class="cat-dot" style="background-color: ${catToday.color}"></span>
          <span class="lw-text">${escapeHtml(todayBlock.entry || '—')}</span>
        </div>
        <div class="lw-entry-box lw-past-box">
          <span class="cat-dot" style="background-color: ${catPast.color}"></span>
          <span class="lw-text">${escapeHtml(pastBlock.entry || '—')}</span>
        </div>
        <button class="lw-copy-btn" title="Copy last week's activity into today">⎘ Copy</button>
      `;

      const copyBtn = row.querySelector('.lw-copy-btn');
      if (!pastBlock.entry || !pastBlock.entry.trim()) {
        copyBtn.disabled = true;
        copyBtn.style.opacity = '0.3';
      } else {
        copyBtn.addEventListener('click', async () => {
          await copyPastEntryIntoToday(idx, pastBlock.entry);
        });
      }

      lastweekRowsContainer.appendChild(row);
    }
  }

  async function copyPastEntryIntoToday(idx, entryText) {
    setSaveStatus('saving');
    try {
      const payload = {
        date: currentDate,
        updates: [{ block_index: idx, entry: entryText }]
      };
      const res = await fetch('/api/blocks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.blocks && data.blocks[0]) {
        const updated = data.blocks[0];
        dayBlocks[idx] = updated;
        originalValues.set(idx, updated.entry);

        const leftInput = document.getElementById(`block-input-${idx}`);
        if (leftInput) leftInput.value = updated.entry;
        const leftCat = document.getElementById(`block-cat-${idx}`);
        const cat = categoryInfo[updated.primary_category_code] || MNEMOSYNE_PALETTE[updated.primary_category_code] || MNEMOSYNE_PALETTE['-1'];
        if (leftCat) leftCat.style.backgroundColor = cat.color;

        setSaveStatus('saved', 'Copied from Last Week');
        scheduleHeatmapRefresh();
        loadLastWeekComparison(currentDate);
      }
    } catch (e) {
      console.error('Error copying block:', e);
      setSaveStatus('error', 'Copy Failed');
    }
  }

  async function copyEntireDayFromLastWeek() {
    const confirmCopy = confirm(
      `Copy all entries from 7 days ago into Today (${currentDate})?\n\nThis will populate your recurring schedule for today.`
    );
    if (!confirmCopy) return;

    setSaveStatus('saving', 'Auto-filling day...');
    try {
      const res = await fetch(`/api/last-week?date=${encodeURIComponent(currentDate)}`);
      const data = await res.json();

      const updates = [];
      data.last_week_blocks.forEach((b, idx) => {
        if (b.entry && b.entry.trim()) {
          updates.push({ block_index: idx, entry: b.entry });
        }
      });

      if (updates.length === 0) {
        alert('No entries found from 7 days ago to copy.');
        setSaveStatus('saved');
        return;
      }

      const postRes = await fetch('/api/blocks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: currentDate, updates })
      });
      if (!postRes.ok) throw new Error(`HTTP ${postRes.status}`);

      await loadBlocksForDate(currentDate);
      setSaveStatus('saved', `Copied ${updates.length} blocks`);
      scheduleHeatmapRefresh();
    } catch (e) {
      console.error('Error auto-filling day:', e);
      setSaveStatus('error', 'Auto-fill Failed');
    }
  }

  // ==========================================================================
  // Pane 4: Time Breakdown Dashboard
  // ==========================================================================
  async function loadStatsBreakdown(dateStr, range) {
    activeStatRange = range;
    showPaneLoader('pane-stats', 'Crunching Longitudinal Breakdown...', 'Computing focus ratios, pacing & chronobiology');
    try {
      const res = await fetch(`/api/stats?date=${encodeURIComponent(dateStr)}&range=${range}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderStatsBreakdown(data);
      await Promise.all([
        loadCoursePacing(dateStr),
        loadChronobiology(dateStr),
        loadExtendedStats(dateStr)
      ]);
      initAnalyticsTooltips();
    } catch (err) {
      console.error('Failed to load stats breakdown:', err);
    } finally {
      hidePaneLoader('pane-stats');
    }
  }

  function renderStatsBreakdown(data) {
    currentStatsData = data;
    statsTitleLabel.textContent = data.title;
    statTotalTracked.textContent = `${data.total_tracked_hours.toFixed(1)}h`;
    statTrackingRate.textContent = `${data.tracking_percentage.toFixed(0)}%`;

    const activeCats = (data.category_breakdown || []).filter(c => c.code !== -1 && c.hours > 0);
    statTopCat.textContent = activeCats.length > 0 ? activeCats[0].name : '—';

    // Render Category Bars
    categoryBarsList.innerHTML = '';
    (data.category_breakdown || []).forEach(cat => {
      if (cat.hours === 0) return;
      const row = document.createElement('div');
      row.className = 'category-bar-row';
      row.innerHTML = `
        <div class="cat-bar-header">
          <div class="cat-name-badge">
            <span class="cat-dot" style="background-color: ${cat.color}"></span>
            <strong>${cat.name}</strong>
          </div>
          <span class="cat-hours-text">${cat.hours.toFixed(1)}h (${cat.percentage}%)</span>
        </div>
        <div class="cat-progress-track">
          <div class="cat-progress-fill" style="width: ${Math.min(100, cat.percentage)}%; background-color: ${cat.color}"></div>
        </div>
      `;
      categoryBarsList.appendChild(row);
    });

    // Render Top Tags Cloud
    topTagsCloud.innerHTML = '';
    (data.top_tags || []).forEach(t => {
      const pill = document.createElement('div');
      pill.className = 'tag-stat-pill';
      pill.innerHTML = `
        <span class="cat-dot" style="background-color: ${t.color}"></span>
        <strong>#${t.tag}</strong>
        <span>${t.hours.toFixed(1)}h</span>
      `;
      topTagsCloud.appendChild(pill);
    });
  }

  // --- Markdown Recap Exporter ---
  function generateMarkdownRecap() {
    if (!currentStatsData) return '';
    const dateLabel = statsTitleLabel ? statsTitleLabel.textContent : currentDate;
    const totalHours = statTotalTracked ? statTotalTracked.textContent : '0h';
    const trackingRate = statTrackingRate ? statTrackingRate.textContent : '0%';
    const topCategory = statTopCat ? statTopCat.textContent : '—';

    let md = `# 📊 Mnemosyne Log Summary · ${dateLabel}\n\n`;
    md += `- **Date/Period:** ${currentDate} (${dateLabel})\n`;
    md += `- **Total Tracked:** ${totalHours} (${trackingRate} coverage)\n`;
    md += `- **Top Category:** ${topCategory}\n\n`;
    md += `### ⏱️ Category Time Allocation\n\n`;

    if (currentStatsData.category_breakdown) {
      currentStatsData.category_breakdown.forEach(cat => {
        if (cat.hours > 0) {
          const pct = cat.percentage ? `(${cat.percentage.toFixed(1)}%)` : '';
          md += `- **${cat.name}**: ${cat.hours.toFixed(1)} hrs ${pct} — *${cat.blocks} blocks*\n`;
        }
      });
      md += '\n';
    }

    if (currentStatsData.top_tags && currentStatsData.top_tags.length > 0) {
      md += `### 🏷️ Top Activity Tags\n\n`;
      const tagsList = currentStatsData.top_tags.map(t => `\`#${t.tag}\` (${t.hours.toFixed(1)}h)`).join(' · ');
      md += `${tagsList}\n\n`;
    }

    md += `---\n*Generated by Project Mnemosyne v2 on ${new Date().toLocaleString()}*`;
    return md;
  }

  function copyMarkdownRecap() {
    const md = generateMarkdownRecap();
    if (!md) {
      showToast('⚠️ No statistics data available yet');
      return;
    }
    navigator.clipboard.writeText(md).then(() => {
      showToast('📋 Markdown recap copied to clipboard!');
    }).catch(() => {
      showToast('⚠️ Clipboard write failed');
    });
  }

  function downloadMarkdownRecap() {
    const md = generateMarkdownRecap();
    if (!md) {
      showToast('⚠️ No statistics data available yet');
      return;
    }
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Mnemosyne_Recap_${currentDate}_${activeStatRange}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showToast('⬇️ Downloaded Markdown recap file');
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

  function updateGitStatusUI(data) {
    if (!gitStatusPill) return;
    if (data.enabled === false || data.status === 'disabled') {
      gitStatusPill.style.display = 'none';
      return;
    }
    gitStatusPill.style.display = '';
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

      statSearchHours.textContent = Number(data.total_hours || 0).toFixed(1);
      statSearchBlocks.textContent = data.total_blocks || 0;

      const records = data.results || [];
      const uniqueDays = new Set(records.map(r => r.date));
      statSearchDays.textContent = uniqueDays.size;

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

  // --- Global Event Bindings ---
  function initEvents() {
    // Dismiss dropdown on window click outside
    document.addEventListener('click', (e) => {
      if (!autocompleteDropdown.contains(e.target) && e.target !== activeInputEl) {
        hideAutocomplete();
      }
    });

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
    const btnBatchAppend = document.getElementById('btn-batch-append');
    if (btnBatchAppend) {
      btnBatchAppend.addEventListener('click', appendBatchSelection);
    }
    btnBatchCancel.addEventListener('click', clearSelection);
    bindAutocompleteToInput(batchEntryInput, null, currentDate);
    batchEntryInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        if (!autocompleteDropdown.classList.contains('hidden') && selectedAcIndex >= 0) {
          // Autocomplete takes precedence
          return;
        }
        e.preventDefault();
        applyBatchSelection();
      } else if (e.key === 'Escape') {
        clearSelection();
      }
    });

    // Quick fill from last week button on Timeline header
    btnQuickFillLastWeek.addEventListener('click', copyEntireDayFromLastWeek);
    btnCopyEntireDay.addEventListener('click', copyEntireDayFromLastWeek);

    // Weekly Grid View Selector Buttons
    const gridViewBtns = document.querySelectorAll('.grid-view-btn');
    gridViewBtns.forEach(btn => {
      btn.classList.toggle('active', btn.dataset.gridView === gridHorizonView);
      btn.addEventListener('click', () => {
        gridHorizonView = btn.dataset.gridView;
        localStorage.setItem('mnemosyne_grid_view', gridHorizonView);
        gridViewBtns.forEach(b => b.classList.toggle('active', b.dataset.gridView === gridHorizonView));
        loadWeeklySpreadsheet(weeklyTargetDate || currentDate);
      });
    });

    // Weekly Grid Nav
    btnPrevWeek.addEventListener('click', () => {
      const step = gridHorizonView === 'days3' ? 3 : 7;
      const [y, m, d] = (weeklyTargetDate || currentDate).split('-').map(Number);
      const prev = new Date(y, m - 1, d - step);
      loadWeeklySpreadsheet(getLocalDateString(prev));
    });

    btnNextWeek.addEventListener('click', () => {
      const step = gridHorizonView === 'days3' ? 3 : 7;
      const [y, m, d] = (weeklyTargetDate || currentDate).split('-').map(Number);
      const next = new Date(y, m - 1, d + step);
      loadWeeklySpreadsheet(getLocalDateString(next));
    });

    btnCurrentWeek.addEventListener('click', () => {
      loadWeeklySpreadsheet(getLocalDateString());
    });

    btnRefreshWeek.addEventListener('click', () => {
      loadWeeklySpreadsheet(weeklyTargetDate || currentDate);
    });

    // Heatmap Scopes & Buttons
    scopeBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        scopeBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        heatmapRange = btn.dataset.range;
        updateHeatmapImage();
      });
    });

    btnRefreshHeatmap.addEventListener('click', updateHeatmapImage);
    btnClearCategoryFilter.addEventListener('click', () => {
      heatmapCategoryFilter = null;
      btnClearCategoryFilter.classList.add('hidden');
      renderLegend();
      updateHeatmapImage();
    });

    // Stats Range Buttons
    statRangeBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        statRangeBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        loadStatsBreakdown(currentDate, btn.dataset.statRange);
      });
    });

    // Git Status Pill Retry Click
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
      statSearchHours.textContent = '0.0';
      statSearchBlocks.textContent = '0';
      statSearchDays.textContent = '0';
      analyticsResults.innerHTML = '<div class="empty-results-msg">Run a search to see matched historical entries</div>';
    });

    // Jump to Now button
    if (btnNow) {
      btnNow.addEventListener('click', jumpToNow);
    }

    // Markdown Recap Actions
    if (btnCopyMarkdownRecap) {
      btnCopyMarkdownRecap.addEventListener('click', copyMarkdownRecap);
    }
    if (btnDownloadMarkdownRecap) {
      btnDownloadMarkdownRecap.addEventListener('click', downloadMarkdownRecap);
    }

    // Shortcuts Modal
    if (btnOpenShortcuts && shortcutsModal) {
      btnOpenShortcuts.addEventListener('click', () => {
        shortcutsModal.classList.remove('hidden');
      });
    }

    if (btnCloseShortcuts && shortcutsModal) {
      btnCloseShortcuts.addEventListener('click', () => {
        shortcutsModal.classList.add('hidden');
      });
    }

    if (shortcutsModal) {
      shortcutsModal.addEventListener('click', (e) => {
        if (e.target === shortcutsModal) {
          shortcutsModal.classList.add('hidden');
        }
      });
    }

    // Theme Selector
    if (themeSelect) {
      themeSelect.addEventListener('change', (e) => {
        applyTheme(e.target.value);
      });
    }

    // Global Keyboard Shortcuts
    document.addEventListener('keydown', (e) => {
      // 1. While inside an active input or textarea
      const isInputActive = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName);
      if (isInputActive) {
        if (e.key === 'Escape') {
          document.activeElement.blur();
          hideAutocomplete();
        }
        return;
      }

      // 2. Modals open: close on Escape
      if (e.key === 'Escape') {
        if (shortcutsModal && !shortcutsModal.classList.contains('hidden')) {
          shortcutsModal.classList.add('hidden');
          return;
        }
        if (analyticsModal && !analyticsModal.classList.contains('hidden')) {
          analyticsModal.classList.add('hidden');
          return;
        }
        if (wallpaperModal && !wallpaperModal.classList.contains('hidden')) {
          wallpaperModal.classList.add('hidden');
          return;
        }
        if (tagDirectoryModal && !tagDirectoryModal.classList.contains('hidden')) {
          tagDirectoryModal.classList.add('hidden');
          return;
        }
        clearSelection();
        return;
      }

      // 3. Shortcuts modal toggle (?)
      if (e.key === '?' || (e.shiftKey && e.key === '/')) {
        e.preventDefault();
        if (shortcutsModal) shortcutsModal.classList.toggle('hidden');
        return;
      }

      // 4. Analytics search (/)
      if (e.key === '/') {
        e.preventDefault();
        if (analyticsModal) {
          analyticsModal.classList.remove('hidden');
          if (filterQuery) filterQuery.focus();
        }
        return;
      }

      // 5. Jump to Today (t)
      if (e.key === 't' || e.key === 'T') {
        e.preventDefault();
        loadBlocksForDate(getLocalDateString());
        return;
      }

      // 6. Jump to Now (n)
      if (e.key === 'n' || e.key === 'N') {
        e.preventDefault();
        jumpToNow();
        return;
      }

      // 7. Workspace Panes: 1..4
      if (e.key === '1') { switchWorkspacePane('pane-weekly'); return; }
      if (e.key === '2') { switchWorkspacePane('pane-heatmap'); return; }
      if (e.key === '3') { switchWorkspacePane('pane-lastweek'); return; }
      if (e.key === '4') { switchWorkspacePane('pane-stats'); return; }

      // 8. Day navigation: h (prev) / l (next)
      if (e.key === 'h' || e.key === 'ArrowLeft') {
        btnPrevDay.click();
        return;
      }
      if (e.key === 'l' || e.key === 'ArrowRight') {
        btnNextDay.click();
        return;
      }

      // 9. Block navigation: j (down) / k (up)
      if (e.key === 'j' || e.key === 'ArrowDown') {
        e.preventDefault();
        if (activeNavBlockIndex === null) {
          activeNavBlockIndex = getCurrentBlockIndex();
        } else {
          activeNavBlockIndex = Math.min(47, activeNavBlockIndex + 1);
        }
        highlightNavBlock(activeNavBlockIndex);
        return;
      }
      if (e.key === 'k' || e.key === 'ArrowUp') {
        e.preventDefault();
        if (activeNavBlockIndex === null) {
          activeNavBlockIndex = getCurrentBlockIndex();
        } else {
          activeNavBlockIndex = Math.max(0, activeNavBlockIndex - 1);
        }
        highlightNavBlock(activeNavBlockIndex);
        return;
      }

      // 10. Enter to edit focused block
      if (e.key === 'Enter') {
        if (activeNavBlockIndex !== null) {
          e.preventDefault();
          const targetInput = document.getElementById(`block-input-${activeNavBlockIndex}`);
          if (targetInput) targetInput.focus();
        }
      }
    });
  }

  // ==========================================================================
  // macOS Frosted Glass Wallpaper System (with IndexedDB Persistent Storage)
  // ==========================================================================
  const WP_DB_NAME = 'mnemosyne_wallpaper_db';
  const WP_DB_VERSION = 1;
  const WP_STORE = 'wallpapers';

  function openWallpaperDB() {
    return new Promise((resolve, reject) => {
      if (!window.indexedDB) {
        return reject(new Error('IndexedDB not supported'));
      }
      const req = indexedDB.open(WP_DB_NAME, WP_DB_VERSION);
      req.onupgradeneeded = (e) => {
        const db = e.target.result;
        if (!db.objectStoreNames.contains(WP_STORE)) {
          db.createObjectStore(WP_STORE);
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function persistWallpaperData(dataUrl) {
    // 1. Try IndexedDB (handles large multi-megabyte images without 5MB quota errors)
    try {
      const db = await openWallpaperDB();
      const tx = db.transaction(WP_STORE, 'readwrite');
      tx.objectStore(WP_STORE).put(dataUrl, 'active_wallpaper');
      await new Promise((resolve, reject) => {
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
      });
      return true;
    } catch (e) {
      console.warn('IndexedDB write failed, falling back to localStorage:', e);
    }

    // 2. Fallback to localStorage
    try {
      localStorage.setItem('mnemosyne_wallpaper', dataUrl);
      return true;
    } catch (storageErr) {
      console.warn('localStorage quota exceeded:', storageErr);
      return false;
    }
  }

  async function retrieveSavedWallpaper() {
    // 1. Try IndexedDB
    try {
      const db = await openWallpaperDB();
      const tx = db.transaction(WP_STORE, 'readonly');
      const req = tx.objectStore(WP_STORE).get('active_wallpaper');
      const result = await new Promise((resolve) => {
        req.onsuccess = () => resolve(req.result || null);
        req.onerror = () => resolve(null);
      });
      if (result) return result;
    } catch (e) {
      // ignore
    }

    // 2. Try legacy localStorage
    try {
      const legacy = localStorage.getItem('mnemosyne_wallpaper');
      if (legacy) {
        persistWallpaperData(legacy);
        return legacy;
      }
    } catch (e) {
      // ignore
    }
    return null;
  }

  async function clearSavedWallpaper() {
    try {
      const db = await openWallpaperDB();
      const tx = db.transaction(WP_STORE, 'readwrite');
      tx.objectStore(WP_STORE).delete('active_wallpaper');
    } catch (e) {}

    try {
      localStorage.removeItem('mnemosyne_wallpaper');
    } catch (e) {}
  }

  function applyWallpaper(dataUrl, blur = 20, opacity = 65) {
    document.body.classList.add('has-custom-wallpaper');
    
    // Set both direct inline style and CSS custom property for max cross-browser resilience
    document.body.style.backgroundImage = `url("${dataUrl}")`;
    document.body.style.backgroundSize = 'cover';
    document.body.style.backgroundPosition = 'center center';
    document.body.style.backgroundAttachment = 'fixed';
    document.body.style.backgroundRepeat = 'no-repeat';

    document.documentElement.style.setProperty('--wallpaper-url', `url("${dataUrl}")`);
    document.documentElement.style.setProperty('--glass-blur', `${blur}px`);
    document.documentElement.style.setProperty('--glass-opacity', `${opacity / 100}`);

    if (wallpaperBlurSlider) wallpaperBlurSlider.value = blur;
    if (blurVal) blurVal.textContent = `${blur}px`;
    if (wallpaperOpacitySlider) wallpaperOpacitySlider.value = opacity;
    if (opacityVal) opacityVal.textContent = `${opacity}%`;
    if (btnRemoveWallpaper) btnRemoveWallpaper.style.display = 'inline-block';
    if (wallpaperDropzoneTitle) wallpaperDropzoneTitle.textContent = 'Change background image';
  }

  function removeWallpaper() {
    clearSavedWallpaper();

    document.body.classList.remove('has-custom-wallpaper');
    document.body.style.backgroundImage = '';
    document.body.style.backgroundSize = '';
    document.body.style.backgroundPosition = '';
    document.body.style.backgroundAttachment = '';
    document.body.style.backgroundRepeat = '';

    document.documentElement.style.removeProperty('--wallpaper-url');
    document.documentElement.style.removeProperty('--glass-blur');
    document.documentElement.style.removeProperty('--glass-opacity');

    if (btnRemoveWallpaper) btnRemoveWallpaper.style.display = 'none';
    if (wallpaperDropzoneTitle) wallpaperDropzoneTitle.textContent = 'Click to choose or drop a background image';
    if (wallpaperFileInput) wallpaperFileInput.value = '';
    showToast('Wallpaper removed');
  }

  function processWallpaperFile(file) {
    if (!file || !file.type.startsWith('image/')) {
      showToast('Please select a valid image file (PNG, JPG, WEBP)');
      return;
    }

    const reader = new FileReader();
    reader.onerror = () => showToast('Failed to read image file');
    reader.onload = (ev) => {
      const rawDataUrl = ev.target.result;
      const img = new Image();
      img.onerror = () => showToast('Failed to decode image');
      img.onload = async () => {
        const maxWidth = 1920;
        const maxHeight = 1080;
        let width = img.width;
        let height = img.height;

        if (width > maxWidth || height > maxHeight) {
          const ratio = Math.min(maxWidth / width, maxHeight / height);
          width = Math.round(width * ratio);
          height = Math.round(height * ratio);
        }

        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, width, height);

        const currentBlur = parseInt(wallpaperBlurSlider ? wallpaperBlurSlider.value : '20', 10);
        const currentOpacity = parseInt(wallpaperOpacitySlider ? wallpaperOpacitySlider.value : '65', 10);

        const compressedDataUrl = canvas.toDataURL('image/jpeg', 0.85);

        // Always apply immediately in-memory so user sees instant feedback
        applyWallpaper(compressedDataUrl, currentBlur, currentOpacity);
        showToast('✨ macOS Frosted Glass Wallpaper Applied!');

        // Persist to IndexedDB / localStorage
        await persistWallpaperData(compressedDataUrl);

        // Reset file input so picking same file again triggers change
        if (wallpaperFileInput) wallpaperFileInput.value = '';
      };
      img.src = rawDataUrl;
    };
    reader.readAsDataURL(file);
  }

  async function initWallpaper() {
    let savedBlur = 20;
    let savedOpacity = 65;
    try {
      savedBlur = parseInt(localStorage.getItem('mnemosyne_wallpaper_blur') || '20', 10);
      savedOpacity = parseInt(localStorage.getItem('mnemosyne_wallpaper_opacity') || '65', 10);
    } catch (e) {}

    // Synchronize slider UI immediately so blur and tint are always visible and accurate
    if (wallpaperBlurSlider) wallpaperBlurSlider.value = savedBlur;
    if (blurVal) blurVal.textContent = `${savedBlur}px`;
    if (wallpaperOpacitySlider) wallpaperOpacitySlider.value = savedOpacity;
    if (opacityVal) opacityVal.textContent = `${savedOpacity}%`;

    // Apply baseline CSS glass variables
    document.documentElement.style.setProperty('--glass-blur', `${savedBlur}px`);
    document.documentElement.style.setProperty('--glass-opacity', `${savedOpacity / 100}`);

    // Load saved wallpaper asynchronously from IndexedDB or localStorage
    try {
      const savedWallpaper = await retrieveSavedWallpaper();
      if (savedWallpaper) {
        applyWallpaper(savedWallpaper, savedBlur, savedOpacity);
      } else {
        if (btnRemoveWallpaper) btnRemoveWallpaper.style.display = 'none';
      }
    } catch (err) {
      console.warn('Failed to load saved wallpaper:', err);
    }

    // Drag-and-drop on dropzone
    const dropzone = document.querySelector('.wallpaper-dropzone');
    if (dropzone) {
      dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.classList.add('drag-over');
      });
      dropzone.addEventListener('dragleave', () => {
        dropzone.classList.remove('drag-over');
      });
      dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('drag-over');
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
          processWallpaperFile(e.dataTransfer.files[0]);
        }
      });
    }

    if (wallpaperFileInput) {
      wallpaperFileInput.addEventListener('change', (e) => {
        const file = e.target.files && e.target.files[0];
        if (file) {
          processWallpaperFile(file);
        }
      });
    }

    if (wallpaperBlurSlider) {
      wallpaperBlurSlider.addEventListener('input', (e) => {
        const val = e.target.value;
        if (blurVal) blurVal.textContent = `${val}px`;
        document.documentElement.style.setProperty('--glass-blur', `${val}px`);
        try { localStorage.setItem('mnemosyne_wallpaper_blur', val); } catch (err) {}
      });
    }

    if (wallpaperOpacitySlider) {
      wallpaperOpacitySlider.addEventListener('input', (e) => {
        const val = e.target.value;
        if (opacityVal) opacityVal.textContent = `${val}%`;
        document.documentElement.style.setProperty('--glass-opacity', `${val / 100}`);
        try { localStorage.setItem('mnemosyne_wallpaper_opacity', val); } catch (err) {}
      });
    }

    if (btnRemoveWallpaper) {
      btnRemoveWallpaper.addEventListener('click', removeWallpaper);
    }
  }

  // ==========================================================================
  // Tag Directory & Category Folders System
  // ==========================================================================
  async function loadTagDirectory() {
    try {
      const res = await fetch('/api/tags/directory');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      tagDirectoryData = await res.json();
      renderTagDirectory(tagDirectorySearchInput ? tagDirectorySearchInput.value : '');
    } catch (err) {
      console.error('Failed to load tag directory:', err);
      if (tagDirectoryGrid) {
        tagDirectoryGrid.innerHTML = '<div class="loading-placeholder" style="color: var(--accent-red)">Failed to load tag folders.</div>';
      }
    }
  }

  function renderTagDirectory(filterText = '') {
    if (!tagDirectoryData || !tagDirectoryGrid) return;
    const cleanFilter = filterText.trim().toLowerCase().replace(/^#/, '');

    tagDirectoryGrid.innerHTML = '';

    if (tagDirectorySummary) {
      tagDirectorySummary.textContent = `${tagDirectoryData.total_folders} Folders · ${tagDirectoryData.total_unique_tags} Unique Tags · ${tagDirectoryData.total_tag_instances.toLocaleString()} Logged Instances`;
    }

    let totalVisibleTags = 0;

    tagDirectoryData.folders.forEach(folder => {
      // Filter tags matching query
      const matchingTags = folder.tags.filter(t => {
        if (!cleanFilter) return true;
        return t.tag.toLowerCase().includes(cleanFilter) || folder.name.toLowerCase().includes(cleanFilter);
      });

      if (cleanFilter && matchingTags.length === 0 && !folder.name.toLowerCase().includes(cleanFilter)) {
        return; // Skip folder if no tags match
      }

      totalVisibleTags += matchingTags.length;

      const card = document.createElement('div');
      card.className = 'folder-card';
      card.style.borderTop = `3px solid ${folder.color}`;

      const header = document.createElement('div');
      header.className = 'folder-header';

      const titleWrap = document.createElement('div');
      titleWrap.className = 'folder-title-wrap';

      const swatch = document.createElement('span');
      swatch.className = 'folder-swatch';
      swatch.style.backgroundColor = folder.color;

      const title = document.createElement('span');
      title.textContent = folder.name;

      titleWrap.appendChild(swatch);
      titleWrap.appendChild(title);

      const metaWrap = document.createElement('div');
      metaWrap.className = 'folder-meta-wrap';

      const badge = document.createElement('span');
      badge.className = 'folder-count-badge';
      badge.textContent = `${matchingTags.length} tags · ${folder.total_usage}x`;

      metaWrap.appendChild(badge);
      header.appendChild(titleWrap);
      header.appendChild(metaWrap);
      card.appendChild(header);

      const tagsWrap = document.createElement('div');
      tagsWrap.className = 'folder-tags-wrap';

      if (matchingTags.length === 0) {
        const emptyMsg = document.createElement('span');
        emptyMsg.className = 'empty-folder-hint';
        emptyMsg.textContent = 'No tags in this folder';
        tagsWrap.appendChild(emptyMsg);
      } else {
        matchingTags.forEach(tagItem => {
          const chip = document.createElement('div');
          chip.className = 'folder-tag-chip';
          const customBadge = tagItem.is_custom ? '<span class="custom-tag-badge">custom</span>' : '';
          chip.innerHTML = `
            <span class="folder-tag-name">#${escapeHtml(tagItem.tag)}</span>
            ${customBadge}
            <span class="folder-tag-count">${tagItem.count}x</span>
            <span class="tag-edit-icon" title="Edit or shift category for #${tagItem.tag}">✏️</span>
          `;
          chip.title = `Click to copy #${tagItem.tag} | ✏️ Click pencil to edit category`;

          chip.addEventListener('click', (e) => {
            if (e.target && e.target.classList.contains('tag-edit-icon')) {
              e.stopPropagation();
              openTagEditor(tagItem.tag, folder.category_code, !!tagItem.is_custom);
              return;
            }

            // 1. Copy to clipboard
            navigator.clipboard.writeText(`#${tagItem.tag}`).catch(() => {});
            chip.classList.add('active-copied');
            setTimeout(() => chip.classList.remove('active-copied'), 600);

            // 2. If an active input exists on timeline or weekly grid, append it
            if (activeInputEl && document.activeElement === activeInputEl) {
              const cur = activeInputEl.value;
              activeInputEl.value = (cur ? cur.trim() + ' ' : '') + `#${tagItem.tag} `;
              activeInputEl.focus();
            }

            showToast(`Copied #${tagItem.tag} to clipboard!`);
          });

          tagsWrap.appendChild(chip);
        });
      }

      card.appendChild(tagsWrap);
      tagDirectoryGrid.appendChild(card);
    });

    if (totalVisibleTags === 0 && cleanFilter) {
      tagDirectoryGrid.innerHTML = `<div class="empty-results-msg" style="grid-column: 1 / -1; padding: 24px; text-align: center;">No tags found matching "#${escapeHtml(cleanFilter)}"</div>`;
    }
  }

  // Global helper for opening tag editor from chips or top button
  let openTagEditor = () => {};

  function initTagDirectory() {
    const tagEditorPanel = document.getElementById('tag-editor-panel');
    const btnOpenTagEditor = document.getElementById('btn-open-tag-editor');
    const btnCloseTagEditor = document.getElementById('btn-close-tag-editor');
    const tagEditorHeading = document.getElementById('tag-editor-heading');
    const tagEditorName = document.getElementById('tag-editor-name');
    const tagEditorCategory = document.getElementById('tag-editor-category');
    const tagEditorReclassify = document.getElementById('tag-editor-reclassify');
    const btnSaveTagEdit = document.getElementById('btn-save-tag-edit');
    const btnCancelTagEdit = document.getElementById('btn-cancel-tag-edit');
    const btnDeleteCustomTag = document.getElementById('btn-delete-custom-tag');

    openTagEditor = (tagName = '', categoryCode = 1, isCustom = false) => {
      if (!tagEditorPanel) return;
      tagEditorPanel.classList.remove('hidden');
      if (tagEditorName) tagEditorName.value = tagName ? tagName.replace(/^#/, '') : '';
      if (tagEditorCategory) tagEditorCategory.value = String(categoryCode !== undefined && categoryCode !== null ? categoryCode : 1);
      if (tagEditorReclassify) tagEditorReclassify.checked = true;
      if (tagEditorHeading) {
        tagEditorHeading.textContent = tagName ? `Edit Tag: #${tagName}` : 'Add New Custom Tag';
      }
      if (btnDeleteCustomTag) {
        btnDeleteCustomTag.classList.toggle('hidden', !isCustom);
      }
      if (tagEditorName) tagEditorName.focus();
      tagEditorPanel.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };

    function closeTagEditor() {
      if (tagEditorPanel) tagEditorPanel.classList.add('hidden');
    }

    if (btnOpenTagEditor) {
      btnOpenTagEditor.addEventListener('click', () => {
        openTagEditor('', 1, false);
      });
    }

    if (btnCloseTagEditor) btnCloseTagEditor.addEventListener('click', closeTagEditor);
    if (btnCancelTagEdit) btnCancelTagEdit.addEventListener('click', closeTagEditor);

    if (btnSaveTagEdit) {
      btnSaveTagEdit.addEventListener('click', async () => {
        const rawName = tagEditorName.value.trim().replace(/^#/, '').toLowerCase();
        if (!rawName) {
          alert('Please enter a valid tag name');
          tagEditorName.focus();
          return;
        }
        const catCode = parseInt(tagEditorCategory.value, 10);
        const reclassify = tagEditorReclassify.checked;

        btnSaveTagEdit.textContent = 'Saving...';
        btnSaveTagEdit.disabled = true;

        try {
          const res = await fetch('/api/tags/edit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tag: rawName,
              category_code: catCode,
              reclassify_historical: reclassify
            })
          });

          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const data = await res.json();

          showToast(`Tag #${data.tag} assigned to ${data.category_name} (${data.updated_blocks_count} logs updated)`);
          closeTagEditor();

          // Refresh data views
          await loadCategories();
          await loadTagDirectory();
          await loadQuickTags();
          await loadBlocksForDate(currentDate);
          if (activePaneId === 'pane-weekly') {
            loadWeeklySpreadsheet(weeklyTargetDate || currentDate);
          }
        } catch (err) {
          console.error('Failed to save tag edit:', err);
          showToast('Failed to save tag assignment');
        } finally {
          btnSaveTagEdit.textContent = 'Save & Update Logs';
          btnSaveTagEdit.disabled = false;
        }
      });
    }

    if (btnDeleteCustomTag) {
      btnDeleteCustomTag.addEventListener('click', async () => {
        const rawName = tagEditorName.value.trim().replace(/^#/, '').toLowerCase();
        if (!rawName) return;
        if (!confirm(`Reset tag #${rawName} back to its default taxonomy?`)) return;

        btnDeleteCustomTag.textContent = 'Resetting...';
        btnDeleteCustomTag.disabled = true;

        try {
          const res = await fetch(`/api/tags/custom/${encodeURIComponent(rawName)}?reclassify=true`, {
            method: 'DELETE'
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const data = await res.json();

          showToast(`Tag #${data.tag} reset to ${data.restored_category_name} (${data.updated_blocks_count} logs updated)`);
          closeTagEditor();

          await loadCategories();
          await loadTagDirectory();
          await loadQuickTags();
          await loadBlocksForDate(currentDate);
          if (activePaneId === 'pane-weekly') {
            loadWeeklySpreadsheet(weeklyTargetDate || currentDate);
          }
        } catch (err) {
          console.error('Failed to reset custom tag:', err);
          showToast('Failed to reset custom tag');
        } finally {
          btnDeleteCustomTag.textContent = 'Reset to Default';
          btnDeleteCustomTag.disabled = false;
        }
      });
    }

    function openDirectory() {
      if (tagDirectoryModal) {
        tagDirectoryModal.classList.remove('hidden');
        if (tagDirectorySearchInput) {
          tagDirectorySearchInput.value = '';
          if (btnClearTagSearch) btnClearTagSearch.classList.add('hidden');
          tagDirectorySearchInput.focus();
        }
        loadTagDirectory();
      }
    }

    if (btnOpenTagDirectory) {
      btnOpenTagDirectory.addEventListener('click', openDirectory);
    }
    if (btnQuickOpenDirectory) {
      btnQuickOpenDirectory.addEventListener('click', openDirectory);
    }

    if (btnCloseTagDirectory && tagDirectoryModal) {
      btnCloseTagDirectory.addEventListener('click', () => {
        tagDirectoryModal.classList.add('hidden');
      });
    }

    if (tagDirectoryModal) {
      tagDirectoryModal.addEventListener('click', (e) => {
        if (e.target === tagDirectoryModal) {
          tagDirectoryModal.classList.add('hidden');
        }
      });
    }

    if (tagDirectorySearchInput) {
      tagDirectorySearchInput.addEventListener('input', (e) => {
        const val = e.target.value;
        if (btnClearTagSearch) {
          btnClearTagSearch.classList.toggle('hidden', !val);
        }
        renderTagDirectory(val);
      });
    }

    if (btnClearTagSearch && tagDirectorySearchInput) {
      btnClearTagSearch.addEventListener('click', () => {
        tagDirectorySearchInput.value = '';
        btnClearTagSearch.classList.add('hidden');
        tagDirectorySearchInput.focus();
        renderTagDirectory('');
      });
    }
  }

  // ==========================================================================
  // Batch Register Course / Category Tags
  // ==========================================================================
  function initBatchTagAdd() {
    const btnOpenTagBatch = document.getElementById('btn-open-tag-batch');
    const tagBatchPanel = document.getElementById('tag-batch-panel');
    const btnCloseTagBatch = document.getElementById('btn-close-tag-batch');
    const btnCancelTagBatch = document.getElementById('btn-cancel-tag-batch');
    const btnSaveTagBatch = document.getElementById('btn-save-tag-batch');
    const tagBatchInput = document.getElementById('tag-batch-input');
    const tagBatchCategory = document.getElementById('tag-batch-category');
    const tagBatchReclassify = document.getElementById('tag-batch-reclassify');

    if (!btnOpenTagBatch || !tagBatchPanel) return;

    const openPanel = () => {
      tagBatchPanel.classList.remove('hidden');
      if (tagBatchInput) {
        tagBatchInput.value = '';
        tagBatchInput.focus();
      }
      tagBatchPanel.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };

    const closePanel = () => {
      tagBatchPanel.classList.add('hidden');
    };

    btnOpenTagBatch.addEventListener('click', openPanel);
    if (btnCloseTagBatch) btnCloseTagBatch.addEventListener('click', closePanel);
    if (btnCancelTagBatch) btnCancelTagBatch.addEventListener('click', closePanel);

    if (btnSaveTagBatch) {
      btnSaveTagBatch.addEventListener('click', async () => {
        const rawText = tagBatchInput ? tagBatchInput.value.trim() : '';
        if (!rawText) {
          alert('Please enter at least one tag to register.');
          return;
        }

        const rawTokens = rawText.split(/[\s,]+/);
        const tags = Array.from(new Set(
          rawTokens
            .map(t => t.trim().replace(/^#/, '').toLowerCase())
            .filter(t => t.length > 0)
        ));

        if (tags.length === 0) {
          alert('No valid tags found in the input.');
          return;
        }

        const categoryCode = parseInt(tagBatchCategory ? tagBatchCategory.value : '1', 10);
        const reclassify = tagBatchReclassify ? tagBatchReclassify.checked : true;

        btnSaveTagBatch.disabled = true;
        btnSaveTagBatch.textContent = 'Registering...';

        try {
          const res = await fetch('/api/tags/batch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tags: tags,
              category_code: categoryCode,
              reclassify: reclassify
            })
          });

          if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.detail || `Server error ${res.status}`);
          }

          const result = await res.json();
          closePanel();
          showToast(`Registered ${result.tags_added.length} tags in Cat ${categoryCode}! (${result.rows_updated || 0} blocks updated)`);

          await loadTagDirectory();
          await loadQuickTags();
          if (currentDate) await loadBlocksForDate(currentDate);
          updateHeatmapImage();
        } catch (err) {
          console.error('Batch tag error:', err);
          alert(`Failed to batch register tags: ${err.message}`);
        } finally {
          btnSaveTagBatch.disabled = false;
          btnSaveTagBatch.textContent = 'Batch Register Tags';
        }
      });
    }
  }

  // ==========================================================================
  // Find & Replace Integration (Inside Search & Analytics Modal)
  // ==========================================================================
  function initFindReplace() {
    const searchTabFilter = document.getElementById('search-tab-filter');
    const searchTabFindReplace = document.getElementById('search-tab-findreplace');
    const searchPanelFilter = document.getElementById('search-panel-filter');
    const searchPanelFindReplace = document.getElementById('search-panel-findreplace');
    const searchModalDesc = document.getElementById('search-modal-desc');

    const frFindInput = document.getElementById('fr-find-input');
    const frReplaceInput = document.getElementById('fr-replace-input');
    const frWholeWord = document.getElementById('fr-whole-word');
    const frCaseSensitive = document.getElementById('fr-case-sensitive');
    const btnFrPreview = document.getElementById('btn-fr-preview');
    const btnFrExecute = document.getElementById('btn-fr-execute');
    const frMatchCount = document.getElementById('fr-match-count');
    const frPreviewContainer = document.getElementById('fr-preview-container');
    const frPreviewCount = document.getElementById('fr-preview-count');
    const frDiffList = document.getElementById('fr-diff-list');

    // Bind autocomplete to Search tag input & Find-Replace inputs!
    if (filterTag) {
      bindAutocompleteToInput(filterTag, null, currentDate, { tagOnly: true });
    }
    if (frFindInput) {
      bindAutocompleteToInput(frFindInput, null, currentDate);
    }
    if (frReplaceInput) {
      bindAutocompleteToInput(frReplaceInput, null, currentDate);
    }

    const switchSearchTab = (tab) => {
      if (tab === 'findreplace') {
        searchTabFilter?.classList.remove('active');
        searchTabFindReplace?.classList.add('active');
        searchPanelFilter?.classList.add('hidden');
        searchPanelFindReplace?.classList.remove('hidden');
        if (searchModalDesc) searchModalDesc.textContent = 'Safely rename tags or replace text across your entire log history';
        if (frFindInput) frFindInput.focus();
      } else {
        searchTabFilter?.classList.add('active');
        searchTabFindReplace?.classList.remove('active');
        searchPanelFilter?.classList.remove('hidden');
        searchPanelFindReplace?.classList.add('hidden');
        if (searchModalDesc) searchModalDesc.textContent = 'Filter longitudinal records by tag, category, or date range';
      }
    };

    if (searchTabFilter) {
      searchTabFilter.addEventListener('click', () => switchSearchTab('filter'));
    }
    if (searchTabFindReplace) {
      searchTabFindReplace.addEventListener('click', () => switchSearchTab('findreplace'));
    }

    const runFindReplace = async (dryRun) => {
      const findText = frFindInput ? frFindInput.value.trim() : '';
      const replaceText = frReplaceInput ? frReplaceInput.value.trim() : '';
      if (!findText) {
        alert('Please enter a tag or text to find.');
        return;
      }

      const wholeWord = frWholeWord ? frWholeWord.checked : true;
      const caseSensitive = frCaseSensitive ? frCaseSensitive.checked : false;

      const actionBtn = dryRun ? btnFrPreview : btnFrExecute;
      const origText = actionBtn ? actionBtn.textContent : '';
      if (actionBtn) {
        actionBtn.disabled = true;
        actionBtn.textContent = dryRun ? 'Scanning...' : 'Replacing...';
      }

      try {
        const res = await fetch('/api/tools/find-replace', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            find_text: findText,
            replace_text: replaceText,
            whole_word_only: wholeWord,
            case_sensitive: caseSensitive,
            dry_run: dryRun
          })
        });

        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || `Server error ${res.status}`);
        }

        const data = await res.json();

        if (dryRun) {
          if (frMatchCount) frMatchCount.textContent = String(data.count);
          if (frPreviewCount) frPreviewCount.textContent = String(data.count);
          if (btnFrExecute) btnFrExecute.disabled = (data.count === 0);

          if (frPreviewContainer) frPreviewContainer.classList.remove('hidden');
          if (frDiffList) {
            frDiffList.innerHTML = '';
            if (data.count === 0) {
              frDiffList.innerHTML = '<div style="color: var(--text-muted); font-style: italic; padding: 8px;">No matching blocks found across log history.</div>';
            } else {
              data.affected_rows.forEach(item => {
                const diffItem = document.createElement('div');
                diffItem.className = 'fr-diff-item';
                diffItem.innerHTML = `
                  <div class="fr-diff-meta">
                    <span>${item.date}</span>
                    <span>Block ${item.block_index} (${item.time_label})</span>
                  </div>
                  <div class="fr-diff-row">
                    <span class="fr-diff-old">"${escapeHtml(item.old_entry)}"</span>
                    <span class="fr-diff-arrow">→</span>
                    <span class="fr-diff-new">"${escapeHtml(item.new_entry)}"</span>
                  </div>
                `;
                frDiffList.appendChild(diffItem);
              });
            }
          }
        } else {
          analyticsModal?.classList.add('hidden');
          showToast(`Successfully updated ${data.count} blocks across logs!`);

          if (currentDate) await loadBlocksForDate(currentDate);
          if (activePaneId === 'pane-weekly' && weeklyTargetDate) await loadWeeklyGrid(weeklyTargetDate);
          updateHeatmapImage();
          await loadQuickTags();
        }
      } catch (err) {
        console.error('Find/replace error:', err);
        alert(`Find & Replace failed: ${err.message}`);
      } finally {
        if (actionBtn) {
          actionBtn.disabled = false;
          actionBtn.textContent = origText;
        }
      }
    };

    if (btnFrPreview) {
      btnFrPreview.addEventListener('click', () => runFindReplace(true));
    }
    if (btnFrExecute) {
      btnFrExecute.addEventListener('click', () => runFindReplace(false));
    }
  }

  // ==========================================================================
  // Interactive Guided Tutorial System
  // ==========================================================================
  function initTutorial() {
    const tutorialModal = document.getElementById('tutorial-modal');
    const btnStartTutorial = document.getElementById('btn-start-tutorial');
    const btnCloseTutorial = document.getElementById('btn-close-tutorial');
    const tutorialStepTitle = document.getElementById('tutorial-step-title');
    const tutorialStepSubtitle = document.getElementById('tutorial-step-subtitle');
    const tutorialContent = document.getElementById('tutorial-content');
    const tutorialIndicators = document.getElementById('tutorial-indicators');
    const btnTutorialPrev = document.getElementById('btn-tutorial-prev');
    const btnTutorialNext = document.getElementById('btn-tutorial-next');

    let currentStep = 0;
    const TUTORIAL_STEPS = [
      {
        icon: '⏱️',
        title: '48-Block Daily Timeline',
        subtitle: 'The longitudinal foundation of Mnemosyne',
        body: 'Every day is split into 48 discrete thirty-minute blocks (0000–2330). Click into any row to type what you did, and tag it with hashtags (e.g. "Calculus review #math").',
        features: [
          'Live color coding by category: #sleep (Deep Blue), #math (Study Orange), #snu (School Yellow), #coding (Project Purple), #walk (Exercise Green), and more.',
          'If an entry has untagged text or an unrecognized hashtag, the whole row highlights red to help you maintain clean structured data.',
          'Quick navigation: press "t" to jump to Today, or "n" to focus the active block right now.'
        ]
      },
      {
        icon: '💡',
        title: 'Smart Autocomplete & Time Last Week',
        subtitle: 'Log habitual routines in milliseconds',
        body: 'Type "#" into any cell to immediately reveal intelligent tag suggestions, or type plain text to match recurring routines.',
        features: [
          'Recommends frequent tags from your last 30 days (so vacation breaks won\'t suggest old classes).',
          'Suggests "Same time last week" (e.g., your regular Thursday 11:30 AM lecture).',
          'Press Tab or Enter to accept any completion instantly.'
        ]
      },
      {
        icon: '⚡',
        title: 'Multi-Block Drag Selection & Batch Fill',
        subtitle: 'Log continuous sessions in seconds',
        body: 'Click and drag the drag-handle (⠿) across multiple blocks or click "Select Mode" on touch devices to highlight consecutive time blocks.',
        features: [
          'A floating Batch Action Bar appears at the bottom with the block count and range.',
          'Type your note once with tags (with tag autocomplete built right in!) and press Enter.',
          'Every selected block updates simultaneously, saving hundreds of repetitive keystrokes.'
        ]
      },
      {
        icon: '📅',
        title: 'Horizon Views & Spreadsheet Matrix',
        subtitle: 'Multi-day perspective tailored to your rhythm',
        body: 'The Weekly Spreadsheet pane lets you view and edit blocks across multiple days simultaneously. Click any cell to jump or edit directly.',
        features: [
          'Dynamic Today+6 Horizon (e.g. Tue–Mon): 7 continuous forward days starting from your selected date.',
          'Sun–Sat: Traditional calendar week for retrospective reviews.',
          '7 Days: Trailing 7 days of historical logged momentum.',
          '3 Days: Focused triad (Yesterday, Today, Tomorrow) for compact screens.'
        ]
      },
      {
        icon: '📁',
        title: 'Tag Directory & Category Shift Manager',
        subtitle: 'Full taxonomic control over your activities',
        body: 'Click [📁 Tags] in the header to open the full Tag Directory. All tags are grouped into their 11 functional folders with real-time usage stats.',
        features: [
          'Instant live search across all categories and hashtags.',
          'Click any tag to copy it or insert it directly into your active input.',
          'Click "+ Add / Edit Tag" or the pencil icon (✏️) on any tag chip to assign new tags or shift existing tags between categories with retroactive historical updates!'
        ]
      },
      {
        icon: '💾',
        title: 'Zero-Database CSV & Background Git Sync',
        subtitle: 'Uncompromising data privacy and longevity',
        body: 'Mnemosyne has zero opaque database locks. All data lives in a human-readable CSV file (time_logs.csv) with atomic file operations.',
        features: [
          'Every edit is debounced and auto-committed to Git and pushed to your remote repository in the background.',
          'Check the Git Status pill in the header anytime (Git Idle / Git Syncing / Git Synced).',
          'Full offline support via PWA Service Worker — logs update locally and sync automatically.'
        ]
      }
    ];

    function renderStep(idx) {
      currentStep = Math.max(0, Math.min(idx, TUTORIAL_STEPS.length - 1));
      const step = TUTORIAL_STEPS[currentStep];

      if (tutorialStepTitle) tutorialStepTitle.textContent = step.title;
      if (tutorialStepSubtitle) tutorialStepSubtitle.textContent = step.subtitle;

      if (tutorialContent) {
        tutorialContent.innerHTML = `
          <div class="tutorial-slide">
            <div class="tutorial-slide-header">
              <span class="tutorial-icon">${step.icon}</span>
              <div class="tutorial-slide-title">${escapeHtml(step.title)}</div>
            </div>
            <div class="tutorial-slide-body">${escapeHtml(step.body)}</div>
            <ul class="tutorial-feature-list">
              ${step.features.map(f => `<li>${escapeHtml(f)}</li>`).join('')}
            </ul>
          </div>
        `;
      }

      if (tutorialIndicators) {
        tutorialIndicators.innerHTML = '';
        TUTORIAL_STEPS.forEach((_, sIdx) => {
          const dot = document.createElement('span');
          dot.className = `tutorial-dot ${sIdx === currentStep ? 'active' : ''}`;
          dot.addEventListener('click', () => renderStep(sIdx));
          tutorialIndicators.appendChild(dot);
        });
      }

      if (btnTutorialPrev) {
        btnTutorialPrev.disabled = (currentStep === 0);
        btnTutorialPrev.style.opacity = currentStep === 0 ? '0.4' : '1';
      }

      if (btnTutorialNext) {
        btnTutorialNext.textContent = (currentStep === TUTORIAL_STEPS.length - 1) ? 'Finish Walkthrough' : 'Next ▶';
      }
    }

    function openTutorial() {
      if (shortcutsModal) shortcutsModal.classList.add('hidden');
      if (tutorialModal) {
        tutorialModal.classList.remove('hidden');
        renderStep(0);
      }
    }

    function closeTutorial() {
      if (tutorialModal) tutorialModal.classList.add('hidden');
    }

    if (btnStartTutorial) {
      btnStartTutorial.addEventListener('click', openTutorial);
    }
    if (btnCloseTutorial) {
      btnCloseTutorial.addEventListener('click', closeTutorial);
    }
    if (tutorialModal) {
      tutorialModal.addEventListener('click', (e) => {
        if (e.target === tutorialModal) closeTutorial();
      });
    }

    if (btnTutorialPrev) {
      btnTutorialPrev.addEventListener('click', () => {
        if (currentStep > 0) renderStep(currentStep - 1);
      });
    }

    if (btnTutorialNext) {
      btnTutorialNext.addEventListener('click', () => {
        if (currentStep < TUTORIAL_STEPS.length - 1) {
          renderStep(currentStep + 1);
        } else {
          closeTutorial();
          showToast('Walkthrough completed! Happy tracking.');
        }
      });
    }

    document.addEventListener('keydown', (e) => {
      if (!tutorialModal || tutorialModal.classList.contains('hidden')) return;
      if (e.key === 'ArrowRight' || e.key === ' ') {
        e.preventDefault();
        if (currentStep < TUTORIAL_STEPS.length - 1) renderStep(currentStep + 1);
        else closeTutorial();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        if (currentStep > 0) renderStep(currentStep - 1);
      } else if (e.key === 'Escape') {
        closeTutorial();
      }
    });
  }

  // ==========================================================================
  // Feature 1: Daily Headline Controller
  // ==========================================================================
  async function loadHeadlineForDate(dateStr) {
    if (!dailyHeadlineInput) return;
    try {
      const res = await fetch(`/api/headline?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) return;
      const data = await res.json();
      dailyHeadlineInput.value = data.headline || '';
    } catch (e) {
      console.warn('Failed to load headline:', e);
    }
  }

  async function saveDailyHeadline() {
    if (!dailyHeadlineInput) return;
    const headline = dailyHeadlineInput.value.trim();
    try {
      const res = await fetch('/api/headline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: currentDate, headline })
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      if (headlineSaveIndicator) {
        headlineSaveIndicator.classList.remove('hidden');
        setTimeout(() => headlineSaveIndicator.classList.add('hidden'), 1800);
      }
      if (activePaneId === 'pane-weekly') {
        loadWeeklySpreadsheet(weeklyTargetDate || currentDate);
      }
    } catch (e) {
      console.error('Failed to save headline:', e);
    }
  }

  function initDailyHeadline() {
    if (!dailyHeadlineInput) return;
    dailyHeadlineInput.addEventListener('blur', saveDailyHeadline);
    dailyHeadlineInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        dailyHeadlineInput.blur();
      }
    });

    const headlineCard = document.getElementById('daily-headline-card');
    if (headlineCard) {
      headlineCard.addEventListener('mouseenter', (e) => {
        if (document.activeElement === dailyHeadlineInput) return;
        const val = dailyHeadlineInput.value.trim();
        if (!val) return;
        const html = `
          <div class="tooltip-meta-row">
            <span>📰 Daily Narrative Headline</span>
            <span>📅 ${currentDate}</span>
          </div>
          <div class="tooltip-entry-body" style="font-size: 13px; font-weight: 600; color: var(--text-primary); margin: 6px 0; line-height: 1.45;">
            "${escapeHtml(val)}"
          </div>
          <div style="font-size: 11px; color: var(--text-muted); font-style: italic; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 4px; margin-top: 5px;">
            Click input to edit · Auto-saves on blur or Enter
          </div>
        `;
        showAppTooltip(e.clientX, e.clientY, html);
      });
      headlineCard.addEventListener('mousemove', (e) => {
        if (document.activeElement !== dailyHeadlineInput) {
          moveAppTooltip(e.clientX, e.clientY);
        }
      });
      headlineCard.addEventListener('mouseleave', hideAppTooltip);
    }
  }

  // ==========================================================================
  // Feature 2: University Timetable Templates Controller
  // ==========================================================================
  async function loadTimetableTemplates() {
    try {
      const res = await fetch('/api/timetable/template');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      currentTimetableTemplate = data.template || {};
      renderTimetableSlotsForDay(activeTimetableDay);
    } catch (e) {
      console.error('Failed to load timetable templates:', e);
    }
  }

  function renderTimetableSlotsForDay(dayName) {
    activeTimetableDay = dayName;
    if (ttActiveDayHeading) {
      ttActiveDayHeading.textContent = `${dayName} Scheduled Classes`;
    }
    document.querySelectorAll('.tt-day-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.day === dayName);
    });

    if (!timetableSlotsList) return;
    timetableSlotsList.innerHTML = '';
    const slots = currentTimetableTemplate[dayName] || [];

    if (slots.length === 0) {
      timetableSlotsList.innerHTML = '<div style="color: var(--text-muted); font-size: 11px; padding: 12px; font-style: italic;">No classes scheduled for this day. Click "+ Add Class Slot" to add one.</div>';
      return;
    }

    slots.forEach((slot, idx) => {
      const row = document.createElement('div');
      row.className = 'tt-slot-item';

      const startSelect = document.createElement('select');
      startSelect.className = 'tt-slot-select';
      for (let i = 0; i < 48; i++) {
        const opt = document.createElement('option');
        opt.value = i;
        opt.textContent = STANDARD_TIME_LABELS[i].split(' - ')[0];
        if (i === slot.start_block) opt.selected = true;
        startSelect.appendChild(opt);
      }
      startSelect.addEventListener('change', () => {
        slot.start_block = parseInt(startSelect.value, 10);
        if (slot.end_block < slot.start_block) slot.end_block = slot.start_block;
        renderTimetableSlotsForDay(dayName);
      });

      const endSelect = document.createElement('select');
      endSelect.className = 'tt-slot-select';
      for (let i = 0; i < 48; i++) {
        const opt = document.createElement('option');
        opt.value = i;
        opt.textContent = STANDARD_TIME_LABELS[i].split(' - ')[1];
        if (i === slot.end_block) opt.selected = true;
        endSelect.appendChild(opt);
      }
      endSelect.addEventListener('change', () => {
        slot.end_block = parseInt(endSelect.value, 10);
        if (slot.end_block < slot.start_block) slot.start_block = slot.end_block;
      });

      const entryInput = document.createElement('input');
      entryInput.type = 'text';
      entryInput.className = 'tt-slot-entry';
      entryInput.value = slot.entry || '';
      entryInput.placeholder = 'e.g. CSD1001 Programming #csd1001 #study';
      entryInput.addEventListener('input', () => {
        slot.entry = entryInput.value;
      });

      const deleteBtn = document.createElement('button');
      deleteBtn.type = 'button';
      deleteBtn.className = 'tt-slot-delete';
      deleteBtn.innerHTML = '🗑️';
      deleteBtn.title = 'Remove this class slot';
      deleteBtn.addEventListener('click', () => {
        currentTimetableTemplate[dayName].splice(idx, 1);
        renderTimetableSlotsForDay(dayName);
      });

      row.appendChild(startSelect);
      const toSpan = document.createElement('span');
      toSpan.textContent = '→';
      toSpan.style.color = 'var(--text-muted)';
      toSpan.style.fontSize = '11px';
      row.appendChild(toSpan);
      row.appendChild(endSelect);
      row.appendChild(entryInput);
      row.appendChild(deleteBtn);

      timetableSlotsList.appendChild(row);
    });
  }

  function initTimetableTemplates() {
    const btnOpenTimetableWeekly = document.getElementById('btn-open-timetable-weekly');
    const btnOpenTimetableTimeline = document.getElementById('btn-open-timetable-timeline');

    function openTimetableModal() {
      if (timetableModal) timetableModal.classList.remove('hidden');
      loadTimetableTemplates();
    }

    if (btnOpenTimetable) btnOpenTimetable.addEventListener('click', openTimetableModal);
    if (btnOpenTimetableWeekly) btnOpenTimetableWeekly.addEventListener('click', openTimetableModal);
    if (btnOpenTimetableTimeline) btnOpenTimetableTimeline.addEventListener('click', openTimetableModal);

    if (btnCloseTimetable) {
      btnCloseTimetable.addEventListener('click', () => {
        if (timetableModal) timetableModal.classList.add('hidden');
      });
    }

    if (btnCancelTimetable) {
      btnCancelTimetable.addEventListener('click', () => {
        if (timetableModal) timetableModal.classList.add('hidden');
      });
    }

    if (timetableModal) {
      timetableModal.addEventListener('click', (e) => {
        if (e.target === timetableModal) timetableModal.classList.add('hidden');
      });
    }

    document.querySelectorAll('.tt-day-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        renderTimetableSlotsForDay(btn.dataset.day);
      });
    });

    // Quick Add Course buttons in Timetable Modal
    document.querySelectorAll('.tt-quick-add').forEach(btn => {
      btn.addEventListener('click', () => {
        const course = btn.dataset.code || 'Course';
        const tag = btn.dataset.tag || 'study';
        if (!currentTimetableTemplate[activeTimetableDay]) {
          currentTimetableTemplate[activeTimetableDay] = [];
        }
        currentTimetableTemplate[activeTimetableDay].push({
          start_block: 18,
          end_block: 20,
          entry: `${course} Lecture #${tag} #study`
        });
        renderTimetableSlotsForDay(activeTimetableDay);
      });
    });

    if (btnAddTimetableSlot) {
      btnAddTimetableSlot.addEventListener('click', () => {
        if (!currentTimetableTemplate[activeTimetableDay]) {
          currentTimetableTemplate[activeTimetableDay] = [];
        }
        currentTimetableTemplate[activeTimetableDay].push({
          start_block: 18,
          end_block: 20,
          entry: 'CSD1001 Class #csd1001 #study'
        });
        renderTimetableSlotsForDay(activeTimetableDay);
      });
    }

    if (btnSaveTimetable) {
      btnSaveTimetable.addEventListener('click', async () => {
        try {
          const res = await fetch('/api/timetable/template', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ template: currentTimetableTemplate })
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          showToast('✔ University Timetable Template saved!');
          if (timetableModal) timetableModal.classList.add('hidden');
          await loadBlocksForDate(currentDate);
        } catch (e) {
          console.error('Failed to save timetable template:', e);
          showToast('Failed to save timetable template');
        }
      });
    }
  }

  // ==========================================================================
  // Feature 3: Course Targets & Pacing Allocator
  // ==========================================================================
  let currentCourseTargets = {};

  async function loadCoursePacing(dateStr) {
    if (!coursePacingList) return;
    try {
      const res = await fetch(`/api/course-pacing?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderCoursePacing(data);
    } catch (e) {
      console.warn('Failed to load course pacing:', e);
    }
  }

  function renderCoursePacing(data) {
    if (!coursePacingList) return;
    coursePacingList.innerHTML = '';
    const courses = data.courses || [];
    currentCourseTargets = {};
    courses.forEach(c => {
      currentCourseTargets[c.tag] = c.target_hours;
    });

    if (courses.length === 0) {
      coursePacingList.innerHTML = '<div style="color: var(--text-muted); font-size: 11px;">No target courses configured. Click "Set Targets" to add course targets.</div>';
      return;
    }

    courses.forEach(c => {
      const item = document.createElement('div');
      item.className = 'pacing-item';

      const pct = Math.min(100, Math.round(c.percentage));
      let fillCol = 'var(--accent-blue)';
      if (c.status_badge === 'success') fillCol = 'var(--accent-green)';
      else if (c.status_badge === 'warning') fillCol = 'var(--accent-yellow)';

      item.innerHTML = `
        <div class="pacing-header">
          <div style="display: flex; align-items: center;">
            <span class="pacing-tag">${escapeHtml(c.tag)}</span>
            <span class="pacing-badge status-${c.status_badge}">${c.status}</span>
          </div>
          <span class="pacing-meta"><strong>${c.actual_hours.toFixed(1)}h</strong> / ${c.target_hours.toFixed(1)}h (${c.percentage.toFixed(0)}%)</span>
        </div>
        <div class="pacing-bar-track">
          <div class="pacing-bar-fill" style="width: ${pct}%; background-color: ${fillCol};"></div>
        </div>
      `;
      coursePacingList.appendChild(item);
    });
  }

  function initCourseTargetsAndPacing() {
    if (btnEditCourseTargets) {
      btnEditCourseTargets.addEventListener('click', () => {
        if (!courseTargetsForm) return;
        courseTargetsForm.innerHTML = '';
        Object.keys(currentCourseTargets).forEach(tag => {
          const row = document.createElement('div');
          row.className = 'target-row';
          row.innerHTML = `
            <span class="target-tag-label">${escapeHtml(tag)}</span>
            <div style="display: flex; align-items: center; gap: 6px;">
              <input type="number" step="0.5" min="0" max="60" class="target-hours-input" data-tag="${escapeHtml(tag)}" value="${currentCourseTargets[tag]}" />
              <span style="font-size: 11px; color: var(--text-muted);">hrs/wk</span>
            </div>
          `;
          courseTargetsForm.appendChild(row);
        });
        if (courseTargetsModal) courseTargetsModal.classList.remove('hidden');
      });
    }

    if (btnCloseCourseTargets) {
      btnCloseCourseTargets.addEventListener('click', () => {
        if (courseTargetsModal) courseTargetsModal.classList.add('hidden');
      });
    }

    if (btnCancelCourseTargets) {
      btnCancelCourseTargets.addEventListener('click', () => {
        if (courseTargetsModal) courseTargetsModal.classList.add('hidden');
      });
    }

    if (btnSaveCourseTargets) {
      btnSaveCourseTargets.addEventListener('click', async () => {
        const inputs = document.querySelectorAll('.target-hours-input');
        const updatedTargets = {};
        inputs.forEach(inp => {
          updatedTargets[inp.dataset.tag] = parseFloat(inp.value) || 0;
        });

        try {
          const res = await fetch('/api/course-targets', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ targets: updatedTargets })
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          showToast('✔ Course targets updated!');
          if (courseTargetsModal) courseTargetsModal.classList.add('hidden');
          loadCoursePacing(currentDate);
        } catch (e) {
          console.error('Failed to update course targets:', e);
          showToast('Failed to update course targets');
        }
      });
    }
  }

  // ==========================================================================
  // Feature 4: Chronobiology & Circadian Dashboard
  // ==========================================================================
  async function loadChronobiology(dateStr) {
    if (!chronoSleepAvg) return;
    try {
      const res = await fetch(`/api/chronobiology?days=30&date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderChronobiology(data);
    } catch (e) {
      console.warn('Failed to load chronobiology metrics:', e);
    }
  }

  function renderChronobiology(data) {
    if (chronoSleepAvg) chronoSleepAvg.textContent = `${data.avg_sleep_hours.toFixed(1)}h`;
    if (chronoMidpointWeekday) chronoMidpointWeekday.textContent = data.weekday_sleep_midpoint || '--:--';
    if (chronoSocialJetlag) {
      const jMin = data.social_jetlag_minutes || 0;
      chronoSocialJetlag.textContent = jMin > 0 ? `±${jMin}m` : '0m';
      chronoSocialJetlag.style.color = jMin > 60 ? 'var(--accent-yellow)' : 'var(--text-primary)';
    }
    if (chronoPeakWindow) chronoPeakWindow.textContent = data.peak_focus_window || 'N/A';
    if (chronotypeBadge) chronotypeBadge.textContent = data.chronotype || 'Intermediate Focus';

    if (!diurnalBarContainer) return;
    diurnalBarContainer.innerHTML = '';
    const profile = data.diurnal_profile || [];
    const maxDeepCount = Math.max(1, ...profile.map(p => p.deep_work_count));

    profile.forEach((p) => {
      const col = document.createElement('div');
      col.className = 'diurnal-col';

      const heightPct = Math.round((p.deep_work_count / maxDeepCount) * 100);
      const isSleepHour = p.sleep_probability > 0.45;

      const bar = document.createElement('div');
      bar.className = 'diurnal-bar';
      bar.style.height = `${Math.max(4, heightPct)}%`;
      bar.style.backgroundColor = isSleepHour ? 'var(--accent-purple)' : 'var(--accent-orange)';

      col.appendChild(bar);

      col.addEventListener('mouseenter', (e) => {
        const html = `
          <div class="tooltip-meta-row">
            <span>⏱️ ${p.time_label}</span>
            <span>Focus: ${p.deep_work_count} sessions</span>
          </div>
          <div style="font-size: 11px; margin-top: 3px;">
            <div>Deep Work Prob: <strong>${Math.round(p.deep_work_probability * 100)}%</strong></div>
            <div>Sleep Prob: <strong>${Math.round(p.sleep_probability * 100)}%</strong></div>
          </div>
        `;
        showAppTooltip(e.clientX, e.clientY, html);
      });
      col.addEventListener('mousemove', (e) => moveAppTooltip(e.clientX, e.clientY));
      col.addEventListener('mouseleave', hideAppTooltip);

      diurnalBarContainer.appendChild(col);
    });
  }

  // ==========================================================================
  // Feature 5: Obsidian Vault Direct Sync
  // ==========================================================================
  async function syncObsidian(dateStr) {
    showToast('Syncing log to Obsidian 07_Journals...');
    try {
      const res = await fetch('/api/export/obsidian', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date: dateStr })
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.disabled) {
        showToast(data.message || 'Obsidian sync is disabled. Configure in Settings (⚙️).');
        if (obsidianSyncMsg) {
          obsidianSyncMsg.textContent = data.message || 'Obsidian sync is disabled. Configure in Settings (⚙️).';
          obsidianSyncMsg.style.color = 'var(--text-muted)';
        }
        return;
      }
      showToast(`✔ Synced to ${data.file_name}! (Habit checked off)`);
      if (obsidianSyncMsg) {
        obsidianSyncMsg.textContent = `✔ Successfully synchronized with ${data.file_name} (${data.total_hours.toFixed(1)}h logged). Dailies task checked off!`;
        obsidianSyncMsg.style.color = 'var(--accent-green)';
      }
    } catch (e) {
      console.error('Obsidian sync error:', e);
      showToast('Obsidian sync failed');
      if (obsidianSyncMsg) {
        obsidianSyncMsg.textContent = 'Sync failed. Ensure Obsidian vault path is accessible.';
        obsidianSyncMsg.style.color = 'var(--accent-red)';
      }
    }
  }

  function initObsidianSync() {
    if (btnSyncObsidian) {
      btnSyncObsidian.addEventListener('click', () => syncObsidian(currentDate));
    }
    if (btnSyncObsidianPane) {
      btnSyncObsidianPane.addEventListener('click', () => syncObsidian(currentDate));
    }
  }

  // ==========================================================================
  // Feature 6: Vim / Power-User Navigation System
  // ==========================================================================
  function setVimMode(mode) {
    vimMode = mode;
    updateVimStatus();
  }

  function updateVimStatus() {
    if (!vimStatusPill || !vimStatusText) return;
    if (!vimModeEnabled) {
      vimStatusPill.style.display = 'none';
      return;
    }

    vimStatusPill.style.display = 'inline-flex';
    vimStatusPill.style.opacity = '1';
    vimStatusPill.className = `status-pill status-vim mode-${vimMode.toLowerCase()}`;
    vimStatusText.textContent = vimMode;
  }

  function initVimNavigation() {
    updateVimStatus();
    if (vimStatusPill) {
      vimStatusPill.addEventListener('click', () => {
        vimModeEnabled = !vimModeEnabled;
        localStorage.setItem('mnemosyne_vim', vimModeEnabled);
        updateVimStatus();
        showToast(vimModeEnabled ? 'Vim Mode Activated (NORMAL)' : 'Vim Mode Disabled');
      });
    }

    document.addEventListener('keydown', (e) => {
      // Toggle Vim with Alt+V
      if (e.altKey && (e.key === 'v' || e.key === 'V')) {
        e.preventDefault();
        vimModeEnabled = !vimModeEnabled;
        localStorage.setItem('mnemosyne_vim', vimModeEnabled);
        updateVimStatus();
        showToast(vimModeEnabled ? 'Vim Mode Activated' : 'Vim Mode Disabled');
        return;
      }

      if (!vimModeEnabled) return;

      const isInputActive = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName);

      if (isInputActive && e.key === 'Escape') {
        document.activeElement.blur();
        setVimMode('NORMAL');
        return;
      }

      if (isInputActive) return;

      if (vimMode === 'NORMAL') {
        if (e.key === 'i' || e.key === 'a') {
          e.preventDefault();
          if (activeNavBlockIndex !== null) {
            const inp = document.getElementById(`block-input-${activeNavBlockIndex}`);
            if (inp) inp.focus();
          }
          return;
        }

        if (e.key === 'V' || (e.shiftKey && e.key === 'v')) {
          e.preventDefault();
          setVimMode('VISUAL');
          vimVisualStartIndex = activeNavBlockIndex !== null ? activeNavBlockIndex : getCurrentBlockIndex();
          selectRange(vimVisualStartIndex, vimVisualStartIndex);
          showToast('VISUAL MODE — Move with j/k, press c to change, y to copy');
          return;
        }

        if (e.key === 'y' && !e.ctrlKey) {
          e.preventDefault();
          if (activeNavBlockIndex !== null && dayBlocks[activeNavBlockIndex]) {
            vimYankBuffer = dayBlocks[activeNavBlockIndex].entry || '';
            showToast(`Yanked: "${vimYankBuffer || '(empty)'}"`);
          }
          return;
        }

        if (e.key === 'p' && !e.ctrlKey) {
          e.preventDefault();
          if (activeNavBlockIndex !== null && vimYankBuffer !== undefined) {
            handleBlockBlur(activeNavBlockIndex, vimYankBuffer);
            showToast(`Pasted: "${vimYankBuffer}"`);
          }
          return;
        }

        if (e.key === 'x') {
          e.preventDefault();
          if (activeNavBlockIndex !== null) {
            handleBlockBlur(activeNavBlockIndex, '');
            showToast('Cleared block');
          }
          return;
        }
      } else if (vimMode === 'VISUAL') {
        if (e.key === 'Escape') {
          e.preventDefault();
          clearSelection();
          setVimMode('NORMAL');
          return;
        }

        if (e.key === 'j' || e.key === 'ArrowDown') {
          e.preventDefault();
          activeNavBlockIndex = Math.min(47, (activeNavBlockIndex !== null ? activeNavBlockIndex : vimVisualStartIndex) + 1);
          selectRange(Math.min(vimVisualStartIndex, activeNavBlockIndex), Math.max(vimVisualStartIndex, activeNavBlockIndex));
          return;
        }

        if (e.key === 'k' || e.key === 'ArrowUp') {
          e.preventDefault();
          activeNavBlockIndex = Math.max(0, (activeNavBlockIndex !== null ? activeNavBlockIndex : vimVisualStartIndex) - 1);
          selectRange(Math.min(vimVisualStartIndex, activeNavBlockIndex), Math.max(vimVisualStartIndex, activeNavBlockIndex));
          return;
        }

        if (e.key === 'c') {
          e.preventDefault();
          if (batchEntryInput) {
            batchEntryInput.focus();
            setVimMode('INSERT');
          }
          return;
        }

        if (e.key === 'y') {
          e.preventDefault();
          if (activeNavBlockIndex !== null && dayBlocks[activeNavBlockIndex]) {
            vimYankBuffer = dayBlocks[activeNavBlockIndex].entry || '';
            showToast(`Yanked: "${vimYankBuffer}"`);
            clearSelection();
            setVimMode('NORMAL');
          }
          return;
        }
      }
    });
  }

  // ==========================================================================
  // Release 2.3: Extended Analytics, Hover Tooltips & Release Lore
  // ==========================================================================
  const statDeepRatio = document.getElementById('stat-deep-ratio');
  const statFocusDensity = document.getElementById('stat-focus-density');
  const statSriScore = document.getElementById('stat-sri-score');
  const rhythmPowerDay = document.getElementById('rhythm-power-day');
  const rhythmBarsGrid = document.getElementById('rhythm-bars-grid');
  const quadrantSummaryBadge = document.getElementById('quadrant-summary-badge');
  const quadrantsGrid = document.getElementById('quadrants-grid');
  const statMaxStretch = document.getElementById('stat-max-stretch');
  const statAvgBout = document.getElementById('stat-avg-bout');
  const statActiveStreak = document.getElementById('stat-active-streak');
  const statLifetimeHours = document.getElementById('stat-lifetime-hours');

  async function loadExtendedStats(dateStr) {
    if (!statDeepRatio) return;
    try {
      const res = await fetch(`/api/stats/extended?days=30&date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderExtendedStats(data);
    } catch (e) {
      console.warn('Failed to load extended stats:', e);
    }
  }

  function renderExtendedStats(data) {
    if (statDeepRatio) statDeepRatio.textContent = `${data.deep_shallow_ratio.toFixed(2)}x`;
    if (statFocusDensity) statFocusDensity.textContent = `${data.focus_density_pct.toFixed(0)}%`;
    if (statSriScore) {
      statSriScore.textContent = `${data.sri_score.toFixed(0)}%`;
      statSriScore.style.color = data.sri_score >= 80 ? 'var(--accent-green)' : (data.sri_score >= 65 ? 'var(--accent-blue)' : 'var(--accent-yellow)');
    }

    if (rhythmPowerDay) {
      rhythmPowerDay.textContent = `Power Day: ${data.peak_day} (${data.peak_day_hours.toFixed(1)}h)`;
    }

    if (rhythmBarsGrid) {
      rhythmBarsGrid.innerHTML = '';
      const days = data.day_rhythm || [];
      days.forEach(d => {
        const col = document.createElement('div');
        col.className = `rhythm-col ${d.day_full === data.peak_day ? 'is-peak' : ''}`;

        const fillH = Math.max(8, Math.round(d.pct_of_peak));
        const fillCol = d.day_full === data.peak_day ? 'var(--accent-orange)' : 'var(--accent-blue)';

        col.innerHTML = `
          <span class="rhythm-hours-val">${d.avg_focus_hours.toFixed(1)}h</span>
          <div class="rhythm-bar-wrap">
            <div class="rhythm-bar-fill" style="height: ${fillH}%; background-color: ${fillCol};"></div>
          </div>
          <span class="rhythm-day-lbl">${escapeHtml(d.day)}</span>
        `;

        col.addEventListener('mouseenter', (e) => {
          const html = `
            <div class="tooltip-meta-row">
              <span>📅 ${escapeHtml(d.day_full)} Historical Focus</span>
              <span>${d.avg_focus_hours.toFixed(2)}h / day</span>
            </div>
            <div style="font-size: 11px; margin-top: 3px; color: var(--text-secondary);">
              <div>Sample Size: <strong>${d.sample_days} weeks</strong> analyzed</div>
              <div>Relative to Peak: <strong>${d.pct_of_peak.toFixed(0)}%</strong></div>
            </div>
          `;
          showAppTooltip(e.clientX, e.clientY, html);
        });
        col.addEventListener('mousemove', (e) => moveAppTooltip(e.clientX, e.clientY));
        col.addEventListener('mouseleave', hideAppTooltip);

        rhythmBarsGrid.appendChild(col);
      });
    }

    if (quadrantSummaryBadge) {
      const bestQ = (data.quadrant_data || []).reduce((max, q) => q.percentage > max.percentage ? q : max, { label: 'Afternoon', percentage: 0 });
      quadrantSummaryBadge.textContent = `Peak: ${bestQ.label.split(' ')[0]} (${bestQ.percentage.toFixed(0)}%)`;
    }

    if (quadrantsGrid) {
      quadrantsGrid.innerHTML = '';
      (data.quadrant_data || []).forEach(q => {
        const card = document.createElement('div');
        card.className = 'quadrant-card';
        card.innerHTML = `
          <div class="quadrant-header">
            <span class="quadrant-title">${escapeHtml(q.label)}</span>
            <span class="quadrant-time">${escapeHtml(q.time)}</span>
          </div>
          <div class="quadrant-stat-row">
            <span class="quadrant-pct" style="color: ${q.color};">${q.percentage.toFixed(1)}%</span>
            <span class="quadrant-hours">(${q.hours.toFixed(1)}h focus)</span>
          </div>
          <div class="quadrant-track">
            <div class="quadrant-fill" style="width: ${Math.min(100, q.percentage)}%; background-color: ${q.color};"></div>
          </div>
        `;

        card.addEventListener('mouseenter', (e) => {
          const html = `
            <div class="tooltip-meta-row">
              <span>🕒 ${escapeHtml(q.label)}</span>
              <span>${escapeHtml(q.time)}</span>
            </div>
            <div style="font-size: 11px; margin-top: 3px; color: var(--text-secondary);">
              <div>Deep Work Hours: <strong>${q.hours.toFixed(1)}h</strong></div>
              <div>Share of Total Focus: <strong>${q.percentage.toFixed(1)}%</strong></div>
            </div>
          `;
          showAppTooltip(e.clientX, e.clientY, html);
        });
        card.addEventListener('mousemove', (e) => moveAppTooltip(e.clientX, e.clientY));
        card.addEventListener('mouseleave', hideAppTooltip);

        quadrantsGrid.appendChild(card);
      });
    }

    if (statMaxStretch) statMaxStretch.textContent = `${data.max_stretch_today.toFixed(1)}h`;
    if (statAvgBout) statAvgBout.textContent = `${data.avg_bout_hours.toFixed(1)}h`;
    if (statActiveStreak) statActiveStreak.textContent = `${data.active_streak}d`;
    if (statLifetimeHours) statLifetimeHours.textContent = `${data.lifetime_hours.toFixed(0)}h`;
  }

  function initAnalyticsTooltips() {
    document.querySelectorAll('[data-tooltip]').forEach(el => {
      if (el._tooltipBound) return;
      el._tooltipBound = true;

      el.addEventListener('mouseenter', (e) => {
        const text = el.getAttribute('data-tooltip');
        if (!text) return;
        const html = `
          <div class="tooltip-meta-row">
            <span>ℹ️ Scientific Context</span>
          </div>
          <div style="font-size: 11.5px; line-height: 1.45; margin-top: 4px; max-width: 270px; color: var(--text-primary);">
            ${escapeHtml(text)}
          </div>
        `;
        showAppTooltip(e.clientX, e.clientY, html);
      });
      el.addEventListener('mousemove', (e) => moveAppTooltip(e.clientX, e.clientY));
      el.addEventListener('mouseleave', hideAppTooltip);
    });
  }

  // Release Lore & About Modal
  const btnOpenAbout = document.getElementById('btn-open-about');
  const aboutModal = document.getElementById('about-modal');
  const btnCloseAbout = document.getElementById('btn-close-about');
  const releasesTimeline = document.getElementById('releases-timeline');

  function initReleaseNotesAndAbout() {
    if (btnOpenAbout) {
      btnOpenAbout.addEventListener('click', async () => {
        if (aboutModal) aboutModal.classList.remove('hidden');
        await loadReleaseNotes();
      });
    }

    if (btnCloseAbout) {
      btnCloseAbout.addEventListener('click', () => {
        if (aboutModal) aboutModal.classList.add('hidden');
      });
    }

    if (aboutModal) {
      aboutModal.addEventListener('click', (e) => {
        if (e.target === aboutModal) aboutModal.classList.add('hidden');
      });
    }
  }

  async function loadReleaseNotes() {
    if (!releasesTimeline) return;
    try {
      const res = await fetch('/api/system/releases');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      renderReleaseNotes(data);
    } catch (e) {
      console.warn('Failed to load release notes:', e);
    }
  }

  function renderReleaseNotes(data) {
    const targets = [
      releasesTimeline,
      document.getElementById('releases-timeline-settings')
    ].filter(Boolean);

    if (targets.length === 0) return;

    targets.forEach(container => {
      container.innerHTML = '';
      const releases = data.releases || [];

      releases.forEach((rel, idx) => {
        const item = document.createElement('div');
        item.className = `release-item ${idx === 0 ? 'is-current' : ''}`;

        const highlights = (rel.highlights || []).map(h => `<li>${escapeHtml(h)}</li>`).join('');

        item.innerHTML = `
          <div class="release-header">
            <div class="release-title-row">
              <span class="release-icon">${rel.icon || '✨'}</span>
              <span class="release-name">v${escapeHtml(rel.version)} — ${escapeHtml(rel.codename)} <em style="font-size:11px; color:var(--text-muted); font-weight:normal;">(${escapeHtml(rel.sub_codename)})</em></span>
            </div>
            <span class="release-date">${escapeHtml(rel.date)}</span>
          </div>
          <div class="release-muse-domain">🏛️ ${escapeHtml(rel.muse_domain)}</div>
          <div class="release-summary">${escapeHtml(rel.summary)}</div>
          <ul class="release-highlights-list">
            ${highlights}
          </ul>
        `;
        container.appendChild(item);
      });
    });
  }

  // ==========================================================================
  // Settings & Integrations Modal (v2.4 Calliope)
  // ==========================================================================
  const btnOpenSettings = document.getElementById('btn-open-settings');
  const settingsModal = document.getElementById('settings-modal');
  const btnCloseSettings = document.getElementById('btn-close-settings');
  const btnCancelSettings = document.getElementById('btn-cancel-settings');
  const btnSaveSettings = document.getElementById('btn-save-settings');
  const btnTestObsidianPath = document.getElementById('btn-test-obsidian-path');
  
  const settingsObsidianEnabled = document.getElementById('settings-obsidian-enabled');
  const settingsObsidianPath = document.getElementById('settings-obsidian-path');
  const settingsObsidianStatus = document.getElementById('settings-obsidian-status');
  
  const settingsDataDir = document.getElementById('settings-data-dir');
  const settingsDataRecords = document.getElementById('settings-data-records');
  const settingsDataRange = document.getElementById('settings-data-range');
  
  const settingsGitEnabled = document.getElementById('settings-git-enabled');
  const settingsGitBadge = document.getElementById('settings-git-badge');

  function initSettingsModal() {
    if (btnOpenSettings) {
      btnOpenSettings.addEventListener('click', async () => {
        if (settingsModal) settingsModal.classList.remove('hidden');
        await loadSettingsData();
      });
    }

    if (btnCloseSettings) {
      btnCloseSettings.addEventListener('click', () => {
        if (settingsModal) settingsModal.classList.add('hidden');
      });
    }

    if (btnCancelSettings) {
      btnCancelSettings.addEventListener('click', () => {
        if (settingsModal) settingsModal.classList.add('hidden');
      });
    }

    if (settingsModal) {
      settingsModal.addEventListener('click', (e) => {
        if (e.target === settingsModal) settingsModal.classList.add('hidden');
      });

      // Tab switching in Settings modal
      const tabBtns = settingsModal.querySelectorAll('.settings-tab-btn');
      tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
          const targetTab = btn.getAttribute('data-tab');
          tabBtns.forEach(b => b.classList.remove('active'));
          btn.classList.add('active');

          settingsModal.querySelectorAll('.settings-pane').forEach(pane => {
            pane.classList.toggle('active', pane.id === targetTab);
          });
        });
      });
    }

    if (btnTestObsidianPath) {
      btnTestObsidianPath.addEventListener('click', async () => {
        const pathVal = settingsObsidianPath ? settingsObsidianPath.value.trim() : '';
        if (!pathVal) {
          if (settingsObsidianStatus) {
            settingsObsidianStatus.className = 'settings-status-indicator invalid';
            settingsObsidianStatus.textContent = '❌ Please enter a directory path';
          }
          return;
        }
        try {
          const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              obsidian_vault_dir: pathVal,
              obsidian_sync_enabled: settingsObsidianEnabled ? settingsObsidianEnabled.checked : false,
              git_sync_enabled: settingsGitEnabled ? settingsGitEnabled.checked : false
            })
          });
          const data = await res.json();
          if (data.settings && data.settings.obsidian_vault_exists) {
            settingsObsidianStatus.className = 'settings-status-indicator valid';
            settingsObsidianStatus.textContent = '✅ Valid Obsidian vault directory detected!';
          } else {
            settingsObsidianStatus.className = 'settings-status-indicator invalid';
            settingsObsidianStatus.textContent = '❌ Path does not exist or is not a valid folder on this machine.';
          }
        } catch (e) {
          if (settingsObsidianStatus) {
            settingsObsidianStatus.className = 'settings-status-indicator invalid';
            settingsObsidianStatus.textContent = '❌ Error testing path: ' + e.message;
          }
        }
      });
    }

    if (btnSaveSettings) {
      btnSaveSettings.addEventListener('click', async () => {
        try {
          const payload = {
            obsidian_vault_dir: settingsObsidianPath ? settingsObsidianPath.value.trim() : '',
            obsidian_sync_enabled: settingsObsidianEnabled ? settingsObsidianEnabled.checked : false,
            git_sync_enabled: settingsGitEnabled ? settingsGitEnabled.checked : false
          };
          const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          showToast('Settings saved successfully!');
          if (settingsModal) settingsModal.classList.add('hidden');
          pollGitStatus();
        } catch (e) {
          showToast('Failed to save settings: ' + e.message);
        }
      });
    }

    if (settingsGitEnabled) {
      settingsGitEnabled.addEventListener('change', () => {
        if (settingsGitBadge) {
          if (settingsGitEnabled.checked) {
            settingsGitBadge.className = 'badge-disabled';
            settingsGitBadge.style.color = '#ff9e64';
            settingsGitBadge.textContent = 'Enabled (Auto-push active)';
          } else {
            settingsGitBadge.className = 'badge-disabled';
            settingsGitBadge.style.color = '';
            settingsGitBadge.textContent = 'Disabled (Safe for Public Repo)';
          }
        }
      });
    }
  }

  async function loadSettingsData() {
    try {
      const res = await fetch('/api/settings');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      if (settingsObsidianPath) settingsObsidianPath.value = data.obsidian_vault_dir || '';
      if (settingsObsidianEnabled) settingsObsidianEnabled.checked = !!data.obsidian_sync_enabled;
      if (settingsGitEnabled) {
        settingsGitEnabled.checked = !!data.git_sync_enabled;
        settingsGitEnabled.dispatchEvent(new Event('change'));
      }

      if (settingsObsidianStatus) {
        if (data.obsidian_vault_dir) {
          if (data.obsidian_vault_exists) {
            settingsObsidianStatus.className = 'settings-status-indicator valid';
            settingsObsidianStatus.textContent = '✅ Valid Obsidian vault directory';
          } else {
            settingsObsidianStatus.className = 'settings-status-indicator invalid';
            settingsObsidianStatus.textContent = '⚠️ Configured folder not found on this machine';
          }
        } else {
          settingsObsidianStatus.className = 'settings-status-indicator';
          settingsObsidianStatus.textContent = '';
        }
      }

      if (settingsDataDir) settingsDataDir.textContent = data.data_dir || 'data/';
      if (settingsDataRecords) settingsDataRecords.textContent = `${data.total_log_records.toLocaleString()} blocks`;
      if (settingsDataRange && data.date_range && data.date_range.start) {
        settingsDataRange.textContent = `${data.date_range.start} → ${data.date_range.end}`;
      }
    } catch (e) {
      console.warn('Failed to load settings:', e);
    }

    await loadPluginsList();
    await loadReleaseNotes();
  }

  // ==========================================================================
  // Dynamic Per-Plugin Settings & Manager
  // ==========================================================================
  const pluginConfigModal = document.getElementById('plugin-config-modal');
  const btnClosePluginConfig = document.getElementById('btn-close-plugin-config');
  const btnCancelPluginConfig = document.getElementById('btn-cancel-plugin-config');
  const btnSavePluginConfig = document.getElementById('btn-save-plugin-config');
  const pluginConfigTitle = document.getElementById('plugin-config-title');
  const pluginConfigDesc = document.getElementById('plugin-config-desc');
  const pluginConfigFields = document.getElementById('plugin-config-fields');

  let activeConfiguringPlugin = null;
  let installedPluginsCache = [];

  function initPluginConfigModal() {
    if (btnClosePluginConfig) {
      btnClosePluginConfig.addEventListener('click', () => {
        if (pluginConfigModal) pluginConfigModal.classList.add('hidden');
      });
    }

    if (btnCancelPluginConfig) {
      btnCancelPluginConfig.addEventListener('click', () => {
        if (pluginConfigModal) pluginConfigModal.classList.add('hidden');
      });
    }

    if (pluginConfigModal) {
      pluginConfigModal.addEventListener('click', (e) => {
        if (e.target === pluginConfigModal) pluginConfigModal.classList.add('hidden');
      });
    }

    if (btnSavePluginConfig) {
      btnSavePluginConfig.addEventListener('click', async () => {
        if (!activeConfiguringPlugin) return;
        const newSettings = {};

        if (pluginConfigFields) {
          pluginConfigFields.querySelectorAll('.config-field-val').forEach(el => {
            const key = el.getAttribute('data-key');
            const type = el.getAttribute('data-type');
            if (!key) return;

            if (type === 'boolean') {
              newSettings[key] = el.checked;
            } else if (type === 'number') {
              newSettings[key] = el.value === '' ? 0 : Number(el.value);
            } else {
              newSettings[key] = el.value;
            }
          });
        }

        try {
          const res = await fetch('/api/plugins/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              plugin_id: activeConfiguringPlugin.id,
              settings: newSettings
            })
          });
          const result = await res.json();
          if (result.success) {
            showToast(`⚙️ Settings saved for ${activeConfiguringPlugin.name}`);
            if (activeConfiguringPlugin.id === 'obsidian_sync' && settingsObsidianPath && newSettings.vault_dir) {
              settingsObsidianPath.value = newSettings.vault_dir;
            }
            if (pluginConfigModal) pluginConfigModal.classList.add('hidden');
            await loadPluginsList();
            await syncPluginUIState();
            refreshActivePane();
    await loadReleaseNotes();
          } else {
            showToast('Failed to save plugin settings: ' + (result.error || 'Unknown error'));
          }
        } catch (err) {
          showToast('Network error saving plugin settings: ' + err.message);
        }
      });
    }
  }

  function openPluginConfigModal(plugin) {
    if (!plugin || !pluginConfigModal || !pluginConfigFields) return;
    activeConfiguringPlugin = plugin;

    if (pluginConfigTitle) {
      pluginConfigTitle.textContent = `⚙️ ${plugin.name} Settings`;
    }
    if (pluginConfigDesc) {
      pluginConfigDesc.textContent = plugin.description || 'Configure parameters for this extension';
    }

    const schema = plugin.settings_schema || [];
    const current = plugin.settings || {};

    if (schema.length === 0) {
      pluginConfigFields.innerHTML = '<p class="empty-state-text" style="color:var(--text-muted); font-size:12px;">This plugin does not require any additional configuration parameters.</p>';
    } else {
      pluginConfigFields.innerHTML = schema.map(field => {
        const key = field.key;
        const label = field.label || key;
        const desc = field.description ? `<p class="config-field-desc">${field.description}</p>` : '';
        const val = current[key] !== undefined ? current[key] : (field.default !== undefined ? field.default : '');

        if (field.type === 'boolean') {
          return `
            <div class="config-field-checkbox-row">
              <div class="config-field-checkbox-label">
                <span>${label}</span>
                ${desc}
              </div>
              <label class="settings-toggle-label">
                <input type="checkbox" class="config-field-val" data-key="${key}" data-type="boolean" ${val ? 'checked' : ''}>
                <span class="toggle-switch"></span>
              </label>
            </div>
          `;
        } else if (field.type === 'select' || (Array.isArray(field.options) && field.options.length > 0)) {
          const options = field.options || [];
          return `
            <div class="config-field-group">
              <label class="config-field-label">${label}</label>
              ${desc}
              <select class="config-field-select config-field-val" data-key="${key}" data-type="select">
                ${options.map(opt => `<option value="${opt}" ${String(opt) === String(val) ? 'selected' : ''}>${opt}</option>`).join('')}
              </select>
            </div>
          `;
        } else if (field.type === 'number') {
          return `
            <div class="config-field-group">
              <label class="config-field-label">${label}</label>
              ${desc}
              <input type="number" step="any" class="config-field-input config-field-val" data-key="${key}" data-type="number" value="${val}" placeholder="${field.placeholder || ''}">
            </div>
          `;
        } else {
          return `
            <div class="config-field-group">
              <label class="config-field-label">${label}</label>
              ${desc}
              <input type="text" class="config-field-input config-field-val" data-key="${key}" data-type="string" value="${val ? String(val).replace(/"/g, '&quot;') : ''}" placeholder="${field.placeholder || ''}" autocomplete="off" spellcheck="false">
            </div>
          `;
        }
      }).join('');
    }

    pluginConfigModal.classList.remove('hidden');
  }

  async function loadPluginsList() {
    const container = document.getElementById('settings-plugins-list');
    if (!container) return;
    try {
      const res = await fetch('/api/plugins');
      if (!res.ok) return;
      const data = await res.json();
      const plugins = data.plugins || [];
      installedPluginsCache = plugins;

      if (plugins.length === 0) {
        container.innerHTML = '<p class="empty-state-text" style="color:var(--text-muted); font-size:12px;">No plugins detected in <code>plugins/</code>.</p>';
        return;
      }
      container.innerHTML = plugins.map(p => {
        const hasSchema = Array.isArray(p.settings_schema) && p.settings_schema.length > 0;
        return `
          <div class="plugin-card" data-plugin-id="${p.id}">
            <div class="plugin-card-header">
              <div class="plugin-info">
                <span class="plugin-title">📦 ${p.name} <span class="plugin-version">v${p.version}</span></span>
                <p class="plugin-desc">${p.description || ''}</p>
              </div>
              <div class="plugin-actions">
                ${p.id === 'tag_macros' && p.enabled ? `<button type="button" class="btn-plugin-settings btn-open-macro-editor">⚡ Macros</button>` : ''}
                ${hasSchema ? `<button type="button" class="btn-plugin-settings" data-plugin-id="${p.id}">⚙️ Configure</button>` : ''}
                <label class="settings-toggle-label" title="${p.enabled ? 'Click to disable' : 'Click to enable'}">
                  <input type="checkbox" class="plugin-toggle-checkbox" data-plugin-id="${p.id}" ${p.enabled ? 'checked' : ''}>
                  <span class="toggle-switch"></span>
                </label>
              </div>
            </div>
          </div>
        `;
      }).join('');

      container.querySelectorAll('.btn-plugin-settings').forEach(btn => {
        btn.addEventListener('click', (e) => {
          const pid = e.currentTarget.getAttribute('data-plugin-id');
          const plugin = installedPluginsCache.find(p => p.id === pid);
          if (plugin) {
            openPluginConfigModal(plugin);
          }
        });
      });

      container.querySelectorAll('.btn-open-macro-editor').forEach(btn => {
        btn.addEventListener('click', () => {
          if (typeof openMacroEditorModal === 'function') openMacroEditorModal();
        });
      });

      container.querySelectorAll('.plugin-toggle-checkbox').forEach(cb => {
        cb.addEventListener('change', async (e) => {
          const pid = e.target.getAttribute('data-plugin-id');
          const isEnabled = e.target.checked;
          try {
            await fetch('/api/plugins/toggle', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ plugin_id: pid, enabled: isEnabled })
            });
            showToast(`${isEnabled ? 'Enabled' : 'Disabled'} ${pid}`);
            if (pid === 'obsidian_sync' && settingsObsidianEnabled) {
              settingsObsidianEnabled.checked = isEnabled;
            }
            await syncPluginUIState();
            await loadPluginsList();
          } catch (err) {
            showToast('Failed to toggle plugin: ' + err.message);
          }
        });
      });
    } catch (e) {
      console.warn('Failed to load plugins list:', e);
    }
  }

  // ==========================================================================
  // Dynamic First-Party Plugins UI (Calendar Horizons, Sleep Lab, Tag Macros)
  // ==========================================================================
  let activePluginIds = new Set();
  const nowDt = new Date();
  let monthViewYear = nowDt.getFullYear();
  let monthViewMonth = nowDt.getMonth() + 1;
  let yaagViewYear = nowDt.getFullYear();
  let yaagColorMode = 'category';
  let sleepLabDays = 30;
  let tagMacrosState = { macros: [], auto_rules: [], config: { expand_on_space: true, auto_tag_on_save: true } };

  async function syncPluginUIState() {
    try {
      const res = await fetch('/api/plugins');
      if (!res.ok) return;
      const data = await res.json();
      const plugins = data.plugins || [];
      installedPluginsCache = plugins;
      activePluginIds = new Set(plugins.filter(p => p.enabled).map(p => p.id));

      // Show/hide plugin-backed workspace tabs
      document.querySelectorAll('.plugin-tab').forEach(tab => {
        const pid = tab.getAttribute('data-plugin-id');
        if (pid && activePluginIds.has(pid)) {
          tab.classList.remove('hidden');
        } else {
          tab.classList.add('hidden');
          if (tab.dataset.pane === activePaneId) {
            switchWorkspacePane('pane-weekly');
          }
        }
      });

      // Sync tag macros cache
      if (activePluginIds.has('tag_macros')) {
        await loadTagMacros();
      } else {
        tagMacrosState = { macros: [], auto_rules: [], config: { expand_on_space: false, auto_tag_on_save: false } };
      }
    } catch (e) {
      console.warn('Failed to sync plugin UI state:', e);
    }
  }

  // --- Plugin 1: Calendar Horizons (Month View & YAAG) ---
  async function loadMonthView(year, month) {
    const grid = document.getElementById('month-calendar-grid');
    const weekdaysHeader = document.getElementById('month-weekdays-header');
    const labelEl = document.getElementById('month-view-label');
    const statsEl = document.getElementById('month-summary-stats');
    if (!grid) return;

    showPaneLoader('pane-month', 'Building Month Horizon...', `Aggregating 48-block barcodes for ${year}-${String(month).padStart(2, '0')}`);
    try {
      const res = await fetch(`/api/plugins/calendar_horizons/month?year=${year}&month=${month}`);
      if (!res.ok) return;
      const data = await res.json();

      if (labelEl) labelEl.textContent = `${data.month_name} ${data.year}`;
      if (statsEl && data.month_stats) {
        statsEl.innerHTML = `<span class="pane-hint">${data.month_stats.total_hours}h logged · ${data.month_stats.active_days} active days · ${data.month_stats.avg_daily_hours}h/day avg</span>`;
      }

      const startSunday = data.week_start === 'Sunday';
      const weekdayNames = startSunday
        ? ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
        : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
      if (weekdaysHeader) {
        weekdaysHeader.innerHTML = weekdayNames.map(w => `<div>${w}</div>`).join('');
      }

      // Compute leading empty cells
      const firstPyWeekday = data.first_weekday; // 0=Mon..6=Sun
      const leadingEmpty = startSunday ? ((firstPyWeekday + 1) % 7) : firstPyWeekday;

      const todayStr = getLocalDateString();
      const catMeta = data.category_meta || {};

      let html = '';
      for (let i = 0; i < leadingEmpty; i++) {
        html += '<div class="month-day-card is-empty-pad"></div>';
      }

      for (const dayObj of data.days) {
        const isToday = dayObj.date === todayStr;
        const barcodeHtml = dayObj.barcode.map(code => {
          const color = (code === -2)
            ? 'transparent'
            : ((catMeta[code] && catMeta[code].color) || '#565f89');
          return `<div class="barcode-seg" style="background:${color};"></div>`;
        }).join('');

        html += `
          <div class="month-day-card ${isToday ? 'is-today' : ''}" data-date="${dayObj.date}">
            <div>
              <div class="month-day-top">
                <span class="month-day-num">${dayObj.day}</span>
                ${dayObj.logged_hours > 0 ? `<span class="month-day-hours">${dayObj.logged_hours}h</span>` : ''}
              </div>
              <div class="month-day-headline">${dayObj.headline ? escapeHtml(dayObj.headline) : '<span style="opacity:0.35;">—</span>'}</div>
            </div>
            <div class="month-barcode-strip" title="${dayObj.logged_blocks}/48 blocks">${barcodeHtml}</div>
          </div>
        `;
      }

      grid.innerHTML = html;
      grid.querySelectorAll('.month-day-card[data-date]').forEach(card => {
        card.addEventListener('click', () => {
          const targetDate = card.getAttribute('data-date');
          if (targetDate) {
            loadBlocksForDate(targetDate);
            showToast(`Jumped to ${targetDate}`);
          }
        });
      });
    } catch (e) {
      console.warn('Month View load error:', e);
    } finally {
      hidePaneLoader('pane-month');
    }
  }

  async function loadYaagView(year) {
    const container = document.getElementById('yaag-container');
    const labelEl = document.getElementById('yaag-year-label');
    const statsEl = document.getElementById('yaag-summary-stats');
    if (!container) return;

    showPaneLoader('pane-yaag', `Computing ${year} Year At A Glance...`, 'Vectorizing 365 days & computing longitudinal streaks');
    try {
      const res = await fetch(`/api/plugins/calendar_horizons/year?year=${year}`);
      if (!res.ok) return;
      const data = await res.json();

      if (labelEl) labelEl.textContent = String(data.year);
      if (statsEl && data.year_stats) {
        statsEl.innerHTML = `<span class="pane-hint">${data.year_stats.total_hours}h total · ${data.year_stats.active_days} days · 🔥 ${data.year_stats.longest_streak}d streak · Top: ${data.year_stats.top_category}</span>`;
      }

      const monthNames = ['January', 'February', 'March', 'April', 'May', 'June',
        'July', 'August', 'September', 'October', 'November', 'December'];
      const daysMap = data.days || {};

      let html = '<div class="yaag-months-grid">';
      for (let m = 1; m <= 12; m++) {
        const firstDt = new Date(year, m - 1, 1);
        const daysInMonth = new Date(year, m, 0).getDate();
        // Convert JS getDay (0=Sun..6=Sat) to Mon-start (0=Mon..6=Sun)
        const leadingPads = (firstDt.getDay() + 6) % 7;

        let cellsHtml = '';
        for (let p = 0; p < leadingPads; p++) {
          cellsHtml += '<div class="yaag-day-cell is-pad"></div>';
        }
        for (let d = 1; d <= daysInMonth; d++) {
          const dStr = `${year}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
          const info = daysMap[dStr] || { logged_blocks: 0, logged_hours: 0, dominant_category_code: -2, dominant_category_name: 'Unfilled', dominant_category_color: '', headline: '' };
          let bgStyle = '';
          if (info.logged_blocks > 0) {
            if (yaagColorMode === 'density') {
              const alpha = Math.min(1.0, Math.max(0.2, info.logged_blocks / 36));
              bgStyle = `background: rgba(122, 162, 247, ${alpha.toFixed(2)});`;
            } else {
              bgStyle = `background: ${info.dominant_category_color}; opacity: ${Math.min(1.0, Math.max(0.45, info.logged_blocks / 24)).toFixed(2)};`;
            }
          }
          const titleTxt = `${dStr}: ${info.logged_hours}h (${info.dominant_category_name})${info.headline ? ' — ' + info.headline : ''}`;
          cellsHtml += `<div class="yaag-day-cell" data-date="${dStr}" style="${bgStyle}" title="${escapeHtml(titleTxt)}">${d}</div>`;
        }

        html += `
          <div class="yaag-month-block">
            <div class="yaag-month-title"><span>${monthNames[m - 1]}</span></div>
            <div class="yaag-days-grid">${cellsHtml}</div>
          </div>
        `;
      }
      html += '</div>';
      container.innerHTML = html;

      container.querySelectorAll('.yaag-day-cell[data-date]').forEach(cell => {
        cell.addEventListener('click', () => {
          const targetDate = cell.getAttribute('data-date');
          if (targetDate) {
            loadBlocksForDate(targetDate);
            showToast(`Jumped to ${targetDate}`);
          }
        });
      });
    } catch (e) {
      console.warn('YAAG load error:', e);
    } finally {
      hidePaneLoader('pane-yaag');
    }
  }

  function initCalendarHorizons() {
    const btnPrevM = document.getElementById('btn-prev-month');
    const btnNextM = document.getElementById('btn-next-month');
    const btnCurrM = document.getElementById('btn-current-month');
    if (btnPrevM) btnPrevM.addEventListener('click', () => {
      monthViewMonth--;
      if (monthViewMonth < 1) { monthViewMonth = 12; monthViewYear--; }
      loadMonthView(monthViewYear, monthViewMonth);
    });
    if (btnNextM) btnNextM.addEventListener('click', () => {
      monthViewMonth++;
      if (monthViewMonth > 12) { monthViewMonth = 1; monthViewYear++; }
      loadMonthView(monthViewYear, monthViewMonth);
    });
    if (btnCurrM) btnCurrM.addEventListener('click', () => {
      const now = new Date();
      monthViewYear = now.getFullYear();
      monthViewMonth = now.getMonth() + 1;
      loadMonthView(monthViewYear, monthViewMonth);
    });

    const btnPrevY = document.getElementById('btn-prev-year');
    const btnNextY = document.getElementById('btn-next-year');
    const btnCurrY = document.getElementById('btn-current-year');
    if (btnPrevY) btnPrevY.addEventListener('click', () => { yaagViewYear--; loadYaagView(yaagViewYear); });
    if (btnNextY) btnNextY.addEventListener('click', () => { yaagViewYear++; loadYaagView(yaagViewYear); });
    if (btnCurrY) btnCurrY.addEventListener('click', () => { yaagViewYear = new Date().getFullYear(); loadYaagView(yaagViewYear); });

    const modeSelector = document.getElementById('yaag-mode-selector');
    if (modeSelector) {
      modeSelector.querySelectorAll('.grid-view-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          modeSelector.querySelectorAll('.grid-view-btn').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          yaagColorMode = btn.dataset.yaagMode || 'category';
          loadYaagView(yaagViewYear);
        });
      });
    }
  }

  // --- Plugin 2: Sleep Regularity & Chronotype Lab ---
  async function loadSleepLab(days = 30) {
    const kpiGrid = document.getElementById('sleep-kpi-grid');
    const ribbonsList = document.getElementById('sleep-ribbons-list');
    if (!kpiGrid || !ribbonsList) return;

    showPaneLoader('pane-sleep-lab', 'Analyzing Circadian Rhythms...', `Computing SRI, social jetlag & ${days}-day sleep ribbons`);
    try {
      const res = await fetch(`/api/plugins/circadian_sleep/summary?days=${days}&date=${encodeURIComponent(currentDate)}`);
      if (!res.ok) return;
      const data = await res.json();

      kpiGrid.innerHTML = `
        <div class="sleep-kpi-card">
          <span class="sleep-kpi-label">Sleep Regularity (SRI)</span>
          <span class="sleep-kpi-value" style="color: var(--accent-cyan);">${data.sri_score}<span style="font-size:13px; color:var(--text-muted);">/100</span></span>
          <span class="sleep-kpi-sub">${data.sri_status}</span>
        </div>
        <div class="sleep-kpi-card">
          <span class="sleep-kpi-label">Avg Sleep & Debt</span>
          <span class="sleep-kpi-value">${data.avg_sleep_hours}h <span style="font-size:13px; color:${data.sleep_debt_hours > 0 ? 'var(--accent-red)' : 'var(--accent-green)'};">(${data.sleep_debt_hours > 0 ? '-' : '+'}${Math.abs(data.sleep_debt_hours)}h)</span></span>
          <span class="sleep-kpi-sub">Target: ${data.target_sleep_hours}h/night · Naps: ${data.total_nap_hours}h total</span>
        </div>
        <div class="sleep-kpi-card">
          <span class="sleep-kpi-label">Social Jetlag</span>
          <span class="sleep-kpi-value">${data.social_jetlag_hours}h <span style="font-size:13px; color:var(--text-muted);">(${data.social_jetlag_minutes}m)</span></span>
          <span class="sleep-kpi-sub">Wkday ${data.weekday_sleep_midpoint} vs Wkend ${data.weekend_sleep_midpoint}</span>
        </div>
        <div class="sleep-kpi-card">
          <span class="sleep-kpi-label">Chronotype & Peak Focus</span>
          <span class="sleep-kpi-value" style="font-size:17px;">${data.chronotype}</span>
          <span class="sleep-kpi-sub">Peak Focus: ${data.peak_focus_window}</span>
        </div>
      `;

      const timeline = data.nightly_timeline || [];
      if (timeline.length === 0) {
        ribbonsList.innerHTML = '<div class="loading-placeholder">No sleep logs found in this window.</div>';
        return;
      }

      ribbonsList.innerHTML = timeline.map(day => {
        const segs = day.mask.map(m => {
          if (m === 1) return '<div class="sleep-seg is-sleep"></div>';
          if (m === 2) return '<div class="sleep-seg is-nap"></div>';
          return '<div class="sleep-seg"></div>';
        }).join('');
        return `
          <div class="sleep-ribbon-row">
            <span class="sleep-ribbon-date">${day.date.slice(5)} ${day.weekday_short}</span>
            <div class="sleep-ribbon-bar">${segs}</div>
            <span class="sleep-ribbon-hrs">${day.total_rest_hours}h</span>
          </div>
        `;
      }).join('');
    } catch (e) {
      console.warn('Sleep Lab load error:', e);
    } finally {
      hidePaneLoader('pane-sleep-lab');
    }
  }

  function initCircadianSleepLab() {
    const winSel = document.getElementById('sleep-window-selector');
    if (winSel) {
      winSel.querySelectorAll('.grid-view-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          winSel.querySelectorAll('.grid-view-btn').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          sleepLabDays = parseInt(btn.dataset.sleepDays || '30', 10);
          loadSleepLab(sleepLabDays);
        });
      });
    }
    const btnRefresh = document.getElementById('btn-refresh-sleep-lab');
    if (btnRefresh) {
      btnRefresh.addEventListener('click', () => loadSleepLab(sleepLabDays));
    }
  }

  // --- Plugin 3: Text-Expander & Tag Macro Engine ---
  async function loadTagMacros() {
    try {
      const res = await fetch('/api/plugins/tag_macros/macros');
      if (!res.ok) return;
      tagMacrosState = await res.json();
    } catch (e) {
      console.warn('Failed to load tag macros:', e);
    }
  }

  function applyTagMacrosOnSave(text) {
    if (!text || !activePluginIds.has('tag_macros')) return text;
    let out = text.trim();
    const macros = tagMacrosState.macros || [];
    const rules = tagMacrosState.auto_rules || [];
    const cfg = tagMacrosState.config || {};

    // 1. Exact shorthand trigger expansion
    const lowerOut = out.toLowerCase();
    for (const m of macros) {
      if (m.trigger && lowerOut === m.trigger.toLowerCase()) {
        out = m.expansion;
        break;
      }
    }

    // 2. Deterministic keyword auto-tagging
    if (cfg.auto_tag_on_save !== false) {
      const lowerNow = out.toLowerCase();
      for (const r of rules) {
        if (r.keyword && r.append_tags && lowerNow.includes(r.keyword.toLowerCase())) {
          const tagsToAdd = r.append_tags.split(/\s+/).filter(Boolean);
          for (const t of tagsToAdd) {
            const normTag = t.startsWith('#') ? t : `#${t}`;
            if (!out.toLowerCase().includes(normTag.toLowerCase())) {
              out += ` ${normTag}`;
            }
          }
        }
      }
    }
    return out.trim();
  }

  function openMacroEditorModal() {
    const modal = document.getElementById('macro-editor-modal');
    const macroList = document.getElementById('macro-rows-list');
    const ruleList = document.getElementById('autorule-rows-list');
    if (!modal || !macroList || !ruleList) return;

    const renderMacroRow = (trigger = '', expansion = '') => {
      const row = document.createElement('div');
      row.className = 'macro-row-item';
      row.innerHTML = `
        <input type="text" class="macro-trig-in" value="${escapeHtml(trigger)}" placeholder="Trigger (e.g. gym)">
        <input type="text" class="macro-exp-in" value="${escapeHtml(expansion)}" placeholder="Expansion (e.g. Workout #gym #exercise)">
        <button type="button" class="btn-del-macro" title="Delete">&times;</button>
      `;
      row.querySelector('.btn-del-macro').addEventListener('click', () => row.remove());
      return row;
    };

    const renderRuleRow = (keyword = '', append_tags = '') => {
      const row = document.createElement('div');
      row.className = 'macro-row-item';
      row.innerHTML = `
        <input type="text" class="rule-kw-in" value="${escapeHtml(keyword)}" placeholder="Keyword (e.g. lecture)">
        <input type="text" class="rule-tags-in" value="${escapeHtml(append_tags)}" placeholder="Auto-tags (e.g. #study)">
        <button type="button" class="btn-del-macro" title="Delete">&times;</button>
      `;
      row.querySelector('.btn-del-macro').addEventListener('click', () => row.remove());
      return row;
    };

    macroList.innerHTML = '';
    (tagMacrosState.macros || []).forEach(m => macroList.appendChild(renderMacroRow(m.trigger, m.expansion)));
    ruleList.innerHTML = '';
    (tagMacrosState.auto_rules || []).forEach(r => ruleList.appendChild(renderRuleRow(r.keyword, r.append_tags)));

    const btnAddMacro = document.getElementById('btn-add-macro-row');
    const btnAddRule = document.getElementById('btn-add-autorule-row');
    if (btnAddMacro) btnAddMacro.onclick = () => macroList.appendChild(renderMacroRow());
    if (btnAddRule) btnAddRule.onclick = () => ruleList.appendChild(renderRuleRow());

    modal.classList.remove('hidden');
  }

  function initTagMacrosEngine() {
    // Spacebar live expansion inside Daily Timeline & Weekly Grid inputs
    const handleSpaceExpand = (e) => {
      if (e.key !== ' ' || !activePluginIds.has('tag_macros')) return;
      const cfg = tagMacrosState.config || {};
      if (cfg.expand_on_space === false) return;

      const inp = e.target;
      if (!inp || inp.tagName !== 'INPUT') return;
      if (!inp.classList.contains('block-input') && !inp.classList.contains('weekly-input')) return;

      const val = inp.value.trim().toLowerCase();
      if (!val) return;
      const match = (tagMacrosState.macros || []).find(m => m.trigger && m.trigger.toLowerCase() === val);
      if (match) {
        e.preventDefault();
        inp.value = match.expansion + ' ';
      }
    };

    document.addEventListener('keydown', handleSpaceExpand);

    const modal = document.getElementById('macro-editor-modal');
    const btnClose = document.getElementById('btn-close-macro-editor');
    const btnCancel = document.getElementById('btn-cancel-macros');
    const btnSave = document.getElementById('btn-save-macros');

    if (btnClose) btnClose.addEventListener('click', () => modal && modal.classList.add('hidden'));
    if (btnCancel) btnCancel.addEventListener('click', () => modal && modal.classList.add('hidden'));

    if (btnSave) {
      btnSave.addEventListener('click', async () => {
        const macros = [];
        document.querySelectorAll('#macro-rows-list .macro-row-item').forEach(row => {
          const trigger = row.querySelector('.macro-trig-in')?.value.trim();
          const expansion = row.querySelector('.macro-exp-in')?.value.trim();
          if (trigger && expansion) macros.push({ trigger, expansion });
        });
        const auto_rules = [];
        document.querySelectorAll('#autorule-rows-list .macro-row-item').forEach(row => {
          const keyword = row.querySelector('.rule-kw-in')?.value.trim();
          const append_tags = row.querySelector('.rule-tags-in')?.value.trim();
          if (keyword && append_tags) auto_rules.push({ keyword, append_tags });
        });

        try {
          const res = await fetch('/api/plugins/tag_macros/macros', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ macros, auto_rules })
          });
          if (res.ok) {
            const saved = await res.json();
            tagMacrosState.macros = saved.macros || [];
            tagMacrosState.auto_rules = saved.auto_rules || [];
            if (modal) modal.classList.add('hidden');
            showToast('Macros & Auto-Tag rules saved!');
          }
        } catch (err) {
          showToast('Failed to save macros: ' + err.message);
        }
      });
    }
  }

  // --- Initializer ---
  async function init() {
    // Immediately apply saved or default theme
    applyTheme(currentTheme);
    initHeatmapThemePickers();

    initEvents();
    initWallpaper();
    initTagDirectory();
    initBatchTagAdd();
    initFindReplace();
    initHeatmapHover();
    initTutorial();
    initWorkspaceTabs();
    initDailyHeadline();
    initTimetableTemplates();
    initCourseTargetsAndPacing();
    initObsidianSync();
    initVimNavigation();
    initReleaseNotesAndAbout();
    initAnalyticsTooltips();
    initSettingsModal();
    initPluginConfigModal();
    initCalendarHorizons();
    initCircadianSleepLab();
    initTagMacrosEngine();
    await syncPluginUIState();
    await loadCategories();

    const urlParams = new URLSearchParams(window.location.search);
    const dateParam = urlParams.get('date');
    const initialDate = (dateParam && /^\d{4}-\d{2}-\d{2}$/.test(dateParam))
      ? dateParam
      : getLocalDateString();

    currentDate = initialDate;
    await loadQuickTags();
    await loadBlocksForDate(initialDate);

    // Live 'Now' block ticker every 60s
    if (nowTickerTimer) clearInterval(nowTickerTimer);
    nowTickerTimer = setInterval(updateCurrentBlockHighlight, 60000);

    // Background git status poller every 3.5s
    pollGitStatus();
    gitStatusPollInterval = setInterval(pollGitStatus, 3500);

    // Register PWA Service Worker
    if ('serviceWorker' in navigator) {
      window.addEventListener('load', () => {
        navigator.serviceWorker.register('/static/sw.js').catch((err) => {
          console.warn('PWA service worker registration notice:', err);
        });
      });
    }
  }

  // Start app
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
