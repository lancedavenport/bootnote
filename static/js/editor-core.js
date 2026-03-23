/**
 * Core text editor
 */

// -----------------------
// Debounce helper
// -----------------------
function createDebouncedSave(saveFn, delay = 500) {
  let timeout;
  return {
    trigger: () => {
      clearTimeout(timeout);
      timeout = setTimeout(saveFn, delay);
    },
    flush: () => {
      clearTimeout(timeout);
      saveFn();
    },
    cancel: () => {
      clearTimeout(timeout);
    }
  };
}

function createEditor(config = {}) {
  const {
    editorSelector = '#editor',
    titleSelector = '#note-title',
    charCountSelector = '#char-count',
    saveStatusSelector = '#save-status',
    spellcheckStatusSelector = '#spellcheck-status',
    initialOps = null,
    onSave = () => {},
    saveDelay = 500
  } = config;

  const elements = {
    editor: document.querySelector(editorSelector),
    title: document.querySelector(titleSelector),
    charCount: document.querySelector(charCountSelector),
    saveStatus: document.querySelector(saveStatusSelector),
    spellcheckStatus: document.querySelector(spellcheckStatusSelector)
  };

  // -----------------------
  // Status helpers
  // -----------------------
  function setSaveStatus(state, text) {
    if (elements.saveStatus) {
      elements.saveStatus.textContent = text;
      elements.saveStatus.dataset.state = state;
    }
  }

  function setSpellcheckStatus(enabled) {
    if (elements.spellcheckStatus) {
      elements.spellcheckStatus.textContent = `Spellcheck: ${enabled ? 'On' : 'Off'}`;
      elements.spellcheckStatus.dataset.state = enabled ? 'on' : 'off';
    }
  }

  // -----------------------
  // Spellcheck helpers
  // -----------------------
  function setSpellcheck(enabled) {
    if (!elements.editor) return;

    elements.editor.setAttribute('spellcheck', enabled);
    setSpellcheckStatus(enabled);
  }

  function toggleSpellcheck() {
    if (!elements.editor) return;

    const enabled = elements.editor.getAttribute('spellcheck') !== 'false';
    setSpellcheck(!enabled);
  }


  // -----------------------
  // Debounced save
  // -----------------------
  // Stable proxy - inner debouncer swaps when delay changes,
  let _inner = createDebouncedSave(() => onSave(setSaveStatus), saveDelay);
  const save = {
    trigger: () => _inner.trigger(),
    flush:   () => _inner.flush(),
    cancel:  () => _inner.cancel()
  };

  function setSaveDelay(newDelay) {
    _inner.flush();
    _inner = createDebouncedSave(() => onSave(setSaveStatus), newDelay);
  }

  // -----------------------
  // Quill Init
  // -----------------------
  const quill = new Quill(editorSelector, {
    theme: 'bubble',
    placeholder: 'Start writing...',
    bounds: document.querySelector('.main-container'),
    modules: {
      syntax: true,
      toolbar: [
        // text styles
        ['bold', 'italic', 'underline', 'strike'],

        // blocks
        ['blockquote', 'code-block'],

        // script
        [{ script: 'super' }],

        // headers
        [{ header: [1, 2, 3, 4, 5, 6, false] }],

        // size & font
        [{ font: [] }],

        // links & media
        ['link', 'image', 'video'],

        // colors
        [
          {
            color: [
              'transparent',
              '#000000', '#3f3f3f', '#ffffff',
              '#e60000', '#ff9900', '#ffff00',
              '#008a00', '#0066cc', '#9933ff'
            ]
          },
          {
            background: [
              'transparent',
              '#000000', '#e60000', '#ff9900',
              '#ffff00', '#008a00', '#0066cc',
              '#9933ff'
            ]
          }
        ],

        // cleanup
        ['clean']
      ]
    }
  });


  if (initialOps && initialOps.ops) {
    quill.setContents(initialOps);
  }

  // -----------------------
  // Mobile cursor fix: Quill's bubble theme bug
  // -----------------------
  const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
  if (isMobile) {
    let firstFocusHandled = false;
    const qlEditor = elements.editor.querySelector('.ql-editor');
    if (qlEditor) {
      qlEditor.addEventListener('focus', function onFirstFocus() {
        if (firstFocusHandled) return;
        firstFocusHandled = true;
        // If editor is empty (just a newline), force selection to end
        if (quill.getText().trim().length === 0) {
          setTimeout(() => quill.setSelection(0, 0, 'silent'), 50);
        }
      });
      // Also handle compositionstart
      qlEditor.addEventListener('compositionstart', function onCompStart() {
        if (quill.getText().trim().length === 0) {
          // Insert a zero-width space to anchor the cursor, remove after composition
          quill.insertText(0, '\u200B', 'silent');
          quill.setSelection(1, 0, 'silent');
          qlEditor.addEventListener('compositionend', function onCompEnd() {
            qlEditor.removeEventListener('compositionend', onCompEnd);
            // Remove the zero-width space after composition finishes
            const text = quill.getText();
            const zwspIndex = text.indexOf('\u200B');
            if (zwspIndex !== -1) {
              quill.deleteText(zwspIndex, 1, 'silent');
            }
          });
        }
        qlEditor.removeEventListener('compositionstart', onCompStart);
      });
    }
  }

  // -----------------------
  // Helpers
  // -----------------------
  function updateCharCount() {
    if (elements.charCount) {
      elements.charCount.textContent = quill.getText().length - 1;
    }
  }

  function getContents() {
    return {
      title: elements.title?.value || '',
      ops: quill.getContents(),
      plaintext: quill.getText()
    };
  }

  // -----------------------
  // Event Listeners
  // -----------------------
  // Title textbox
  if (elements.title) {
    elements.title.addEventListener('input', function() {
      document.title = `${elements.title.value || 'Untitled Note'}`;
      setSaveStatus('unsaved', 'Unsaved');
      save.trigger();
    });
  }

  // Quill text changes
  quill.on('text-change', function(delta, oldDelta, source) {
    logger.debug('Text change:', { delta, source });
    updateCharCount();
    setSaveStatus('unsaved', 'Unsaved');
    save.trigger();
  });


  // Clicking
  elements.editor.addEventListener('click', (e) => {
    const link = e.target.closest('a');
    if (!link) return;

    // Cmd (macOS) or Ctrl (Windows/Linux) + click
    if (e.metaKey || e.ctrlKey) {
      e.preventDefault();
      window.open(link.href, '_blank', 'noopener');
    }
  });

  // Smart wrapping
  const wrapPairs = {
    '(': ')',
    '[': ']',
    '{': '}',
    '"': '"',
    "'": "'",
    '`': '`',
    '<': '>'
  };

  elements.editor.addEventListener('keydown', (e) => {
    const key = e.key;
    
    // Check if the pressed key is a wrapping character
    if (!wrapPairs[key]) return;
    
    const selection = quill.getSelection();
    
    // Only wrap if there's an actual selection (length > 0)
    if (!selection || selection.length === 0) return;
    
    e.preventDefault();
    
    const selectedText = quill.getText(selection.index, selection.length);
    const wrappedText = key + selectedText + wrapPairs[key];
    
    // Replace selection with wrapped text
    quill.deleteText(selection.index, selection.length);
    quill.insertText(selection.index, wrappedText);
    
    // Select the wrapped content (excluding the wrapping characters)
    quill.setSelection(selection.index + 1, selection.length);
    
    logger.debug('Wrapped selection with', key);
  });



  // -----------------------
  // Keyboard Shortcuts (managed by settings.keyboard)
  // -----------------------
  
  // Register paste as code block
  window.settings.keyboard.register('paste_code', async function(e) {
    e.preventDefault();
    
    if (!navigator.clipboard?.readText) {
      logger.warn('Clipboard API not available');
      return;
    }
    
    try {
      const text = await navigator.clipboard.readText();
      if (!text) return;
      
      const range = quill.getSelection(true);
      const codeText = text.endsWith('\n') ? text : text + '\n';
      
      const detected = hljs.highlightAuto(codeText);
      const language = detected.language || 'plain';
      logger.debug('Detected language:', language);
      
      quill.insertText(range.index, codeText, { 'code-block': language });
      quill.setSelection(range.index + codeText.length);
      logger.debug('Pasted as code block');
    } catch (err) {
      logger.warn('Paste as code not available:', err.message);
    }
  });

  // Register close toolbar
  window.settings.keyboard.register('close_toolbar', function(e) {
    const tooltip = quill.theme.tooltip;
    if (tooltip && !tooltip.root.classList.contains('ql-hidden')) {
      e.preventDefault();
      tooltip.hide();
      logger.debug('Toolbar hidden via hotkey');
    }
  });

  // Register toggle toolbar
  window.settings.keyboard.register('toggle_toolbar', function(e) {
    e.preventDefault();
    
    const range = quill.getSelection(true);
    if (!range) {
      // No selection - select current word or place cursor
      quill.setSelection(range || 0, 0);
    }
    
    // Force show the bubble toolbar
    const tooltip = quill.theme.tooltip;
    if (tooltip) {
      if (tooltip.root.classList.contains('ql-hidden')) {
        // Show toolbar
        const bounds = quill.getBounds(range || quill.getSelection());
        tooltip.show();
        tooltip.position(bounds);
        logger.debug('Toolbar shown via hotkey');
      } else {
        // Hide toolbar
        tooltip.hide();
        logger.debug('Toolbar hidden via hotkey');
      }
    }
  });

  // Register clear formatting
  window.settings.keyboard.register('clear_format', function(e) {
    e.preventDefault();
    const range = quill.getSelection(true);
    
    if (!range) return;
    
    if (range.length > 0) {
      // Clear formatting on selected text
      quill.removeFormat(range.index, range.length, 'user');
      logger.debug('Cleared formatting for selection');
    } else {
      // No selection - clear all active formats at cursor
      const formats = quill.getFormat(range.index);
      Object.keys(formats).forEach(format => {
        quill.format(format, false);
      });
      logger.debug('Cleared active formatting at cursor');
    }
  });

  // Register toggle spellcheck
  window.settings.keyboard.register('toggle_spellcheck', function(e) {
    e.preventDefault();
    toggleSpellcheck();
    logger.info('Spellcheck toggled');
  });

  updateCharCount();

  // -----------------------
  // Public API
  // -----------------------
  return {
    quill,
    elements,
    getContents,
    updateCharCount,
    save,
    setSaveStatus,
    setSaveDelay,
    setSpellcheck,
    toggleSpellcheck
  };
}

window.createEditor = createEditor;