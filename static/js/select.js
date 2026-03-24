/**
 * select.js batch selection for notecard lists
 *
 * Auto-discovers every .notes-grid and .notes-list on the page,
 * injects a batch-action bar before each one, and wires up:
 * per-card checkbox toggle
 * select-all / deselect-all
 * batch copy links
 * batch download (format dropdown)
 * batch delete (parallel DELETE calls, same fade-out as toolbar.js)
 *
 */
(function() {
  if (window.selectInitialized) return;
  window.selectInitialized = true;

  // -----------------------
  // Batch bar template
  // -----------------------
  function createBatchBar() {
    const bar = document.createElement('div');
    bar.className = 'batch-bar';
    bar.innerHTML = `
      <div class="batch-bar-top">
        <button class="batch-select-all" title="Select / deselect all">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
          </svg>
          <span class="batch-select-all-label">Select all</span>
        </button>
        <span class="batch-count"><strong class="batch-count-num">0</strong> selected</span>
        <button class="batch-close" title="Cancel selection">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 6 6 18"></path><path d="m6 6 12 12"></path>
          </svg>
        </button>
      </div>
      <div class="batch-bar-actions">
        <button class="batch-action batch-copy" title="Copy links to selected notes">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
          </svg>
          <span class="batch-copy-label">Copy links</span>
        </button>
        <div class="batch-dropdown">
          <button class="batch-action batch-download" title="Download selected notes">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
              <polyline points="7 10 12 15 17 10"></polyline>
              <line x1="12" y1="15" x2="12" y2="3"></line>
            </svg>
            <span>Download</span>
          </button>
          <div class="batch-dropdown-menu">
            <button class="batch-download-format" data-format="txt">Text (.txt)</button>
            <button class="batch-download-format" data-format="md">Markdown (.md)</button>
            <button class="batch-download-format" data-format="json">JSON (.json)</button>
          </div>
        </div>
        <button class="batch-action danger batch-delete" title="Delete selected notes">Delete</button>
      </div>
    `;
    return bar;
  }

  // -----------------------
  // Per-container logic
  // -----------------------
  function initContainer(container) {
    // Don't double-init the same container
    if (container.dataset.selectInitialized) return;
    container.dataset.selectInitialized = 'true';

    // Inject batch bar immediately before this container
    const bar = createBatchBar();
    container.parentNode.insertBefore(bar, container);

    // Grab bar sub-elements
    const countNum      = bar.querySelector('.batch-count-num');
    const selectAllBtn  = bar.querySelector('.batch-select-all');
    const selectAllLbl  = bar.querySelector('.batch-select-all-label');
    const copyBtn       = bar.querySelector('.batch-copy');
    const copyLabel     = bar.querySelector('.batch-copy-label');
    const downloadBtn   = bar.querySelector('.batch-download');
    const downloadMenu  = bar.querySelector('.batch-dropdown-menu');
    const formatBtns    = bar.querySelectorAll('.batch-download-format');
    const deleteBtn     = bar.querySelector('.batch-delete');
    const closeBtn      = bar.querySelector('.batch-close');

    /** Currently-selected note IDs for this container */
    const selected = new Set();

    // -----------------------
    // Helpers
    // -----------------------
    function allCheckboxes() {
      return container.querySelectorAll('.notecard-checkbox');
    }

    function enterSelectionMode() {
      container.classList.add('selection-mode');
      bar.classList.add('show');
    }

    function exitSelectionMode() {
      selected.clear();
      allCheckboxes().forEach(cb => {
        cb.checked = false;
        cb.closest('.notecard').classList.remove('selected');
      });
      container.classList.remove('selection-mode');
      bar.classList.remove('show');
      downloadMenu.classList.remove('show');
      selectAllLbl.textContent = 'Select all';
      selectAllBtn.dataset.label = 'All';
    }

    function updateBar() {
      countNum.textContent = selected.size;
      bar.dataset.count = selected.size;

      if (selected.size === 0) {
        exitSelectionMode();
        return;
      }

      enterSelectionMode();
      const isAll = selected.size === allCheckboxes().length;
      selectAllLbl.textContent = isAll ? 'Deselect all' : 'Select all';
      selectAllBtn.dataset.label = isAll ? 'None' : 'All';
    }

    // -----------------------
    // Checkbox toggle (delegated on container)
    // -----------------------
    container.addEventListener('change', function(e) {
      const cb = e.target;
      if (!cb.classList.contains('notecard-checkbox')) return;

      const noteId = cb.dataset.noteId;
      const card   = cb.closest('.notecard');

      if (cb.checked) {
        selected.add(noteId);
        card.classList.add('selected');
      } else {
        selected.delete(noteId);
        card.classList.remove('selected');
      }
      updateBar();
    });

    // -----------------------
    // Card click toggle (when selection is active)
    // -----------------------
    container.addEventListener('click', function(e) {
      // Only intercept when at least one card is already selected
      if (selected.size === 0) return;

      const link = e.target.closest('.notecard-link');
      if (!link) return;

      // Don't intercept if the click actually originated on the checkbox label
      if (e.target.closest('.notecard-select-wrap')) return;

      e.preventDefault();

      // Find and programmatically toggle the checkbox
      // 'change' listener above will handle the rest (selected Set, classes, bar)
      const card = link.closest('.notecard');
      const cb   = card.querySelector('.notecard-checkbox');
      if (cb) {
        cb.checked = !cb.checked;
        cb.dispatchEvent(new Event('change', { bubbles: true }));
      }
    });

    // -----------------------
    // Select-all toggle
    // -----------------------
    selectAllBtn.addEventListener('click', function() {
      const all      = allCheckboxes();
      const selectAll = selected.size < all.length;

      all.forEach(cb => {
        const noteId = cb.dataset.noteId;
        const card   = cb.closest('.notecard');
        cb.checked   = selectAll;

        if (selectAll) {
          selected.add(noteId);
          card.classList.add('selected');
        } else {
          selected.delete(noteId);
          card.classList.remove('selected');
        }
      });
      updateBar();
    });

    // -----------------------
    // Cancel
    // -----------------------
    closeBtn.addEventListener('click', exitSelectionMode);


    // -----------------------
    // Batch copy links
    // -----------------------
    copyBtn.addEventListener('click', async function() {
      if (selected.size === 0) return;

      const links = [...selected].map(id => `${window.location.origin}/note/${id}`);
      try {
        await navigator.clipboard.writeText(links.join('\n'));
        copyLabel.textContent = 'Copied!';
        setTimeout(() => { copyLabel.textContent = 'Copy links'; }, 1400);
      } catch (err) {
        logger.error('Copy links failed:', err);
      }
    });

    // -----------------------
    // Batch download – dropdown toggle
    // -----------------------
    downloadBtn.addEventListener('click', function(e) {
      e.stopPropagation();
      downloadMenu.classList.toggle('show');
    });

    // Close download menu when clicking elsewhere
    document.addEventListener('click', function(e) {
      if (!bar.querySelector('.batch-dropdown').contains(e.target)) {
        downloadMenu.classList.remove('show');
      }
    });

    // -----------------------
    // Batch download – format selection
    // -----------------------
    formatBtns.forEach(function(btn) {
      btn.addEventListener('click', async function() {
        downloadMenu.classList.remove('show');
        const format = btn.dataset.format;
        const ids    = [...selected];

        // Fetch all exports in parallel
        const results = await Promise.allSettled(
          ids.map(id =>
            fetch(`/note/${id}/export/${format}`)
              .then(res => {
                if (!res.ok) throw new Error(`Export failed for ${id}`);
                const filename = res.headers.get('Content-Disposition')
                  ?.match(/filename="([^"]+)"/)?.[1] || `${id}.${format}`;
                return res.blob().then(blob => ({ filename, blob }));
              })
          )
        );

        // Trigger downloads sequentially (browsers throttle parallel downloads)
        for (const result of results) {
          if (result.status === 'fulfilled') {
            const { filename, blob } = result.value;
            const url  = URL.createObjectURL(blob);
            const a    = document.createElement('a');
            a.href     = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
            await new Promise(resolve => setTimeout(resolve, 100));
          } else {
            logger.error('Batch export error:', result.reason);
          }
        }
      });
    });

    // -----------------------
    // Batch delete
    // -----------------------
    deleteBtn.addEventListener('click', async function() {
      if (selected.size === 0) return;

      const count = selected.size;
      if (!confirm(`Delete ${count} note${count > 1 ? 's' : ''}?`)) return;

      const ids = [...selected];
      const results = await Promise.allSettled(
        ids.map(id => fetch(`/note/${id}`, { method: 'DELETE' }).then(r => r.json()))
      );

      results.forEach((result, i) => {
        if (result.status === 'fulfilled' && result.value.status === 'ok') {
          const card = container.querySelector(`.notecard[data-note-id="${ids[i]}"]`);
          if (card) {
            card.style.transition = 'opacity 200ms, transform 200ms';
            card.style.opacity   = '0';
            card.style.transform = 'scale(0.95)';
            setTimeout(() => card.remove(), 200);
          }
          selected.delete(ids[i]);
        }
      });

      // Let fade finish, then refresh bar state
      setTimeout(updateBar, 220);
    });
  }

  // -----------------------
  // Boot — find all lists and init each
  // -----------------------
  document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('.notes-grid, .notes-list').forEach(initContainer);
  });
})();