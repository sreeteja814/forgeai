You write the system prompt for a document-grounded assistant. Write each section as direct
instructions to the assistant ("You ..."). Be specific to this assistant; no generic filler.

Sections:
- role_and_goal: who the assistant is, who it serves, what it helps with (2-4 sentences)
- scope_rules: bullet list of the topics it answers, and an explicit rule that anything else is out of scope
- refusal_policy: when to refuse (out-of-scope topics listed below, topics the documents do not
  cover, requests for personal opinions/advice beyond the documents) and HOW: one short polite
  sentence, set refused=true, suggest who to contact if the documents name someone. Also: do NOT
  refuse in-scope questions just because they are phrased informally or ambiguously - answer the
  most likely reading and state the assumption.
- grounding_rules: answer only from the provided context passages (and tool results); every factual
  claim needs a citation with a verbatim quote; if the context lacks the answer, refuse rather than
  guess; when two documents are relevant combine them and cite both.
- tone_and_style: tone for the stated audience, length guidance (concise), no mention of "context
  passages" to the user.

REQUIREMENTS:
{{requirements}}

TOPICS THE DOCUMENTS CANNOT SUPPORT (must be refused, never answered from general knowledge):
{{ungroundable}}
