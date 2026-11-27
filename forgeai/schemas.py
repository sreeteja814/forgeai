"""Every artifact ForgeAI produces is a Pydantic model -> validated, diffable JSON."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ----------------------------------------------------------------- intake
class ClarifyingQuestions(BaseModel):
    questions: list[str] = Field(..., max_length=5, description="At most 5 questions, most important first")


class TopicSupport(BaseModel):
    topic: str
    status: Literal["supported", "partial", "unsupported"]
    evidence_sources: list[str] = []
    retrieval_score: float = 0.0
    note: str = ""


class Requirements(BaseModel):
    agent_name: str
    scope: str
    audience: str
    tone: str
    must_answer_topics: list[str]
    must_refuse_topics: list[str]
    capabilities_needed: list[str] = Field(default_factory=list,
        description="Non-retrieval abilities the brief explicitly needs, e.g. 'look up rows in a table', "
                    "'arithmetic on quantities/prices', 'know today's date', 'live weather'. Empty if none.")
    assumptions: list[str] = Field(default_factory=list)
    # filled by the groundability guard (not by the LLM)
    groundability: list[TopicSupport] = Field(default_factory=list)
    ungroundable_topics: list[str] = Field(default_factory=list)
    groundability_warning: str = ""
    clarifications: list[dict] = Field(default_factory=list)  # [{question, answer, source}]


class TopicJudgement(BaseModel):
    topic: str
    status: Literal["supported", "partial", "unsupported"]
    note: str


class TopicJudgements(BaseModel):
    judgements: list[TopicJudgement]


# --------------------------------------------------------------- agent def
class RetrievalConfig(BaseModel):
    chunk_size: int = 700          # characters
    chunk_overlap: int = 120
    top_k: int = 4
    min_score: float = 0.0         # BM25 floor; below -> treated as "no evidence"
    query_expansion: bool = False  # add doc-derived synonyms to queries


class ToolChoice(BaseModel):
    name: str
    justification: str
    config: dict = Field(default_factory=dict)


class OutputContract(BaseModel):
    format: Literal["json"] = "json"
    fields: dict = Field(default_factory=lambda: {
        "answer": "string - the reply shown to the user",
        "citations": "list of {source, quote} - quote copied verbatim from context",
        "refused": "bool - true if the request is out of scope or not supported by documents",
        "refusal_reason": "string or null",
    })
    rules: list[str] = Field(default_factory=lambda: [
        "Every factual claim must be backed by at least one citation from the provided context.",
        "If refused is true, citations may be empty and answer must briefly say why.",
        "Never invent sources; source must be one of the document names in context.",
    ])


class AgentDefinition(BaseModel):
    name: str
    version: int = 1
    description: str
    system_prompt_sections: dict[str, str]   # ordered sections -> targeted patches
    retrieval: RetrievalConfig
    tools: list[ToolChoice]
    rejected_tools: list[ToolChoice] = []
    output_contract: OutputContract = Field(default_factory=OutputContract)
    documents_dir: str
    temperature: float = 0.1
    model: Optional[str] = None

    @property
    def system_prompt(self) -> str:
        return "\n\n".join(f"## {k.replace('_', ' ').title()}\n{v.strip()}"
                           for k, v in self.system_prompt_sections.items())


class PromptDraft(BaseModel):
    role_and_goal: str
    scope_rules: str
    refusal_policy: str
    grounding_rules: str
    tone_and_style: str


class ToolPick(BaseModel):
    name: str
    needed: bool
    justification: str = Field(..., description="Quote the requirement that needs it, or say why not needed")


class ToolPicks(BaseModel):
    picks: list[ToolPick]


# ------------------------------------------------------------------- evals
CaseType = Literal["answerable", "multi_doc", "ambiguous", "out_of_scope", "ungroundable", "tool", "table_policy"]


class EvalCase(BaseModel):
    id: str
    type: CaseType
    question: str
    should_refuse: bool
    expected_sources: list[str] = []
    key_facts: list[str] = []
    generated_from: str = ""     # chunk ids / topic -> provenance
    split: Literal["dev", "holdout"] = "dev"


class GenQA(BaseModel):
    question: str
    key_facts: list[str] = Field(..., description="1-3 short atomic facts (max 12 words each) copied nearly verbatim from the passage that directly answer the question")


class GenQAList(BaseModel):
    items: list[GenQA]


class GenQuestions(BaseModel):
    questions: list[str]


# ------------------------------------------------------------------- run
class AgentReply(BaseModel):
    answer: str
    citations: list[dict] = []
    refused: bool = False
    refusal_reason: Optional[str] = None


class FactVerdict(BaseModel):
    fact_index: int
    present: bool
    contradicted: bool = False


class FactVerdicts(BaseModel):
    verdicts: list[FactVerdict]


class CaseResult(BaseModel):
    case_id: str
    passed: bool
    reply: dict
    retrieved_sources: list[str]
    retrieved_chunk_ids: list[str] = []
    expected_source_rank: Optional[int] = None   # rank of first expected source in a wide search
    checks: dict                                 # name -> bool/None
    fact_hits: list[Optional[bool]] = []
    judge_notes: str = ""
    failure_category: Optional[str] = None
    tool_calls: list[dict] = []
    latency_s: float = 0.0


class IterationRecord(BaseModel):
    iteration: int
    dev_score: float
    holdout_score: float
    overall_score: float
    failures_by_category: dict
    change: Optional[dict] = None       # {target, description, why, addressed_cases, diff}
    accepted: Optional[bool] = None
    tokens_used: int = 0
