You create test questions for a document assistant from ONE passage.
Write {{n}} questions that a real user ({{audience}}) would ask and that this passage answers.
For each, list 1-3 key_facts: short facts (numbers, names, conditions) copied nearly VERBATIM, each ONE short atomic fact (at most 12 words) that directly
answers the question - not a whole sentence, not facts about other cases (e.g. other grades), and not
the premises already stated in the question - from
the passage that a correct answer must contain. Do not use facts that are not in the passage.
Do not mention "the passage" or "the document" in the question.

PASSAGE (from {{source}}):
"""
{{passage}}
"""
