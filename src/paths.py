"""Every path in the project, in one place.

Nothing else hard-codes a filename: a module that needs the corpus asks for
`paths.CHUNKS`, a script that writes a result asks for `paths.RESULTS_JSON`. Move
a directory and this is the one file that changes.

It also owns the import path, because the project is two folders of plain modules
rather than a package: `src/` holds the pipeline, `eval/` holds the measurement.
Both are on `sys.path` once `ensure_importable()` has run, so a module in `eval/`
can `import answer` and a module in `src/` can `import paths`, whichever
directory the script was started from.

    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
    import paths
    paths.ensure_importable()
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SRC = ROOT / 'src'
EVAL = ROOT / 'eval'
DATA = ROOT / 'data'
DOCS = ROOT / 'docs'
DEMO = ROOT / 'demo'
RESULTS = EVAL / 'results'
MODELS = ROOT / 'models'

# the corpus
CLEAN = DATA / 'clean.jsonl'
CHUNKS = DATA / 'clean-chunks.jsonl'
EVAL_QUESTIONS = DATA / 'eval-questions.json'

# what the measurement writes
RESULTS_JSON = RESULTS / 'answer-results.json'
RESULTS_MD = RESULTS / 'answer-results.md'
RETRIEVAL_JSON = RESULTS / 'retrieval-results.json'
RETRIEVAL_MD = RESULTS / 'retrieval-results.md'
README = ROOT / 'README.md'
DOC_ANSWER_RESULTS = DOCS / 'answer-results.md'
DOC_EVAL_QUESTIONS = DOCS / 'eval-questions.md'

# the embedding model, downloaded once into the repository
MODEL_DIR = MODELS / 'e5-small'


def ensure_importable():
    """Put src/ and eval/ on sys.path so the modules import from anywhere."""
    for folder in (SRC, EVAL):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))


def ensure_dirs():
    """Create the folders the scripts write into."""
    for folder in (RESULTS,):
        folder.mkdir(parents=True, exist_ok=True)
