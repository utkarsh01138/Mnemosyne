/**
 * Lightweight 3-Zone Split-Dock Layout Engine (Mnemosyne)
 * Supports Left / Center / Right dock zones, drag-and-drop tab movement,
 * resizable splitters, Focus Mode, and localStorage persistence.
 */
(function () {
  const STORAGE_KEY = 'mnemosyne_dock_layout_v1';
  const ZONES = ['left', 'center', 'right'];

  const DEFAULT_LAYOUT = {
    panes: {
      'pane-daily': 'center',
      'pane-weekly': 'right',
      'pane-heatmap': 'right',
      'pane-lastweek': 'right',
      'pane-stats': 'right',
      'pane-month': 'right',
      'pane-yaag': 'right',
      'pane-sleep-lab': 'right',
      'pane-timetable': 'right',
      'pane-academics': 'right'
    },
    active: {
      left: null,
      center: 'pane-daily',
      right: 'pane-weekly'
    },
    collapsed: {
      left: true,
      center: false,
      right: false
    },
    widths: {
      left: 340,
      right: 580
    },
    focusMode: false
  };

  let layout = null;
  let draggedPaneId = null;
  let onPaneActivated = () => {};

  function loadLayout() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        return {
          panes: { ...DEFAULT_LAYOUT.panes, ...(parsed.panes || {}) },
          active: { ...DEFAULT_LAYOUT.active, ...(parsed.active || {}) },
          collapsed: { ...DEFAULT_LAYOUT.collapsed, ...(parsed.collapsed || {}) },
          widths: { ...DEFAULT_LAYOUT.widths, ...(parsed.widths || {}) },
          focusMode: Boolean(parsed.focusMode)
        };
      }
    } catch (e) {
      console.warn('Could not parse dock layout:', e);
    }
    return JSON.parse(JSON.stringify(DEFAULT_LAYOUT));
  }

  function saveLayout() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(layout));
    } catch (e) {
      // ignore quota errors
    }
  }

  function getZoneEls(zone) {
    return {
      dock: document.getElementById(`dock-${zone}`),
      tabBar: document.getElementById(`dock-tabs-${zone}`),
      panesWrap: document.getElementById(`dock-panes-${zone}`)
    };
  }

  function getVisibleTabsInZone(zone) {
    const { tabBar } = getZoneEls(zone);
    if (!tabBar) return [];
    return Array.from(tabBar.querySelectorAll('.ws-tab')).filter(
      (t) => !t.classList.contains('hidden')
    );
  }

  function applyWidthsAndCollapse() {
    const leftDock = document.getElementById('dock-left');
    const centerDock = document.getElementById('dock-center');
    const rightDock = document.getElementById('dock-right');
    const resizerLeft = document.getElementById('dock-resizer-left');
    const resizerRight = document.getElementById('dock-resizer-right');
    const focusBtn = document.getElementById('btn-focus-mode');

    const leftEmpty = getVisibleTabsInZone('left').length === 0;
    const centerEmpty = getVisibleTabsInZone('center').length === 0;
    const rightEmpty = getVisibleTabsInZone('right').length === 0;

    const centerCollapsed = centerEmpty;
    let leftCollapsed = layout.focusMode || layout.collapsed.left;
    let rightCollapsed = layout.focusMode || layout.collapsed.right || rightEmpty;

    // Never leave all zones collapsed if a side dock has tabs
    if (centerCollapsed && rightCollapsed && !rightEmpty) {
      rightCollapsed = false;
      layout.collapsed.right = false;
      layout.focusMode = false;
    }
    if (centerCollapsed && rightEmpty && leftCollapsed && !leftEmpty) {
      leftCollapsed = false;
      layout.collapsed.left = false;
      layout.focusMode = false;
    }

    if (leftDock) {
      leftDock.classList.toggle('dock-collapsed', leftCollapsed);
      leftDock.classList.toggle('dock-expand-fill', !leftCollapsed && centerCollapsed && rightCollapsed);
      if (!leftCollapsed && !(centerCollapsed && rightCollapsed)) {
        leftDock.style.width = `${Math.max(220, Math.min(720, layout.widths.left))}px`;
      } else if (!leftCollapsed) {
        leftDock.style.width = '';
      }
    }
    if (centerDock) {
      centerDock.classList.toggle('dock-collapsed', centerCollapsed);
    }
    if (rightDock) {
      rightDock.classList.toggle('dock-collapsed', rightCollapsed);
      rightDock.classList.toggle('dock-expand-fill', !rightCollapsed && centerCollapsed);
      if (!rightCollapsed && !centerCollapsed) {
        rightDock.style.width = `${Math.max(220, Math.min(900, layout.widths.right))}px`;
      } else if (!rightCollapsed) {
        rightDock.style.width = '';
      }
    }

    if (resizerLeft) {
      resizerLeft.classList.toggle('hidden', centerCollapsed);
      resizerLeft.classList.toggle('is-collapsed-edge', leftCollapsed);
      resizerLeft.title = leftCollapsed ? 'Click to expand Left Dock' : 'Drag to resize (drag to edge to collapse)';
    }
    if (resizerRight) {
      resizerRight.classList.toggle('hidden', rightEmpty || centerCollapsed);
      resizerRight.classList.toggle('is-collapsed-edge', !rightEmpty && rightCollapsed);
      resizerRight.title = rightCollapsed ? 'Click to expand Right Dock' : 'Drag to resize (drag to edge to collapse)';
    }
    if (focusBtn) focusBtn.classList.toggle('active', layout.focusMode);
  }

  function syncZoneActiveState(zone) {
    const { tabBar, panesWrap } = getZoneEls(zone);
    if (!tabBar || !panesWrap) return;

    const visibleTabs = getVisibleTabsInZone(zone);
    let activeId = layout.active[zone];

    const validActive = visibleTabs.some((t) => t.dataset.pane === activeId);
    if (!validActive) {
      activeId = visibleTabs.length > 0 ? visibleTabs[0].dataset.pane : null;
      layout.active[zone] = activeId;
    }

    tabBar.querySelectorAll('.ws-tab').forEach((tab) => {
      tab.classList.toggle('active', tab.dataset.pane === activeId);
    });
    panesWrap.querySelectorAll(':scope > .workspace-pane').forEach((pane) => {
      pane.classList.toggle('active', pane.id === activeId);
    });
  }

  function mountAllPanes() {
    ZONES.forEach((zone) => {
      const { tabBar, panesWrap } = getZoneEls(zone);
      if (!tabBar || !panesWrap) return;
      // Preserve order of tabs
      Object.entries(layout.panes).forEach(([paneId, targetZone]) => {
        if (targetZone !== zone) return;
        const tab = document.querySelector(`.ws-tab[data-pane="${paneId}"]`);
        const pane = document.getElementById(paneId);
        if (tab && tab.parentElement !== tabBar) tabBar.appendChild(tab);
        if (pane && pane.parentElement !== panesWrap) panesWrap.appendChild(pane);
      });
    });

    ZONES.forEach(syncZoneActiveState);
    applyWidthsAndCollapse();
  }

  function movePaneToZone(paneId, targetZone) {
    if (!ZONES.includes(targetZone)) return;
    const prevZone = layout.panes[paneId];
    const { tabBar, panesWrap } = getZoneEls(targetZone);
    const tab = document.querySelector(`.ws-tab[data-pane="${paneId}"]`);
    const pane = document.getElementById(paneId);
    if (!tabBar || !panesWrap || !tab || !pane) return;

    tabBar.appendChild(tab);
    panesWrap.appendChild(pane);
    layout.panes[paneId] = targetZone;
    layout.active[targetZone] = paneId;
    layout.collapsed[targetZone] = false;
    if (layout.focusMode && targetZone !== 'center') {
      layout.focusMode = false;
    }

    if (prevZone && prevZone !== targetZone) {
      syncZoneActiveState(prevZone);
      if (getVisibleTabsInZone(prevZone).length === 0 && prevZone !== 'center') {
        layout.collapsed[prevZone] = true;
      }
    }
    syncZoneActiveState(targetZone);
    applyWidthsAndCollapse();
    saveLayout();
    onPaneActivated(paneId);
  }

  function activatePane(paneId) {
    const zone = layout.panes[paneId] || 'right';
    layout.active[zone] = paneId;
    if (layout.collapsed[zone]) {
      layout.collapsed[zone] = false;
    }
    if (layout.focusMode && zone !== 'center') {
      layout.focusMode = false;
    }
    syncZoneActiveState(zone);
    applyWidthsAndCollapse();
    saveLayout();
    onPaneActivated(paneId);
  }

  function bindDragAndDrop() {
    document.querySelectorAll('.ws-tab').forEach((tab) => {
      tab.setAttribute('draggable', 'true');
      tab.addEventListener('dragstart', (e) => {
        draggedPaneId = tab.dataset.pane;
        tab.classList.add('is-dragging');
        document.body.classList.add('dock-is-dragging');
        if (e.dataTransfer) {
          e.dataTransfer.effectAllowed = 'move';
          e.dataTransfer.setData('text/plain', draggedPaneId);
        }
      });
      tab.addEventListener('dragend', () => {
        draggedPaneId = null;
        tab.classList.remove('is-dragging');
        document.body.classList.remove('dock-is-dragging');
        document.querySelectorAll('.dock-drop-active').forEach((el) => el.classList.remove('dock-drop-active'));
      });
    });

    ZONES.forEach((zone) => {
      const { dock } = getZoneEls(zone);
      if (!dock) return;

      dock.addEventListener('dragover', (e) => {
        if (!draggedPaneId) return;
        e.preventDefault();
        if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
        dock.classList.add('dock-drop-active');
      });

      dock.addEventListener('dragleave', (e) => {
        if (!dock.contains(e.relatedTarget)) {
          dock.classList.remove('dock-drop-active');
        }
      });

      dock.addEventListener('drop', (e) => {
        e.preventDefault();
        dock.classList.remove('dock-drop-active');
        const pid = draggedPaneId || (e.dataTransfer && e.dataTransfer.getData('text/plain'));
        if (pid) {
          movePaneToZone(pid, zone);
        }
      });
    });
  }

  function bindResizers() {
    const setupResizer = (resizerId, zone, direction) => {
      const resizer = document.getElementById(resizerId);
      const { dock } = getZoneEls(zone);
      if (!resizer || !dock) return;

      let startX = 0;
      let startW = 0;
      let moved = false;
      let wasCollapsed = false;

      const onMove = (e) => {
        if (Math.abs(e.clientX - startX) > 6) moved = true;
        const delta = (e.clientX - startX) * direction;
        const rawW = startW + delta;

        if (wasCollapsed) {
          if (delta > 16) {
            layout.collapsed[zone] = false;
            layout.focusMode = false;
            const nextW = Math.max(220, Math.min(900, rawW));
            layout.widths[zone] = nextW;
            applyWidthsAndCollapse();
            dock.style.width = `${nextW}px`;
          }
          return;
        }

        if (rawW < 110) {
          layout.collapsed[zone] = true;
          applyWidthsAndCollapse();
          return;
        }
        if (layout.collapsed[zone]) {
          layout.collapsed[zone] = false;
          layout.focusMode = false;
        }
        const nextW = Math.max(220, Math.min(900, rawW));
        layout.widths[zone] = nextW;
        applyWidthsAndCollapse();
        dock.style.width = `${nextW}px`;
      };

      const onUp = () => {
        document.removeEventListener('mousemove', onMove);
        document.removeEventListener('mouseup', onUp);
        resizer.classList.remove('is-resizing');
        document.body.style.cursor = '';
        if (!moved && wasCollapsed) {
          layout.collapsed[zone] = false;
          layout.focusMode = false;
          applyWidthsAndCollapse();
          if (layout.active[zone]) onPaneActivated(layout.active[zone]);
        }
        saveLayout();
      };

      resizer.addEventListener('mousedown', (e) => {
        e.preventDefault();
        moved = false;
        wasCollapsed = !!layout.collapsed[zone] || layout.focusMode;
        startX = e.clientX;
        startW = wasCollapsed ? 0 : dock.getBoundingClientRect().width;
        resizer.classList.add('is-resizing');
        document.body.style.cursor = 'col-resize';
        document.addEventListener('mousemove', onMove);
        document.addEventListener('mouseup', onUp);
      });
    };

    setupResizer('dock-resizer-left', 'left', 1);
    setupResizer('dock-resizer-right', 'right', -1);
  }

  function bindControls() {
    const focusBtn = document.getElementById('btn-focus-mode');
    if (focusBtn) {
      focusBtn.addEventListener('click', () => {
        layout.focusMode = !layout.focusMode;
        applyWidthsAndCollapse();
        saveLayout();
      });
    }

    const resetBtn = document.getElementById('btn-reset-layout');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        layout = JSON.parse(JSON.stringify(DEFAULT_LAYOUT));
        mountAllPanes();
        saveLayout();
        ZONES.forEach((z) => {
          if (!layout.collapsed[z] && layout.active[z]) {
            onPaneActivated(layout.active[z]);
          }
        });
      });
    }

    document.querySelectorAll('.dock-collapse-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const zone = btn.dataset.dock;
        if (!zone || zone === 'center') return;
        layout.collapsed[zone] = !layout.collapsed[zone];
        if (!layout.collapsed[zone]) layout.focusMode = false;
        applyWidthsAndCollapse();
        saveLayout();
      });
    });
  }

  function getActivePaneIds() {
    const ids = [];
    ZONES.forEach((z) => {
      const dock = document.getElementById(`dock-${z}`);
      if (dock && !dock.classList.contains('dock-collapsed') && layout.active[z]) {
        ids.push(layout.active[z]);
      }
    });
    return ids;
  }

  window.MnemosyneDock = {
    init(options = {}) {
      onPaneActivated = options.onPaneActivated || (() => {});
      layout = loadLayout();
      mountAllPanes();
      bindDragAndDrop();
      bindResizers();
      bindControls();
    },
    activatePane,
    movePaneToZone,
    syncAfterPluginVisibilityChange() {
      ZONES.forEach(syncZoneActiveState);
      applyWidthsAndCollapse();
      saveLayout();
    },
    getActivePaneIds
  };
})();
