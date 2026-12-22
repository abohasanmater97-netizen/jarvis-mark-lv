import type { Pair } from "./plan.ts";
export type Guide = { photo: string; kit?: Pair; setup: Pair; movement: Pair };
function guide(photo: string, setup: Pair, movement: Pair, kit?: Pair): Guide {
  return { photo, setup, movement, kit };
}
export const guides: Record<string, Guide> = {
  "Chest press": guide(
    "upper1",
    [
      "Set the seat so the handles line up with mid-chest. Plant your feet.",
      "اضبط المقعد ليكون المقبضان بمنتصف الصدر وثبّت القدمين.",
    ],
    [
      "Keep your back on the pad. Press forward, then slowly return to chest level.",
      "أسند ظهرك واضغط للأمام ثم ارجع ببطء لمستوى الصدر.",
    ],
  ),
  "Dumbbell bench press": guide(
    "mix6",
    [
      "Lie back with feet planted. Start with the weights beside your chest and wrists over elbows.",
      "استلقِ وثبّت قدميك وضع الدمبلين بجوار صدرك والرسغين فوق المرفقين.",
    ],
    [
      "Press up above the chest. Lower slowly with elbows slightly tucked.",
      "ادفع للأعلى فوق الصدر وأنزل ببطء مع تقريب المرفقين قليلًا من الجسم.",
    ],
    ["Flat bench + two dumbbells", "مقعد مستوٍ ودمبلان"],
  ),
  "Standing cable chest press": guide(
    "altA1",
    [
      "Set the pulleys at chest height. Face away and step one foot forward.",
      "اضبط البكرتين بمستوى الصدر وأدر ظهرك للجهاز وقدّم قدمًا.",
    ],
    [
      "Brace your middle. Press the handles forward together and ease back.",
      "ثبّت جذعك وادفع المقبضين للأمام معًا ثم أعدهما ببطء.",
    ],
    ["Dual cable station · two handles", "جهاز كابل مزدوج بمقبضين"],
  ),
  "Seated row": guide(
    "upper2",
    [
      "Brace feet on the plates. Take the narrow handle and sit tall.",
      "ثبّت القدمين على الدعامتين وأمسك المقبض الضيق واجلس مستقيمًا.",
    ],
    [
      "Draw elbows back to bring the handle to your waist. Reach forward without rocking.",
      "اسحب المرفقين للخلف حتى يصل المقبض للخصر ثم مدّ ذراعيك دون تأرجح.",
    ],
  ),
  "Chest-supported dumbbell row": guide(
    "altA2",
    [
      "Rest your chest on the inclined pad with your feet planted and arms hanging.",
      "أسند صدرك على المقعد المائل وثبّت قدميك ودع الذراعين تتدليان.",
    ],
    [
      "Pull toward the lower ribs. Lower both weights with your chest still on the pad.",
      "اسحب الدمبلين نحو أسفل الأضلاع ثم أنزلهما مع بقاء صدرك مسنودًا.",
    ],
    ["Incline bench + two dumbbells", "مقعد مائل ودمبلان"],
  ),
  "Machine row": guide(
    "row",
    [
      "Adjust the chest pad to reach both handles without rounding your back.",
      "اضبط مسند الصدر لتصل للمقبضين دون تقويس ظهرك.",
    ],
    [
      "Keep your chest against the pad. Pull elbows back and return slowly.",
      "أبقِ صدرك على المسند واسحب المرفقين للخلف ثم عد ببطء.",
    ],
    ["Seated row machine · chest pad", "جهاز التجديف بمسند للصدر"],
  ),
  "Lat pulldown": guide(
    "upper3",
    [
      "Secure thighs under the pad. Grip the bar just outside shoulder width.",
      "ثبّت الفخذين تحت الوسادة وأمسك البار بقبضة أوسع قليلًا من الكتفين.",
    ],
    [
      "Draw elbows down and bring the bar in front to the upper chest. Return slowly.",
      "اسحب المرفقين لأسفل والبار أمامك نحو أعلى الصدر ثم أعده ببطء.",
    ],
  ),
  "Assisted pull-up machine": guide(
    "altA4",
    [
      "Ask a trainer to set the assistance and show you how to mount the moving pad. More assistance makes it easier.",
      "اطلب من المدرب ضبط المساعدة وشرح الصعود على الوسادة المتحركة. زيادة المساعدة تسهّل الحركة.",
    ],
    [
      "Draw elbows down to lift yourself. Lower under control and use the steps to exit.",
      "اسحب المرفقين للأسفل لترتفع ثم انزل بتحكّم واستخدم الدرج للنزول.",
    ],
    [
      "Assisted chin / dip machine · knee pad",
      "جهاز العقلة المساعدة بوسادة للركبتين",
    ],
  ),
  "Kneeling cable pulldown": guide(
    "altA5",
    [
      "Face the pulley and kneel tall with the bar overhead. Choose a light load.",
      "اركع أمام البكرة والجذع مستقيم والبار فوق الرأس بوزن خفيف.",
    ],
    [
      "Pull the bar in front toward the upper chest. Reach back up without leaning back.",
      "اسحب البار أمامك لأعلى الصدر ثم أعده للأعلى دون الميل للخلف.",
    ],
    ["High pulley + long bar + mat", "بكرة علوية وبار طويل وبساط"],
  ),
  "Lateral raise": guide(
    "upper4",
    [
      "Stand tall with light weights at your sides and elbows soft.",
      "قف باستقامة ودمبل خفيف في كل يد مع ثني بسيط للمرفقين.",
    ],
    [
      "Lift out to the sides to shoulder height or lower. Lower slowly without shrugging.",
      "ارفع جانبيًا حتى مستوى الكتفين أو أقل ثم انزل ببطء دون رفع الكتفين نحو الأذنين.",
    ],
  ),
  "Cable lateral raise": guide(
    "mix9",
    [
      "Stand sideways and take the low handle in your far hand. Brace with the other hand.",
      "قف بجانب الجهاز وأمسك المقبض باليد الأبعد واستند باليد الأخرى.",
    ],
    [
      "Raise out to the side with a soft elbow, then lower. Switch arms.",
      "ارفع الذراع جانبًا مع ثني بسيط للمرفق ثم اخفضها وبدّل الجهة.",
    ],
    ["Low cable + single handle", "كابل منخفض بمقبض فردي"],
  ),
  "Machine lateral raise": guide(
    "altA6",
    [
      "Set the seat so your shoulders line up with the pivots. Rest upper arms on the pads.",
      "حاذِ الكتفين مع محوري الجهاز وضع العضدين على الوسادتين.",
    ],
    [
      "Lift the pads out to the sides to a comfortable height. Return slowly.",
      "ارفع الوسادتين جانبيًا لارتفاع مريح ثم أعدهما ببطء.",
    ],
    [
      "Lateral raise machine · elbow pads",
      "جهاز الرفع الجانبي بوسادتي المرفقين",
    ],
  ),
  "Hammer curl": guide(
    "upper5",
    [
      "Hold the weights by your thighs, palms facing each other.",
      "أمسك الدمبلين بجانب الفخذين وراحتا اليدين متقابلتان.",
    ],
    [
      "Keep thumbs up and elbows close. Curl toward shoulders and lower without swinging.",
      "أبقِ الإبهامين للأعلى والمرفقين بجانبك واثنِ الذراعين نحو الكتفين ثم أنزل دون تأرجح.",
    ],
  ),
  "Rope cable curl": guide(
    "altA7",
    [
      "Face the low pulley, gripping the rope ends with thumbs up.",
      "واجه البكرة المنخفضة وأمسك طرفي الحبل والإبهامان للأعلى.",
    ],
    [
      "Keep upper arms still. Curl toward shoulders and lower under control.",
      "ثبّت العضدين واثنِ المرفقين نحو الكتفين ثم اخفض بتحكّم.",
    ],
    ["Low cable + rope", "بكرة منخفضة بحبل"],
  ),
  "Dumbbell curl": guide(
    "altA8",
    [
      "Stand tall with palms facing forward and elbows by your ribs.",
      "قف باستقامة وراحتا اليدين للأمام والمرفقان بجانب الأضلاع.",
    ],
    [
      "Bend your elbows to lift the weights, palms up. Lower without leaning back.",
      "اثنِ المرفقين وارفع الدمبلين والراحتان للأعلى ثم أنزل دون الميل للخلف.",
    ],
    ["Two dumbbells", "دمبلان"],
  ),
  "Triceps pushdown": guide(
    "upper6",
    [
      "Face the high pulley. Hold both rope ends with elbows bent at your sides.",
      "واجه البكرة العلوية وأمسك طرفي الحبل والمرفقان مثنيان بجانبك.",
    ],
    [
      "Straighten the elbows toward your thighs. Let the forearms rise slowly.",
      "مدّ المرفقين باتجاه الفخذين ثم ارفع الساعدين ببطء.",
    ],
    ["High cable + rope", "بكرة علوية بحبل"],
  ),
  "Dumbbell triceps extension": guide(
    "altA9",
    [
      "Sit with back supported. Hold one light dumbbell securely with both hands overhead.",
      "اجلس وظهرك مسنود وأمسك دمبلًا خفيفًا بكلتا اليدين فوق الرأس بإحكام.",
    ],
    [
      "Keep elbows pointing up. Bend them to lower behind your head a short way, then extend.",
      "وجّه المرفقين للأعلى واثنهما قليلًا خلف الرأس ثم مدّهما.",
    ],
    ["Upright bench + one dumbbell", "مقعد بظهر ودمبل واحد"],
  ),
  "Cable overhead extension": guide(
    "altB1",
    [
      "Face away from the low pulley in a split stance. Bring the rope behind your head with help setting up.",
      "أدر ظهرك للبكرة المنخفضة وقدّم قدمًا واطلب المساعدة لوضع الحبل خلف الرأس.",
    ],
    [
      "Keep upper arms steady. Extend elbows overhead and return slowly.",
      "ثبّت العضدين ومدّ المرفقين فوق الرأس ثم عد ببطء.",
    ],
    ["Low cable + rope", "بكرة منخفضة بحبل"],
  ),
  "Kneeling cable crunch": guide(
    "upper7",
    [
      "Kneel facing the pulley with rope ends beside your head.",
      "اركع أمام البكرة وطرفا الحبل بجانب الرأس.",
    ],
    [
      "Keep hips still and curl ribs toward the pelvis. Uncurl slowly without pulling your neck.",
      "ثبّت الوركين وقرّب الأضلاع من الحوض ثم اعتدل ببطء دون شد الرقبة.",
    ],
  ),
  "Ab crunch machine": guide(
    "altB2",
    [
      "Set the seat and upper pad to fit. Secure your feet and take the grips.",
      "اضبط المقعد والوسادة العلوية وثبّت قدميك وأمسك المقبضين.",
    ],
    [
      "Curl your ribs toward your hips. Return slowly without yanking the handles.",
      "قرّب أضلاعك من الحوض ثم عد ببطء دون جرّ المقابض بذراعيك.",
    ],
    ["Seated abdominal crunch machine", "جهاز كرنش البطن جالسًا"],
  ),
  "Mat crunch": guide(
    "altB3",
    [
      "Lie on your back with knees bent and feet flat. Reach toward your knees.",
      "استلقِ واثنِ الركبتين وثبّت القدمين ومدّ اليدين نحو الركبتين.",
    ],
    [
      "Lift your shoulder blades a little as you breathe out. Ease down, neck relaxed.",
      "ارفع لوحي الكتف قليلًا مع الزفير ثم انزل بهدوء وأرخِ الرقبة.",
    ],
    ["Exercise mat", "بساط تمرين"],
  ),
  "Forearm plank": guide(
    "upper8",
    [
      "Set elbows under shoulders and rest on forearms and toes.",
      "ضع المرفقين تحت الكتفين واستند إلى الساعدين وأصابع القدمين.",
    ],
    [
      "Keep head, hips and heels in line. Breathe normally and stop when hips drop.",
      "حافظ على استقامة الرأس والوركين والكعبين وتنفّس بانتظام وتوقف عند هبوط الحوض.",
    ],
  ),
  "High plank on mat": guide(
    "altB4",
    [
      "Place palms below shoulders and step feet back.",
      "ضع الكفين تحت الكتفين وارجع بقدميك للخلف.",
    ],
    [
      "Press the floor away and hold a straight line from head to heels. Keep breathing.",
      "ادفع الأرض وحافظ على خط مستقيم من الرأس إلى الكعبين مع استمرار التنفّس.",
    ],
    ["Exercise mat", "بساط تمرين"],
  ),
  "Bench plank": guide(
    "altB5",
    [
      "Place hands on a bench that cannot slide. Step back until your body is straight.",
      "ضع الكفين على مقعد لا ينزلق وارجع حتى يستقيم جسمك.",
    ],
    [
      "Keep shoulders over hands and hips level. Breathe throughout.",
      "ثبّت الكتفين فوق اليدين وحافظ على استواء الحوض وتنفّس بانتظام.",
    ],
    ["Fixed bench or sturdy raised surface", "مقعد ثابت أو سطح مرتفع ثابت"],
  ),
  "Leg press": guide(
    "lower1",
    [
      "Support your back and hips. Set feet about shoulder-width apart on the plate.",
      "أسند ظهرك وحوضك وضع القدمين بعرض الكتفين على اللوح.",
    ],
    [
      "Push through both feet without locking knees. Bend slowly only as far as your hips stay down.",
      "ادفع بالقدمين دون قفل الركبتين واثنهما ببطء ما دام الحوض ثابتًا.",
    ],
  ),
  "Dumbbell box squat": guide(
    "altB6",
    [
      "Stand just in front of the box with a dumbbell at your chest.",
      "قف أمام الصندوق وأمسك الدمبل عند الصدر.",
    ],
    [
      "Sit back until you touch the box lightly, then stand through both feet.",
      "ارجع بالوركين حتى تلمس الصندوق برفق ثم ادفع بالقدمين للوقوف.",
    ],
    ["Stable box + one dumbbell", "صندوق ثابت ودمبل"],
  ),
  "Hack squat machine": guide(
    "altB7",
    [
      "Ask staff to demonstrate the safety catches first. Keep back and shoulders against the pads.",
      "اطلب شرح أقفال الأمان أولًا وأسند ظهرك وكتفيك للوسائد.",
    ],
    [
      "Bend knees in line with toes, then push up smoothly. Re-engage the catches before exiting.",
      "اثنِ الركبتين باتجاه أصابع القدمين ثم ادفع للأعلى بهدوء وأعد أقفال الأمان قبل النزول.",
    ],
    ["Hack squat sled · shoulder pads", "جهاز هاك سكوات بوسادتي كتف"],
  ),
  "Hamstring curl": guide(
    "curl",
    [
      "Line up knees with the pivot. Set the roller behind your lower legs just above the heels and secure the thigh pad.",
      "حاذِ الركبتين مع محور الجهاز وضع الأسطوانة خلف الساقين فوق الكعبين وثبّت وسادة الفخذين.",
    ],
    [
      "Pull heels down and back under the seat. Slowly let the knees straighten.",
      "اسحب الكعبين للأسفل والخلف تحت المقعد ثم مدّ الركبتين ببطء.",
    ],
  ),
  "Lying leg curl machine": guide(
    "mix8",
    [
      "Lie face down with knees at the pivot and roller above your heels.",
      "استلقِ على بطنك والركبتان بمحاذاة المحور والأسطوانة فوق الكعبين.",
    ],
    [
      "Keep hips on the pad. Curl heels toward your seat and lower slowly.",
      "ثبّت الحوض على الوسادة واثنِ الركبتين لتقريب الكعبين من المقعدة ثم انزل ببطء.",
    ],
    ["Prone leg curl machine", "جهاز ثني الساقين من وضع الانبطاح"],
  ),
  "Ankle strap cable curl": guide(
    "altB8",
    [
      "Face the low pulley. Secure the cuff to one ankle and hold a fixed support.",
      "واجه البكرة وثبّت الحزام حول كاحل واحد وأمسك دعامة ثابتة.",
    ],
    [
      "Keep thighs aligned. Curl that heel back, lower slowly and repeat on the other side.",
      "حافظ على توازي الفخذين وارفع الكعب للخلف ثم أنزله ببطء وبدّل الجهة.",
    ],
    ["Low pulley + ankle cuff", "بكرة منخفضة وحزام للكاحل"],
  ),
  "Glute bridge": guide(
    "lower3",
    [
      "Lie back with knees bent and feet flat, hip-width apart.",
      "استلقِ واثنِ الركبتين وثبّت القدمين بعرض الحوض.",
    ],
    [
      "Press feet down and squeeze glutes until hips line up with shoulders and knees. Lower gently.",
      "ادفع بالقدمين وشدّ عضلات المؤخرة حتى يستقيم الوركان مع الكتفين والركبتين ثم انزل بهدوء.",
    ],
  ),
  "Machine glute bridge": guide(
    "altB9",
    [
      "Set the back support and secure the pad across your hips. Plant feet flat.",
      "اضبط مسند الظهر وثبّت الوسادة فوق الحوض والقدمين على اللوح.",
    ],
    [
      "Press through your feet and lift the pad with your hips. Lower without arching your back.",
      "ادفع بقدميك وارفع الوسادة بالوركين ثم انزل دون تقويس الظهر.",
    ],
    ["Glute drive machine", "جهاز دفع الورك"],
  ),
  "Dumbbell glute bridge": guide(
    "altC1",
    [
      "Lie back with bent knees. Hold a padded light dumbbell securely across your hips.",
      "استلقِ واثنِ الركبتين وثبّت دمبلًا خفيفًا فوق الحوض مع تبطين.",
    ],
    [
      "Lift hips until shoulders, hips and knees align. Keep both hands on the weight as you lower.",
      "ارفع الحوض حتى يستقيم مع الكتفين والركبتين وأمسك الوزن بيديك أثناء النزول.",
    ],
    ["Mat + one padded dumbbell", "بساط ودمبل مع تبطين"],
  ),
  "Reverse lunge": guide(
    "lower4",
    [
      "Stand tall, feet hip-width apart. Take a step straight back.",
      "قف باستقامة وباعد القدمين بعرض الحوض واخطُ للخلف.",
    ],
    [
      "Bend both knees with front heel planted. Push through the front foot to return and alternate.",
      "اثنِ الركبتين مع ثبات الكعب الأمامي وادفع بالقدم الأمامية للرجوع ثم بدّل.",
    ],
  ),
  "Dumbbell split squat": guide(
    "altC2",
    [
      "Take a staggered stance with a weight at each side. Keep both feet in place.",
      "قدّم قدمًا وأمسك دمبلًا بكل يد وثبّت القدمين.",
    ],
    [
      "Lower the back knee toward the floor. Press through the front foot to rise, then switch sides.",
      "اخفض الركبة الخلفية نحو الأرض ثم ادفع بالقدم الأمامية وبدّل الجهة.",
    ],
    ["Two dumbbells", "دمبلان"],
  ),
  "Cable reverse lunge": guide(
    "altC3",
    [
      "Face the pulley holding the handle with both hands. Step back with one foot.",
      "واجه البكرة وأمسك المقبض باليدين واخطُ بقدم للخلف.",
    ],
    [
      "Lower the rear knee and stand through the front leg. Keep the cable steady and alternate.",
      "اخفض الركبة الخلفية ثم انهض بالساق الأمامية وثبّت الكابل وبدّل.",
    ],
    ["Low pulley + handle", "بكرة منخفضة بمقبض"],
  ),
  "Standing calf raise": guide(
    "lower5",
    [
      "Hold a rail and place the balls of your feet on a low step.",
      "أمسك الدرابزين وضع مقدمة القدمين على درجة منخفضة.",
    ],
    [
      "Rise onto your toes, pause and lower slowly to a comfortable height.",
      "ارتفع على أطراف القدمين وتوقف لحظة ثم انزل ببطء لمدى مريح.",
    ],
  ),
  "Seated calf machine": guide(
    "altC4",
    [
      "Set the pad above the knees and place forefeet on the ledge. Ask staff to show the latch.",
      "ضع الوسادة فوق الركبتين ومقدمة القدمين على الحافة واسأل المدرب عن القفل.",
    ],
    [
      "Raise both heels, pause and lower under control. Secure the latch before leaving.",
      "ارفع الكعبين وتوقف لحظة ثم اخفضهما بتحكّم وثبّت القفل قبل النزول.",
    ],
    ["Seated calf raise machine", "جهاز السمانة جالسًا"],
  ),
  "Dumbbell calf raise": guide(
    "altC5",
    [
      "Stand on flat ground with weights at your sides. Use a support if needed.",
      "قف على أرض مستوية والأوزان بجانبك واستند عند الحاجة.",
    ],
    [
      "Raise heels together without bouncing and lower slowly.",
      "ارفع الكعبين معًا دون ارتداد ثم انزل ببطء.",
    ],
    ["Light dumbbells + flat floor", "دمبلان خفيفان وأرض مستوية"],
  ),
  "Dead bug": guide(
    "lower6",
    [
      "Lie back with arms up and knees over hips, bent at right angles.",
      "استلقِ وارفع الذراعين والركبتين فوق الحوض بزاوية قائمة.",
    ],
    [
      "Slowly reach opposite arm and leg away. Keep the lower back steady, return and alternate.",
      "مدّ ذراعًا والساق المقابلة ببطء وثبّت أسفل الظهر ثم عد وبدّل.",
    ],
  ),
  "Mat bird dog": guide(
    "altC6",
    [
      "Start on hands and knees, hands under shoulders.",
      "استند إلى اليدين والركبتين والكفان تحت الكتفين.",
    ],
    [
      "Reach one arm forward and opposite leg back. Keep hips level, return and alternate.",
      "مدّ ذراعًا للأمام والساق المقابلة للخلف وثبّت الحوض ثم عد وبدّل.",
    ],
    ["Exercise mat", "بساط تمرين"],
  ),
  "Mat heel taps": guide(
    "altC7",
    [
      "Lie back with knees bent above your hips.",
      "استلقِ وارفع الركبتين مثنيتين فوق الحوض.",
    ],
    [
      "Lower one heel to tap the mat. Bring it back up without arching your back and alternate.",
      "اخفض كعبًا للمس البساط ثم ارفعه دون تقويس الظهر وبدّل.",
    ],
    ["Exercise mat", "بساط تمرين"],
  ),
  "Lying leg raise": guide(
    "lower7",
    [
      "Lie flat with arms by your sides. Soften knees if needed.",
      "استلقِ والذراعان بجانبك واثنِ الركبتين قليلًا عند الحاجة.",
    ],
    [
      "Raise legs together. Lower only until just before your back starts lifting off the mat.",
      "ارفع الساقين معًا ثم اخفضهما وتوقف قبل أن يرتفع الظهر عن البساط.",
    ],
  ),
  "Mat reverse crunch": guide(
    "altC8",
    [
      "Lie back with knees above hips. Rest arms at your sides.",
      "استلقِ والركبتان فوق الوركين والذراعان بجانبك.",
    ],
    [
      "Curl the pelvis slightly off the mat toward your ribs. Set it down without swinging.",
      "ارفع الحوض قليلًا باتجاه الأضلاع ثم أنزله دون تأرجح.",
    ],
    ["Exercise mat", "بساط تمرين"],
  ),
  "Bench knee tuck": guide(
    "altC9",
    [
      "Sit on the edge and hold the bench beside your hips. Lean back slightly.",
      "اجلس على الحافة وأمسك المقعد بجانب الوركين ومل قليلًا للخلف.",
    ],
    [
      "Draw knees toward your chest, then extend partway while keeping your torso still.",
      "قرّب الركبتين من الصدر ثم مدّ الساقين جزئيًا مع ثبات الجذع.",
    ],
    ["Stable flat bench", "مقعد مستوٍ ثابت"],
  ),
  "Incline dumbbell press": guide(
    "upper9",
    [
      "Set a slight incline and plant feet flat. Hold dumbbells beside upper chest.",
      "اضبط ميلًا بسيطًا وثبّت القدمين وأمسك الدمبلين بجانب أعلى الصدر.",
    ],
    [
      "Press up over your chest, keeping wrists over elbows. Lower slowly.",
      "اضغط فوق الصدر والرسغان فوق المرفقين ثم أنزل ببطء.",
    ],
  ),
  "Incline chest press machine": guide(
    "altD1",
    [
      "Adjust the seat so the grips start near your upper chest.",
      "اضبط المقعد ليبدأ المقبضان عند أعلى الصدر.",
    ],
    [
      "Keep back supported and press up and forward. Return under control.",
      "أسند الظهر واضغط للأمام والأعلى ثم عد بتحكّم.",
    ],
    ["Incline press machine", "جهاز ضغط الصدر المائل"],
  ),
  "Low-to-high cable press": guide(
    "altD2",
    [
      "Face away from the pulleys with one foot forward. Begin with hands by your ribs.",
      "أدر ظهرك للبكرتين وقدّم قدمًا وضع اليدين بجانب الأضلاع.",
    ],
    [
      "Press diagonally forward and up to shoulder height. Ease back.",
      "ادفع قطريًا للأمام والأعلى حتى مستوى الكتفين ثم ارجع بهدوء.",
    ],
    ["Two low pulleys + handles", "بكرتان منخفضتان بمقبضين"],
  ),
  "Single-arm cable row": guide(
    "mix4",
    [
      "Face the pulley and take one handle. Keep shoulders square.",
      "واجه البكرة وأمسك المقبض بيد واحدة وثبّت الكتفين.",
    ],
    [
      "Pull your elbow back toward your waist. Reach forward slowly, then change sides.",
      "اسحب المرفق للخلف نحو الخصر ثم مدّ الذراع ببطء وبدّل الجهة.",
    ],
    ["Waist-height cable + D-handle", "بكرة بارتفاع الخصر ومقبض فردي"],
  ),
  "One-arm dumbbell row": guide(
    "mix7",
    [
      "Support one hand and knee on the bench. Keep your back flat.",
      "أسند يدًا وركبة من الجهة نفسها على المقعد وثبّت الظهر مستقيمًا.",
    ],
    [
      "Pull the other elbow toward your hip. Lower the weight and repeat on the other side.",
      "اسحب المرفق الآخر نحو الورك ثم اخفض الدمبل وبدّل الجهة.",
    ],
    ["Bench + one dumbbell", "مقعد ودمبل"],
  ),
  "Single-arm machine row": guide(
    "altD3",
    [
      "Rest chest on pad and grasp one handle. Brace the other hand.",
      "أسند صدرك وأمسك مقبضًا واحدًا واستند باليد الأخرى.",
    ],
    [
      "Pull toward your lower ribs without twisting. Return and change arms.",
      "اسحب نحو أسفل الأضلاع دون دوران ثم عد وبدّل اليد.",
    ],
    ["Independent-arm row machine", "جهاز تجديف بذراعين مستقلين"],
  ),
  "Rear delt fly": guide(
    "mix5",
    [
      "Face the pad. Set handles near shoulder height in the rear fly position.",
      "واجه الوسادة واضبط المقبضين قرب مستوى الكتفين لوضع الرفرفة الخلفية.",
    ],
    [
      "With elbows soft, open arms out wide. Return slowly without shrugging.",
      "افتح الذراعين جانبًا مع ثني خفيف للمرفقين ثم عد دون رفع الكتفين.",
    ],
  ),
  "Reverse cable fly": guide(
    "altD4",
    [
      "Face both pulleys. Hold the opposite handle in each hand with arms in front.",
      "واجه البكرتين وأمسك بكل يد المقبض المقابل والذراعان أمامك.",
    ],
    [
      "Open arms out to the sides with elbows slightly bent. Return slowly.",
      "افتح الذراعين جانبًا والمرفقان مثنيان قليلًا ثم عد ببطء.",
    ],
    ["Two shoulder-height pulleys", "بكرتان بمستوى الكتفين"],
  ),
  "Bent-over dumbbell fly": guide(
    "altD5",
    [
      "Push hips back and hinge with a flat back. Let weights hang.",
      "ادفع الوركين للخلف ومل بظهر مستقيم واترك الدمبلين يتدليان.",
    ],
    [
      "Lift out to the sides with soft elbows. Lower without swinging.",
      "ارفع جانبيًا مع ثني المرفقين قليلًا وأنزل دون تأرجح.",
    ],
    ["Two light dumbbells", "دمبلان خفيفان"],
  ),
  "Goblet squat": guide(
    "lower8",
    [
      "Hold one dumbbell close to your chest with both hands. Plant your heels.",
      "أمسك الدمبل بكلتا اليدين قرب الصدر وثبّت الكعبين.",
    ],
    [
      "Sit down between your hips, knees following toes. Push the floor away to rise.",
      "انزل بالحوض والركبتان باتجاه أصابع القدمين ثم ادفع الأرض للوقوف.",
    ],
  ),
  "Cable squat": guide(
    "altD6",
    [
      "Face the low pulley and hold the handle with both hands.",
      "واجه البكرة المنخفضة وأمسك المقبض بكلتا اليدين.",
    ],
    [
      "Sit back and down, heels planted. Stand without pulling with your arms.",
      "انزل للخلف والأسفل مع ثبات الكعبين ثم قف دون سحب بالذراعين.",
    ],
    ["Low cable + close handle", "كابل منخفض بمقبض ضيق"],
  ),
  "Romanian deadlift": guide(
    "lower9",
    [
      "Stand with dumbbells against the thighs and knees slightly bent.",
      "قف والدمبلان أمام الفخذين والركبتان مثنيتان قليلًا.",
    ],
    [
      "Move hips back, keeping weights close and spine neutral. Stop at a gentle hamstring stretch and stand tall.",
      "ادفع الوركين للخلف والظهر مستقيم والأوزان قريبة ثم قف عند الشعور بشدّ خفيف خلف الفخذين.",
    ],
  ),
  "Cable pull-through": guide(
    "altD7",
    [
      "Face away from the pulley with the rope between your legs. Step forward to take up slack.",
      "أدر ظهرك للبكرة والحبل بين ساقيك وتقدّم لشد الحبل.",
    ],
    [
      "Push hips back with a neutral spine. Drive hips forward to stand, arms relaxed.",
      "ادفع الوركين للخلف والظهر مستقيم ثم حرّكهما للأمام للوقوف مع إرخاء الذراعين.",
    ],
    ["Low cable + rope", "بكرة منخفضة بحبل"],
  ),
  "Dumbbell hip hinge": guide(
    "lower9",
    [
      "Start with light dumbbells by your thighs and soften your knees.",
      "ابدأ بدمبلين خفيفين عند الفخذين مع ثني بسيط للركبتين.",
    ],
    [
      "Practise a shorter range. Push hips back just until weights reach knees, then stand.",
      "استخدم مدى أقصر وادفع الوركين للخلف حتى تصل الأوزان للركبتين ثم قف.",
    ],
    ["Two light dumbbells", "دمبلان خفيفان"],
  ),
  "Controlled power step-up": guide(
    "mix1",
    [
      "Place the whole foot on a low stable step.",
      "ضع كامل القدم على درجة منخفضة ثابتة.",
    ],
    [
      "Press through that foot to stand tall. Step down slowly and switch legs.",
      "ادفع بالقدم للصعود باستقامة ثم انزل ببطء وبدّل الساق.",
    ],
  ),
  "Low dumbbell step-up": guide(
    "altD8",
    [
      "Hold weights by your sides. Place one foot fully on the step.",
      "أمسك الدمبلين بجانبك وضع كامل القدم على الدرجة.",
    ],
    [
      "Rise through the front leg without jumping. Step down slowly and alternate.",
      "اصعد بالساق الأمامية دون قفز ثم انزل ببطء وبدّل.",
    ],
    ["Low step + light dumbbells", "درجة منخفضة ودمبلان خفيفان"],
  ),
  "Single-leg press machine": guide(
    "altD9",
    [
      "Ask staff to check single-leg use and reduce the load. Support the resting leg clear of moving parts.",
      "تأكد من المدرب أن الجهاز يدعم ساقًا واحدة وخفّف الوزن وأبعد الساق الأخرى عن الأجزاء المتحركة.",
    ],
    [
      "Keep hips level. Press with one foot without locking the knee. Return slowly and switch.",
      "ثبّت الحوض وادفع بقدم واحدة دون قفل الركبة ثم عد ببطء وبدّل.",
    ],
    ["Leg press rated for unilateral use", "جهاز دفع يسمح باستخدام ساق واحدة"],
  ),
  "Hip thrust": guide(
    "mix2",
    [
      "Brace upper back on a fixed low bench. Plant feet and bend knees.",
      "أسند أعلى الظهر على مقعد منخفض ثابت واثنِ الركبتين وثبّت القدمين.",
    ],
    [
      "Drive through feet to raise hips level with shoulders and knees. Lower without arching.",
      "ادفع بالقدمين وارفع الحوض لمستوى الكتفين والركبتين ثم أنزله دون تقويس الظهر.",
    ],
  ),
  "Hip thrust machine": guide(
    "altB9",
    [
      "Set the hip pad and footplate with a trainer. Brace your upper back.",
      "اضبط وسادة الوركين ولوح القدمين مع المدرب وأسند أعلى ظهرك.",
    ],
    [
      "Lift the pad by extending your hips to a straight torso. Lower slowly.",
      "ارفع الوسادة بمدّ الوركين حتى يستقيم الجذع ثم انزل ببطء.",
    ],
    ["Hip thrust machine · padded lever", "جهاز دفع الحوض بذراع مبطنة"],
  ),
  "Pallof press": guide(
    "pallof",
    [
      "Stand side-on with both hands holding the handle against your chest.",
      "قف بجانب البكرة وأمسك المقبض باليدين عند الصدر.",
    ],
    [
      "Press straight ahead without turning toward the cable. Bring hands back and change sides.",
      "ادفع أمامك دون الالتفاف نحو الكابل ثم أعد اليدين وبدّل الجهة.",
    ],
    ["Chest-height cable + handle", "بكرة بمستوى الصدر ومقبض"],
  ),
  "Band Pallof press": guide(
    "pallof",
    [
      "Use a securely anchored band in place of the pictured cable. Stand sideways with light tension.",
      "استبدل الكابل في الصورة بشريط مثبّت بإحكام وقف جانبيًا مع شدّ خفيف.",
    ],
    [
      "Press both hands forward. Resist rotation, return to the chest and change sides.",
      "ادفع اليدين للأمام وقاوم الدوران ثم عد للصدر وبدّل الجهة.",
    ],
    [
      "Resistance band + secure chest-height anchor",
      "شريط مقاومة ونقطة تثبيت آمنة بمستوى الصدر",
    ],
  ),
  "Cable anti-rotation hold": guide(
    "pallof",
    [
      "Stand side-on and press the handle straight ahead with both hands.",
      "قف جانبيًا وادفع المقبض للأمام باليدين.",
    ],
    [
      "Pause for one calm breath without twisting. Return to your chest for one rep. Change sides.",
      "اثبت لنَفَس هادئ دون دوران ثم أعد اليدين للصدر لتكرار واحد وبدّل الجهة.",
    ],
    ["Chest-height cable + handle", "بكرة بمستوى الصدر ومقبض"],
  ),
  "Joint circles & side steps": guide(
    "field1",
    [
      "Start with small shoulder and ankle circles.",
      "ابدأ بدوائر صغيرة للكتفين والكاحلين.",
    ],
    [
      "Step sideways with soft knees. Bring feet together and change direction.",
      "اخطُ جانبًا مع ثني الركبتين قليلًا وضم القدمين ثم غيّر الاتجاه.",
    ],
  ),
  "Leg swings & ball touches": guide(
    "field2",
    [
      "Hold a support and swing one leg gently forward and back. Switch legs.",
      "استند وحرّك الساق برفق للأمام والخلف ثم بدّل.",
    ],
    [
      "Alternate light touches on the ball. Without a ball, tap a floor marker.",
      "المس الكرة برفق بالتناوب أو المس علامة أرضية إذا لم تتوفر كرة.",
    ],
  ),
  "Match play or passing": guide(
    "field3",
    [
      "Choose a partner or a safe rebound wall. Plant your standing foot beside the ball.",
      "اختر زميلًا أو جدارًا آمنًا وثبّت قدم الارتكاز بجانب الكرة.",
    ],
    [
      "Pass with the inside of your foot. Cushion the return before passing again.",
      "مرّر بباطن القدم وامتصّ سرعة الكرة عند عودتها ثم مرّر مجددًا.",
    ],
  ),
  "Slow walk": guide(
    "field4",
    [
      "Choose a level path. Relax your shoulders.",
      "اختر مسارًا مستويًا وأرخِ كتفيك.",
    ],
    [
      "Take short easy steps and slow down gradually. Walk in place if space is limited.",
      "امشِ بخطوات قصيرة وخفّف السرعة تدريجيًا أو امشِ في مكانك.",
    ],
  ),
  "Gentle leg stretches": guide(
    "field5",
    [
      "Place hands on a wall and step one foot back, heel down.",
      "ضع اليدين على الجدار وأرجع قدمًا مع ثبات الكعب.",
    ],
    [
      "Bend the front knee gently until the back calf stretches. Hold without bouncing, then switch.",
      "اثنِ الركبة الأمامية برفق حتى تشعر بإطالة السمانة الخلفية واثبت دون ارتداد ثم بدّل.",
    ],
    ["Wall or fixed support", "جدار أو دعامة ثابتة"],
  ),
  "Close control & turns": guide(
    "field6",
    [
      "Space out cones or use marks on the pitch.",
      "وزّع أقماعًا أو استخدم علامات الملعب.",
    ],
    [
      "Take small touches between markers. Slow down, turn with the inside of your foot and return.",
      "حرّك الكرة بلمسات قصيرة بين العلامات وخفّف السرعة واستدر بباطن القدم ثم عد.",
    ],
  ),
  "Passing & first touch": guide(
    "field7",
    [
      "Face a partner or rebound wall with knees soft.",
      "واجه زميلًا أو جدارًا واثنِ الركبتين قليلًا.",
    ],
    [
      "Cushion the ball with your inside foot into space. Pass back on the next touch.",
      "استقبل الكرة بباطن القدم ووجّهها لمساحة خالية ثم مرّر باللمسة التالية.",
    ],
  ),
  "Easy walk or quiet rest": guide(
    "field4",
    [
      "Choose a flat route or a comfortable seat.",
      "اختر طريقًا مستويًا أو مقعدًا مريحًا.",
    ],
    [
      "Walk at a relaxed pace or simply rest. No distance target.",
      "امشِ بهدوء أو استرح دون هدف للمسافة.",
    ],
  ),
  "Hip & ankle mobility": guide(
    "field8",
    [
      "Kneel on padding with the other foot flat ahead. Use a supported split stance if needed.",
      "اركع على وسادة وقدّم القدم الأخرى أو قف مع تقديم قدم والاستناد.",
    ],
    [
      "Shift hips forward gently, keeping front heel down. Rock back and switch sides.",
      "حرّك الحوض للأمام برفق مع ثبات الكعب الأمامي ثم ارجع وبدّل.",
    ],
  ),
  "Stretch & breathe": guide(
    "field9",
    [
      "Sit comfortably on a mat or chair and relax your shoulders.",
      "اجلس براحة على بساط أو كرسي وأرخِ الكتفين.",
    ],
    [
      "Reach up gently as you inhale. Lower your arms as you exhale.",
      "مدّ الذراعين للأعلى برفق مع الشهيق وأنزلهما مع الزفير.",
    ],
  ),
  "Elbow Lever": guide(
    "skillsheet1",
    [
      "Start with knees tucked and toes supported. Place palms firmly down and keep elbows close to your waist.",
      "ابدأ بضم الركبتين وإسناد أصابع القدمين وثبّت الكفين وقرّب المرفقين من الخصر.",
    ],
    [
      "With a coach, shift a little weight onto your hands. Return feet to the mat before losing balance.",
      "مع المدرب انقل قليلًا من الوزن إلى اليدين وأعد القدمين للبساط قبل اختلال التوازن.",
    ],
    ["Firm mat · coach support", "بساط ثابت وإشراف مدرب"],
  ),
  "L-Sit": guide(
    "skillsheet2",
    [
      "Sit between the handles with knees bent. Press down and keep shoulders away from ears.",
      "اجلس بين المقبضين واثنِ الركبتين واضغط لأسفل وأبعد الكتفين عن الأذنين.",
    ],
    [
      "Start with heels supported. Lift the hips a little, then lower. Keep the tuck until controlled.",
      "ابدأ بإسناد الكعبين وارفع الحوض قليلًا ثم أنزله وحافظ على ضم الركبتين حتى تتحكم بالحركة.",
    ],
    ["Low parallettes or fixed handles", "متوازي منخفض أو مقابض ثابتة"],
  ),
  Handstand: guide(
    "skillsheet3",
    [
      "Begin upright with palms on a wall. Step back into a straight inclined plank.",
      "ابدأ واقفًا والكفان على الحائط وارجع للخلف لوضع بلانك مائل مستقيم.",
    ],
    [
      "Push the wall away and breathe. Practise inversions and exits only with a coach.",
      "ادفع الحائط وتنفّس ولا تتدرّب على الانقلاب والنزول إلا مع مدرب.",
    ],
    ["Clear wall + mat + coach", "جدار خالٍ وبساط ومدرب"],
  ),
  "Human Flag": guide(
    "skillsheet4",
    [
      "Have a coach check the pole and hand positions. Keep feet grounded to start.",
      "اطلب من المدرب فحص العمود وموضع اليدين وأبقِ القدمين على الأرض بدايةً.",
    ],
    [
      "Pull gently with the upper hand and push with the lower hand. Practise both sides. Without a pole, use a supported side plank.",
      "اسحب برفق باليد العليا وادفع بالسفلى ودرّب الجانبين. دون عمود استخدم بلانك جانبيًا مدعومًا.",
    ],
    ["Fixed calisthenics pole + coach", "عمود كاليستنكس ثابت ومدرب"],
  ),
  "90-Degree Hold": guide(
    "skillsheet5",
    [
      "Begin in a high plank with toes grounded and shoulders over hands.",
      "ابدأ ببلانك مرتفع وأصابع القدمين على الأرض والكتفان فوق اليدين.",
    ],
    [
      "Keep a straight body. Lean a little forward and return. Work on feet-off holds only with a coach.",
      "ثبّت استقامة الجسم ومل قليلًا للأمام ثم عد ولا ترفع القدمين دون مدرب.",
    ],
    ["Firm mat + coach", "بساط ثابت ومدرب"],
  ),
};
export const credits: Record<string, [string, string]> = {
  pallof: [
    "wger",
    "https://wger.de/media/exercise-images/1194/0506cb82-b7d6-4e1a-92c9-cfbcfbcd5776.png",
  ],
  row: [
    "barry · wger",
    "https://wger.de/media/exercise-images/1725/f0ebd44e-b8e1-400c-b598-ca371f3a07af.png",
  ],
  curl: [
    "gustavo5 · wger",
    "https://wger.de/media/exercise-images/366/f6f9b3c7-0039-4e59-b764-571d290e72ec.webp",
  ],
};
