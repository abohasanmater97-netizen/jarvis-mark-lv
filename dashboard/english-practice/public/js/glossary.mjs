import { vocabulary } from './bank.mjs';
import { button, escape, iconBox } from './dashboard.mjs';
import { t } from './language.mjs';

const examples = {
  9: {
    simile: ['The simile “like little moons” makes the street lights seem gentle.', 'يجعل التشبيه «كأقمار صغيرة» أضواء الشارع تبدو هادئة.'],
    tone: ['The closing line has a playful tone.', 'في السطر الأخير نبرة مرحة.'],
    identify: ['Identify two details about the setting.', 'حدِّد تفصيلين عن مكان الأحداث.'],
    imply: ['The tiny suitcase seems to imply that she is leaving in a hurry.', 'يبدو أن الحقيبة الصغيرة توحي بأنها ترحل على عجل.'],
    contrast: ['Contrast the room before and after the party.', 'بيّن الاختلاف بين الغرفة قبل الحفلة وبعدها.'],
    hesitant: ['His hesitant answer came after a long silence.', 'جاء ردّه المتردّد بعد صمت طويل.'],
    metaphor: ['The metaphor “the classroom was a furnace” makes the heat seem unbearable.', 'تجعل استعارة «كان الصفّ فرنًا» الحرّ يبدو لا يُطاق.'],
    foreshadowing: ['The loose stair is an example of foreshadowing because it hints at the fall later in the story.', 'الدرجة غير الثابتة مثال على التمهيد لأنها تلمّح إلى السقوط في وقت لاحق من القصّة.'],
    summarise: ['Summarise the writer’s main argument in one sentence.', 'لخّص حجّة الكاتب الرئيسية في جملة واحدة.'],
    convey: ['The writer uses short sentences to convey a sense of urgency.', 'يستخدم الكاتب جملًا قصيرة لينقل إحساسًا بالإلحاح.'],
    personification: ['The author uses personification when the empty house “sighs” in the wind.', 'يستخدم الكاتب التشخيص حين يجعل المنزل الخالي «يتنهّد» في مهب الريح.'],
    plausible: ['Offer a plausible reason for the character’s silence.', 'اقترح سببًا معقولًا لصمت الشخصية.'],
    oxymoron: ['The oxymoron “deafening silence” makes the quiet seem overwhelming.', 'يجعل التضادّ في عبارة «صمت يصمّ الآذان» الهدوء يبدو طاغيًا.'],
    'pathetic fallacy': ['The angry clouds are an example of pathetic fallacy because they reflect the narrator’s distress.', 'الغيوم الغاضبة مثال على تصوير الطبيعة بما يعكس المشاعر، إذ تعكس ضيق السارد.'],
    juxtaposition: ['The juxtaposition of the birthday party and the empty hospital ward highlights the contrast.', 'تبرز المجاورة بين حفلة عيد الميلاد وجناح المستشفى الخالي التباين بينهما.'],
    qualify: ['Qualify your claim by acknowledging the small sample.', 'قيّد ادّعاءك بالإقرار بأن العيّنة صغيرة.'],
    register: ['The letter uses a formal register.', 'تستخدم الرسالة لغةً رسمية.'],
    ambiguous: ['The final signal is deliberately ambiguous.', 'الإشارة الأخيرة ملتبسة عن قصد.'],
  },
  11: {
    analyse: ['Analyse the effect of “crept” in the opening line.', 'حلّل أثر الفعل «تسلّل» في السطر الأول.'],
    infer: ['Infer what the writer thinks about the closure.', 'استنتج رأي الكاتب في الإغلاق.'],
    evaluate: ['Evaluate how successfully the ending challenges the reader.', 'قيّم مدى نجاح النهاية في تحدّي القارئ.'],
    sceptical: ['The columnist remains sceptical about the proposal.', 'لا يزال كاتب العمود متشكّكًا في المقترح.'],
    motif: ['Locked doors become a motif for exclusion throughout the novel.', 'تصبح الأبواب الموصدة عنصرًا متكرّرًا يرمز إلى الإقصاء على امتداد الرواية.'],
    literal: ['Consider the literal meaning before interpreting the image.', 'تأمّل المعنى الحرفي قبل تأويل الصورة.'],
    connotation: ['One connotation of “clutched” is desperation.', 'من إيحاءات كلمة «تشبّث» الإحساس باليأس.'],
    juxtaposition: ['The juxtaposition of a promise with evidence of neglect exposes a gap between words and actions.', 'يكشف وضع الوعد إلى جانب دليل على الإهمال الفجوة بين الأقوال والأفعال.'],
    undermine: ['The witness’s contradictions begin to undermine her earlier claim.', 'تبدأ تناقضات الشاهدة بإضعاف ادّعائها السابق.'],
    'rhetorical question': ['The rhetorical question “How many more warnings do we need?” urges the audience to act.', 'يحثّ السؤال البلاغي «كم تحذيرًا آخر نحتاج؟» الجمهور على التحرّك.'],
    'pathetic fallacy': ['Through pathetic fallacy, the thickening fog reflects the speaker’s growing confusion.', 'يعكس الضباب المتكاثف ازدياد حيرة المتكلّم، وهو مثال على تصوير الطبيعة بما يعكس المشاعر.'],
    disparity: ['The article exposes a disparity in access to books.', 'يكشف المقال تفاوتًا في الوصول إلى الكتب.'],
    equivocal: ['The minister’s equivocal reply left both sides guessing.', 'ترك ردّ الوزير الملتبس الطرفين يخمّنان مقصده.'],
    subvert: ['The final paragraph uses humour to subvert the expectations of a ghost story.', 'تستخدم الفقرة الأخيرة الفكاهة لقلب توقّعات القارئ من قصّة أشباح.'],
    antithesis: ['The writer uses antithesis by setting “peace with words” against “war with deeds”.', 'يستخدم الكاتب المقابلة إذ يضع «السلام بالكلمات» في مقابل «الحرب بالأفعال».'],
    'syntactic parallelism': ['The repeated pattern in “to listen, to learn, to lead” is an example of syntactic parallelism.', 'النمط المتكرّر في «لتستمع، ولتتعلّم، ولتقود» مثال على التوازي النحوي.'],
    synthesise: ['Synthesise both writers’ ideas about public space.', 'ادمج أفكار الكاتبين عن الأماكن العامة في طرح واحد.'],
    cumulative: ['The cumulative effect of the details is unsettling.', 'الأثر التراكمي لهذه التفاصيل يثير القلق.'],
  },
};

export const glossary = Object.fromEntries(Object.entries(vocabulary).flatMap(([year, entries]) => entries.map((word, index) => {
  const id = `${year}-${index}`;
  const [example, translation] = examples[year][word.term];
  return [id, { id, year, term: word.term, english: word.correct, arabic: word.hint, example, translation }];
})));

const searchText = value => value.toLowerCase().normalize('NFKD').replace(/\p{M}|ـ/gu, '').replace(/[إأآٱ]/g, 'ا').replace(/ى/g, 'ي').trim();

export function findWords(year, query) {
  const preferred = Object.values(glossary).filter(word => word.year === year);
  const other = Object.values(glossary).filter(word => word.year !== year);
  const search = searchText(query).split(/\s+/).filter(Boolean);
  const results = [...preferred, ...other].filter(word => {
    const content = searchText([word.term, word.english, word.arabic, word.example, word.translation].join(' '));
    return search.every(part => content.includes(part));
  });
  return [...new Map(results.reverse().map(word => [word.term, word])).values()].sort((left, right) => left.term.localeCompare(right.term, 'en'));
}

export function entryFor(term, year) {
  return Object.values(glossary).find(word => word.term === term && word.year === year)
    ?? Object.values(glossary).find(word => word.term === term);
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

export function wordResults(year, query) {
  const words = findWords(year, query);
  return {
    count: words.length,
    cards: words.length ? words.map(word => `<article class="panel word-card">
      <h2 lang="en-GB" dir="ltr">${escape(word.term)}</h2>${wordDetails(word)}
    </article>`).join('') : `<p class="widget-note">${t('Try another word or search for a meaning.', 'جرّب كلمة أخرى أو ابحث عن معنى.')}</p>`,
  };
}

export function wordPage(year, query) {
  return `<div class="page-intro"><div><h1>${t('Word guide', 'دليل الكلمات')}</h1><p>${t('Look up exam words in English and Arabic.', 'ابحث عن كلمات الامتحان بالإنجليزية والعربية.')}</p></div>${iconBox('letters', 'lime', 'large')}</div>
  <div class="word-tools">
    <label for="word-search">${t('Find a word', 'ابحث عن كلمة')}</label>
    <input type="search" id="word-search" dir="auto" placeholder="${t('e.g. infer or استنتج', 'مثل استنتج أو infer')}" value="${escape(query)}" autocomplete="off">
    <p id="word-count" class="widget-note" role="status"></p>
  </div>
  <div class="word-grid" id="word-grid">${wordResults(year, query).cards}</div>`;
}
