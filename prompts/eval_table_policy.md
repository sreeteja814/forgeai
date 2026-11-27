You create ONE realistic test question for an assistant used by {{audience}}. Answering it needs
BOTH a value from the TABLE ROW (found by looking the item up) AND a rule from the POLICY PASSAGE
(for example: which approval level, discount tier, surcharge, deadline or condition applies).
Identify the item by its part number or description. If arithmetic is needed, keep it to
quantity x unit price (state a whole-number quantity). Do not ask for anything that needs facts
outside the row and the passage.
key_facts (2-3, each a short atomic fact):
- at least one from the row: an exact cell value, or quantity x unit price written as a plain number
- at least one copied nearly verbatim from the passage (the rule that applies)
Return items with exactly one element.

TABLE ROW (from {{source_t}}):
{{row}}

POLICY PASSAGE (from {{source_p}}):
"""
{{passage}}
"""
