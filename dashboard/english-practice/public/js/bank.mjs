const q = (prompt, correct, distractors, explanation, hint, extra = {}) => ({
  prompt, correct, choices: [correct, ...distractors], explanation, hint, ...extra,
});

export const diagnostics = {
  9: [
    q('Choose the right word: “I ___ fifteen years old.”', 'am', ['have', 'is'], 'Use “am” after “I” when giving your age.', 'يُستخدم فعل الكينونة مع العمر بالإنجليزية.'),
    q('Which sentence talks about yesterday?', 'We walked to the park.', ['We walk to the park.', 'We will walk to the park.'], '“Walked” is the past form of “walk”.', 'ابحث عن صيغة الماضي.'),
    q('When will the shop open?', 'At ten.', ['At nine.', 'At noon.'], '“Opens at 10” tells you when you can go in.', 'تحدّد العبارة وقت فتح المتجر.', { context: 'Sunday hours: opens at 10, closes at 4.' }),
    q('Choose the natural request.', 'Could I have some water, please?', ['I could some water, please.', 'I have some water already.'], '“Could I have …?” is a polite way to ask for something.', 'اختر طلبًا مهذّبًا باستعمال could.'),
    q('Choose the right word: “Let’s meet ___ Saturday.”', 'on', ['in', 'at'], 'Use “on” with days of the week.', 'تأتي أداة خاصة قبل أيام الأسبوع.'),
    q('What does the message ask you to do?', 'Wait indoors.', ['Go to the car.', 'Cancel the meeting.'], '“Stay inside” means to remain indoors.', 'ركّز على الطلب في آخر الرسالة.', { context: 'It’s pouring outside. Please stay inside until I arrive.' }),
    q('Choose the best reply to “I’m running late.”', 'No problem. I’ll wait here.', ['Enjoy your run!', 'It’s lunchtime tomorrow.'], '“Running late” means being behind schedule.', 'هذا التعبير يتعلّق بالموعد.'),
    q('Which sentence describes something still true now?', 'I’ve lived here since May.', ['I lived here once in May.', 'I’ll move here in May.'], '“I’ve lived here since May” connects the past with the present.', 'ابحث عن شيء بدأ في الماضي ولا يزال مستمرًّا.'),
    q('What should you do before arriving?', 'Send a message.', ['Leave your phone at home.', 'Go straight in without asking.'], '“Give me a heads-up” means let someone know in advance.', 'ما الذي يطلبه صاحب الرسالة قبل وصولك؟', { context: 'Give me a heads-up before you come, and I’ll open the side gate.' }),
    q('Which reply politely says you cannot make it?', 'I’d love to, but I already have plans.', ['I’ll be there at seven.', 'I hope I can invite you again.'], '“I’d love to, but …” softens a refusal before you give the reason.', 'اختر ردًّا مهذّبًا يوضح أنك لا تستطيع الحضور.'),
  ],
  11: [
    q('Choose the right word: “There ___ two seats left.”', 'are', ['is', 'be'], 'Use “are” because “two seats” is plural.', 'لاحظ أن seats جمع.'),
    q('Which outfit do you need?', 'Something for rain.', ['Swimming clothes.', 'Sunglasses only.'], 'A waterproof jacket helps you stay dry in rain.', 'ماذا يفعل المعطف المقاوم للماء؟', { context: 'It might rain later. Take your waterproof jacket.' }),
    q('Which sentence puts the trip in the past?', 'I went to London last week.', ['I go to London every week.', 'I’m going to London next week.'], '“Went” is the past form of “go”.', 'ابحث عن رحلة حدثت الأسبوع الماضي.'),
    q('Choose the polite reply to “Would you like some tea?”', 'Yes, please.', ['Yes, I like always.', 'Can tea you?'], '“Yes, please” politely accepts an offer.', 'اختر ردًّا مهذّبًا لقبول العرض.'),
    q('Choose the right word: “I don’t have ___ cash.”', 'any', ['many', 'a'], '“Cash” is uncountable. “Any” works naturally in this negative sentence.', 'كلمة cash لا تُعَدّ بالإنجليزية.'),
    q('Which means the speaker is busy right now?', 'I’m helping my brother.', ['I help my brother most weekends.', 'I helped my brother yesterday.'], '“I’m helping” describes what is happening at the moment.', 'ابحث عن الفعل الذي يحدث الآن.'),
    q('What does the customer want?', 'To arrange a different time.', ['To find the shop address.', 'To buy a different phone.'], '“Move it” refers to changing the confirmed time.', 'المتحدّث يريد تغيير الموعد.', { context: 'Ten o’clock is difficult. Could we move it to half past eleven?' }),
    q('Which answer makes a conditional offer?', 'If you send the address, I’ll meet you there.', ['You sent the address yesterday.', 'I’m already there.'], 'The offer depends on receiving the address.', 'أين الشرط الذي يعتمد عليه العرض؟'),
    q('Which reply keeps the conversation friendly?', 'I see your point. Could we try something cheaper?', ['Your suggestion is wrong.', 'I agree with everything.'], 'Acknowledge the other idea, then make a clear suggestion.', 'اعترف بالاقتراح ثم قدّم بديلًا بلطف.'),
    q('What does “I’ll play it by ear” mean?', 'I’ll decide when I know how things go.', ['I’ll practise music first.', 'I’ve already made a firm plan.'], 'The expression means making a decision as the situation develops.', 'هذا التعبير يدلّ على اتخاذ قرار حسب الظروف.'),
  ],
};

const word = ([term, meaning, a, b, arabic, example, translation], band) => ({
  ...q(`What does “${term}” mean?`, meaning, [a, b], meaning, arabic, { context: example }),
  term, band, translation,
});

const words = {
  9: [
    ['available', 'Free or ready to be used.', 'Broken or missing.', 'Too expensive to buy.', 'متاح؛ جاهز للاستعمال أو لديه وقت فراغ.', 'Is this seat available?', 'هل هذا المقعد متاح؟'],
    ['borrow', 'Take and use something, then give it back.', 'Give something away permanently.', 'Pay for something new.', 'يستعير؛ يأخذ شيئًا مؤقّتًا ثم يعيده.', 'Can I borrow your charger until tonight?', 'هل يمكنني استعارة شاحنك حتى الليلة؟'],
    ['appointment', 'An agreed time to meet someone.', 'The bill for a meal.', 'A message from a friend.', 'موعد محدّد مسبقًا للقاء شخص أو تلقّي خدمة.', 'I have an appointment at the dentist at three.', 'لديّ موعد عند طبيب الأسنان الساعة الثالثة.'],
    ['receipt', 'A record showing you paid for something.', 'A list of ingredients.', 'A form for making a booking.', 'إيصال يثبت أنك دفعت ثمن شيء.', 'Could I have a receipt for these trainers, please?', 'هل يمكنني الحصول على إيصال لهذا الحذاء الرياضي من فضلك؟'],
    ['nearby', 'Close to where you are.', 'Far across the country.', 'At some time next week.', 'بالقرب؛ على مسافة قصيرة من مكانك.', 'Is there a bus stop nearby?', 'هل توجد محطة حافلات بالقرب من هنا؟'],
    ['prefer', 'Like one option more than another.', 'Decide to avoid all options.', 'Find two things identical.', 'يفضّل؛ يحبّ خيارًا أكثر من خيار آخر.', 'I prefer the window seat because I like looking outside.', 'أفضّل المقعد بجوار النافذة لأنني أحبّ النظر إلى الخارج.'],
    ['reschedule', 'Arrange a new time for something already planned.', 'Arrive earlier without telling anyone.', 'Write down the old time again.', 'يعيد تحديد موعد أمر مخطّط له.', 'Could we reschedule our meeting for Monday?', 'هل يمكننا إعادة تحديد موعد لقائنا ليكون يوم الاثنين؟'],
    ['delayed', 'Arriving or happening later than expected.', 'Arriving ahead of time.', 'Closed for good.', 'متأخّر عن الوقت المتوقّع.', 'Our train is delayed by twenty minutes.', 'قطارنا متأخّر عشرين دقيقة.'],
    ['enough', 'As much as you need.', 'More than you can carry.', 'Very little of something.', 'ما يكفي؛ المقدار الذي تحتاج إليه.', 'Do we have enough chairs for everyone?', 'هل لدينا كراسٍ كافية للجميع؟'],
    ['recommend', 'Suggest something you think is good.', 'Demand that someone buys something.', 'Tell someone to stop immediately.', 'يوصي بشيء أو يقترحه لأنه يراه جيّدًا.', 'Which café would you recommend around here?', 'أيّ مقهى تنصح به في هذه المنطقة؟'],
    ['change', 'Coins or notes returned after you pay.', 'A discount before you pay.', 'The amount you still owe.', 'الباقي من النقود بعد الدفع.', 'Here is your change from the ten-pound note.', 'هذا باقي النقود من ورقة العشرة جنيهات.'],
    ['refund', 'Money returned after a purchase or payment.', 'Money paid to reserve a place.', 'A higher price for a better product.', 'مبلغ يُعاد إليك بعد الشراء أو الدفع.', 'The shop gave me a refund for the broken headphones.', 'أعاد إليّ المتجر ثمن سمّاعات الرأس المعطّلة.'],
    ['flexible', 'Able to adapt when plans change.', 'Only available at one exact time.', 'Unwilling to listen to ideas.', 'مرن؛ يستطيع التكيّف عندما تتغيّر الخطط.', 'I’m flexible about the time, so choose what works for you.', 'أنا مرن بشأن الموعد، فاختر الوقت الذي يناسبك.'],
    ['reliable', 'Able to be trusted to work or do what is promised.', 'Likely to forget every promise.', 'Always more expensive than usual.', 'موثوق؛ يمكنك الاعتماد عليه.', 'I need a reliable way to get to work on Sundays.', 'أحتاج إلى وسيلة يمكن الاعتماد عليها للوصول إلى العمل أيام الأحد.'],
    ['convenient', 'Easy or suitable for you at that time or place.', 'Difficult to get to or use.', 'Too dangerous to try.', 'مناسب أو سهل لك في ذلك الوقت أو المكان.', 'Would lunchtime be more convenient for you?', 'هل سيكون وقت الغداء أنسب لك؟'],
    ['awkward', 'Uncomfortable or difficult to handle.', 'Easy and relaxing for everyone.', 'Certain to happen again.', 'محرج أو يصعب التعامل معه.', 'There was an awkward silence after I forgot her name.', 'ساد صمت محرج بعدما نسيت اسمها.'],
    ['compromise', 'An agreement in which each side gives up something.', 'A rule that only one side chooses.', 'A competition with a single winner.', 'حلّ وسط يتنازل فيه كلّ طرف عن شيء.', 'We reached a compromise and chose a café halfway between our homes.', 'توصلنا إلى حلّ وسط واخترنا مقهى في منتصف المسافة بين منزلينا.'],
    ['keep in touch', 'Continue communicating with someone over time.', 'Avoid speaking to someone after they leave.', 'Stay physically close to someone.', 'يبقى على تواصل مع شخص مع مرور الوقت.', 'Let’s keep in touch after the course ends.', 'لنبقَ على تواصل بعد انتهاء الدورة.'],
  ],
  11: [
    ['directions', 'Instructions for finding a place.', 'Reasons for leaving early.', 'Rules about clothing.', 'إرشادات للوصول إلى مكان.', 'Could you give me directions to the library?', 'هل تستطيع إرشادي إلى المكتبة؟'],
    ['collect', 'Go and get something that is waiting for you.', 'Send something to another country.', 'Put something in the bin.', 'يذهب لأخذ شيء ينتظره أو يستلمه.', 'I’ll collect the parcel after lunch.', 'سأستلم الطرد بعد الغداء.'],
    ['offer', 'Say you are willing to give or do something.', 'Refuse a request immediately.', 'Forget a promise.', 'يعرض أن يعطي أو يفعل شيئًا.', 'I can offer you a lift home if you need one.', 'يمكنني أن أوصلك إلى المنزل إذا احتجت إلى ذلك.'],
    ['share', 'Let someone else use or have part of something.', 'Hide something from everyone.', 'Keep something for yourself.', 'يشارك غيره في شيء أو يعطيه جزءًا منه.', 'Would you like to share a table with us?', 'هل ترغب في مشاركتنا الطاولة؟'],
    ['invite', 'Ask someone to come to an event or place.', 'Ask someone to leave quietly.', 'Tell someone the event was cancelled.', 'يدعو شخصًا إلى مناسبة أو مكان.', 'We’d like to invite you to dinner on Friday.', 'نودّ دعوتك إلى العشاء يوم الجمعة.'],
    ['explain', 'Make something clear by giving details or reasons.', 'Say a word more loudly.', 'Repeat something with no extra information.', 'يشرح شيئًا بإعطاء تفاصيل أو أسباب.', 'Can you explain how to use this machine?', 'هل يمكنك شرح طريقة استخدام هذه الآلة؟'],
    ['assume', 'Think something is true without checking first.', 'Know something is definitely true.', 'Find out something by asking.', 'يفترض أن شيئًا صحيح دون التأكّد أوّلًا.', 'I usually assume the bus is on time, but I checked today.', 'أفترض عادةً أن الحافلة في موعدها، لكنني تحقّقت اليوم.'],
    ['afford', 'Have enough money to pay for something.', 'Try to sell something for a higher price.', 'Buy something on behalf of a friend.', 'يستطيع تحمّل تكلفة شيء.', 'I can afford the ticket if I book it in advance.', 'أستطيع تحمّل ثمن التذكرة إذا حجزتها مسبقًا.'],
    ['avoid', 'Keep away from something or prevent it from happening.', 'Choose something first.', 'Say that something will happen soon.', 'يتجنّب شيئًا أو يحول دون وقوعه.', 'Let’s leave early to avoid the traffic.', 'لنغادر مبكّرًا لتجنّب الازدحام.'],
    ['interrupt', 'Start speaking or acting before someone else has finished.', 'Listen until the other person has finished.', 'Answer a written message later.', 'يقاطع شخصًا قبل أن ينتهي من الكلام أو الفعل.', 'Sorry to interrupt, but did you say half past six?', 'آسف على المقاطعة، لكن هل قلت السادسة والنصف؟'],
    ['confirm', 'Say or check that a detail is correct or agreed.', 'Ask for a cheaper option.', 'Plan an event without a date.', 'يؤكّد أن تفصيلًا صحيح أو متّفق عليه.', 'Could you confirm the address before I set off?', 'هل يمكنك تأكيد العنوان قبل أن أنطلق؟'],
    ['run out of', 'Use all of something so that none is left.', 'Buy more than you need.', 'Find something you thought was lost.', 'ينفد منه شيء لأنه استعمله كلّه.', 'We might run out of milk before breakfast.', 'قد ينفد الحليب لدينا قبل الإفطار.'],
    ['reasonable', 'Fair or sensible in the situation.', 'The biggest possible amount.', 'Impossible to understand.', 'معقول أو منصف في ذلك الموقف.', 'Thirty pounds sounds like a reasonable price for both tickets.', 'يبدو أن ثلاثين جنيهًا سعر معقول للتذكرتين.'],
    ['hesitant', 'Unsure, so slow to speak or act.', 'Confident and ready to start.', 'Angry about waiting.', 'متردّد؛ غير متأكّد لذلك يتأخّر في الكلام أو الفعل.', 'I was hesitant to join the club until a friend offered to come.', 'كنت متردّدًا في الانضمام إلى النادي إلى أن عرض صديق أن يأتي معي.'],
    ['clarify', 'Make an unclear point easier to understand.', 'Change the subject to something easier.', 'Make something louder.', 'يوضّح نقطة غير واضحة.', 'Could you clarify which entrance we should use?', 'هل يمكنك توضيح أيّ مدخل ينبغي أن نستخدم؟'],
    ['appreciate', 'Be grateful for something or recognise its value.', 'Complain about something.', 'Decide that something is unimportant.', 'يقدّر شيئًا أو يشعر بالامتنان له.', 'I really appreciate your help with the move.', 'أقدّر حقًّا مساعدتك لي في الانتقال.'],
    ['get back to', 'Contact someone again later with a reply.', 'Return something to a shop for a refund.', 'End a conversation for good.', 'يتواصل مع شخص لاحقًا بعد أن يتوفّر لديه ردّ.', 'I’ll check my diary and get back to you this evening.', 'سأراجع جدول مواعيدي وأردّ عليك هذا المساء.'],
    ['work out', 'Find an answer or understand something by thinking.', 'Ask someone to solve it for you immediately.', 'Ignore a problem until it disappears.', 'يجد حلًّا أو يفهم أمرًا بعد التفكير.', 'Let’s work out how much we’ll each pay for the food.', 'لنحسب كم سيدفع كلّ واحد منّا مقابل الطعام.'],
  ],
};

export const vocabulary = Object.fromEntries(Object.entries(words).map(([track, rows]) => [
  track, rows.map((row, index) => word(row, Math.floor(index / 6))),
]));

const passage = (title, genre, text, arabic, evidence, questions) =>
  ({ title, genre, text, arabic, evidence, questions: questions.map(args => q(...args)) });

export const reading = {
  9: [
    passage('After-school football', 'Group message',
      'Hi everyone! Football practice is on Tuesday this week. Meet outside the sports hall at half past four. Bring water and trainers. If you can’t come, message Mia by lunchtime.',
      'مرحبًا بالجميع! تدريب كرة القدم يوم الثلاثاء هذا الأسبوع. تجمّعوا أمام القاعة الرياضية الساعة الرابعة والنصف. أحضروا الماء والحذاء الرياضي. إذا لم تتمكّنوا من الحضور، أرسلوا رسالة إلى ميا بحلول وقت الغداء.',
      ['on Tuesday', 'outside the sports hall', 'by lunchtime'], [
        ['Where should you meet?', 'Outside the sports hall.', ['Inside the café.', 'At Mia’s home.'], '“Outside the sports hall” identifies the meeting place.', 'ابحث عن مكان التجمّع.'],
        ['When should you message if you cannot come?', 'By lunchtime.', ['After practice.', 'On Wednesday.'], '“By lunchtime” means at lunchtime or earlier.', 'ماذا يعني تعبير by قبل موعد؟'],
      ]),
    passage('Library hours', 'Notice',
      'The library is open until six on Fridays. On Saturdays it closes at two. You can return books to the box by the front door at any time. Please bring your card if you want to borrow another book.',
      'تفتح المكتبة أبوابها حتى السادسة أيام الجمعة. وتغلق الساعة الثانية أيام السبت. يمكنك إعادة الكتب إلى الصندوق قرب الباب الرئيسي في أيّ وقت. يُرجى إحضار بطاقتك إذا أردت استعارة كتاب آخر.',
      ['closes at two', 'at any time', 'bring your card'], [
        ['Can you return a book after the library closes?', 'Yes, use the box by the door.', ['Yes, hand it to the librarian.', 'No, come back on Friday.'], 'The box is available at any time.', 'متى يجوز استخدام صندوق إعادة الكتب؟'],
        ['What do you need to borrow a book?', 'Your library card.', ['An appointment.', 'Money for the box.'], 'Bring your card when you want to borrow a book.', 'ما الذي تطلبه اللافتة للاستعارة؟'],
      ]),
    passage('Café order', 'Order confirmation',
      'Thanks for your order. Your two sandwiches and one orange juice will be ready to collect from the counter at 12:40. We’ve put the chicken sandwich in a separate bag. Tell us if you need to change the collection time.',
      'شكرًا على طلبك. ستكون شطيرتاك وعصير البرتقال جاهزة للاستلام من طاولة الخدمة الساعة ١٢:٤٠. وضعنا شطيرة الدجاج في كيس منفصل. أخبرنا إذا احتجت إلى تغيير موعد الاستلام.',
      ['ready to collect from the counter', 'a separate bag', 'change the collection time'], [
        ['What will be in a separate bag?', 'The chicken sandwich.', ['The orange juice.', 'Both sandwiches together.'], 'The message specifically names the chicken sandwich.', 'ما الشيء الذي وضعوه في كيس منفصل؟'],
        ['What should you do if you need to come later?', 'Contact the café to change the time.', ['Pay for a second order.', 'Pick up the order at another café.'], 'The café asks you to tell them if the time needs to change.', 'ماذا يفعل الزبون إذا تغيّر موعده؟'],
      ]),
    passage('A parcel next door', 'Note from a neighbour',
      'A parcel arrived while you were out, so I took it in. I’ll be home after six this evening. If that is too late, text me and I can leave it with the caretaker tomorrow morning.',
      'وصل طرد أثناء غيابك فاستلمته عنك. سأكون في المنزل بعد السادسة هذا المساء. إذا كان ذلك متأخّرًا عليك، أرسل لي رسالة ويمكنني أن أتركه لدى مسؤول المبنى غدًا صباحًا.',
      ['I took it in', 'after six this evening', 'with the caretaker'], [
        ['Why does the neighbour have the parcel?', 'They accepted it while you were away.', ['They ordered it by mistake.', 'They took it to the post office.'], '“While you were out” explains why they helped.', 'لماذا تولّى الجار استلام الطرد؟'],
        ['What is the alternative to collecting it this evening?', 'Ask them to leave it with the caretaker tomorrow.', ['Go to a different flat now.', 'Order the parcel again.'], 'The neighbour offers to leave it with the caretaker.', 'ما الخيار الآخر الذي يقدّمه الجار؟'],
      ]),
    passage('A plan for Saturday', 'Chat message',
      'I’m happy to go to the market, but could we avoid the lunchtime crowd? We could get there for ten, then find somewhere warm for a coffee. If you’d rather have a lie-in, tell me and we’ll work something out.',
      'يسعدني الذهاب إلى السوق، لكن هل يمكننا تجنّب ازدحام وقت الغداء؟ يمكننا الوصول عند العاشرة ثم إيجاد مكان دافئ لتناول القهوة. إذا كنت تفضّل النوم لوقت أطول، أخبرني وسنجد حلًّا يناسبنا.',
      ['avoid the lunchtime crowd', 'get there for ten', 'rather have a lie-in'], [
        ['Why does the writer suggest arriving at ten?', 'To arrive before it gets busy.', ['To meet a friend who finishes at ten.', 'To buy coffee before the shops open.'], 'The writer wants to avoid the lunchtime crowd.', 'ما الذي يريد تجنّبه بالذهاب مبكرًا؟'],
        ['What does the final sentence tell you about the plan?', 'The writer is open to changing it.', ['The plan cannot change.', 'The writer has cancelled it already.'], '“We’ll work something out” offers to find another plan together.', 'هل الموعد نهائي أم يمكن تغييره؟'],
      ]),
    passage('Repair or replace?', 'Customer service email',
      'I’m sorry the lamp stopped working. We can send a replacement this week, or you can bring it in for a repair. Repairs are usually cheaper, but they take up to ten working days. Please let me know which option suits you.',
      'نأسف لتوقّف المصباح عن العمل. يمكننا إرسال بديل هذا الأسبوع أو يمكنك إحضاره لإصلاحه. عادةً ما يكون الإصلاح أقلّ تكلفة، لكنه قد يستغرق عشرة أيام عمل. أرجو إخباري بالخيار الأنسب لك.',
      ['send a replacement this week', 'usually cheaper', 'up to ten working days'], [
        ['Which option is likely to be quicker?', 'Getting a replacement.', ['Choosing a repair.', 'Waiting ten days before replying.'], 'The replacement can be sent this week. A repair could take longer.', 'قارن الوقت المذكور لكلّ خيار.'],
        ['What does “up to ten working days” mean?', 'Ten working days is the longest expected time.', ['It always takes exactly ten days.', 'The repair takes at least ten calendar days.'], '“Up to” sets an upper limit. It may take less time.', 'هل عشرة أيام هي الحدّ الأدنى أم الأقصى؟'],
      ]),
  ],
  11: [
    passage('Pick a meeting place', 'Text message',
      'Meet me by the main entrance at five. The doors next to the car park are closed today. If it is raining, wait under the roof by the café instead. I’ll text when I’m nearly there.',
      'قابلني عند المدخل الرئيسي الساعة الخامسة. الأبواب المجاورة لموقف السيارات مغلقة اليوم. إذا كانت تمطر، فانتظر تحت السقف بجوار المقهى بدلًا من ذلك. سأرسل لك رسالة عندما أقترب.',
      ['by the main entrance', 'closed today', 'under the roof by the café'], [
        ['What time is the meeting?', 'Five.', ['Four.', 'Six.'], '“At five” gives the time of the meeting.', 'ابحث عن الوقت المتّفق عليه.'],
        ['Where should you wait if it is raining?', 'Under the roof by the café.', ['By the car park doors.', 'On the other side of the road.'], '“Instead” gives the alternative place to wait.', 'أين يوجد المكان البديل عند المطر؟'],
      ]),
    passage('Weekend swimming', 'Leisure centre notice',
      'Family swimming starts at nine on Sundays. Children under eight must swim with an adult. Lockers cost one pound. Please arrive ten minutes before your session to get changed.',
      'تبدأ السباحة العائلية الساعة التاسعة أيام الأحد. يجب أن يسبح الأطفال دون الثامنة مع شخص بالغ. تكلّف خزائن الأغراض جنيهًا واحدًا. يُرجى الوصول قبل حصّتكم بعشر دقائق لتبديل الملابس.',
      ['starts at nine', 'with an adult', 'ten minutes before'], [
        ['Who must swim with a seven-year-old?', 'An adult.', ['A receptionist.', 'A child aged eight.'], 'Seven is under eight, so the adult rule applies.', 'هل العمر سبع سنوات أقلّ من ثماني سنوات؟'],
        ['When should you arrive for a nine o’clock session?', 'At ten to nine.', ['At ten past nine.', 'At ten o’clock.'], 'Ten minutes before nine is 8:50.', 'اطرح عشر دقائق من وقت البداية.'],
      ]),
    passage('Taking a bike on the train', 'Travel advice',
      'You can bring a folding bike on this service without booking if you fold it before boarding. For other bikes you must reserve a space in advance. There are only four spaces, so book one early on busy days.',
      'يمكنك اصطحاب درّاجة قابلة للطيّ على هذه الرحلة دون حجز إذا طويتها قبل الصعود. أمّا الدراجات الأخرى فيجب حجز مكان لها مسبقًا. هناك أربعة أماكن فقط، لذا احجز مبكّرًا في الأيام المزدحمة.',
      ['fold it before boarding', 'reserve a space in advance', 'only four spaces'], [
        ['When can you bring a folding bike without booking?', 'When you fold it before getting on.', ['When it is the only bike there.', 'Only after speaking to the driver.'], 'The word “if” introduces the condition.', 'ما الشرط المذكور بعد if؟'],
        ['Why should someone with an ordinary bike book early?', 'There are only a few spaces.', ['The train leaves every ten minutes.', 'The ticket price changes with the weather.'], 'The service has only four spaces for bikes that need a reservation.', 'كم مكانًا مخصّصًا للدراجات؟'],
      ]),
    passage('Changing a lift', 'Message from a friend',
      'I said I could pick you up at half past seven, but my shift has been extended. Could you get the bus to town and meet me there at eight instead? I’ll still be able to give you a lift home afterwards.',
      'قلت إنني أستطيع أن آتي لاصطحابك الساعة السابعة والنصف، لكنّ نوبة عملي امتدّت. هل يمكنك ركوب الحافلة إلى وسط المدينة ومقابلتي هناك الساعة الثامنة بدلًا من ذلك؟ سأظلّ قادرًا على إيصالك إلى المنزل بعد ذلك.',
      ['my shift has been extended', 'meet me there at eight', 'give you a lift home afterwards'], [
        ['What is the new plan for the journey into town?', 'Take the bus and meet the friend at eight.', ['Wait at home for a lift at half past seven.', 'Walk home before the friend arrives.'], 'The friend asks you to take the bus and meet at eight.', 'ما وسيلة النقل والساعة في الخطة الجديدة؟'],
        ['What part of the offer is still possible?', 'A lift home.', ['A lift into town at half past seven.', 'Leaving work early.'], 'The last sentence confirms the return lift.', 'ما العرض الذي ما زال ممكنًا؟'],
      ]),
    passage('Room for one more?', 'Club invitation',
      'There’s a place on our Thursday cooking course if you’d like it. We usually split the cost of ingredients, although the first week is free. Let me know by Monday, otherwise I’ll offer the place to someone on the waiting list.',
      'ثمّة مكان شاغر في دورة الطبخ يوم الخميس إن رغبت فيه. عادةً ما نتقاسم تكلفة المكوّنات، لكن الأسبوع الأول مجاني. أخبرني بحلول يوم الاثنين، وإلا فسأعرض المكان على شخص في قائمة الانتظار.',
      ['split the cost of ingredients', 'the first week is free', 'by Monday'], [
        ['What will probably happen after the first week?', 'You’ll share the cost of ingredients.', ['The ingredients will always be free.', 'You’ll have to teach the course.'], 'The first week is the exception to the usual shared cost.', 'ما الاستثناء المذكور للأسبوع الأول؟'],
        ['Why does the writer want an answer by Monday?', 'They need time to offer the place to somebody else.', ['The course starts on Monday.', 'They are changing the day of the course.'], '“Otherwise” explains what happens if you do not reply.', 'ماذا يحدث إذا لم يردّ الشخص في الوقت المحدّد؟'],
      ]),
    passage('Two flatmates, one kitchen', 'Group message',
      'I don’t mind sharing the pans, but could we wash them the same evening? When they’re left overnight, I sometimes can’t make breakfast before work. I’m happy to leave a spare pan out if that would make mornings easier.',
      'لا أمانع مشاركة أواني الطبخ، لكن هل يمكننا غسلها في المساء نفسه؟ حين تُترك طوال الليل، لا أتمكّن أحيانًا من تحضير الإفطار قبل العمل. يسعدني ترك إناء احتياطي خارج الخزانة إذا كان ذلك سيجعل الصباح أسهل.',
      ['wash them the same evening', 'can’t make breakfast before work', 'leave a spare pan out'], [
        ['What change does the writer ask for?', 'Wash shared pans before the next day.', ['Stop everyone using the pans.', 'Make breakfast for the whole flat.'], '“The same evening” gives the requested deadline.', 'أيّ جزء من استخدام الأواني يريد الكاتب تغييره؟'],
        ['What is the tone of the message?', 'Polite and willing to help solve the problem.', ['Angry and refusing to compromise.', 'Confused about who owns the pans.'], 'The writer explains the inconvenience and offers a practical alternative.', 'لاحظ أسلوب الطلب والحلّ البديل.'],
      ]),
  ],
};

const rewrite = (context, correct, alternatives, explanation, hint, modelArabic) =>
  q('Which message fits the situation best?', correct, alternatives, explanation, hint, { context, modelArabic });

export const writing = {
  9: [
    rewrite('At a café, ask for a cup of tea.', 'Could I have a cup of tea, please?', ['I can tea have please?', 'I gave you a cup of tea.'], '“Could I have …?” is a natural, polite request.', 'ابدأ بسؤال مهذّب عند الطلب.', 'هل يمكنني الحصول على كوب من الشاي من فضلك؟'),
    rewrite('Text a friend to say you are late.', 'Sorry, I’m running ten minutes late.', ['I run late the minutes.', 'Sorry, give me some time last week.'], 'Give the reason for the message and a useful estimate.', 'اذكر مقدار التأخّر بوضوح.', 'آسف، سأتأخّر عشر دقائق.'),
    rewrite('Ask a passer-by where the station is.', 'Excuse me, is the station near here?', ['Station went near here?', 'Excuse me, the station is closed yesterday.'], '“Excuse me” politely gets someone’s attention before the question.', 'اختر افتتاحية مهذّبة لسؤال غريب.', 'عذرًا، هل المحطّة قريبة من هنا؟'),
    rewrite('You are running late for a haircut. Ask to change the appointment.', 'I can’t make three o’clock. Could we move my appointment to four?', ['I already cut my hair at four.', 'I cannot make a clock, make my hair tomorrow.'], 'Name the current appointment time and give a clear alternative.', 'اذكر الموعد الحالي واقترح وقتًا بديلًا.', 'لا أستطيع الحضور الساعة الثالثة. هل يمكن نقل موعدي إلى الرابعة؟'),
    rewrite('You bought the wrong size. Write what you would say in the shop.', 'These are too small. Could I exchange them for a larger size?', ['I exchanged them yesterday and they fitted.', 'These is small so yesterday change enough.'], 'State the problem, then ask clearly for an exchange.', 'اشرح المشكلة ثم اطلب الاستبدال.', 'هذه صغيرة جدًّا. هل يمكنني استبدالها بمقاس أكبر؟'),
    rewrite('Write to a friend who invited you out. You can go after seven.', 'Thanks for inviting me! I can join you any time after seven.', ['I invite you at before seven tomorrow last.', 'Thanks, I don’t want you to go.'], 'Respond to the invitation and specify when you’re free.', 'اشكر صديقك وأخبره متى تكون متاحًا.', 'شكرًا على دعوتي! يمكنني الانضمام إليكم في أيّ وقت بعد السابعة.'),
    rewrite('Reply to a neighbour who plays music late. Ask politely for a change.', 'Could you turn the music down after ten? I get up early for work.', ['You always play music and I want it gone.', 'Could you make work less music early?'], 'A specific request and a brief reason are easier to respond to.', 'قدّم طلبًا محدّدًا واشرح السبب باختصار.', 'هل يمكنك خفض صوت الموسيقى بعد العاشرة؟ أستيقظ مبكّرًا للعمل.'),
    rewrite('You like the idea of going to dinner, but it is outside your budget. Suggest an alternative.', 'That sounds good, but it’s a bit over my budget. Could we meet for lunch instead?', ['I hope dinner costs even more next time.', 'No, you should never spend money on dinner.'], 'Acknowledge the idea, explain your limit and offer a different plan.', 'ابدأ بتقدير الفكرة ثم اقترح بديلًا يناسب ميزانيتك.', 'تبدو فكرة جيّدة، لكنّها تتجاوز ميزانيتي قليلًا. هل يمكننا اللقاء للغداء بدلًا من ذلك؟'),
    rewrite('Write a short note saying you can help only if someone sends the address tonight.', 'I can help tomorrow if you send me the address tonight.', ['I helped yesterday even if you will wrote address.', 'Tomorrow’s address had sent help yesterday.'], 'Put the action and the condition in a clear order.', 'اربط العرض بالشرط باستخدام if.', 'أستطيع المساعدة غدًا إذا أرسلت لي العنوان الليلة.'),
  ],
  11: [
    rewrite('Introduce yourself to a new neighbour.', 'Hi, I’m Sam. I’ve just moved in next door.', ['Hi Sam, you move next door last.', 'I just live after door tomorrow.'], 'Give your name and a simple reason for saying hello.', 'عرّف بنفسك واشرح لماذا تلقي التحية.', 'مرحبًا، أنا سام. انتقلتُ للتوّ إلى المنزل المجاور.'),
    rewrite('Ask someone if you can use the empty seat next to them.', 'Excuse me, is anyone sitting here?', ['Excuse me, nobody seated yesterday here?', 'You are sitting somewhere else already.'], 'This is a natural way to check if an empty seat is free.', 'اسأل إن كان المقعد محجوزًا لأحد.', 'عذرًا، هل يجلس أحد هنا؟'),
    rewrite('Thank someone for carrying a heavy bag for you.', 'Thanks for carrying my bag. That was very kind of you.', ['Thanks carry me bag will.', 'You carried my bag and I didn’t notice tomorrow.'], 'Thank the person and name what they did.', 'اشكر الشخص على المساعدة المحدّدة.', 'شكرًا على حمل حقيبتي. كان ذلك لطيفًا جدًّا منك.'),
    rewrite('You cannot hear someone on the phone. Ask them to repeat the address.', 'Sorry, the line is bad. Could you repeat the address, please?', ['The address repeated me badly on the line.', 'Please don’t tell me the address.'], 'Explain the problem and ask exactly what you need.', 'اشرح مشكلة الاتصال واطلب تكرار العنوان.', 'آسف، الاتصال سيّئ. هل يمكنك تكرار العنوان من فضلك؟'),
    rewrite('Send a message saying you will arrive when your shift ends.', 'I’ll come straight over when I finish work.', ['I’ll finish come when work is straight.', 'I came over before my shift begins tomorrow.'], 'Use the present tense after “when” to talk about the future event here.', 'استخدم المضارع بعد when في هذه الجملة المستقبلية.', 'سآتي مباشرةً حين أنتهي من العمل.'),
    rewrite('Ask a hotel for a quiet room. Explain that you are a light sleeper.', 'Could I have a quiet room, please? I’m a light sleeper.', ['Could I have a room with lighter lamps? I sleep in light.', 'My sleep is quiet so no room, thanks.'], 'A “light sleeper” is someone who wakes easily.', 'المقصود شخص يستيقظ بسهولة.', 'هل يمكنني الحصول على غرفة هادئة من فضلك؟ فأنا أستيقظ بسهولة أثناء النوم.'),
    rewrite('You need more time to answer an invitation. Keep the reply friendly.', 'Thanks for asking! Can I check my plans and get back to you tonight?', ['I answered you tonight yesterday, so check.', 'I won’t reply or give you a time.'], 'Show appreciation and tell the person when you’ll reply.', 'اشكر صاحب الدعوة وحدّد متى ستردّ.', 'شكرًا على دعوتي! هل يمكنني مراجعة خططي والردّ عليك الليلة؟'),
    rewrite('Your order has arrived damaged. Write a clear, polite message to customer service.', 'My order arrived damaged. Could you let me know whether a replacement is available?', ['I demand a replacement immediately and refuse any reply.', 'I accidentally damaged some things somewhere yesterday.'], 'Describe the problem and ask for a specific solution.', 'صف المشكلة واطلب حلًّا محدّدًا بلطف.', 'وصل طلبي تالفًا. هل يمكنكم إخباري إن كان البديل متاحًا؟'),
    rewrite('You disagree about when to meet. Suggest a compromise.', 'Six is a bit early for me. Would half past six work for both of us?', ['Six is wrong and my time is always the right one.', 'I disagree with time and want not meet.'], 'Explain the difficulty and suggest a time the two of you can discuss.', 'وضّح الصعوبة واقترح وقتًا وسطًا.', 'السادسة مبكّرة قليلًا بالنسبة لي. هل تناسبنا السادسة والنصف؟'),
  ],
};

const audio = (title, genre, text, arabic, questions) => passage(title, genre, text, arabic, [], questions);

export const listening = {
  9: [
    audio('The bus stop has moved', 'Announcement',
      'The bus to the town centre will leave from stop B today. Stop B is opposite the post office. The next bus leaves in fifteen minutes.',
      'ستنطلق حافلة وسط المدينة من الموقف B اليوم. يقع الموقف B مقابل مكتب البريد. تنطلق الحافلة التالية بعد خمس عشرة دقيقة.',
      [
        ['Where is stop B?', 'Opposite the post office.', ['Behind the library.', 'Inside the bus station.'], 'Listen for the place after “opposite”.', 'استمع للمكان الذي يأتي بعد opposite.'],
        ['How soon is the next bus?', 'In fifteen minutes.', ['In five minutes.', 'In fifty minutes.'], 'The announcement says “in fifteen minutes”.', 'انتبه إلى الفرق بين fifteen وfifty.'],
      ]),
    audio('Lunch in the café', 'Café conversation',
      'I’d like a cheese sandwich and a glass of water, please. The sandwich is for here, but could I have the water in a bottle if possible? Thanks very much.',
      'أودّ شطيرة جبن وكوبًا من الماء من فضلك. سآكل الشطيرة هنا، لكن هل يمكنني الحصول على الماء في زجاجة إذا أمكن؟ شكرًا جزيلًا.',
      [
        ['What kind of sandwich does the customer ask for?', 'Cheese.', ['Ham.', 'Chicken.'], 'The customer says “a cheese sandwich”.', 'استمع لنوع الشطيرة.'],
        ['How would they prefer the water?', 'In a bottle.', ['In a cup of tea.', 'In a paper bag.'], 'The second request says “in a bottle if possible”.', 'كيف يفضّل الزبون تقديم الماء؟'],
      ]),
    audio('A call from the dentist', 'Voicemail',
      'Hello, it’s Nadia from the dental practice. You’re booked in for Thursday at two, but the dentist will be away that afternoon. We have half past four on Friday instead. Please call us back today if that suits you.',
      'مرحبًا، معك نادية من عيادة الأسنان. موعدك يوم الخميس الساعة الثانية، لكن طبيب الأسنان سيتغيّب بعد ظهر ذلك اليوم. لدينا موعد بديل يوم الجمعة الساعة الرابعة والنصف. يُرجى معاودة الاتصال اليوم إذا كان الموعد يناسبك.',
      [
        ['What is the new time on offer?', 'Friday at half past four.', ['Thursday at two.', 'Friday at two.'], '“Instead” introduces the available replacement time.', 'ركّز على الموعد الذي يأتي قبل instead.'],
        ['What should you do to accept?', 'Call the dental practice back today.', ['Go there on Thursday anyway.', 'Pay for the visit online now.'], 'The message asks you to call back today.', 'ما الإجراء الذي يطلبه التسجيل؟'],
      ]),
    audio('Parcels at the desk', 'Building announcement',
      'The parcel desk will close an hour early today, at five rather than six. If you can’t get here in time, bring your collection code tomorrow morning. We’ll keep the parcel for you.',
      'سيغلق مكتب الطرود اليوم قبل ساعة من المعتاد، الساعة الخامسة بدلًا من السادسة. إذا لم تتمكّن من الوصول في الوقت المحدّد، أحضر رمز الاستلام غدًا صباحًا. سنحتفظ بالطرد من أجلك.',
      [
        ['What time will the desk close today?', 'Five o’clock.', ['Six o’clock.', 'Four o’clock.'], '“At five rather than six” gives the changed closing time.', 'أيّ الوقتين هو الجديد؟'],
        ['What should you bring if you go tomorrow?', 'Your collection code.', ['Your own parcel box.', 'Money to book a new parcel.'], 'The desk asks for the collection code.', 'ما الذي يجب إحضاره غدًا؟'],
      ]),
    audio('A favour for a friend', 'Voice message',
      'Thanks for offering to pick me up. My meeting’s been moved online, so I don’t need a lift after all. Could you still drop the keys through my letterbox on your way back? No rush if it’s out of your way.',
      'شكرًا على عرضك اصطحابي. أصبح اجتماعي عبر الإنترنت، لذلك لم أعد بحاجة إلى من يقلّني. هل يمكنك مع ذلك وضع المفاتيح في فتحة البريد عند عودتك؟ الأمر غير عاجل إذا كان منزلي بعيدًا عن طريقك.',
      [
        ['Which part of the original plan is now unnecessary?', 'Giving the speaker a lift.', ['Returning the keys.', 'Going to a meeting online.'], '“After all” introduces the change about the lift.', 'أيّ عرض لم يعد مطلوبًا بعد تغيير الاجتماع؟'],
        ['What does “no rush” tell you?', 'The speaker is happy to wait for the keys.', ['The keys must arrive immediately.', 'The speaker never wants the keys back.'], '“No rush” means there is no urgent deadline.', 'هل يحتاج المتحدّث إلى المفاتيح فورًا؟'],
      ]),
    audio('Making a weekend plan', 'Conversation',
      'I’d be up for going to the park, but the weather looks uncertain. Shall we decide in the morning? If it’s wet, there’s a board game café near the station. That way we still get to meet.',
      'يسعدني الذهاب إلى الحديقة، لكن حالة الطقس غير مؤكّدة. هل نقرّر في الصباح؟ إذا أمطرت، فهناك مقهى لألعاب الطاولة قريب من المحطّة. وبهذا نتمكّن من اللقاء في الحالتين.',
      [
        ['Why does the speaker want to decide tomorrow morning?', 'To see what the weather is like.', ['To wait for the café to close.', 'To learn the train timetable.'], 'The uncertainty about weather affects the choice.', 'ما الأمر غير المؤكّد الذي يؤثّر على الخطة؟'],
        ['What is the alternative if it rains?', 'Meet at the board game café.', ['Cancel all plans.', 'Wait at the park all day.'], 'The café is the wet-weather plan.', 'ما البديل إذا أمطرت؟'],
      ]),
  ],
  11: [
    audio('At the corner shop', 'Shop conversation',
      'That’s seven pounds fifty altogether. You gave me ten pounds, so here’s two pounds fifty change. Would you like a bag?',
      'المجموع سبعة جنيهات وخمسون بنسًا. أعطيتني عشرة جنيهات، فالباقي جنيهان وخمسون بنسًا. هل تريد كيسًا؟',
      [
        ['How much does the shopping cost?', 'Seven pounds fifty.', ['Ten pounds.', 'Two pounds fifty.'], '“Altogether” tells you the total cost.', 'استمع إلى السعر الإجمالي.'],
        ['What does the shop assistant offer?', 'A bag.', ['A seat.', 'A free drink.'], 'The last question offers a bag.', 'ما الشيء الذي يعرضه البائع في النهاية؟'],
      ]),
    audio('Lost scarf', 'Phone message',
      'Hi, this is the library. We found your blue scarf next to the computers. You can collect it at the front desk before six today.',
      'مرحبًا، معكم المكتبة. وجدنا وشاحك الأزرق قرب أجهزة الكمبيوتر. يمكنك استلامه من مكتب الاستقبال قبل السادسة اليوم.',
      [
        ['Where did they find the scarf?', 'Next to the computers.', ['In the car park.', 'By the café door.'], 'The location comes after “found your blue scarf”.', 'أين عُثر على الوشاح؟'],
        ['What is the latest time to collect it today?', 'Before six.', ['Before nine.', 'After six.'], '“Before six today” gives the deadline.', 'ما آخر موعد للاستلام اليوم؟'],
      ]),
    audio('Registering for a class', 'Welcome message',
      'The beginner class is full tonight, but there are two spaces on Monday. You can book online or give us a call. If you have already paid for tonight, we can move your payment to the new session.',
      'حصة المبتدئين ممتلئة الليلة، لكن يوجد مكانان يوم الاثنين. يمكنك الحجز عبر الإنترنت أو الاتصال بنا. إذا دفعت بالفعل لحصة الليلة، يمكننا تحويل المبلغ إلى الحصة الجديدة.',
      [
        ['When are there spaces left?', 'On Monday.', ['Tonight.', 'On Tuesday.'], 'The word “but” introduces the available day.', 'أيّ يوم فيه أماكن متاحة؟'],
        ['What can someone do if they already paid?', 'Use the same payment for the new session.', ['Pay again with cash only.', 'Attend tonight even though it is full.'], '“Move your payment” means it can be applied to the later session.', 'كيف يتعامل المركز مع المبلغ المدفوع مسبقًا؟'],
      ]),
    audio('Order delay', 'Customer service call',
      'Your order is running a day late. We expect it to arrive on Wednesday now. If you need the item before then, we do have one available to collect from the shop this afternoon. Just let us know before you set off.',
      'طلبك متأخّر يومًا واحدًا. نتوقّع وصوله يوم الأربعاء الآن. إذا احتجت إلى الغرض قبل ذلك، فلدينا قطعة متاحة للاستلام من المتجر بعد ظهر اليوم. أخبرنا فقط قبل أن تنطلق.',
      [
        ['When is the order expected to arrive?', 'On Wednesday.', ['This afternoon.', 'Next Friday.'], 'Wednesday is the new delivery date. This afternoon is the collection option.', 'ميّز بين موعد التوصيل وموعد الاستلام من المتجر.'],
        ['What should you do before going to collect it?', 'Contact the shop.', ['Place the same order again.', 'Wait for the Wednesday delivery.'], '“Let us know before you set off” means contact them before leaving.', 'ما المطلوب قبل الانطلاق إلى المتجر؟'],
      ]),
    audio('A quiet table', 'Restaurant conversation',
      'I can seat you by the kitchen now, but it’s quite noisy there. If you don’t mind waiting a few minutes, a quieter table by the window should be available soon. I can bring you a menu while you wait.',
      'يمكنني إجلاسكم قرب المطبخ الآن، لكن المكان صاخب بعض الشيء. إذا لم تمانعوا الانتظار بضع دقائق، فمن المفترض أن تتوفّر طاولة أهدأ قرب النافذة قريبًا. يمكنني إحضار قائمة الطعام في أثناء انتظاركم.',
      [
        ['What is the trade-off between the two tables?', 'The immediate table is noisier, and the quieter one needs a wait.', ['The window table costs more than the other table.', 'The quieter table is available now.'], 'The speaker contrasts immediate seating with a quieter spot later.', 'قارن بين وقت الانتظار والضوضاء.'],
        ['How does the server make the wait easier?', 'They offer to bring a menu.', ['They offer a free meal.', 'They ask you to wait outside.'], 'The final sentence offers a menu while you wait.', 'ما الشيء المعروض في أثناء الانتظار؟'],
      ]),
    audio('Returning a jacket', 'Shop conversation',
      'I can exchange the jacket straight away if we have the size you need. If we’ve run out, I can order it for next week or give you a refund. Would you mind waiting a moment while I check?',
      'يمكنني استبدال السترة فورًا إذا كان المقاس الذي تحتاجه متاحًا. وإذا نفد، فيمكنني طلبه للأسبوع المقبل أو إعادة المبلغ إليك. هل تمانع الانتظار لحظة بينما أتحقّق؟',
      [
        ['What needs to be true for an immediate exchange?', 'The shop must have the right size.', ['The jacket must be cheaper this week.', 'The customer must order a new one online.'], '“If we have the size” is the condition for exchanging it today.', 'ما الشرط اللازم للاستبدال اليوم؟'],
        ['What can the customer choose if the right size has run out?', 'Order it or get their money back.', ['Take the same jacket without paying.', 'Wait outside until the shop closes.'], 'The assistant offers an order or a refund.', 'ما الخياران عندما ينفد المقاس؟'],
      ]),
  ],
};

const say = (text, keys, hint) => ({ text, keys, hint });

export const speaking = {
  9: [
    say('Could I borrow your pen, please?', ['borrow', 'pen', 'please'], 'هل يمكنني استعارة قلمك من فضلك؟'),
    say('Is there a bus stop nearby?', ['bus', 'stop', 'nearby'], 'هل توجد محطة حافلات بالقرب من هنا؟'),
    say('I have an appointment at three.', ['appointment', 'three'], 'لديّ موعد الساعة الثالثة.'),
    say('Could we reschedule for Monday?', ['reschedule', 'monday'], 'هل يمكننا نقل الموعد إلى يوم الاثنين؟'),
    say('Can I get a refund for these headphones?', ['refund', 'headphones'], 'هل يمكنني استرداد ثمن سمّاعات الرأس هذه؟'),
    say('We should have enough time to catch the train.', ['enough', 'catch', 'train'], 'يفترض أن يكون لدينا وقت كافٍ للحاق بالقطار.'),
    say('Would lunchtime be more convenient for you?', ['lunchtime', 'convenient'], 'هل سيكون وقت الغداء أنسب لك؟'),
    say('I’m flexible about the date if you need more time.', ['flexible', 'date', 'time'], 'أنا مرن بشأن التاريخ إذا كنت تحتاج إلى وقت إضافي.'),
    say('Let’s keep in touch when you move to a different city.', ['keep', 'touch', 'different'], 'لنبقَ على تواصل عندما تنتقل إلى مدينة أخرى.'),
  ],
  11: [
    say('Could you give me directions to the library?', ['directions', 'library'], 'هل يمكنك إرشادي إلى المكتبة؟'),
    say('I’ll collect the parcel after lunch.', ['collect', 'parcel', 'lunch'], 'سأستلم الطرد بعد الغداء.'),
    say('Would you like to share a table with us?', ['share', 'table'], 'هل ترغب في مشاركتنا الطاولة؟'),
    say('Could you confirm the address before I leave?', ['confirm', 'address'], 'هل يمكنك تأكيد العنوان قبل أن أغادر؟'),
    say('Let’s leave early to avoid the traffic.', ['early', 'avoid', 'traffic'], 'لنغادر مبكّرًا لتجنّب الازدحام.'),
    say('Sorry to interrupt, but what time do we meet?', ['sorry', 'interrupt', 'meet'], 'آسف على المقاطعة، لكن في أيّ وقت نلتقي؟'),
    say('Could you clarify which entrance we should use?', ['clarify', 'entrance'], 'هل يمكنك توضيح أيّ مدخل ينبغي أن نستخدم؟'),
    say('I really appreciate your help with the move.', ['appreciate', 'help', 'move'], 'أقدّر حقًّا مساعدتك لي في الانتقال.'),
    say('I’ll check my diary and get back to you tonight.', ['check', 'diary', 'tonight'], 'سأراجع جدول مواعيدي وأردّ عليك الليلة.'),
  ],
};

export const packs = {
  9: [
    ['Asking for help', 'Excuse me, could you show me how this works?', 'عذرًا، هل يمكنك أن تريني كيف يعمل هذا؟'],
    ['Rearranging a plan', 'I can’t make it at four. Would five work for you?', 'لا أستطيع الحضور الساعة الرابعة. هل تناسبك الخامسة؟'],
    ['Keeping in touch', 'It was lovely seeing you. Let’s meet again soon.', 'كان من الجميل أن أراك. لنلتقِ مجدّدًا قريبًا.'],
  ],
  11: [
    ['Checking a detail', 'Could you confirm which entrance we should use?', 'هل يمكنك تأكيد أيّ مدخل ينبغي أن نستخدم؟'],
    ['Offering help', 'Would you like me to give you a hand with that?', 'هل تريد أن أساعدك في ذلك؟'],
    ['Suggesting a different plan', 'That might be tricky for me. Could we try Saturday instead?', 'قد يصعب عليّ ذلك. هل يمكننا اختيار السبت بدلًا من ذلك؟'],
  ],
};
