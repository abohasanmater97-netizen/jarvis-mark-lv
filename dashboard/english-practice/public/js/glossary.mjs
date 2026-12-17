import { vocabulary } from './bank.mjs';
import { button, escape, iconBox } from './dashboard.mjs';
import { t } from './language.mjs';

export const glossary = Object.fromEntries(Object.entries(vocabulary).flatMap(([profile, entries]) => entries.map((word, index) => {
  const id = `${profile}-${index}`;
  return [id, {
    id, profile, term: word.term, english: word.correct, arabic: word.hint,
    example: word.context, translation: word.translation,
  }];
})));

const searchText = value => value.toLowerCase().normalize('NFKD').replace(/\p{M}|ـ/gu, '').replace(/[إأآٱ]/g, 'ا').replace(/ى/g, 'ي').trim();

export function findWords(profile, query) {
  const search = searchText(query).split(/\s+/).filter(Boolean);
  return Object.values(glossary).filter(word => {
    const content = searchText([word.term, word.english, word.arabic, word.example, word.translation].join(' '));
    return search.every(part => content.includes(part));
  }).sort((left, right) => Number(right.profile === profile) - Number(left.profile === profile) || left.term.localeCompare(right.term, 'en'));
}

export function entryFor(term) {
  return Object.values(glossary).find(word => word.term === term);
}

export function wordDetails(word) {
  return `<dl class="word-details">
    <dt>${t('English meaning', 'المعنى بالإنجليزية')}</dt><dd lang="en-GB" dir="ltr">${escape(word.english)}</dd>
    <dt>${t('Arabic meaning', 'المعنى بالعربية')}</dt><dd lang="ar" dir="rtl">${escape(word.arabic)}</dd>
    <dt>${t('In a sentence', 'الكلمة في جملة')}</dt><dd lang="en-GB" dir="ltr" class="word-example">${escape(word.example)}</dd>
    <dt>${t('Sentence in Arabic', 'ترجمة الجملة')}</dt><dd lang="ar" dir="rtl">${escape(word.translation)}</dd>
  </dl>
  ${button(t('Hear the example', 'استمع إلى المثال'), `word-audio:${word.id}`, 'button secondary word-audio', 'volume')}`;
}

export function wordResults(profile, query) {
  const words = findWords(profile, query);
  return {
    count: words.length,
    cards: words.length ? words.map(word => `<article class="panel word-card">
      <h2 lang="en-GB" dir="ltr">${escape(word.term)}</h2>${wordDetails(word)}
    </article>`).join('') : `<p class="widget-note">${t('Try another word or search for a meaning.', 'جرّب كلمة أخرى أو ابحث عن معنى.')}</p>`,
  };
}

export function wordPage(profile, query) {
  return `<div class="page-intro"><div><h1>${t('Word guide', 'دليل الكلمات')}</h1><p>${t('Look up everyday words and phrases in English and Arabic.', 'ابحث عن كلمات وعبارات يومية بالإنجليزية والعربية.')}</p></div>${iconBox('letters', 'lime', 'large')}</div>
  <div class="word-tools">
    <label for="word-search">${t('Find a word', 'ابحث عن كلمة')}</label>
    <input type="search" id="word-search" dir="auto" placeholder="${t('e.g. borrow or يستعير', 'مثل يستعير أو borrow')}" value="${escape(query)}" autocomplete="off">
    <p id="word-count" class="widget-note" role="status"></p>
  </div>
  <div class="word-grid" id="word-grid">${wordResults(profile, query).cards}</div>`;
}
