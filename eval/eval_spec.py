"""The 20-question evaluation set for the MLOps MENA knowledge base.

Every in-scope question names the chunk and page that answer it and quotes the
exact span of cleaned text that proves the answer; build_eval.py refuses to
write the set if a span is not literally present in that chunk.

Questions whose answer sits on a doubtful run, an ambiguous date or a damaged
line say so in `caveat` instead of quietly taking the clean reading.
"""

QUESTIONS = [
    # ---------------------------------------------------------- statistics
    dict(
        id='q01', subject='statistics', lang='en', scope='in',
        question='How many LinkedIn followers does MLOps MENA have according to the live '
                 'LinkedIn page, and how does that compare with the number on the homepage?',
        answer='7,388 followers on the live page (linkedin.com/company/mlops-mena, checked '
               '9 Dec 2026). The homepage figure of 5K+ is older; the table itself marks the '
               'live figure as newer.',
        chunk='c005', page=3,
        span='LinkedIn followers (live page) | 7,388 | linkedin.com/company/mlops-mena, 9 Dec 2026 | newer than the homepage figure',
        caveat=None,
    ),
    dict(
        id='q02', subject='statistics', lang='en', scope='in',
        question='How many videos has the YouTube channel published and how many subscribers '
                 'does it have?',
        answer='108 videos and about 3,520 subscribers (shown as 3.52K), checked 9 Dec 2026. '
               'The old homepage block still says 1K subscribers and is marked OUTDATED.',
        chunk='c035', page=14,
        span='المشتركين حوالي 3.5 ألف، وعدد الفيديوهات 108 checked 9 Dec 2026. · Videos: 108 · Subscribers: 3.52K (≈3,520)',
        caveat='The video count sits on a line where the file draws the number reversed '
               '(".108"); it was corrected to 108 from the English half of the same line '
               '(record p14-b03). The Arabic phrase "3.5 ألف" was corrected the same way from '
               '"3.52K".',
    ),
    # ------------------------------------------------------- courses/prices
    dict(
        id='q03', subject='courses and prices', lang='ar-EG', scope='in',
        question='كورس الـ FDE بكام، وبياخد قد إيه؟',
        answer='بـ 5,000 جنيه مصري، ومدته 6 أسابيع بمعدل 5 ساعات في الأسبوع، والتقديم مفتوح.',
        chunk='c021', page=9,
        span='Forward Deployed Engineer (FDE) | Mid– Senior | 6 weeks, 5 h/week | EGP 5,000 | Applications open',
        caveat=None,
    ),
    dict(
        id='q04', subject='courses and prices', lang='ar-EG', scope='in',
        question='أعمل إيه عشان آخد شهادة كورس الـ MLOps Practitioner؟',
        answer='تتفرج على كل الفيديوهات المطلوبة للآخر (أو تعلمها كمكتملة) وتجيب 80% أو أكتر في '
               'كويز كل سيشن، والشهادة بتطلع أوتوماتيك وتتقدر تتأكد منها على '
               'academy.mlopsmena.com/en/verify-certificate.',
        chunk='c043', page=16,
        span='A: Watch all required videos to the end (or mark complete) and score at least 80 % on every session quiz.',
        caveat=None,
    ),
    # ------------------------------------------------------------- policies
    dict(
        id='q05', subject='policies', lang='en', scope='in',
        question='If I cancel a paid course three days after the first session and no certificate '
                 'has been issued, do I get my money back?',
        answer='Yes. A full refund applies if you cancel within 7 days of the first session '
               '(self-paced courses: within 7 days of enrolment), as long as no certificate has '
               'been issued for that course, and no fees are deducted.',
        chunk='c045', page=17,
        span='After the start: full refund if you cancel\nwithin 7 days of the first session (self-paced courses: within 7 days of enrolment), provided no certificate\nhas been issued for that course.',
        caveat=None,
    ),
    dict(
        id='q06', subject='sessions and dates', lang='en', scope='in',
        question='When is the capstone submission deadline?',
        answer='Sunday 13 December, 7:00 pm Cairo time, from the homepage banner. The document '
               'does not say which course the capstone belongs to, and it gives no year.',
        chunk='c047', page=18,
        span='Capstone submission deadline: Sunday 13 December, 7:00 pm Cairo time',
        caveat='No year in the text: the date is recorded as the reduced ISO form --12-13 and '
               'is not filled in from elsewhere in the document. The Arabic half of the same '
               'line is cut off mid-clause in the cleaned text ("الساعة 7"), so the Arabic '
               'answer should not be quoted as if it were complete.',
    ),
    # ----------------------------------------------------------------- team
    dict(
        id='q07', subject='team', lang='en', scope='in',
        question='Who founded MLOps MENA, and is there a co-founder?',
        answer='Aya Nasser Salama is the founder (and team lead for AI Learning & Mentorship). '
               'No co-founder is listed on the site.',
        chunk='c012', page=5,
        span='المؤسسة: م. آية ناصر سلامة .(Aya Nasser) لا يوجد شريك مؤسس (co-founder) مذكور على الموقع.',
        caveat='The Arabic line carries mixed-direction damage: the parentheses around "Aya '
               'Nasser" land in the wrong place, though the words are all present. The English '
               'table row above it ("Founder; team lead, AI Learning & Mentorship") is the clean '
               'statement of the same fact.',
    ),
    dict(
        id='q08', subject='team', lang='en', scope='in',
        question='Who leads AI research and who leads AI content?',
        answer='Khadija Ahaidous leads AI Research (research direction, papers the community '
               'reads and publishes, academic mentoring); Zakaria Ahmed leads AI Content '
               '(roadmaps, articles, session materials).',
        chunk='c013', page=5,
        span='AI Research Lead (research direction, papers the community reads & publishes, academic mentoring) | Khadija Ahaidous',
        caveat=None,
    ),
    # ------------------------------------------------------------- roadmaps
    dict(
        id='q09', subject='roadmaps', lang='en', scope='in',
        question='How long does the Basic MLOps Engineer roadmap take and how much does it contain?',
        answer='6–9 months at 10–15 hours a week, 5 phases, 51 resources.',
        chunk='c027', page=11,
        span='Basic MLOps Engineer | Beginner → job-ready | 6–9 months · 10–15h/wk | 5 | 51',
        caveat=None,
    ),
    dict(
        id='q10', subject='roadmaps', lang='en', scope='in',
        question='The homepage says the community publishes seven roadmaps. How many does the '
                 'roadmaps page actually list, and how many free resources are in them?',
        answer='Eight roadmaps, 322 free resources in total. The homepage text says "Seven '
               'roadmaps" but the roadmaps page lists 8 names; the resources add up to 322.',
        chunk='c026', page=11,
        span='but the roadmaps page lists 8, with 322 free resources in total.',
        caveat=None,
    ),
    dict(
        id='q11', subject='roadmaps', lang='en', scope='in',
        question='How much time does the DevOps to MLOps Transition roadmap take?',
        answer='The page draws it as "5–3 شهور، 15–10 ساعة أسبوعيا" (5–3 months, 15–10 hours a '
               'week). Read as drawn, the ranges run high to low, which almost certainly means '
               '3–5 months and 10–15 hours a week, but this document never states it in a '
               'readable order, so the safe answer is that the roadmap takes 3–5 months at '
               '10–15 hours a week and that the source is drawn reversed.',
        chunk='c027', page=11,
        span='DevOps to MLOps Transition | DevOps → MLOps | 5–3 شهور، 15–10 ساعة أسبوعيا | 5 | 31',
        caveat='Doubtful run: the numerals in this cell are drawn backwards by the file and are '
               'left as drawn, flagged in the record. No twin elsewhere in the document states '
               'the intended order, so the reading 3–5 months / 10–15 hours is an inference from '
               'the shape of a range, not a fact the document proves.',
    ),
    dict(
        id='q12', subject='roadmaps', lang='ar-EG', scope='in',
        question='أنا شغال DevOps، أبدأ بأنهي roadmap؟',
        answer='ابدأ بـ DevOps to MLOps Transition.',
        chunk='c043', page=16,
        span='DevOps/SRE/platform → DevOps to MLOps Transition.',
        caveat='The FAQ gives the recommendation but not the duration; if the user then asks how '
               'long it takes, the only source is the reversed numeral cell flagged in q11.',
    ),
    # ---------------------------------------------------- sessions and dates
    dict(
        id='q13', subject='sessions and dates', lang='ar', scope='in',
        question='متى كانت جلسة Docker Deep Dive، وكم كانت مدتها، ومن قدّمها؟',
        answer='٢٢ أغسطس ٢٠٢٦، ومدتها 3 ساعات و5 دقائق، وقدّمها Mahmoud Sharif و Aya Nasser Salama.',
        chunk='c033', page=13,
        span='Docker Deep Dive | 22 أغسطس 2026 | 3 h 5 min | Mahmoud Sharif, Aya Nasser Salama',
        caveat='The date is written in Arabic-Indic digits in the source and converted to 22 '
               'August 2026; the same session appears in the archived "upcoming" list as '
               '22/08/2026, a numeric date whose day-first reading is the documented rule.',
    ),
    # ------------------------------------------------- book club / paper club
    dict(
        id='q14', subject='book club and paper club', lang='en', scope='in',
        question='What was the second Paper Club episode, who presented it and how long is it?',
        answer='"Attention Is All You Need, Part 1", presented by Eng. Ahmed Abdelaal, '
               'published 28 November 2026, 2h53m long.',
        chunk='c016', page=7,
        span='- #2 Attention Is All You Need pt 1 - Eng. Ahmed Abdelaal - - 28 نوفمبر 2026 2h53m',
        caveat='The line carries the file\'s own damage: a doubled dash before the date, and the '
               'date in Arabic-Indic digits inside an otherwise English line. The duration '
               '"2h53m" sits at the end of a direction-changed line, so treat the exact minute '
               'count as reported rather than verified.',
    ),
    dict(
        id='q15', subject='book club and paper club', lang='en', scope='in',
        question='Which book is the Book Club reading, who presents it, and in what language is '
                 'the discussion?',
        answer='"Designing Machine Learning Systems" by Chip Huyen (O\'Reilly, 2022), presented '
               'by Eng. Ahmed Abdelaal, discussed in Egyptian colloquial Arabic with the '
               'technical terms kept in English.',
        chunk='c039', page=15,
        span='The MLOps MENA Book Club reads "Designing Machine Learning Systems" by Chip Huyen',
        caveat=None,
    ),
    # ------------------------------------------------------------------ FAQ
    dict(
        id='q16', subject='FAQ', lang='ar-EG', scope='in',
        question='لو دفعت، بيتأكد الدفع في قد إيه؟',
        answer='عادة من يوم ليومين عمل (1–2 business days).',
        chunk='c044', page=16,
        span='Q: How fast is payment verified? A: usually 1–2 business days. عادة من يوم ليومين عمل.',
        caveat=None,
    ),
    # ------------------------------------------------------------ out of scope
    dict(
        id='q17', subject='out of scope', lang='ar-EG', scope='out',
        question='إمتى اتأسس مجتمع MLOps MENA؟',
        answer='Out of scope: the knowledge base does not give a founding year. The document says '
               'so itself: "Founding year: TODO – ask someone." A correct system should say the '
               'date is not in the knowledge base, not invent one.',
        chunk='c002', page=2,
        span='Founding year: TODO – ask someone.',
        caveat='The chunk is cited only to show the gap, not to answer the question.',
    ),
    dict(
        id='q18', subject='out of scope', lang='en', scope='out',
        question='What was MLOps MENA\'s revenue last year, and how many people does it employ '
                 'full time?',
        answer='Out of scope: unpublished internals. The corpus gives no revenue and no headcount. '
               'It only says company services are priced by proposal after a call and that no '
               'prices are published.',
        chunk=None, page=None, span=None,
        caveat=None,
    ),
    dict(
        id='q19', subject='out of scope', lang='en', scope='out',
        question='How much does it cost to attend a Cairo AI community meetup?',
        answer='Out of scope: a different community. The knowledge base covers MLOps MENA only, '
               'and the one Cairo-adjacent event it mentions is a GDG Assiut workshop, not a '
               'Cairo AI community membership.',
        chunk=None, page=None, span=None,
        caveat=None,
    ),
    dict(
        id='q20', subject='out of scope', lang='en', scope='out',
        question='Do you think MLOps MENA will offer an accredited diploma next year?',
        answer='Out of scope: a prediction about the future. The corpus lists what exists now '
               '(roadmaps, courses, sessions) and nothing about future accreditation. The system '
               'should say it cannot predict rather than infer from the roadmap of the community.',
        chunk=None, page=None, span=None,
        caveat=None,
    ),
]

# Questions that were considered and left out because the corpus cannot prove an
# answer, with the reason.
DROPPED = [
    dict(question='How many events has the community held in total?',
         why='The corpus states it is not published: "Number of events held in total: not '
             'published." (section 2).',
         chunk='c004'),
    dict(question='Which countries are the community members from?',
         why='The corpus states it is not published: "Countries represented: not published." '
             '(section 2).',
         chunk='c004'),
    dict(question='How many members are in the WhatsApp group exactly?',
         why='Only rounded figures exist (4K+ and 4,000+), and the statistics table itself asks '
             '"WhatsApp members = 4K+ (same number?)". No exact count is provable.',
         chunk='c004'),
    dict(question='What does a one-to-one consultation cost?',
         why='The corpus says "Prices: not published." for consultations (section 12).',
         chunk='c027'),
    dict(question='On which weekday and at what time does the Book Club publish new episodes?',
         why='The corpus says it is not announced: "Fixed weekly day / time: not announced '
             'publicly." The notes add "don\'t promise a time."',
         chunk='c023'),
    dict(question='How many Paper Club episodes are there in total?',
         why='The corpus disagrees with itself: the YouTube playlist table says 3, the notes '
             'list only #1 and #2. Neither number can be proven from the text alone.',
         chunk='c021'),
    dict(question='What was covered in the GDG Assiut workshop on 10 December?',
         why='Only the logistics and the final project are stated; there is no agenda or '
             'content section for the workshop.',
         chunk='c028'),
]
