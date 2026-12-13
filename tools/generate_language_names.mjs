// Pipe the mobile language registry to Node with full ICU data. Shipping just
// the sorted names gives every design the same picker, even on older devices.
// Run from the mobile checkout with the shared core on PYTHONPATH.
import {execFileSync} from 'node:child_process';
import {writeFileSync} from 'node:fs';

const registry = JSON.parse(execFileSync(process.env.PYTHON || 'python3', ['-c', `
import json, sys
sys.path.insert(0, 'src')
from tg_ascii import i18n
from tg_ascii_mobile import strings
strings.install()
print(json.dumps(i18n.LANGUAGES))
`], {encoding: 'utf8'}));

// CLDR has no display names for the private Spanish variants. Use the
// closest supported locale for collation when there is no dedicated one.
const locales = {'oc-aran': 'oc', 'es-x-chileno': 'es-CL', 'es-x-andaluz': 'es', cbk: 'es', an: 'es'};
const variants = {'oc-aran': 'oc', 'es-x-chileno': 'es-CL', 'pa': 'pa-Guru'};
const overrides = {
  es: {cbk: 'Chabacano', 'oc-aran': 'Aranés', 'ca-valencia': 'Valenciano',
       'es-x-andaluz': 'Andaluz', 'es-x-chileno': 'Chileno', 'pa-Arab': 'Punyabí (shahmukhi)', ps: 'Pastún'},
  en: {cbk: 'Chavacano', 'oc-aran': 'Aranese', 'ca-valencia': 'Valencian',
       'es-x-andaluz': 'Andalusian Spanish', 'es-x-chileno': 'Chilean Spanish', 'pa-Arab': 'Punjabi (Shahmukhi)'},
  ca: {'ca-valencia': 'Valencià', 'oc-aran': 'Aranès'},
};
const names = {};
for (const language of Object.keys(registry)) {
  const locale = locales[language] || language;
  const base = locale.split('-')[0];
  const display = new Intl.DisplayNames(locale, {type: 'language', fallback: 'none'});
  const collator = new Intl.Collator(locale, {usage: 'sort', sensitivity: 'accent'});
  const entries = Object.entries(registry).map(([code, native]) => {
    const tag = variants[code] || code;
    const name = overrides[base]?.[code] || (tag.includes('-x-') ? null : display.of(tag)) || native;
    const label = name[0].toLocaleUpperCase(locale) + name.slice(1);
    return [code, label];
  });
  entries.sort((a, b) => collator.compare(a[1], b[1]) || collator.compare(registry[a[0]], registry[b[0]]));
  names[language] = Object.fromEntries(entries);
}
writeFileSync('src/tg_ascii_mobile/language_names.json', JSON.stringify(names, null, 2) + '\n');
