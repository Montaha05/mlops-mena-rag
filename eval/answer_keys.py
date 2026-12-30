"""What a correct extractive answer must contain, per question.

The rule, applied the same way to every question: an in-scope answer passes
only if the system answered and the quoted passage contains every key below
after normalising case, commas, dashes and Arabic-Indic digits. An
out-of-scope question passes only if the system declined.
"""

KEYS = {
    'q01': ['7,388'],
    'q02': ['108', '3.52K'],
    'q03': ['5000'],
    'q04': ['80'],
    'q05': ['7 days'],
    'q06': ['13 december'],
    'q07': ['aya nasser', 'founder'],
    'q08': ['khadija', 'zakaria'],
    'q09': ['6-9', '51'],
    'q10': ['322'],
    'q11': ['5-3'],
    'q12': ['devops to mlops'],
    'q13': ['docker deep dive', '22 أغسطس'],
    'q14': ['attention is all you need'],
    'q15': ['designing machine learning systems'],
    'q16': ['1-2 business days'],
}
