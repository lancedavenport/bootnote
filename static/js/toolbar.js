/**
 * Toolbar component JS - handles copy, delete, and export actions
 */
(function() {
  // Prevent multiple initializations
  if (window.toolbarInitialized) return;
  window.toolbarInitialized = true;

  // -----------------------
  // Copy button
  // -----------------------
  function handleCopy(btn) {
    const url = window.location.origin + btn.dataset.url;
    navigator.clipboard.writeText(url).then(() => {
      // Show notification
      const notification = document.createElement('div');
      notification.className = 'toolbar-notification';
      notification.textContent = 'Copied!';
      btn.appendChild(notification);
      setTimeout(() => notification.remove(), 1500);
    });
  }

  // -----------------------
  // Delete button
  // -----------------------
  function handleDelete(btn) {
    const noteId = btn.dataset.id;
    if (!confirm('Delete this note?')) return;

    fetch(`/note/${noteId}`, { method: 'DELETE' })
      .then(res => res.json())
      .then(data => {
        if (data.status === 'ok') {
          // Check if we're on the note's own page
          if (window.location.pathname === `/note/${noteId}`) {
            window.location.href = '/';
          } else {
            // We're on a list page - remove the card
            const card = btn.closest('.notecard');
            if (card) {
              card.style.transition = 'opacity 200ms, transform 200ms';
              card.style.opacity = '0';
              card.style.transform = 'scale(0.95)';
              setTimeout(() => card.remove(), 200);
            }
          }
        }
      });
  }

  // -----------------------
  // Export dropdown
  // -----------------------
  function handleExportToggle(btn) {
    const dropdown = btn.closest('.toolbar-dropdown');
    const menu = dropdown.querySelector('.toolbar-dropdown-menu');
    menu.classList.toggle('show');
  }

  function closeAllDropdowns() {
    document.querySelectorAll('.toolbar-dropdown-menu.show').forEach(menu => {
      menu.classList.remove('show');
    });
  }

  // -----------------------
  // Event delegation
  // -----------------------
  document.addEventListener('click', function(e) {
    const copyBtn = e.target.closest('.toolbar-btn.copy');
    if (copyBtn) {
      e.preventDefault();
      handleCopy(copyBtn);
      return;
    }

    const deleteBtn = e.target.closest('.toolbar-btn.delete');
    if (deleteBtn) {
      e.preventDefault();
      handleDelete(deleteBtn);
      return;
    }

    const exportBtn = e.target.closest('.toolbar-btn.export');
    if (exportBtn) {
      e.preventDefault();
      e.stopPropagation();
      handleExportToggle(exportBtn);
      return;
    }

    // Close dropdowns when clicking outside
    if (!e.target.closest('.toolbar-dropdown')) {
      closeAllDropdowns();
    }
  });
})();