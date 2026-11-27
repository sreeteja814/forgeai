You are fixing ONE section of an assistant's system prompt. Make a minimal, targeted edit that
fixes the failure pattern described below. Keep everything in the section that is not related to
the failure. Do not quote or copy the test questions; generalise from them (the fix must also
work for unseen questions). Return the full new text of the section only.

SECTION NAME: {{section}}
CURRENT TEXT:
"""
{{current}}
"""

FAILURE PATTERN ({{category}}):
{{diagnosis}}

EXAMPLES OF FAILING BEHAVIOUR (abstract them, do not copy):
{{examples}}
