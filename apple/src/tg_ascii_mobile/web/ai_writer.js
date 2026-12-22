'use strict';
// Telegram's writing tools. Only an explicit Apply or Send replaces the draft.
// The existing compose_ai actions stay separate.
function createAIWriter() {
  const available = field => field?.isConnected && state.open && !state.locked && !unavailableWindow()
    && state.open.chat?.kind !== 'secret' && !state.open.sending && (!state.editing || state.editing.edit_text != null) && !field.readOnly;
  const canWrite = field => available(field) && field.value.trim().length > 0;

  // scrollHeight counts soft wraps too. The shortcut occupies the free space
  // above the existing controls, so showing it cannot change the wrap points.
  function multiline(field) {
    const css = getComputedStyle(field);
    const height = field.scrollHeight - parseFloat(css.paddingTop) - parseFloat(css.paddingBottom);
    return Math.round(height / parseFloat(css.lineHeight)) > 3;
  }

  function update(field) {
    const line = field.closest('#composer-line');
    if (!line) return;
    let shortcut = line.querySelector('.ai-writer-trigger');
    if (!shortcut) {
      shortcut = h('button', {class: 'ai-writer-trigger', type: 'button', hidden: true,
        onclick: () => start(field), 'aria-haspopup': 'dialog'},
        h('span', {'aria-hidden': 'true', html: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 16 15 5a2.8 2.8 0 0 1 4 4L8 20l-5 1zM13 7l4 4M6 3v6M3 6h6M18 14v7M14.5 17.5h7"/></svg>'}));
      line.append(shortcut);
      if ('ResizeObserver' in window) {
        let width = field.clientWidth;
        new ResizeObserver(() => {
          if (!field.isConnected) return;
          if (width !== field.clientWidth) {
            width = field.clientWidth;
            resizeComposer(field);
          }
          update(field);
        }).observe(field);
      }
    }
    shortcut.title = t('Telegram AI');
    shortcut.setAttribute('aria-label', shortcut.title);
    shortcut.hidden = !canWrite(field) || !multiline(field);
    line.classList.toggle('has-ai-writer', !shortcut.hidden);
  }

  function options() {
    const field = document.getElementById('field');
    return canWrite(field) ? [[t('Writing tones'), () => start(field)]] : [];
  }

  // draftContents uses Unicode code points. formatText and DOM slices take
  // UTF-16 indices. Keep each custom emoji on its exact occurrence, even when
  // the same fallback character also occurs as an ordinary emoji.
  function formatted(value) {
    const {text, custom = []} = value;
    if (!custom.length && value.formats) return formatText(text, value.formats, value.emojis, false);
    const positions = [0];
    for (const char of text) positions.push(positions[positions.length - 1] + char.length);
    const styles = value.formats || value.draft_formats.map(([a, b, ...rest]) => [positions[a], positions[b], ...rest]);
    const nodes = [];
    let cursor = 0;
    function segment(end, emoji) {
      if (end <= cursor) return;
      const spans = styles.filter(([a, b]) => a < end && b > cursor)
        .map(([a, b, ...rest]) => [Math.max(a, cursor) - cursor, Math.min(b, end) - cursor, ...rest]);
      nodes.push(...formatText(text.slice(cursor, end), spans, emoji ? [emoji] : [], false));
      cursor = end;
    }
    for (const [a, b, id, alt] of custom) {
      segment(positions[a]);
      segment(positions[b], [id, alt]);
    }
    segment(text.length);
    return nodes;
  }

  function changes({text, changes}) {
    const parts = [];
    let cursor = 0;
    for (const [a, b, kind, old] of [...changes].sort((x, y) => x[0] - y[0])) {
      parts.push(text.slice(cursor, a));
      if (kind === 'replace') parts.push(h('del', {}, old));
      parts.push(h(kind === 'delete' ? 'del' : 'ins', {}, text.slice(a, b)));
      cursor = b; // old_text is not part of Telegram's offsets.
    }
    return [...parts, text.slice(cursor)];
  }

  const textBox = (label, nodes) => h('div', {class: 'ai-writer-text'},
    h('div', {class: 'muted small'}, label), h('div', {class: 'result-text', dir: 'auto'}, nodes));
  const row = (...nodes) => h('div', {class: 'ai-writer-row'}, nodes);
  const icon = id => id && id !== '0' ? customEmoji(id, '✦', false) : '✦';

  // Match the exclusion in the app's message translation and language menus.
  const excludedLanguage = code => /^de(?:[-_]|$)/i.test(code);

  function languageNames() {
    // Intl supplies the same localised ISO language names as the OS pickers.
    // Older webviews retain the app's complete quick-translation list.
    const names = new Map(TRANSLATE_LANGS.filter(([code]) => !excludedLanguage(code)));
    try {
      const locale = interfaceLanguage();
      const labels = new Intl.DisplayNames(locale, {type: 'language', fallback: 'none'});
      const letters = 'abcdefghijklmnopqrstuvwxyz';
      for (const a of letters) for (const b of letters) {
        const code = a + b;
        if (excludedLanguage(code)) continue;
        const label = labels.of(code);
        if (label && Intl.getCanonicalLocales(code)[0] === code) names.set(code, label);
      }
      const compare = new Intl.Collator(locale).compare;
      return new Map([...names].sort((a, b) => compare(a[1], b[1])));
    } catch { return names; }
  }

  function tool(label, path, action) {
    return h('button', {class: 'btn bare ai-writer-tool', type: 'button', title: label, 'aria-label': label,
      onclick: action}, h('span', {'aria-hidden': 'true', html: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' + path + '"/></svg>'}));
  }

  function start(field, classic = false) {
    if (!canWrite(field) || window.tgNativeDialogs?.sync()) return;
    // A lost response must not create another tone or consume a second use.
    NO_RETRY.add('ai_tone');
    NO_RETRY.add('ai_write');
    const {account, accountRevision, open} = state;
    const peer = composerPeer(), chatPeer = open.peer, topic = open.topic?.id;
    const editing = state.editing;
    const draft = draftContents(peer, field.value);
    const original = {...draft, formats: null, draft_formats: draft.formats};
    const layer = document.getElementById('sheet-layer');
    const panel = h('div', {class: 'sheet form ai-writer', onclick: event => event.stopPropagation()});
    const heading = h('h3');
    const content = h('fieldset');
    const body = h('div', {class: 'ai-writer-body'}, content);
    const notice = h('div', {role: 'status', hidden: true});
    const cancel = button(t('Cancelar'), closeSheet);
    const actions = h('div', {class: 'actions'});
    panel.append(heading, body, notice, actions);
    const controller = new AbortController();
    const current = () => state.account === account && state.accountRevision === accountRevision
      && state.open === open && state.editing === editing && open.peer === chatPeer && open.topic?.id === topic
      && available(field) && composerPeer() === peer && document.getElementById('field') === field;
    const active = () => current() && currentSheetPanel === panel && !layer.hidden;
    function unchanged() {
      if (!active()) return false;
      if (JSON.stringify(draftContents(peer, field.value)) === JSON.stringify(draft)) return true;
      closeSheet();
      toast(t('Draft changed. The result was not applied.'));
      return false;
    }

    let catalog = {tones: []}, selected = null, once = false, prompt = '';
    let mode = 'style', language = interfaceLanguage() === 'en' ? 'es' : 'en', translationTone = '';
    let emojify = false, result = null, savedStyle = null, languages;
    let quick = classic;

    function show(title, rows, ...buttons) {
      heading.textContent = title;
      content.replaceChildren(...rows.filter(Boolean));
      actions.replaceChildren(...buttons, cancel);
      notice.hidden = true;
      body.scrollTop = panel.scrollTop = 0;
      if (active()) panel.focus({preventScroll: true});
    }
    function present() {
      layer.replaceChildren(panel);
      activateSheet(layer);
      layer.onclick = closeSheet;
      panel.onDismiss = () => controller.abort();
    }
    function status(message, error = false) {
      notice.className = error ? 'error' : 'muted';
      notice.textContent = message;
      notice.hidden = !message;
    }
    async function request(call, done) {
      if (content.disabled || !unchanged()) return;
      content.disabled = true;
      const controls = [...actions.children].filter(control => control !== cancel && !control.disabled);
      controls.forEach(control => { control.disabled = true; });
      status(t('Cargando...'));
      try {
        const response = await call(controller.signal);
        if (!unchanged()) return;
        status('');
        done(response);
      } catch (error) {
        if (active()) status(error.message || t('Error'), true);
      } finally {
        content.disabled = false;
        controls.forEach(control => { control.disabled = false; });
      }
    }
    const toneAction = (action, tone, values, done) =>
      request(signal => api('ai_tone', {account, action, tone, values}, signal), done);
    const back = () => button(t('Volver'), catalog.title_max ? editor : load);

    // Keep the existing composer as the only dispatch path. Its draft write,
    // reply, topic, attachment and upload checks also apply to "Send now".
    function apply(value, submit) {
      if (!value || !unchanged() || (submit && state.uploading)) return;
      // Captions go through send_files, which has no automatic rewrite.
      if (editing) return replaceDraft(value);
      if (draft.files.length) return replaceDraft(value, submit);
      // The core knows the current style even when the editor's initial
      // read failed or became stale. The quick actions need no extra read.
      toneAction('applied', '', {peer: chatPeer, text: value.text}, marked => {
        if (!marked?.ok) throw new Error(t('Error'));
        replaceDraft(value, submit);
      });
    }

    function replaceDraft(value, submit) {
      if (!unchanged() || (submit && state.uploading)) return;
      closeSheet();
      const reply = state.reply;
      restoreComposer(field, {...draft, text: value.text, formats: value.draft_formats,
        custom: value.custom, files: [...state.attachments]});
      // A quoted message may already be outside the loaded history.
      if (state.reply !== reply) { state.reply = reply; drawContext(); }
      if (submit) submit();
      else {
        saveDraft();
        field.focus();
      }
    }

    function settings() {
      return {
        proofread: mode === 'proofread',
        emojify: mode !== 'proofread' && emojify,
        language: mode === 'translate' ? language : '',
        tone: mode === 'translate' ? translationTone : mode === 'style' ? selected?.key || '' : '',
      };
    }

    function preview() {
      const {text, formats, custom} = draft;
      request(signal => api('ai_write', {account, text, formats, custom, ...settings(),
        prompt: mode === 'style' && once ? prompt.trim() : ''}, signal), value => {
        if (!value?.text?.trim() || !Array.isArray(value.draft_formats) || !Array.isArray(value.custom)) {
          status(t('Sin resultados.'), true);
          return;
        }
        result = value;
        if (quick) {
          show(t('Telegram AI'), panels(), button(t('Apply'), () => apply(value), 'primary'),
            button(t('Copy'), () => { if (active()) copy(value.text); }), back());
        } else editor();
      });
    }

    function panels() {
      return [
        textBox(t('Original'), formatted(original)),
        result?.diff?.changes?.length && textBox(t('Proofread'), changes(result.diff)),
        result && textBox(t('Result'), formatted(result)),
      ];
    }

    function choose(tone, single = false) {
      selected = tone;
      once = single;
      changed();
    }

    function canPersist(style) {
      // A linked style can be previewed, but has to be saved before it can
      // be used automatically. Prompts are always single-use.
      if (mode === 'style' && once) return false;
      if (style.tone) return catalog.tones.some(item => item.key === style.tone && item.saved !== false);
      return !!(style.proofread || style.emojify || style.language);
    }

    function saveStyle(values, generate = false) {
      toneAction('set_chat_style', '', {peer: chatPeer, ...values}, updated => {
        if (typeof updated?.enabled !== 'boolean') throw new Error(t('Error'));
        savedStyle = updated;
        editor();
        if (generate) queueMicrotask(preview);
      });
    }

    function changed(generate = true) {
      result = null;
      editor();
      if (mode === 'style' && (once || (!selected && !emojify))) return;
      const style = settings();
      // Only a switch the user explicitly turned on follows subsequent choices.
      if (savedStyle?.enabled && canPersist(style) && Object.keys(style).some(key => savedStyle[key] !== style[key])) {
        saveStyle({enabled: true, ...style}, generate);
      } else if (generate) preview();
    }

    function toneTools(tone) {
      return row(
        catalog.examples > 0 && button(t('Example'), () => example(tone, 0)),
        tone.link && button(t('Copy link'), () => { if (active()) copy(tone.link); }),
        tone.creator && button(t('Edit tone'), () => edit(tone)),
        tone.creator ? button(t('Delete tone'), () => confirmDelete(tone), 'danger')
          : tone.saved ? button(t('Remove tone'), () => change(tone, 'remove'))
            : button(t('Save tone'), () => change(tone, 'save')));
    }

    function stylePicker() {
      const tones = h('div', {class: 'ai-writer-tones', role: 'group', 'aria-label': t('Writing tones')});
      function chip(label, symbol, chosen, action, tone = null) {
        const hold = tone?.key.startsWith('id:') && holdContextMenu(() => {
          if (!active() || content.disabled) return;
          show(tone.title, [tone.author && h('bdi', {}, tone.author), toneTools(tone)], back());
        }, 550);
        tones.append(h('button', {type: 'button', ...hold?.events, onclick: () => { if (!hold?.fired) action(); },
          'aria-pressed': chosen == null ? null : String(chosen)},
          h('span', {'aria-hidden': 'true'}, symbol), h('bdi', {}, label)));
      }
      chip(t('Prompt'), '✎', once, () => choose(null, !once));
      chip(t('Create'), '＋', null, () => edit(null));
      for (const tone of catalog.tones) {
        const chosen = selected?.key === tone.key;
        chip(tone.title, icon(tone.emoji_id), chosen, () => choose(chosen ? null : tone), tone);
      }
      return tones;
    }

    function translatePicker() {
      // Preserve a previously chosen language even if it is missing from this
      // version's quick-translation list or the local language catalogue.
      if (!languages.has(language)) languages.set(language, language);
      const target = h('select', {'aria-label': t('Translation'), onchange: event => {
        language = event.target.value; changed();
      }}, [...languages].map(([value, name]) => h('option', {value, selected: value === language}, name)));
      const tone = h('select', {'aria-label': t('Style'), onchange: event => {
        translationTone = event.target.value; changed();
      }}, h('option', {value: ''}, t('Neutral')), catalog.tones.map(item =>
        h('option', {value: item.key, selected: item.key === translationTone}, item.title)));
      return h('div', {class: 'ai-writer-row'}, target, tone);
    }

    function alwaysUse() {
      const style = settings();
      const enabled = !!savedStyle?.enabled;
      const effective = enabled ? savedStyle : style;
      const tone = catalog.tones.find(item => item.key === effective.tone);
      const label = [effective.proofread && t('Proofread'), tone?.title,
        effective.language && (excludedLanguage(effective.language) ? t('No disponible')
          : languages.get(effective.language) || effective.language),
        effective.emojify && t('Emojify')].filter(Boolean).join(' + ');
      const [line, toggle] = check(t('Always use in this chat'), enabled);
      toggle.setAttribute('role', 'switch');
      toggle.setAttribute('aria-label', t('Always use in this chat'));
      toggle.disabled = !savedStyle || (!enabled && !canPersist(style));
      toggle.onchange = () => {
        // Keep the last server-confirmed value if Telegram refuses the write.
        toggle.checked = enabled;
        saveStyle(enabled ? {enabled: false} : {enabled: true, ...style});
      };
      if (label && (enabled || !toggle.disabled)) line.lastChild.append(h('bdi', {class: 'muted small'}, ' → ' + label));
      return h('div', {class: 'ai-writer-always'}, line,
        h('div', {class: 'muted small'}, t('Every message you send in this chat will be rewritten with these settings.')));
    }

    function editor() {
      const style = mode === 'style', custom = style && selected?.key.startsWith('id:');
      const tabs = h('div', {class: 'ai-writer-tabs', role: 'group', 'aria-label': t('Telegram AI')},
        [['translate', t('Translate')], ['style', t('Style')], ['proofread', t('Proofread')]].map(([key, title]) =>
          h('button', {type: 'button', 'aria-pressed': String(mode === key),
            onclick: () => { if (mode !== key) {
              if (key === 'translate') {
                const preferred = preferredTranslation();
                if (!preferred) {
                  const target = h('select', {'aria-label':t('Translation'), onchange:event => {
                    if (!active() || !languages.has(event.target.value)) return;
                    language = event.target.value; mode = key; changed();
                  }}, h('option',{value:'',selected:true,disabled:true},t('Idioma')),
                    ...[...languages].map(([value,name]) => h('option',{value},name)));
                  show(t('Translation language'), [target], button(t('Volver'), editor));
                  target.focus();
                  return;
                }
                language = preferred;
              }
              mode = key; changed();
            } }}, title)));
      const tones = style && stylePicker();
      const [emojiLabel, emoji] = check(t('Emojify'), emojify);
      emoji.onchange = () => { emojify = emoji.checked; changed(); };
      const instructions = h('textarea', {rows: 2, dir: 'auto', placeholder: t('Enter a prompt'),
        'aria-label': t('Enter a prompt')});
      instructions.value = prompt;
      const generate = button(t('Generate'), preview, 'primary');
      function refresh() {
        generate.disabled = style && (once ? !prompt.trim() || [...prompt.trim()].length > catalog.prompt_max
          : !(selected || emojify));
      }
      instructions.oninput = () => {
        prompt = instructions.value;
        // Don't generate while typing. Invalidate the old result without
        // replacing the field, its caret, or an active IME composition.
        if (result) {
          result = null;
          content.querySelector('.ai-writer-result').remove();
          actions.replaceChildren(generate, cancel);
        }
        refresh();
      };
      const submit = tool(t('Send now'), 'M3 11 21 3l-5 18-5-7-8-3zm8 3L21 3', () => apply(result, send));
      submit.disabled = !!state.uploading || !!editing;
      submit.hidden = !!editing;
      const [sourceBox, diffBox, resultBox] = panels();
      const copyTool = text => tool(t('Copy'), 'M9 8h11v13H9zM5 16H3V3h11v2', () => { if (active()) copy(text); });
      sourceBox.firstChild.append(copyTool(draft.text));
      if (result) resultBox.firstChild.append(
        tool(t('Regenerate'), 'M4 10a8 8 0 1 1 1 7M4 4v6h6', preview), copyTool(result.text));
      show(t('AI editor'), [
        tabs,
        tones,
        mode === 'translate' && translatePicker(),
        style && once && instructions,
        mode !== 'proofread' && row(emojiLabel, style && button(t('Tone link'), resolve)),
        custom && selected.author && h('bdi', {class: 'muted small'}, selected.author),
        custom && toneTools(selected),
        sourceBox,
        result && h('div', {class: 'ai-writer-result'}, diffBox, resultBox),
        !editing && alwaysUse(),
        (!catalog.title_max || !savedStyle) && button(t('Reintentar'), load),
      ], ...(result ? [button(t('Apply'), () => apply(result), 'primary'), submit] : [generate]));
      refresh();
      if (tones) tones.querySelector('[aria-pressed=true]')?.scrollIntoView({block: 'nearest', inline: 'nearest'});
      if (resultBox) resultBox.scrollIntoView({block: 'nearest'});
    }

    function change(tone, action) {
      toneAction(action, tone.key, {}, () => {
        if (action === 'save') {
          tone.saved = true;
          editor();
        } else {
          catalog.tones = catalog.tones.filter(item => item.key !== tone.key);
          if (translationTone === tone.key) translationTone = '';
          if (selected?.key === tone.key) {
            selected = null;
            result = null;
          }
          editor();
        }
      });
    }

    function confirmDelete(tone) {
      show(t('Delete this tone?'), [h('bdi', {}, tone.title)],
        button(t('Delete tone'), () => change(tone, 'delete'), 'danger'), back());
    }

    function example(tone, num) {
      toneAction('example', tone.key, {num}, ({before, after}) => {
        const controls = [back()];
        if (catalog.examples > 1) controls.unshift(button(t('Another example'), () => example(tone, (num + 1) % catalog.examples)));
        show(t('Example'), [h('bdi', {}, tone.title), textBox(t('Original'), formatted(before)),
          textBox(t('Result'), formatted(after))], ...controls);
      });
    }

    function selectReturned({tone}) {
      const index = catalog.tones.findIndex(item => item.key === tone.key);
      if (index < 0) catalog.tones.push(tone);
      else catalog.tones[index] = tone;
      selected = tone;
      once = false;
      // Let the library mutation finish before syncing an active chat setting.
      // Creating or editing a style alone must not consume a generation.
      queueMicrotask(() => { if (active()) changed(false); });
    }

    function resolve() {
      const link = h('input', {type: 'text', dir: 'ltr', autocomplete: 'off', placeholder: t('Enter a tone link')});
      const submit = button(t('Open'), () => toneAction('resolve', link.value.trim(), {}, selectReturned), 'primary');
      link.oninput = () => { submit.disabled = !link.value.trim(); };
      show(t('Tone link'), [labelled(t('Enter a tone link'), link)], submit, back());
      link.oninput();
      link.focus();
    }

    function edit(tone) {
      const title = h('input', {type: 'text', dir: 'auto', value: tone?.title || '', autocomplete: 'off'});
      const instructions = h('textarea', {rows: 4, dir: 'auto'});
      instructions.value = tone?.prompt || (once ? prompt : '');
      const [creditLabel, credit] = check(t('Add a link to my account'), tone?.display_author || false);
      let emoji = tone?.emoji_id;
      const picker = button(t('Choose an emoji'), () => {
        if (!active()) return;
        // Reuse the app's custom emoji picker. A cancelled pick must not lose
        // the name, instructions or attribution already entered in this form.
        panel.onDismiss = null;
        stickerPicker(true, item => { emoji = item.id; setIcon(); refresh(); }, false, false,
          () => { if (current()) present(); });
      });
      const submit = button(tone ? t('Save tone') : t('Create'),
        () => toneAction(tone ? 'update' : 'create', tone?.key || '',
          {title: title.value.trim(), emoji_id: emoji, prompt: instructions.value.trim(), display_author: credit.checked},
          selectReturned), 'primary');
      function setIcon() {
        picker.replaceChildren(emoji ? icon(emoji) : '＋', ' ', t('Choose an emoji'));
      }
      setIcon();
      const nameCounter = h('span', {class: 'muted small'});
      const promptCounter = h('span', {class: 'muted small'});
      function refresh() {
        const name = [...title.value.trim()].length, description = [...instructions.value.trim()].length;
        if (catalog.title_max) nameCounter.textContent = name + ' / ' + catalog.title_max;
        if (catalog.prompt_max) promptCounter.textContent = description + ' / ' + catalog.prompt_max;
        submit.disabled = !emoji || !name || !description || name > catalog.title_max || description > catalog.prompt_max;
      }
      title.oninput = instructions.oninput = refresh;
      show(tone ? t('Edit tone') : t('New style'), [picker,
        labelled(row(t('Style name'), nameCounter), title),
        labelled(row(t('Instructions'), promptCounter), instructions), creditLabel], submit, back());
      refresh();
    }

    function load() {
      quick = false;
      languages ||= languageNames();
      result = null;
      editor();
      request(signal => Promise.allSettled([
        api('ai_tones', {account}, signal),
        api('ai_tone', {account, action: 'chat_style', values: {peer: chatPeer}}, signal),
      ]), ([library, style]) => {
        if (library.value?.tones) catalog = library.value;
        savedStyle = typeof style.value?.enabled === 'boolean' ? style.value : null;
        if (savedStyle?.enabled && !excludedLanguage(savedStyle.language)) {
          once = false;
          emojify = savedStyle.emojify;
          const tone = catalog.tones.find(item => item.key === savedStyle.tone);
          mode = savedStyle.proofread ? 'proofread' : savedStyle.language ? 'translate' : 'style';
          if (mode === 'translate') {
            language = savedStyle.language;
            translationTone = tone?.key || '';
          } else selected = tone || null;
        }
        editor();
        // Keep the independent tools usable if one catalogue failed.
        const error = library.reason || style.reason;
        if (error) status(error.message || t('Error'), true);
      });
    }
    heading.textContent = t('Telegram AI');
    if (classic) {
      // Preserve the three existing long-press actions for formatted drafts.
      // Capture the draft before showing the menu or the language chooser.
      const run = (action, code = '') => {
        if (!current()) return;
        mode = action === 'emojify' ? 'style' : action;
        emojify = action === 'emojify';
        if (code) language = code;
        show(t('Telegram AI'), [textBox(t('Original'), formatted(original))], button(t('Reintentar'), preview), back());
        present();
        preview();
      };
      sheet(t('Telegram AI'), [
        [t('Proofread'), () => run('proofread')],
        [t('Add emojis'), () => run('emojify')],
        [t('Translation'), () => current() && chooseLanguage(t('Translation'), code => run('translate', code))],
      ]);
      return;
    }
    present();
    load();
  }
  return {update, options, classic: field => start(field, true)};
}
window.tgAIWriter = createAIWriter();
