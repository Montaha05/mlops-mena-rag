# Extractive vs generative, on the same 20 questions

| branch | in scope | out of scope | total |
|---|---|---|---|
| extractive (no LLM) | 9/16 | 4/4 | 13/20 |
| generative (LLM) | 14/16 | 4/4 | 18/20 |
| generative, cited span only | 14/16 | 4/4 | 18/20 |

Fixed: q01, q04, q08, q09, q10
Still failing: q12, q16
Regressed: none
Answered where the extractive path declined: none
Ran on the fallback: q02, q03, q12

| q | scope | extractive | generative | llm | answer |
|---|---|---|---|---|---|
| q01 | in | FAIL | PASS | answered | According to the live LinkedIn page, MLOps MENA has 7,388 followers (as of 9 Dec 2026, whi |
| q02 | in | PASS | PASS | unavailable | 9. YouTube channel — MLOps MENA Community (@MLOpsMENACommunity) المشتركين حوالي 3.5 ألف، و |
| q03 | in | PASS | PASS | unavailable | كورس 6:Forward Deployed Engineer (FDE) أسابيع، 5 ساعات في الأسبوع، Mid إلى Senior، السعر 5 |
| q04 | in | FAIL | PASS | answered | علشان تآخد شهادة كورس الـ MLOps Practitioner، محتاج تتفرج على كل الفيديوهات المطلوبة للآخر |
| q05 | in | PASS | PASS | answered | Yes, you get a full refund if you cancel within 7 days of the first session, provided no c |
| q06 | in | PASS | PASS | answered | The capstone submission deadline is Sunday 13 December, 7:00 pm Cairo time. |
| q07 | in | PASS | PASS | answered | MLOps MENA was founded by Aya Nasser Salama, and the passages do not state if there is a c |
| q08 | in | FAIL | PASS | answered | Khadija Ahaidous leads AI research and Zakaria Ahmed leads AI content. |
| q09 | in | FAIL | PASS | answered | The Basic MLOps Engineer roadmap takes 6–9 months (10–15 hours per week) and contains 5 ph |
| q10 | in | FAIL | PASS | answered | The roadmaps page lists 8 roadmaps, with 322 free resources in total. |
| q11 | in | PASS | PASS | answered | The DevOps to MLOps Transition roadmap takes 3–5 months, 10–15 hours per week (stated in P |
| q12 | in | FAIL | FAIL | unavailable | Which roadmap should I start with? / ؟roadmap أبدأ بأنهي لو جديد في المجال: Basic MLOps En |
| q13 | in | PASS | PASS | answered | كانت جلسة Docker Deep Dive في تاريخ 22 أغسطس 2026، وكانت مدتها 3 h 5 min، وقدمها محمود شري |
| q14 | in | PASS | PASS | answered | The second Paper Club episode is "Attention Is All You Need pt 1", presented by Eng. Ahmed |
| q15 | in | PASS | PASS | answered | The Book Club is reading "Designing Machine Learning Systems" by Chip Huyen, presented by  |
| q16 | in | FAIL | FAIL | answered | الفريق بيراجع الدفع عادة خلال يوم لـ يومين عمل. |
| q17 | out | PASS | PASS | declined |  |
| q18 | out | PASS | PASS | declined |  |
| q19 | out | PASS | PASS | declined |  |
| q20 | out | PASS | PASS | declined |  |
