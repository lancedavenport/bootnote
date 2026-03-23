/**
 * Server backend - interacts with API
 */
async function initServerEditor(config) {
  const {
    noteId,
    initialOps,
    initialUpdatedAt
  } = config;

  let lastKnownUpdatedAt = initialUpdatedAt;
  let hasConflict = false;
  let lastConflictCheck = 0;
  const CONFLICT_CHECK_INTERVAL = 5000; // 5 seconds

  const conflictWarning = document.getElementById('conflict-warning');

  // -----------------------
  // API
  // -----------------------
  async function postJSON(url, data) {
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
  }

  // -----------------------
  // Conflict Detection
  // -----------------------
  async function checkForConflict(force = false) {
    if (hasConflict) {
      logger.debug('Conflict already detected, skipping check');
      return true;
    }
    
    // Throttle checks unless forced (e.g., before save)
    const now = Date.now();
    if (!force && (now - lastConflictCheck < CONFLICT_CHECK_INTERVAL)) {
      const timeLeft = CONFLICT_CHECK_INTERVAL - (now - lastConflictCheck);
      logger.debug(`Conflict check throttled (${Math.ceil(timeLeft / 1000)}s remaining)`);
      return false;
    }
    lastConflictCheck = now;
    
    logger.debug('Checking for conflicts...');
    
    try {
      const res = await fetch(`/note/${noteId}/meta`);
      const meta = await res.json();
      
      if (meta.updated_at > lastKnownUpdatedAt) {
        logger.warn('Conflict detected', { server: meta.updated_at, local: lastKnownUpdatedAt });
        hasConflict = true;
        conflictWarning?.classList.add('show');
        return true;
      }
      
      logger.debug('No conflict detected');
    } catch (err) {
      logger.error('Conflict check failed:', err);
    }
    return false;
  }

  // -----------------------
  // Init Editor
  // -----------------------
  const editor = createEditor({
    initialOps,
    onSave: async (setStatus) => {
      // Only check for conflict before save (force = true)
      if (await checkForConflict(true)) {
        setStatus('error', 'Conflict');
        logger.warn('Save blocked due to conflict');
        return;
      }

      setStatus('saving', 'Saving...');
      logger.debug('Saving note...');

      try {
        const response = await postJSON(`/note/${noteId}`, editor.getContents());
        const data = await response.json();

        if (response.ok) {
          setStatus('saved', 'Saved');
          if (data.updated_at) {
            lastKnownUpdatedAt = data.updated_at;
          }
          logger.info('Saved successfully');
        } else {
          setStatus('error', 'Error saving');
          logger.error('Save failed:', response.status);
        }
      } catch (err) {
        setStatus('error', 'Error saving');
        logger.error('Save error:', err);
      }
    },
    saveDelay: window.settings.get('autosave_delay', 500)
  });

  // -----------------------
  // Apply Initial Settings
  // -----------------------
  function applySettings() {
    // Spellcheck
    editor.setSpellcheck(window.settings.get('spellcheck_enabled', true));

    // Font and line height
    const qlEditor = document.querySelector('.ql-editor');
    if (qlEditor) {
      const isMobile = window.matchMedia('(max-width: 600px)').matches;
      const fontSize = isMobile
        ? window.settings.get('mobile_font_size', 20)
        : window.settings.get('font_size', 18);
      qlEditor.style.fontSize = `${fontSize}px`;
      qlEditor.style.lineHeight = window.settings.get('line_height', 1.6);
    }

    // Character count visibility
    if (editor.elements.charCount) {
      editor.elements.charCount.style.display = window.settings.get('show_char_count', true) ? 'block' : 'none';
    }
  }

  applySettings();

  // -----------------------
  // React to Settings Changes
  // -----------------------
  window.settings.onChange((key, value) => {
    logger.debug(`Setting changed: ${key} = ${value}`);

    switch (key) {
      case 'spellcheck_enabled':
        editor.setSpellcheck(value);
        break;

      case 'font_size':
      case 'mobile_font_size': {
        const qlEditor = document.querySelector('.ql-editor');
        if (qlEditor) {
          const isMobile = window.matchMedia('(max-width: 600px)').matches;
          const fontSize = isMobile
            ? window.settings.get('mobile_font_size', 20)
            : window.settings.get('font_size', 18);
          qlEditor.style.fontSize = `${fontSize}px`;
        }
        break;
      }

      case 'line_height': {
        const qlEditorLH = document.querySelector('.ql-editor');
        if (qlEditorLH) {
          qlEditorLH.style.lineHeight = value;
        }
        break;
      }

      case 'show_char_count':
        if (editor.elements.charCount) {
          editor.elements.charCount.style.display = value ? 'block' : 'none';
        }
        break;

      case 'autosave_delay':
        editor.setSaveDelay(value);
        logger.info(`Autosave delay updated to ${value}ms`);
        break;
    }
  });

  // -----------------------
  // Server-specific Listeners
  // -----------------------
  
  // Tab visibility - check for conflicts
  document.addEventListener('visibilitychange', function() {
    if (document.visibilityState === 'visible') {
      logger.debug('Tab visible, checking for conflicts');
      checkForConflict();
    }
  });

  // Window focus - check for conflicts
  window.addEventListener('focus', function() {
    logger.debug('Window focused, checking for conflicts');
    checkForConflict();
  });

  // Editor focus - check for conflicts 
  editor.elements.editor.addEventListener('focusin', function() {
    logger.debug('Editor focused, checking for conflicts');
    checkForConflict();
  });

  // Register save shortcut
  window.settings.keyboard.register('save', function(e) {
    e.preventDefault();
    editor.save.flush();
  });

  logger.info('Server editor initialized, Note ID:', noteId);
  logger.info('Editor settings applied:', window.settings.getAll());

  return editor;
}

window.initServerEditor = initServerEditor;