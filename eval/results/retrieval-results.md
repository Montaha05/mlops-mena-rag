```
chunks: 50 · questions: 16 · model: multilingual-e5-small (int8 ONNX)

Strict: the chunk each question names
method      R@1    R@3    R@5    MRR  median ms
-----------------------------------------------
dense      0.56   0.75   0.75  0.650        3.2
bm25       0.31   0.69   0.88  0.518        0.1
hybrid     0.44   0.69   0.81  0.596        3.2

Any chunk that carries the fact
method      R@1    R@3    R@5    MRR  median ms
-----------------------------------------------
dense      0.56   0.75   0.75  0.650        3.2
bm25       0.31   0.69   0.88  0.518        0.1
hybrid     0.44   0.69   0.81  0.596        3.2

--- English questions only (11) ---
  dense   strict R@1 0.64 MRR 0.701   any R@1 0.64 MRR 0.701
  bm25    strict R@1 0.36 MRR 0.594   any R@1 0.36 MRR 0.594
  hybrid  strict R@1 0.55 MRR 0.688   any R@1 0.55 MRR 0.688

--- Arabic questions only (5) ---
  dense   strict R@1 0.40 MRR 0.540   any R@1 0.40 MRR 0.540
  bm25    strict R@1 0.20 MRR 0.351   any R@1 0.20 MRR 0.351
  hybrid  strict R@1 0.20 MRR 0.395   any R@1 0.20 MRR 0.395

q    lang   gold    dense   bm25 hybrid  question
q01  en     c005        1      1      1  How many LinkedIn followers does MLOps MENA have accordi
q02  en     c035        1      2      1  How many videos has the YouTube channel published and ho
q03  ar-EG  c021       29      5     12  كورس الـ FDE بكام، وبياخد قد إيه؟
q04  ar-EG  c043        1      5      2  أعمل إيه عشان آخد شهادة كورس الـ MLOps Practitioner؟
q05  en     c045        1      1      1  If I cancel a paid course three days after the first ses
q06  en     c047        3      3      2  When is the capstone submission deadline?
q07  en     c012       25      6     16  Who founded MLOps MENA, and is there a co-founder?
q08  en     c013        1      1      1  Who leads AI research and who leads AI content?
q09  en     c027        6      5      4  How long does the Basic MLOps Engineer roadmap take and 
q10  en     c026        1      1      1  The homepage says the community publishes seven roadmaps
q11  en     c027        6      2      4  How much time does the DevOps to MLOps Transition roadma
q12  ar-EG  c043        3      3      3  أنا شغال DevOps، أبدأ بأنهي roadmap؟
q13  ar     c033        1      1      1  متى كانت جلسة Docker Deep Dive، وكم كانت مدتها، ومن قدّم
q14  en     c016        1      2      1  What was the second Paper Club episode, who presented it
q15  en     c039        1      3      2  Which book is the Book Club reading, who presents it, an
q16  ar-EG  c044        3     45     17  لو دفعت، بيتأكد الدفع في قد إيه؟
```
