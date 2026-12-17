// Original practice material. Track 9 follows KS3 skills; track 11 follows GCSE English Language skills.
const q = (prompt, correct, distractors, explanation, hint, extra = {}) => ({
  prompt, correct, choices: [correct, ...distractors], explanation, hint, ...extra,
});

const word = (term, context, meaning, alternatives, hint) => q(
  `Which meaning matches “${term}”?`, meaning, alternatives,
  `“${term}” means ${meaning.charAt(0).toLowerCase()}${meaning.slice(1).replace(/\.$/, '')}.`,
  hint, { context, term },
);

export const diagnostics = {
  9: [
    word('infer', 'Infer how Amira feels from the way she closes the door.', 'Work something out from clues.', ['Copy the first sentence.', 'Predict an exact date.'], 'استنتج من القرائن.'),
    q('“His voice was like sandpaper.” What technique is used?', 'Simile', ['Metaphor', 'Alliteration'], '“Like” explicitly compares his voice to sandpaper.', 'التشبيه يقارن بين شيئين باستعمال مثل أو كأنّ.'),
    q('What does “they were reluctant to volunteer” tell us?', 'They hesitated to volunteer.', ['They volunteered immediately.', 'They were forbidden to volunteer.'], 'Reluctant describes someone unwilling or unsure about doing something.', 'متردّد أو غير راغب.'),
    q('Which sentence uses its apostrophe correctly?', 'The pupil’s notebook fell.', ['The pupils notebook fell.', 'The pupil’s took notes.'], 'The apostrophe shows that the notebook belongs to one pupil.', 'ابحث عن ملكية دفتر لتلميذ واحد.'),
    q('What can you infer about Noor?', 'She is anxious about opening the envelope.', ['She has already read the letter.', 'She wants to throw the envelope away.'], 'The repeated action suggests hesitation before opening it.', 'ماذا يوحي تمرير إصبعها مراراً على حافة الظرف؟', { context: 'Noor ran a finger along the sealed flap for the third time.' }),
    word('compare', 'Compare the two descriptions of the market.', 'Look at similarities and differences.', ['Retell the first description.', 'Choose the longer description.'], 'قارِن بين أوجه الشبه والاختلاف.'),
    q('Which detail hints at trouble later in the story?', 'The guide quietly pocketed the only map.', ['The group wore trainers.', 'The path ran beside a field.'], 'Taking the only map introduces a problem the group may face later.', 'ابحث عن تلميح مبكر لمشكلة لاحقة.'),
    q('What do the two halves of this sentence place side by side?', 'Celebration and loneliness.', ['Summer and winter.', 'Richness and poverty.'], 'The celebration outside makes the character’s isolation inside stand out.', 'قارن بين جوّ الخارج وجوّ الداخل.', { context: 'Outside, neighbours danced in the street. Inside, he ate alone.' }),
    q('Which punctuation best joins these closely related statements?', 'The rain eased; the match resumed.', ['The rain eased, the match resumed.', 'The rain eased: and the match resumed.'], 'The semicolon joins two closely related independent clauses.', 'الجملتان كاملتان ومستقلتان.'),
    q('A leaflet reports that a new crossing halved near misses. What would help you evaluate the claim?', 'How near misses were counted before and after.', ['The colour used on the leaflet.', 'The street name in large print.'], 'The method matters when judging the reliability of the reported change.', 'ما الدليل الذي يساعد على تقييم الادعاء؟'),
  ],
  11: [
    word('evaluate', 'Evaluate the view that the narrator is trustworthy.', 'Make and support a judgement.', ['List events in order.', 'Name three techniques.'], 'قيّم الرأي وادعم حكمك بالأدلّة.'),
    q('What is conveyed by “he rationed his words”?', 'He speaks with deliberate restraint.', ['He speaks very loudly.', 'He constantly repeats himself.'], '“Rationed” implies giving out only a limited amount of something.', 'ما المعنى الذي ينقله الفعل هنا؟'),
    q('Which sentence avoids a comma splice?', 'The corridor emptied; the lights went out.', ['The corridor emptied, the lights went out.', 'The corridor emptied, the lights, went out.'], 'A semicolon can join the two independent clauses.', 'ابحث عن الربط الصحيح بين جملتين مستقلتين.'),
    q('What is a plausible inference about the speaker?', 'The speaker thinks the apology was rehearsed.', ['The speaker cannot hear the apology.', 'The speaker admires the delivery.'], 'The exactness of the delivery implies preparation rather than spontaneity.', 'استنتج سبب تكرار الاعتذار بنفس الصياغة.', { context: 'He said he was sorry. The same pause, the same sigh, word for word.' }),
    q('What does this juxtaposition emphasise?', 'The divide between privilege and hardship.', ['A shared view of the weather.', 'The similarity of the two sounds.'], 'The sentence puts extravagance and basic need side by side.', 'المجاورة هنا تبرز تضادّاً.', { context: 'Above, champagne corks popped. Below, families queued for blankets.' }),
    q('Which detail best foreshadows an accident?', 'The fastening had already begun to fray.', ['The station clock read noon.', 'The crew wore new jackets.'], 'The fraying fastening plants an early clue about a possible failure.', 'ابحث عن علامة مبكرة على ما قد يحدث لاحقاً.'),
    q('Which response best analyses “the city swallowed him”?', 'The predatory metaphor casts the city as an overwhelming force.', ['The city is where the story happens.', 'This is a metaphor and it interests the reader.'], 'The answer links the specific verb to an interpretation of the city.', 'اربط اختيار الكلمة بأثرها.'),
    q('Which claim about the campaign is best supported?', 'It drew interest at the event, but later engagement is unclear.', ['It decisively changed local habits.', 'Nobody supported the campaign.'], 'The figures establish event interest; long-term behaviour remains unknown.', 'ميّز بين ما تثبته الأرقام وما لا تثبته.', { context: 'Two hundred people took a leaflet. The organisers did not track follow-up actions.' }),
    q('Which option preserves the intended parallel structure?', 'The speech aims to inform, reassure and persuade.', ['The speech aims to inform, reassurance and persuade.', 'The speech aims informing, to reassure and persuasion.'], 'The list uses three compatible verb forms after “to”.', 'اجعل عناصر القائمة في صيغة نحوية متوازية.'),
    q('Which analysis best explains the shift in narrative perspective?', 'The shift exposes a motive that the first viewpoint could only speculate about.', ['The writer uses paragraphs to organise the text.', 'Both characters are mentioned by name.'], 'Revealing the other character’s motive changes what the reader knows.', 'ما المعلومة الجديدة التي أتاحتها وجهة النظر الأخرى؟', { context: 'At first we see Ilya refusing help; in a later scene he admits he feared letting his friends down.' }),
  ],
};

const vocab = {
  9: [
    ['simile', 'The street lights shone like little moons.', 'A comparison using “like” or “as”.', 'A pattern of end sounds.', 'A question that needs no answer.', 'تشبيه باستخدام مثل أو كأنّ.'],
    ['tone', 'The closing line has a playful tone.', 'The attitude suggested by the writing.', 'How long the text is.', 'The place where a story happens.', 'النبرة التي تدل على موقف الكاتب.'],
    ['identify', 'Identify two details about the setting.', 'Pick out and name.', 'Judge how convincing.', 'Invent a fresh example.', 'حدِّد أو عيِّن المطلوب.'],
    ['imply', 'The tiny suitcase implied she was leaving in a hurry.', 'Suggest something indirectly.', 'State a fact directly.', 'Disagree out loud.', 'أوحى دون أن يصرّح.'],
    ['contrast', 'Contrast the room before and after the party.', 'Show differences.', 'Put events in time order.', 'Correct spelling.', 'بيّن أوجه الاختلاف.'],
    ['hesitant', 'His hesitant answer came after a long silence.', 'Unsure or slow to act.', 'Overconfident.', 'Unable to hear.', 'متردّد.'],
    ['metaphor', 'The classroom was a furnace.', 'A comparison that describes one thing as another.', 'A comparison using “like”.', 'A word imitating a sound.', 'استعارة تصف شيئاً على أنه شيء آخر.'],
    ['foreshadowing', 'A loose stair appears before the chase.', 'An early clue about a later event.', 'A return to an earlier event.', 'An explanation after the story ends.', 'تمهيد أو تلميح إلى حدث لاحق.'],
    ['summarise', 'Summarise the writer’s main argument in one sentence.', 'Give the main ideas briefly.', 'Copy every detail.', 'Decide whether you agree.', 'لخّص الأفكار الرئيسية بإيجاز.'],
    ['convey', 'The writer conveys urgency through short sentences.', 'Communicate an idea or feeling.', 'Remove a detail.', 'Interrupt someone.', 'ينقل معنى أو شعوراً.'],
    ['personification', 'The empty house sighed in the wind.', 'Giving a non-human thing a human quality.', 'Addressing someone by name.', 'Exaggerating a number.', 'تشخيص شيء غير بشري بإعطائه صفة بشرية.'],
    ['plausible', 'Offer a plausible reason for the character’s silence.', 'Reasonable or believable.', 'Certain beyond all doubt.', 'Entirely random.', 'معقول أو قابل للتصديق.'],
    ['oxymoron', 'The room held a deafening silence.', 'Two apparently contradictory words used together.', 'Two unrelated paragraphs joined together.', 'A list of short descriptions.', 'جمع كلمتين تبدوان متضادتين.'],
    ['pathetic fallacy', 'Angry clouds gather as the narrator’s hope fades.', 'Nature reflecting the mood or emotion.', 'A narrator talking about the past.', 'A false claim contradicted by evidence.', 'جعل الطبيعة تعكس المشاعر أو الجو النفسي.'],
    ['juxtaposition', 'A birthday party is described beside an empty hospital ward.', 'Placing contrasting elements side by side.', 'Repeating the same image exactly.', 'Resolving the main problem.', 'وضع عنصرين متباينين جنباً إلى جنب.'],
    ['qualify', 'Qualify your claim by acknowledging the small sample.', 'Limit or add a condition to a claim.', 'Replace the claim with a quotation.', 'Make the claim absolute.', 'قيّد الادّعاء بإضافة شرط أو استثناء.'],
    ['register', 'The letter uses a formal register.', 'The variety of language suited to a situation.', 'The list of events in a story.', 'The pace at which a text is read.', 'مستوى اللغة المناسب للموقف والجمهور.'],
    ['ambiguous', 'The final signal is deliberately ambiguous.', 'Open to more than one interpretation.', 'Completely unrelated.', 'Repeated for emphasis.', 'ملتبس ويحتمل أكثر من تفسير.'],
  ],
  11: [
    ['analyse', 'Analyse the effect of “crept” in the opening line.', 'Examine how a detail works and what effect it creates.', 'Write the whole story again.', 'List the character names.', 'حلّل طريقة عمل التفصيل وأثره.'],
    ['infer', 'Infer what the writer thinks about the closure.', 'Reach a supported conclusion from clues.', 'Quote without explaining.', 'Treat every claim as certain.', 'استنتج من القرائن والأدلّة.'],
    ['evaluate', 'Evaluate how successfully the ending challenges the reader.', 'Make an evidence-based judgement.', 'Paraphrase without judging.', 'Find the longest sentence.', 'قيّم وأصدر حكماً مدعوماً بالأدلّة.'],
    ['sceptical', 'The columnist remains sceptical about the proposal.', 'Doubtful or questioning.', 'Entirely convinced.', 'Concerned only about cost.', 'مشكّك أو غير مقتنع.'],
    ['motif', 'Locked doors recur throughout the novel.', 'A repeated element that develops an idea.', 'A single punctuation mark.', 'The writer’s birthplace.', 'عنصر متكرر يطوّر فكرة.'],
    ['literal', 'Consider the literal meaning before interpreting the image.', 'Using the ordinary, direct meaning.', 'Deliberately exaggerated.', 'Expressed only through sounds.', 'المعنى الحرفي المباشر.'],
    ['connotation', 'Consider the connotations of “clutched”.', 'An idea or feeling associated with a word.', 'Its syllable count.', 'A rule about placement in a sentence.', 'إيحاء أو دلالة مصاحبة للكلمة.'],
    ['juxtaposition', 'The author sets a promise beside evidence of neglect.', 'Placing details side by side to highlight a relationship.', 'Moving between past and present.', 'Using only literal descriptions.', 'تجاور التفاصيل لإبراز العلاقة أو التضادّ.'],
    ['undermine', 'The witness’s contradiction undermines her earlier claim.', 'Weaken the force or credibility of something.', 'Confirm something beyond doubt.', 'Repeat something more slowly.', 'يُضعف مصداقية شيء أو قوّته.'],
    ['rhetorical question', '“How many more warnings do we need?”', 'A question asked for effect rather than an answer.', 'A question printed at the end.', 'A question that requires a factual reply.', 'سؤال بلاغي يُقصد به التأثير.'],
    ['pathetic fallacy', 'Fog thickens as the speaker’s confusion grows.', 'Attributing human feeling to nature or using it to reflect mood.', 'Giving an object a literal description.', 'Describing a place objectively.', 'إسقاط المشاعر البشرية على الطبيعة.'],
    ['disparity', 'The article exposes a disparity in access to books.', 'A marked difference or inequality.', 'A single statistical mistake.', 'An agreement between two groups.', 'تفاوت واضح أو عدم مساواة.'],
    ['equivocal', 'The minister’s equivocal reply left both sides guessing.', 'Open to competing interpretations or evasively unclear.', 'Frank and completely definite.', 'Hostile in every possible reading.', 'ملتبس أو مراوغ ويقبل عدّة تفسيرات.'],
    ['subvert', 'The final paragraph subverts the expectations of a ghost story.', 'Challenge or overturn an established expectation.', 'Follow the expected pattern.', 'Repeat a familiar pattern more loudly.', 'يقلب التوقّعات أو يتحدّاها.'],
    ['antithesis', '“We make peace with words, and war with deeds.”', 'Opposing ideas arranged in a balanced structure.', 'A narrator addressing an object directly.', 'A sequence of identical synonyms.', 'طباق أو مقابلة بين فكرتين متعارضتين بصياغة متوازنة.'],
    ['syntactic parallelism', '“She came to listen, to learn, to lead.”', 'Repetition of a grammatical pattern.', 'Repetition of a single vowel sound.', 'Use of deliberately broken spelling.', 'تكرار نمط نحوي متوازٍ.'],
    ['synthesise', 'Synthesise both writers’ ideas about public space.', 'Combine evidence to form a connected account.', 'Treat each detail as unrelated.', 'Choose a quotation from just one text.', 'ادمج الأدلّة لصياغة فهم مترابط.'],
    ['cumulative', 'The cumulative effect of the details is unsettling.', 'Building in force through successive additions.', 'Remaining fixed from the beginning.', 'Occurring by chance once.', 'تراكمي؛ يزداد أثره بإضافة التفاصيل.'],
  ],
};

export const vocabulary = Object.fromEntries(Object.entries(vocab).map(([track, rows]) => [
  track, rows.map(([term, context, meaning, a, b, hint], index) =>
    ({ ...word(term, context, meaning, [a, b], hint), band: Math.floor(index / 6) })),
]));

const passage = (title, genre, text, evidence, questions) => ({
  title, genre, text, evidence, questions: questions.map(args => q(...args)),
});

export const reading = {
  9: [
    passage('The empty bus stop', 'Fiction', 'Usually the high street rang with the clank of shutters and the hiss of the bus brakes. Today Imani heard only the ticking of the traffic lights. She checked the timetable, folded it into quarters, then checked it again.', ['rang with the clank of shutters', 'only the ticking of the traffic lights', 'checked it again'], [
      ['What mood does “only the ticking” create?', 'An unusually quiet, uneasy mood.', ['A cheerful mood.', 'A noisy, hurried mood.'], '“Only” makes the single repetitive sound stand out against the usual bustle.', 'قارن الأصوات المعتادة بالصوت الوحيد اليوم.'],
      ['What does Imani’s repeated checking suggest?', 'She is worried or unsure.', ['She knows the timetable by heart.', 'She is repairing the timetable.'], 'Checking again after folding it signals uncertainty.', 'ماذا يوحي تكرار الفعل؟'],
    ]),
    passage('Help the swifts', 'Non-fiction', 'Every May, swifts return from Africa to the same streets. Modern roofs leave fewer gaps for nests. A swift box costs less than a takeaway and may shelter several generations. Ask your neighbours to put up one too.', ['fewer gaps for nests', 'less than a takeaway', 'Ask your neighbours'], [
      ['What is the main purpose of the text?', 'To persuade people to help swifts nest.', ['To compare five species of bird.', 'To explain how to order a takeaway.'], 'The low price comparison and direct instruction encourage action.', 'انظر إلى الطلب في نهاية النص.'],
      ['Why compare a box to a takeaway?', 'To make the cost feel familiar and manageable.', ['To give an exact price in pounds.', 'To argue birds need cooked food.'], 'The comparison uses a familiar purchase to make the box seem affordable.', 'لماذا اختير مثال من الحياة اليومية؟'],
    ]),
    passage('Under the stands', 'Fiction', 'The crowd wheeled and roared above Jo like a single animal. Beneath the stands he gripped the paper ticket until the ink came away on his thumb. His father had asked him to save two seats. He had saved them. He had not yet looked at the second.', ['like a single animal', 'the ink came away on his thumb', 'not yet looked at the second'], [
      ['What does the crowd’s simile suggest?', 'It moves and sounds like one powerful creature.', ['It is made up of zoo animals.', 'Each spectator is completely still.'], 'The singular “animal” presents many people as one force.', 'ما أثر وصف الحشد بحيوان واحد؟'],
      ['What does the final sentence suggest?', 'The empty seat has emotional significance for Jo.', ['Jo has forgotten his seat number.', 'Jo needs glasses.'], 'Avoiding a particular seat suggests discomfort beyond finding his place.', 'لماذا يهمّ المقعد الثاني تحديداً؟'],
    ]),
    passage('A lunchtime library', 'Non-fiction', 'A school survey found that 63 of 80 respondents wanted a quiet space at lunch. The librarian opened the reading room twice a week as a trial. Some pupils now read there; others play chess. The school plans to ask non-users what would make the space more welcoming.', ['63 of 80 respondents', 'twice a week as a trial', 'ask non-users'], [
      ['What does the survey establish?', 'Most respondents wanted a quiet space.', ['Most pupils use the room every day.', 'All pupils wanted a reading-only room.'], 'The number describes respondents’ preferences, before the trial began.', 'من شملتهم النتيجة؟'],
      ['Why ask non-users for feedback?', 'To find barriers the people already attending might not report.', ['To cancel the trial immediately.', 'To measure how many chess sets are missing.'], 'Current users may overlook obstacles that keep others away.', 'ما الذي قد يغيب إذا سألنا الزوّار فقط؟'],
    ]),
    passage('The return key', 'Fiction', 'At the old flat, Leila found a key under the mat, its teeth dulled with rust. In her bag lay the letter confirming the building would be pulled down. She slipped the key into her pocket. It unlocked nothing now, yet she felt its weight all the way home.', ['teeth dulled with rust', 'the building would be pulled down', 'she felt its weight all the way home'], [
      ['Which reading of the key is strongest?', 'It represents a connection to a place she is losing.', ['It guarantees access to her new home.', 'It signals that the building will be saved.'], 'The key loses its use but retains personal significance.', 'ما القيمة التي بقيت للمفتاح بعد زوال وظيفته؟'],
      ['What is the effect of “yet” in the last sentence?', 'It sets the key’s lack of practical use against its emotional weight.', ['It explains how rust forms.', 'It suggests the letter has been lost.'], '“Yet” marks the contrast between practical and emotional value.', 'تُبرز أداة الربط مفارقة بين فكرتين.'],
    ]),
    passage('The cycle lane trial', 'Non-fiction', 'The council described the trial lane as “transformative”. Its report counts a 30% rise in cycle journeys during a sunny fortnight. A trader says deliveries became harder, but the report records no delivery times. Both observations merit attention before the trial is made permanent.', ['described the trial lane as “transformative”', 'during a sunny fortnight', 'records no delivery times'], [
      ['Why mention the sunshine?', 'Weather may have influenced the number of cycle journeys.', ['It proves drivers stopped making deliveries.', 'It makes the percentage impossible to calculate.'], 'A fair evaluation considers factors besides the new lane.', 'فكّر في الأسباب الأخرى الممكنة للزيادة.'],
      ['How is the trader’s account treated?', 'As a relevant claim that needs more evidence.', ['As proof that the trial failed.', 'As an unrelated comment to discard.'], 'The writer notes the claim and the missing quantitative evidence.', 'كيف يوازن الكاتب بين الشهادة ونقص البيانات؟'],
    ]),
  ],
  11: [
    passage('The footbridge', 'Fiction', 'Beyond the gate the path was freshly swept, the pale gravel smooth as a sheet. Halfway across the footbridge, Mara caught the tremor in its boards. Below her the river took no notice. She set one foot back exactly where it had been.', ['smooth as a sheet', 'the tremor in its boards', 'the river took no notice'], [
      ['How does the writing move from calm to tension?', 'The ordered path gives way to a bridge that feels unstable.', ['The river suddenly dries up.', 'The writer switches to a different narrator.'], 'The contrast between “smooth” and “tremor” changes the mood.', 'قارن وصف الممر بوصف الجسر.'],
      ['What does Mara’s last movement suggest?', 'She is cautious enough to retreat in a controlled way.', ['She has forgotten where she came from.', 'She wants to make the bridge vibrate.'], '“Exactly” suggests she carefully retraces her step.', 'ما أثر كلمة “exactly” على فهم ردّ فعلها؟'],
    ]),
    passage('The case for the library', 'Non-fiction', 'By six, the building is more than a room of books. It is where a new neighbour prints a first job application; where a carer sits quietly between shifts; where a child can be warm without buying anything. Closing it saves a budget line and removes all of that.', ['more than a room of books', 'where a carer sits quietly between shifts', 'saves a budget line and removes all of that'], [
      ['What is the effect of repeating “where”?', 'It builds an accumulating case for the library’s value.', ['It makes the account chronological.', 'It gives a precise count of visitors.'], 'Parallel examples connect distinct benefits in a single argument.', 'التكرار يراكم أمثلة تدعم حجّة الكاتب.'],
      ['What does the final contrast invite the reader to judge?', 'Whether financial savings justify the social cost.', ['Whether the library has enough books.', 'Whether six is the best opening time.'], 'Money saved is set against the services and shelter lost.', 'وازن بين التوفير والخسارة الاجتماعية.'],
    ]),
    passage('Above the shops', 'Fiction', 'The landlord called it a view. From the fourth floor Nadia could see silver roofs and, in a sliver between them, the pulse of traffic. In the morning the glass ran with water. She placed a folded towel along the sill and watched it darken.', ['The landlord called it a view', 'the pulse of traffic', 'watched it darken'], [
      ['What does the opening more strongly convey?', 'The landlord’s positive framing is open to doubt.', ['Nadia is fully satisfied with the flat.', 'The landlord is also a traffic engineer.'], '“Called it” distances the narrator from the description, which the damp later complicates.', 'هل يتبنّى السارد وصف المالك بالكامل؟'],
      ['What does the final image contribute?', 'Concrete evidence of a condition the sales pitch leaves out.', ['Proof that the window has been replaced.', 'An explanation of why traffic moves slowly.'], 'The darkening towel turns damp into a visible, measurable detail.', 'ما الذي يكشفه تغيّر لون المنشفة؟'],
    ]),
    passage('Two accounts of the harbour', 'Paired non-fiction', 'Account A: “The restored quay gives the town its face again,” said a visitor. “I lingered for hours.” Account B: “I used to unload three boats by dawn,” said a fishmonger. “Now I wait for the barrier to lift.” Both describe the same harbour a year after the restoration.', ['gives the town its face again', 'lingered for hours', 'wait for the barrier to lift'], [
      ['Which comparison best captures the perspectives?', 'The visitor values atmosphere while the fishmonger stresses disruption to work.', ['Both describe the restoration as an unqualified success.', 'Both want the barrier permanently closed.'], 'Leisure time is presented as a benefit in A and lost working time as a cost in B.', 'قارن تجربة الزائر بتجربة العامل.'],
      ['How does the metaphor “its face again” frame restoration?', 'As recovering a recognisable public identity.', ['As making the harbour physically smaller.', 'As creating a public health threat.'], 'A “face” stands for what others recognise about the town.', 'ما الذي ترمز إليه كلمة “face” هنا؟'],
    ]),
    passage('The museum label', 'Fiction', 'The label claimed the object had been “acquired”. Ren read the word again. His grandmother called it stolen. Between the two versions sat the cup, polished to a light no hand at home could ever have made. He wondered which version the light was meant to illuminate.', ['claimed the object had been “acquired”', 'His grandmother called it stolen', 'which version the light was meant to illuminate'], [
      ['What does the juxtaposition of “acquired” and “stolen” do?', 'It exposes how institutional language can soften an accusation.', ['It makes the grandmother agree with the display.', 'It proves the object is a replica.'], 'The neutral label sits against a morally direct account of the same event.', 'قارن حياد صياغة المتحف بصراحة الجدّة.'],
      ['How does the final sentence develop the image of light?', 'It turns literal display lighting into a question of whose story gets attention.', ['It settles the disagreement about ownership.', 'It reveals a technical fault in the case.'], '“Illuminate” applies to both physical visibility and public understanding.', 'الفعل يحمل معنى حرفياً وآخر مجازياً.'],
    ]),
    passage('Flood resilience', 'Paired non-fiction', 'A council report calls the riverside wall “a decisive intervention”, and charts fewer insured losses since it opened. A residents’ newsletter notes that rising rents drove several families inland during the same period. “Protection for whom?” it asks, beside a photograph of their empty flats.', ['a decisive intervention', 'fewer insured losses since it opened', 'Protection for whom?'], [
      ['Which is the strongest synthesis?', 'The accounts use different measures of success: reduced losses and the security of residents.', ['Both disagree that the wall was built.', 'The accounts prove the wall alone increased rents.'], 'The sources address property-level outcomes and who remains able to benefit.', 'اجمع الموقفين دون أن تنسب إليهما ما لم يثبتاه.'],
      ['What does the photograph contribute to the newsletter?', 'It gives a visible counterpart to the question about who benefits.', ['It measures all local property losses.', 'It establishes the precise cause of rent rises.'], 'The image reinforces the newsletter’s human focus; it cannot establish causation.', 'ما الذي توضّحه الصورة؟ وما الذي لا تستطيع إثباته؟'],
    ]),
  ],
};

const rewrite = (context, correct, other, explanation, hint) =>
  q('Which revision develops the clearest analysis?', correct, other, explanation, hint, { context });

export const writing = {
  9: [
    rewrite('The writer shows the room is quiet.', 'The whispering clock makes the silence feel complete.', ['The writer shows there is a room.', 'The room is extremely, very quiet.'], 'The revision uses one precise detail to explain the quiet.', 'استخدم تفصيلاً محدّداً يوضّح الهدوء.'),
    rewrite('The character is worried.', 'By showing Jay twist his sleeve, the writer reveals his anxiety through a small action.', ['Jay is in the story and is worried.', 'Jay is worried because the writer uses words.'], 'The action is linked to a specific emotion.', 'اربط الحركة بشعور محدّد.'),
    rewrite('The poem is sad.', 'The repeated image of the empty chair suggests that the speaker misses someone.', ['The poem is very sad and interesting.', 'The poet wrote this poem about a chair.'], 'An image is connected to an interpretation.', 'اربِط الصورة المتكرّرة بمعنى محتمل.'),
    rewrite('The author makes the dog sound dangerous.', 'The verb “lunged” gives the dog’s movement a sudden, threatening force.', ['The author makes the dog dangerous on purpose.', 'The dog is threatening because it is a dog.'], 'The revision considers what the specific verb adds.', 'ما الإحساس الذي يخلقه الفعل؟'),
    rewrite('The writer makes readers help.', 'The direct address “you” makes each reader feel personally responsible.', ['The writer says help a lot.', 'The readers should help because it is good.'], 'Direct address is linked to an effect on the audience.', 'اربط المخاطبة المباشرة بتأثيرها على القارئ.'),
    rewrite('The story gets exciting.', 'The shift from lengthy description to short sentences quickens the pace of the chase.', ['The chase is pretty exciting.', 'The writer mentions a chase and then it ends.'], 'The response connects sentence length to pacing.', 'اربط طول الجمل بسرعة الأحداث.'),
    rewrite('The river is angry.', 'Personifying the river as “furious” makes it seem like a force determined to break through the banks.', ['The furious river really is a person.', 'It is personification and is effective.'], 'The response explains the particular quality the river gains.', 'اشرح الأثر المحدّد للتشخيص.'),
    rewrite('There is a difference between the streets.', 'Setting crowded shops beside boarded windows draws attention to unequal prosperity within one town.', ['There are two different streets.', 'The town is completely prosperous.'], 'The difference supports a wider point about inequality.', 'حوّل المقارنة إلى استنتاج أوسع.'),
    rewrite('Someone arriving makes the beginning more interesting.', 'The narrator delays naming the visitor, making the knock more unsettling because its source is unknown.', ['The narrator thinks the beginning is good.', 'The door is the most interesting object.'], 'The response explains how withholding information creates tension.', 'كيف يؤثّر تأخير كشف هوية الزائر؟'),
  ],
  11: [
    rewrite('The writer shows the character is scared.', 'The image of the protagonist’s breath “catching” conveys a fear so immediate it disrupts a basic bodily action.', ['The protagonist is scared and says scary things.', 'The writer deploys literary devices to affect readers.'], 'The revision names evidence and traces how it conveys fear.', 'اختر عبارة تفسّر ارتباط الصورة بالخوف.'),
    rewrite('The article sounds angry.', 'The repeated demand “How long?” gives the editorial an impatient tone and implies that inaction has become unacceptable.', ['The article uses a question so it must be angry.', 'The question asks how long something lasts.'], 'The response moves from a technique to a precise effect and implication.', 'اشرح ما توحي به صيغة الطلب المتكرّر.'),
    rewrite('The ending is different to the start.', 'The opening imagines the house as a refuge; ending on the locked door reverses that promise of safety.', ['The start and ending are in different paragraphs.', 'The ending is more different than the start.'], 'The response shows what changes and why the change matters.', 'حدّد ما الذي ينقلب مع النهاية.'),
    rewrite('The two writers disagree about the park.', 'Where the councillor treats the park as a civic achievement, the resident’s list of broken fixtures stresses the gap between official praise and daily experience.', ['There are two opinions, and they are different.', 'The councillor’s opinion is correct because it is official.'], 'The comparison connects each viewpoint to its evidence and context.', 'قارن المنظورين بالاستناد إلى تفاصيل محدّدة.'),
    rewrite('The storm makes the narrator look upset.', 'As the wind turns from a “murmur” to a “howl”, the changing sound externalises the narrator’s building distress.', ['Pathetic fallacy is when the weather is bad.', 'The loud sound is an effective technique.'], 'The response analyses the shift between two word choices.', 'حلّل التدرّج من الهمس إلى العواء.'),
    rewrite('The columnist gives a good argument.', 'The survey figures make the claim persuasive locally, although a sample taken from one street limits the wider conclusion.', ['The figures prove the columnist is completely right.', 'The argument is good because numbers are used.'], 'The evaluation weighs the strength of the evidence against its scope.', 'وازِن بين قوّة الدليل وحدود العيّنة.'),
    rewrite('The narrator is unreliable.', 'The narrator insists he “never went back”, yet gives an exact account of the room’s later damage, inviting suspicion about what he withholds.', ['The narrator is clearly a terrible person.', 'The narrator uses first person, which always means he lies.'], 'The contradiction grounds the interpretation without overstating it.', 'استخرج التناقض الذي يبرّر الشكّ.'),
    rewrite('The building represents wealth.', 'The “polished gates” suggest conspicuous wealth, yet their function as a barrier also aligns status with exclusion.', ['The building’s gates prove its owners are generous.', 'The building is a symbol that makes readers think.'], 'The response develops two connected readings from one detail.', 'ما المعنى المزدوج المحتمل للبوّابة؟'),
    rewrite('The end makes the story ambiguous.', 'By withholding a reply to the apology, the close leaves a tension between possible reconciliation and the speaker’s right to remain silent.', ['The author forgot to finish the story.', 'The ending is confusing to every reader.'], 'Two plausible possibilities are linked to a deliberate choice in the ending.', 'اذكر احتمالين تدعمهما النهاية المفتوحة.'),
  ],
};

const audio = (title, genre, text, questions) => passage(title, genre, text, [], questions);

export const listening = {
  9: [
    audio('A change at the station', 'Station announcement', 'Good morning. The nine twenty service to Leeds will now leave from platform four. Please use the footbridge, as the lift beside the ticket office is temporarily out of order. Staff can help anyone who needs step-free access.', [
      ['Which platform will the service leave from?', 'Platform four.', ['Platform two.', 'Platform nine.'], 'The announcement says the service “will now leave from platform four”.', 'استمع لرقم الرصيف.'],
      ['What should a passenger needing step-free access do?', 'Ask station staff for help.', ['Wait for a later train at the ticket office.', 'Use the broken lift.'], 'The final sentence offers staff assistance.', 'ما المساعدة المذكورة في آخر الإعلان؟'],
    ]),
    audio('One more shelf', 'News report', 'A food bank in York has appealed for extra tins after opening on Saturdays. Its manager says the new day helps shift workers who cannot visit during the week. Volunteers can drop donations at the side entrance before noon.', [
      ['Who is especially helped by Saturday opening?', 'People working shifts during the week.', ['People visiting York on a holiday.', 'Managers buying office supplies.'], 'The manager singles out shift workers.', 'استمع للفئة المستفيدة.'],
      ['Where should volunteers leave donations?', 'At the side entrance.', ['At the bus station.', 'Outside on the pavement.'], 'The final instruction names the side entrance.', 'أين يكون تسليم التبرعات؟'],
    ]),
    audio('The borrowed coat', 'Fiction extract', 'Dan held out the coat, pretending he had brought it by mistake. The playground had emptied and Priya stood under the shed roof, watching the rain. She accepted it without looking up. Only then did he realise his own sleeves were already soaked.', [
      ['Why does Dan probably pretend it was a mistake?', 'To offer help without making a fuss.', ['To stop Priya leaving.', 'To hide damage to the coat.'], 'He offers the coat in the rain while playing down his intention.', 'استنتج سبب إخفاء نيّته.'],
      ['What makes the final detail significant?', 'His own discomfort suggests he was focused on helping Priya.', ['It shows he never went outside.', 'It tells us Priya took both coats.'], 'He notices his wet sleeves only after she accepts the coat.', 'متى لاحظ أن كمّيه مبلّلان؟'],
    ]),
    audio('A bigger school garden', 'School speech', 'The trial bed gave us enough beans for one lunch. A bigger garden will take work, and some seeds will fail. But learning why they fail is part of the point. Give us one term, and we will show you what we can grow.', [
      ['What does the speaker acknowledge?', 'The larger garden could have setbacks.', ['The first bed produced nothing.', 'The project needs no labour.'], 'The speaker admits that work and failed seeds are likely.', 'استمع للاعتراف بصعوبة المشروع.'],
      ['What is the final sentence designed to do?', 'Make a direct request and promise a result.', ['Give the exact date of harvest.', 'Warn against collecting seeds.'], 'The speaker asks for one term and promises to demonstrate progress.', 'ما الطلب والوعد في الجملة الأخيرة؟'],
    ]),
    audio('The clock on the wall', 'Fiction extract', 'The wall clock lost a minute every day, so by winter its hands were almost an hour behind. Sami kept meaning to wind it properly. When his aunt asked why he had not replaced it, he said it was useful. He never said that it was the only sound left from his old home.', [
      ['Why does Sami most likely keep the clock?', 'Its sound connects him to his former home.', ['It is more accurate than a new clock.', 'His aunt insists that he keep it.'], 'The final sentence reveals a personal reason his answer leaves out.', 'ما السبب الذي لم يقله لعمّته؟'],
      ['Why is “it was useful” an incomplete answer?', 'It gives a practical reason while concealing an emotional one.', ['It admits that he cannot tell the time.', 'It explains exactly how the clock works.'], 'The contrast between what he says and what he feels reveals the omission.', 'قارن السبب المعلن بالدافع الحقيقي.'],
    ]),
    audio('Lights at the playing field', 'Community meeting', 'The club says later opening will let teenagers train after school. The neighbours say bright lamps already make the upstairs rooms hard to sleep in. We could measure light levels at the houses and trial shields on the lamps. A vote now would tell us how people feel, but not whether shields work.', [
      ['What practical compromise does the speaker suggest?', 'Testing shields and measuring light at the houses.', ['Closing the club permanently.', 'Adding brighter lights to every house.'], 'The speaker proposes a trial before reaching a decision.', 'ما الحلّ التجريبي المقترح؟'],
      ['Why does the speaker distinguish a vote from a test?', 'Each would answer a different question.', ['A vote measures light more precisely.', 'The club has already voted three times.'], 'A vote measures opinion; the trial measures the shields’ effect.', 'قارن ما يكشفه التصويت بما تكشفه التجربة.'],
    ]),
  ],
  11: [
    audio('An evening book stop', 'News report', 'A new mobile library will visit three estates on Thursday evenings. The organiser says the evening route was chosen because families often missed daytime stops. During the first month, the council will record borrowing and ask visitors which stops are easiest to reach.', [
      ['Why was the evening route chosen?', 'Families were often unable to use daytime stops.', ['Evening fuel costs were lower.', 'All the morning stops were fully booked.'], 'The organiser links the evening change to families missing daytime stops.', 'استمع لسبب اختيار الفترة المسائية.'],
      ['What will the council track besides borrowing?', 'How accessible visitors find the stops.', ['The price of evening meals.', 'Which daytime librarians travel furthest.'], 'They will ask which stops visitors find easiest to reach.', 'ما المعلومة الثانية التي يريدون جمعها؟'],
    ]),
    audio('The station café', 'Fiction extract', 'I recognised the café by the bell over the door. Everything else had changed: new tiles, steel tables, a menu printed on thick white card. I ordered what I used to order. When it arrived, I was relieved to find it tasted slightly burnt.', [
      ['Why might the narrator be relieved by the taste?', 'The familiar flaw brings back a sense of continuity.', ['They had asked for a replacement meal.', 'They wanted the café to close.'], 'Among the visible changes, the taste reconnects the narrator with the past.', 'ما الصلة بين الطعم المألوف والذاكرة؟'],
      ['What is the contrast in the description?', 'Physical renewal is set against a surviving sensory memory.', ['The bell is compared with a steel table.', 'The narrator compares two cafés’ prices.'], 'The appearance is new, while the bell and taste remain familiar.', 'قارن بين التجديد وما بقي على حاله.'],
    ]),
    audio('Night buses', 'Radio opinion', 'We call the late bus an extra service. To the porter clocking off at midnight, it is the thread holding the shift together. Take away the thread and the accounts may look tidier. The porter still has to get home.', [
      ['What is the purpose of the thread metaphor?', 'It frames the bus as a small but essential connection.', ['It identifies a fault in the seat covers.', 'It describes how a bus ticket is made.'], 'A thread holds things together, as the bus makes the porter’s shift practical.', 'ما وظيفة الخيط في الاستعارة؟'],
      ['What is implied by “the accounts may look tidier”?', 'Financial presentation can conceal costs shifted onto workers.', ['The speaker thinks transport funding is too high.', 'The porter is also an accountant.'], 'The speaker sets an accounting benefit against a continuing human need.', 'قارن أثر القرار في الحسابات وأثره على العامل.'],
    ]),
    audio('The missing headline', 'Newsroom monologue', 'Our first headline said the square had recovered. It was accurate if you counted shoppers on Saturday. It was less accurate if you asked the traders whose leases had trebled. We kept the numbers and rewrote the headline, because a measurement can be true and still tell half a story.', [
      ['Why did the editor change the headline?', 'The original wording implied a broader recovery than the evidence showed.', ['The number of shoppers was fabricated.', 'It used more words than the template allowed.'], 'Recovery in visits did not necessarily mean recovery for traders.', 'هل عدد الزبائن يكفي لوصف تعافي الجميع؟'],
      ['What distinction does the final line draw?', 'A fact can be accurate while the framing remains incomplete.', ['Numbers are always less reliable than interviews.', 'No headline should use facts.'], 'The speaker kept the figures while revising the conclusion drawn from them.', 'ميّز بين صحّة القياس واكتمال الرواية.'],
    ]),
    audio('The estate archive', 'Personal essay', 'The archive gives our block a neat beginning and a neat end. Here is the ceremonial ribbon; here is the notice to vacate. I am looking for the years between, when someone lent you a dab of paint and the landing smelt of coriander after prayers. None of that was ever important enough to file.', [
      ['How does the speaker treat the archive’s “neat” story?', 'As an orderly record that leaves lived experience mostly invisible.', ['As a complete account of every important event.', 'As a collection made by unreliable neighbours.'], 'Ceremonial and administrative events appear in the archive; daily life does not.', 'ما الذي وثّقه الأرشيف وما الذي أغفله؟'],
      ['How is the final sentence best understood?', 'As an ironic criticism of what institutions choose to preserve.', ['As an endorsement of discarding ordinary memories.', 'As a literal rule about storing paint.'], 'The loving detail conflicts with the claim that it was unimportant.', 'قارن قيمة التفاصيل لصاحب الذكرى بقيمتها في الأرشيف.'],
    ]),
    audio('The flood warning', 'Public meeting speech', 'Last year we replaced the word “possible” with “likely” in the warning. More people moved their cars. Yet some residents had nowhere higher to put them. Clear wording can change behaviour; it cannot supply the choices that make the behaviour possible.', [
      ['What is the speaker’s central claim?', 'Better wording helps, but action also depends on available options.', ['The new wording should be reversed.', 'Every resident ignored the first warning.'], 'The speaker accepts a language effect and identifies a separate practical limit.', 'ما الذي تقدر عليه اللغة وما الذي يتطلّب حلولاً عمليّة؟'],
      ['What does the contrast in the last sentence achieve?', 'It qualifies the success before it can be treated as a complete solution.', ['It denies that more people moved their cars.', 'It establishes that the warning caused the flooding.'], 'The limits qualify the result without denying the observed improvement.', 'كيف يقيّد المتحدّث استنتاجه؟'],
    ]),
  ],
};

const say = (text, keys, hint) => ({ text, keys, hint });

export const speaking = {
  9: [
    say('The simile makes the street seem peaceful.', ['simile', 'peaceful'], 'يجعل التشبيه الشارع يبدو هادئاً.'),
    say('I infer that the character feels nervous.', ['infer', 'nervous'], 'أستنتج أن الشخصية تشعر بالتوتّر.'),
    say('The writer uses contrast to show a sudden change.', ['contrast', 'sudden'], 'يستخدم الكاتب التضاد لإظهار تغيّر مفاجئ.'),
    say('The repetition helps convey a sense of urgency.', ['repetition', 'convey', 'urgency'], 'يساعد التكرار على نقل الإحساس بالإلحاح.'),
    say('The early description foreshadows the final argument.', ['foreshadows', 'argument'], 'يمهّد الوصف المبكر للجدال الأخير.'),
    say('The formal register suits the audience of the letter.', ['register', 'audience'], 'يناسب مستوى اللغة الرسمي جمهور الرسالة.'),
    say('This juxtaposition emphasises the characters’ opposing experiences.', ['juxtaposition', 'emphasises', 'opposing'], 'تبرز المجاورة اختلاف تجارب الشخصيات.'),
    say('The ambiguous ending leaves room for a second interpretation.', ['ambiguous', 'interpretation'], 'تتيح النهاية الملتبسة مجالاً لتفسير آخر.'),
    say('The oxymoron captures the speaker’s conflicting feelings.', ['oxymoron', 'conflicting'], 'يعبّر الجمع بين المتضادّات عن مشاعر المتكلّم المتعارضة.'),
  ],
  11: [
    say('We can evaluate the claim by considering the evidence.', ['evaluate', 'considering', 'evidence'], 'يمكننا تقييم الادّعاء بالنظر إلى الأدلّة.'),
    say('The writer conveys uncertainty through a series of questions.', ['conveys', 'uncertainty'], 'ينقل الكاتب الشعور بعدم اليقين بسلسلة من الأسئلة.'),
    say('The repeated image becomes a motif for isolation.', ['repeated', 'motif', 'isolation'], 'تتحوّل الصورة المتكرّرة إلى رمز متواتر للعزلة.'),
    say('The predatory metaphor presents the city as an overwhelming force.', ['predatory', 'metaphor', 'overwhelming'], 'تقدّم الاستعارة المدينة كقوّة مفترسة وغامرة.'),
    say('The juxtaposition of silence and applause sharpens the contrast.', ['juxtaposition', 'applause', 'contrast'], 'تبرز مجاورة الصمت والتصفيق التضادّ بينهما.'),
    say('The verb carries connotations of deliberate restraint.', ['connotations', 'deliberate', 'restraint'], 'يحمل الفعل إيحاءات بضبط النفس المتعمّد.'),
    say('The narrator’s equivocal reply subtly undermines his credibility.', ['equivocal', 'subtly', 'credibility'], 'يُضعف ردّ السارد الملتبس مصداقيّته بصورة خفيّة.'),
    say('The cumulative effect of these details is one of mounting unease.', ['cumulative', 'mounting', 'unease'], 'الأثر التراكمي لهذه التفاصيل هو قلق متزايد.'),
    say('Both accounts acknowledge the retreat but differ in how they frame its consequences.', ['acknowledge', 'consequences'], 'يقرّ السردان بالتراجع، لكنّهما يصوّران عواقبه بطريقة مختلفة.'),
  ],
};

export const packs = {
  9: [
    ['Inference', 'Make a clear inference, choose a short quotation, then explain the clue that led you there.'],
    ['Writer’s methods', 'Name the word or technique. Explain what it suggests and how it changes the mood or your view of the character.'],
    ['Sentence check', 'Circle each main verb. If both halves are complete sentences, join them with a full stop, a semicolon or a suitable conjunction.'],
  ],
  11: [
    ['Analyse', 'Zoom in on a word, contrast or structural shift. Trace the effect it has in context and link it to the writer’s purpose.'],
    ['Evaluate', 'Make a judgement, ground it in a precise detail, and qualify it when the evidence supports another interpretation.'],
    ['Compare', 'Link the viewpoints in each paragraph. Use a short reference from each text and then explain what the difference reveals.'],
  ],
};
