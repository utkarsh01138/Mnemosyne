/**
 * Command Palette (Ctrl+K / Cmd+K) for Mnemosyne / Nemo.
 */
(function () {
  const RECENT_KEY = 'mnemosyne_palette_recent_v1';

  let commands = [];
  let filtered = [];
  let selectedIdx = 0;
  let isOpen = false;
  let getCommandsFn = () => [];

  function getRecentIds() {
    try {
      return JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
    } catch {
      return [];
    }
  }

  function pushRecentId(id) {
    try {
      const next = [id, ...getRecentIds().filter((x) => x !== id)].slice(0, 5);
      localStorage.setItem(RECENT_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  }

  function scoreMatch(query, cmd) {
    if (!query) return 1;
    const q = query.toLowerCase().trim();
    const hay = `${cmd.category} ${cmd.label} ${cmd.keywords || ''}`.toLowerCase();
    if (cmd.label.toLowerCase().startsWith(q)) return 100;
    if (hay.includes(q)) return 60;
    // Simple subsequence fuzzy match
    let qi = 0;
    for (let i = 0; i < hay.length && qi < q.length; i++) {
      if (hay[i] === q[qi]) qi++;
    }
    return qi === q.length ? 25 : 0;
  }

  function renderList() {
    const listEl = document.getElementById('cmd-palette-list');
    if (!listEl) return;

    if (filtered.length === 0) {
      listEl.innerHTML = '<div class="cmd-palette-empty">No matching commands</div>';
      return;
    }

    listEl.innerHTML = '';
    filtered.forEach((cmd, idx) => {
      const row = document.createElement('div');
      row.className = `cmd-palette-item${idx === selectedIdx ? ' is-selected' : ''}`;
      row.dataset.idx = String(idx);
      row.innerHTML = `
        <div class="cmd-item-left">
          <span class="cmd-item-icon">${cmd.icon || '›'}</span>
          <span class="cmd-item-cat">${cmd.category}</span>
          <span class="cmd-item-label">${cmd.label}</span>
        </div>
        ${cmd.shortcut ? `<kbd class="cmd-item-kbd">${cmd.shortcut}</kbd>` : ''}
      `;
      row.addEventListener('mouseenter', () => {
        selectedIdx = idx;
        updateSelectionHighlight();
      });
      row.addEventListener('click', () => executeIndex(idx));
      listEl.appendChild(row);
    });
  }

  function updateSelectionHighlight() {
    const listEl = document.getElementById('cmd-palette-list');
    if (!listEl) return;
    const rows = listEl.querySelectorAll('.cmd-palette-item');
    rows.forEach((r, i) => {
      r.classList.toggle('is-selected', i === selectedIdx);
      if (i === selectedIdx) r.scrollIntoView({ block: 'nearest' });
    });
  }

  function filterCommands(query) {
    commands = getCommandsFn();
    if (!query || !query.trim()) {
      const recent = getRecentIds();
      filtered = [...commands].sort((a, b) => {
        const ra = recent.indexOf(a.id);
        const rb = recent.indexOf(b.id);
        if (ra !== -1 && rb !== -1) return ra - rb;
        if (ra !== -1) return -1;
        if (rb !== -1) return 1;
        return 0;
      });
    } else {
      filtered = commands
        .map((c) => ({ c, s: scoreMatch(query, c) }))
        .filter((x) => x.s > 0)
        .sort((a, b) => b.s - a.s)
        .map((x) => x.c);
    }
    selectedIdx = 0;
    renderList();
  }

  function executeIndex(idx) {
    const cmd = filtered[idx];
    if (!cmd) return;
    pushRecentId(cmd.id);
    close();
    try {
      cmd.run();
    } catch (e) {
      console.error('Command execution error:', e);
    }
  }

  function open() {
    const modal = document.getElementById('cmd-palette-modal');
    const inp = document.getElementById('cmd-palette-input');
    if (!modal || !inp) return;
    isOpen = true;
    modal.classList.remove('hidden');
    inp.value = '';
    filterCommands('');
    requestAnimationFrame(() => inp.focus());
  }

  function close() {
    const modal = document.getElementById('cmd-palette-modal');
    if (!modal) return;
    isOpen = false;
    modal.classList.add('hidden');
  }

  function bind() {
    const modal = document.getElementById('cmd-palette-modal');
    const inp = document.getElementById('cmd-palette-input');
    const triggerBtn = document.getElementById('btn-open-palette');

    if (triggerBtn) {
      triggerBtn.addEventListener('click', open);
    }

    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) close();
      });
    }

    if (inp) {
      inp.addEventListener('input', () => filterCommands(inp.value));
      inp.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          if (filtered.length > 0) {
            selectedIdx = (selectedIdx + 1) % filtered.length;
            updateSelectionHighlight();
          }
        } else if (e.key === 'ArrowUp') {
          e.preventDefault();
          if (filtered.length > 0) {
            selectedIdx = (selectedIdx - 1 + filtered.length) % filtered.length;
            updateSelectionHighlight();
          }
        } else if (e.key === 'Enter') {
          e.preventDefault();
          executeIndex(selectedIdx);
        } else if (e.key === 'Escape') {
          e.preventDefault();
          close();
        }
      });
    }

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (isOpen) close();
        else open();
      }
    });
  }

  window.MnemosynePalette = {
    init(providerFn) {
      getCommandsFn = providerFn || (() => []);
      bind();
    },
    open,
    close
  };
})();
