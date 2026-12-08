/**
 * Timetable & Routine Plugin UI (Mnemosyne)
 * Loaded and activated only when the `timetable_sync` plugin is enabled.
 */
(function () {
  const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  const SHORT_DAYS = {
    Monday: 'Mon', Tuesday: 'Tue', Wednesday: 'Wed', Thursday: 'Thu',
    Friday: 'Fri', Saturday: 'Sat', Sunday: 'Sun'
  };

  let deps = {
    showToast: (msg) => console.log(msg),
    escapeHtml: (s) => String(s || '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c])),
    getCurrentDate: () => new Date().toISOString().slice(0, 10),
    onChanged: () => {}
  };

  let initialized = false;
  let pendingIcsContent = null;

  function blockToTime(b) {
    if (b === 48) return '24:00';
    const mins = Math.max(0, Math.min(47, b)) * 30;
    const hh = String(Math.floor(mins / 60)).padStart(2, '0');
    const mm = String(mins % 60).padStart(2, '0');
    return `${hh}:${mm}`;
  }

  function populateTimeSelects() {
    const startSel = document.getElementById('tt-event-start');
    const endSel = document.getElementById('tt-event-end');
    if (!startSel || !endSel) return;

    startSel.innerHTML = '';
    endSel.innerHTML = '';
    for (let i = 0; i < 48; i++) {
      const opt = document.createElement('option');
      opt.value = String(i);
      opt.textContent = blockToTime(i);
      if (i === 18) opt.selected = true; // 09:00 default
      startSel.appendChild(opt);
    }
    for (let i = 0; i <= 48; i++) {
      const opt = document.createElement('option');
      opt.value = String(i);
      opt.textContent = blockToTime(i);
      if (i === 20) opt.selected = true; // 10:00 default
      endSel.appendChild(opt);
    }
  }

  function getSelectedDays() {
    const pills = document.querySelectorAll('#tt-day-pills .tt-day-pill.active');
    return Array.from(pills).map((p) => p.dataset.day).filter(Boolean);
  }

  function setDayPreset(preset) {
    const pills = document.querySelectorAll('#tt-day-pills .tt-day-pill');
    pills.forEach((p) => {
      const d = p.dataset.day;
      if (preset === 'everyday') p.classList.add('active');
      else if (preset === 'weekdays') p.classList.toggle('active', !['Saturday', 'Sunday'].includes(d));
      else if (preset === 'weekends') p.classList.toggle('active', ['Saturday', 'Sunday'].includes(d));
    });
  }

  function eventCoversWeekday(evt, weekday) {
    const days = evt.days || [];
    const sb = Number(evt.start_block);
    const eb = Number(evt.end_block);
    const idx = WEEKDAYS.indexOf(weekday);
    const prevDay = WEEKDAYS[(idx + 6) % 7];

    if (sb < eb) {
      return days.includes(weekday) ? { start: sb, end: eb, overnightPart: null } : null;
    }
    if (sb > eb) {
      const hasEvening = days.includes(weekday);
      const hasMorning = days.includes(prevDay) && eb > 0;
      if (hasEvening && hasMorning) return { start: sb, end: eb, overnightPart: 'both' };
      if (hasEvening) return { start: sb, end: 48, overnightPart: 'evening' };
      if (hasMorning) return { start: 0, end: eb, overnightPart: 'morning' };
      return null;
    }
    return days.includes(weekday) ? { start: sb, end: sb + 1, overnightPart: null } : null;
  }

  function renderWeekBoard(events) {
    const board = document.getElementById('tt-week-board');
    const countBadge = document.getElementById('tt-events-count');
    if (!board) return;

    if (countBadge) {
      countBadge.textContent = `${events.length} event${events.length === 1 ? '' : 's'}`;
    }

    board.innerHTML = '';
    WEEKDAYS.forEach((day) => {
      const col = document.createElement('div');
      col.className = 'tt-day-col';

      const header = document.createElement('div');
      header.className = 'tt-day-col-header';
      header.textContent = SHORT_DAYS[day];
      col.appendChild(header);

      const body = document.createElement('div');
      body.className = 'tt-day-col-body';

      const dayItems = [];
      events.forEach((evt) => {
        const span = eventCoversWeekday(evt, day);
        if (span) {
          dayItems.push({ evt, span });
        }
      });

      dayItems.sort((a, b) => a.span.start - b.span.start);

      if (dayItems.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'tt-day-empty';
        empty.textContent = '—';
        body.appendChild(empty);
      } else {
        dayItems.forEach(({ evt, span }) => {
          const card = document.createElement('div');
          card.className = `tt-event-chip tt-source-${evt.source || 'manual'}`;

          const timeLabel = `${blockToTime(span.start)}–${blockToTime(span.end)}`;
          const dayCount = (evt.days || []).length;
          const badge = dayCount === 7 ? 'Daily' : `${dayCount}d`;

          card.innerHTML = `
            <div class="tt-event-chip-top">
              <span class="tt-event-time">${timeLabel}</span>
              <button type="button" class="tt-event-del" title="Delete event (${deps.escapeHtml(evt.title)})">&times;</button>
            </div>
            <div class="tt-event-title">${deps.escapeHtml(evt.title)}</div>
            <div class="tt-event-meta">${badge} · ${deps.escapeHtml(evt.source || 'manual')}</div>
          `;

          card.querySelector('.tt-event-del').addEventListener('click', async () => {
            try {
              const res = await fetch(`/api/plugins/timetable_sync/events/${encodeURIComponent(evt.id)}`, {
                method: 'DELETE'
              });
              if (!res.ok) throw new Error('Delete failed');
              deps.showToast(`Removed "${evt.title}"`);
              await loadWorkspace();
              deps.onChanged();
            } catch (err) {
              deps.showToast('Failed to delete event');
            }
          });

          body.appendChild(card);
        });
      }

      col.appendChild(body);
      board.appendChild(col);
    });
  }

  function renderAutoSuggestions(autoList) {
    const listEl = document.getElementById('tt-auto-list');
    const countBadge = document.getElementById('tt-auto-count');
    if (!listEl) return;

    if (countBadge) countBadge.textContent = `${autoList.length} detected`;
    listEl.innerHTML = '';

    if (autoList.length === 0) {
      listEl.innerHTML = '<div class="tt-empty-msg">No recurring habits detected yet. Keep logging!</div>';
      return;
    }

    autoList.forEach((sug) => {
      const row = document.createElement('div');
      row.className = 'tt-list-row';
      const pct = Math.round((sug.confidence || 0) * 100);
      row.innerHTML = `
        <div class="tt-list-info">
          <span class="tt-list-slot">${SHORT_DAYS[sug.weekday] || sug.weekday} ${sug.time_label}</span>
          <span class="tt-list-entry">${deps.escapeHtml(sug.entry)}</span>
          <span class="tt-list-stats">${sug.occurrences}/${sug.sample_size} (${pct}%)</span>
        </div>
        <div class="tt-list-actions">
          <button type="button" class="tt-mini-btn tt-promote-btn" title="Pin as permanent timetable event">Pin</button>
          <button type="button" class="tt-mini-btn tt-dismiss-btn" title="Suppress this suggestion">Dismiss</button>
        </div>
      `;

      row.querySelector('.tt-promote-btn').addEventListener('click', async () => {
        try {
          const res = await fetch('/api/plugins/timetable_sync/suggestions/promote', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              weekday: sug.weekday,
              block_index: sug.block_index,
              entry: sug.entry
            })
          });
          if (!res.ok) throw new Error('Promote failed');
          deps.showToast(`Pinned "${sug.entry}" to ${SHORT_DAYS[sug.weekday]} ${sug.time_label}`);
          await loadWorkspace();
          deps.onChanged();
        } catch (err) {
          deps.showToast('Failed to pin suggestion');
        }
      });

      row.querySelector('.tt-dismiss-btn').addEventListener('click', async () => {
        try {
          await punishSuggestion(sug.weekday, sug.block_index, sug.entry);
          deps.showToast(`Suppressed "${sug.entry}" at ${SHORT_DAYS[sug.weekday]} ${sug.time_label}`);
          await loadWorkspace();
          deps.onChanged();
        } catch (err) {
          deps.showToast('Failed to suppress suggestion');
        }
      });

      listEl.appendChild(row);
    });
  }

  function renderPunishments(punishments) {
    const listEl = document.getElementById('tt-punished-list');
    const countBadge = document.getElementById('tt-punished-count');
    if (!listEl) return;

    if (countBadge) countBadge.textContent = `${punishments.length} suppressed`;
    listEl.innerHTML = '';

    if (punishments.length === 0) {
      listEl.innerHTML = '<div class="tt-empty-msg">No suppressed suggestions.</div>';
      return;
    }

    punishments.forEach((p) => {
      const row = document.createElement('div');
      row.className = 'tt-list-row';
      row.innerHTML = `
        <div class="tt-list-info">
          <span class="tt-list-slot">${SHORT_DAYS[p.weekday] || p.weekday} ${p.time_label || blockToTime(p.block_index)}</span>
          <span class="tt-list-entry tt-struck">${deps.escapeHtml(p.entry)}</span>
        </div>
        <div class="tt-list-actions">
          <button type="button" class="tt-mini-btn tt-restore-btn" title="Allow this suggestion again">Restore</button>
        </div>
      `;

      row.querySelector('.tt-restore-btn').addEventListener('click', async () => {
        try {
          const res = await fetch('/api/plugins/timetable_sync/punishments/restore', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ key: p.key })
          });
          if (!res.ok) throw new Error('Restore failed');
          deps.showToast(`Restored "${p.entry}"`);
          await loadWorkspace();
          deps.onChanged();
        } catch (err) {
          deps.showToast('Failed to restore suggestion');
        }
      });

      listEl.appendChild(row);
    });
  }

  async function loadWorkspace() {
    try {
      const dateStr = deps.getCurrentDate();
      const res = await fetch(`/api/plugins/timetable_sync/state?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) return;
      const data = await res.json();
      renderWeekBoard(data.events || []);
      renderAutoSuggestions(data.auto_suggestions || []);
      renderPunishments(data.punishments || []);
    } catch (err) {
      console.error('Failed to load timetable workspace:', err);
    }
  }

  async function fetchSuggestions(dateStr) {
    try {
      const res = await fetch(`/api/plugins/timetable_sync/suggestions?date=${encodeURIComponent(dateStr)}`);
      if (!res.ok) return { date: dateStr, weekday: '', blocks: {} };
      return await res.json();
    } catch (err) {
      return { date: dateStr, weekday: '', blocks: {} };
    }
  }

  async function punishSuggestion(weekday, blockIndex, entry) {
    const res = await fetch('/api/plugins/timetable_sync/suggestions/punish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ weekday, block_index: blockIndex, entry })
    });
    if (!res.ok) throw new Error('Punish failed');
    return await res.json();
  }

  function bindEvents() {
    populateTimeSelects();

    document.querySelectorAll('#tt-day-pills .tt-day-pill').forEach((pill) => {
      pill.addEventListener('click', () => pill.classList.toggle('active'));
    });

    document.querySelectorAll('.tt-preset-btn').forEach((btn) => {
      btn.addEventListener('click', () => setDayPreset(btn.dataset.preset));
    });

    const addBtn = document.getElementById('tt-add-event-btn');
    const titleInp = document.getElementById('tt-event-title');
    if (addBtn && titleInp) {
      const submitEvent = async () => {
        const title = titleInp.value.trim();
        const days = getSelectedDays();
        const startBlock = parseInt(document.getElementById('tt-event-start').value, 10);
        const endBlock = parseInt(document.getElementById('tt-event-end').value, 10);

        if (!title) {
          deps.showToast('Enter an activity or #tag');
          titleInp.focus();
          return;
        }
        if (days.length === 0) {
          deps.showToast('Select at least one weekday');
          return;
        }

        try {
          const res = await fetch('/api/plugins/timetable_sync/events', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              title,
              days,
              start_block: startBlock,
              end_block: endBlock,
              source: 'manual'
            })
          });
          if (!res.ok) throw new Error('Save failed');
          titleInp.value = '';
          deps.showToast(`Added "${title}" to timetable`);
          await loadWorkspace();
          deps.onChanged();
        } catch (err) {
          deps.showToast('Failed to add timetable event');
        }
      };

      addBtn.addEventListener('click', submitEvent);
      titleInp.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          submitEvent();
        }
      });
    }

    const refreshBtn = document.getElementById('tt-refresh-btn');
    if (refreshBtn) {
      refreshBtn.addEventListener('click', loadWorkspace);
    }

    const toggleIcsBtn = document.getElementById('tt-toggle-ics-btn');
    const icsDrawer = document.getElementById('tt-ics-drawer');
    if (toggleIcsBtn && icsDrawer) {
      toggleIcsBtn.addEventListener('click', () => icsDrawer.classList.toggle('hidden'));
    }

    const icsFileInput = document.getElementById('tt-ics-file');
    if (icsFileInput) {
      icsFileInput.addEventListener('change', (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = () => {
          pendingIcsContent = reader.result;
          deps.showToast(`Loaded ${file.name} — click Import`);
        };
        reader.readAsText(file);
      });
    }

    const icsImportBtn = document.getElementById('tt-ics-import-btn');
    if (icsImportBtn) {
      icsImportBtn.addEventListener('click', async () => {
        const url = (document.getElementById('tt-ics-url')?.value || '').trim();
        const tag = (document.getElementById('tt-ics-tag')?.value || '#study').trim();
        try {
          const res = await fetch('/api/plugins/timetable_sync/ics/import', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              ics_url: url || null,
              ics_content: pendingIcsContent || null,
              default_tag: tag,
              replace_ics: true
            })
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || 'Import failed');
          pendingIcsContent = null;
          deps.showToast(`Imported ${data.imported_count} events from .ics`);
          await loadWorkspace();
          deps.onChanged();
        } catch (err) {
          deps.showToast(`Import failed: ${err.message}`);
        }
      });
    }
  }

  window.MnemosyneTimetable = {
    init(options) {
      deps = { ...deps, ...options };
      if (!initialized) {
        initialized = true;
        bindEvents();
      }
    },
    loadWorkspace,
    fetchSuggestions,
    punishSuggestion
  };
})();
