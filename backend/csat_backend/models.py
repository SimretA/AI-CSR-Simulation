"""Versioned, strict data models shared by every API boundary."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(max_length=100_000)]
ShortText = Annotated[str, StringConstraints(max_length=500)]
Identifier = Annotated[str, StringConstraints(min_length=1, max_length=200, pattern=r"^\S+$")]
NonBlank = Annotated[str, StringConstraints(min_length=1, max_length=100_000, pattern=r"\S")]
Revision = Annotated[int, Field(ge=1)]
Delay = Annotated[int, Field(ge=0, le=60_000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Source(StrictModel):
    title: NonBlank
    authors: ShortText | None = None
    year: Annotated[int, Field(ge=1000, le=3000)] | None = None
    url: Annotated[str, StringConstraints(max_length=2000)] | None = None
    doi: ShortText | None = None
    location: Text
    excerpt: Text | None = None
    verification: Literal["supplied-unverified", "locally-verified"]


class Evidence(StrictModel):
    sources: Annotated[list[Source], Field(max_length=100)]
    originalDefinition: Text
    originalMeasurement: Text
    adaptation: Text
    limitations: Text
    examplesAuthorCreated: bool
    localVerification: Literal["pending", "verified", "not-applicable"]
    behavioralValidation: Literal["not-validated", "pilot-reviewed"]


class Runtime(StrictModel):
    targetDelayMs: Delay


class Option(StrictModel):
    key: Identifier
    label: NonBlank
    promptText: Text | None = None
    runtime: Runtime | None = None


class Module(StrictModel):
    id: Identifier
    name: NonBlank
    definition: Text
    scope: Text
    exclusions: Text
    applicability: Text
    kind: Literal["prompt", "runtime"]
    enabled: bool
    order: Annotated[int, Field(ge=0)]
    options: Annotated[list[Option], Field(min_length=1, max_length=100)]
    selectedOption: Identifier
    revision: Revision
    evidence: Evidence

    @model_validator(mode="after")
    def validate_options(self) -> Self:
        keys = [option.key for option in self.options]
        if len(set(keys)) != len(keys):
            raise ValueError("Module option keys must be unique.")
        if self.selectedOption not in keys:
            raise ValueError("Select an existing module option.")
        selected = next(option for option in self.options if option.key == self.selectedOption)
        if self.enabled:
            if self.kind == "prompt" and not (selected.promptText and selected.promptText.strip()):
                raise ValueError("An enabled prompt option requires usable instructions.")
            if self.kind == "runtime" and selected.runtime is None:
                raise ValueError("An enabled runtime option requires supported runtime parameters.")
        return self


class PolicyEntry(StrictModel):
    id: Identifier
    title: NonBlank
    text: Text


class CsrPolicy(StrictModel):
    """Legacy topic-by-topic policy layer, superseded by Configuration.policyText.

    Still accepted and compiled exactly as before so configurations and frozen conversation snapshots saved with it keep
    loading and keep their fingerprints. New configurations use policyText instead."""
    version: Literal[1]
    enabled: bool
    entries: Annotated[list[PolicyEntry], Field(max_length=50)]

    @model_validator(mode="after")
    def validate_entries(self) -> Self:
        ids = [entry.id for entry in self.entries]
        if len(set(ids)) != len(ids):
            raise ValueError("Policy entry IDs must be unique.")
        if self.enabled and not any(entry.text.strip() for entry in self.entries):
            raise ValueError("An enabled CSR policy needs at least one entry with text.")
        return self


class Scenario(StrictModel):
    # Optional additions preserve the schema-1 historical snapshot format.
    # promptVersion 2 keeps the customer brief out of the CSR prompt. Version 3 additionally compiles the scenario as a
    # CSR case record (facts) with the searchable records as a section of their own. Version 4 gates both: each "## "
    # section is a lookup result that a model request receives only after the customer has supplied what its Match line
    # names (see compiler.turn_request).
    promptVersion: Literal[2, 3, 4] | None = None
    privateCustomerBackground: Text | None = None
    # Participant-facing booking/order summary (times, seats, refs). Never compiled into the CSR prompt.
    customerBooking: Text | None = None
    csrPolicy: CsrPolicy | None = None
    # Static data standing in for airline systems: what a lookup would return. Absent in scenarios saved before it existed.
    searchableRecords: Text | None = None
    id: Identifier
    name: NonBlank
    customerBrief: Text
    facts: Text
    policies: Text
    requiredInformation: Text
    permittedAssistance: Text
    researcherChecklist: Text


class FailureRecovery(Module):
    """What the CSR does after a scripted failure, in the module format. appliesTo names the failure conditions
    (option keys of Configuration.failure) it can follow."""
    appliesTo: Annotated[list[Identifier], Field(min_length=1, max_length=100)]


class Configuration(StrictModel):
    schemaVersion: Literal[1]
    id: Identifier
    name: NonBlank
    revision: Revision
    basePrompt: NonBlank
    # The unified CSR policy: one Markdown document, domain-neutral, shared by every experimental condition.
    # Optional so configurations saved before it existed keep their format and fingerprint; when present the
    # compiler emits the layered prompt (scenario, policy, behavioral instructions).
    policyText: Text | None = None
    scenario: Scenario
    modules: Annotated[list[Module], Field(max_length=100)]
    # Researcher-scripted service failure and what the CSR does after it. Both reuse the module format: a disabled
    # module is the "None" condition, and the option keys are the Code V2 identifiers. Optional so configurations
    # saved before they existed keep their format and fingerprint.
    failure: Module | None = None
    failureRecovery: FailureRecovery | None = None

    @model_validator(mode="before")
    @classmethod
    def strict_version(cls, value):
        # Literal equality alone accepts True and 1.0; versions are JSON integers.
        if isinstance(value, dict) and type(value.get("schemaVersion")) is not int:
            raise ValueError("schemaVersion must be integer 1.")
        return value

    @model_validator(mode="after")
    def validate_modules(self) -> Self:
        ids = [module.id for module in self.modules]
        if len(set(ids)) != len(ids):
            raise ValueError("Module IDs must be unique.")
        if sum(module.enabled and module.kind == "runtime" for module in self.modules) > 1:
            raise ValueError("Enable only one response delay module.")
        if self.policyText is not None and self.scenario.csrPolicy is not None:
            raise ValueError("Use either policyText or the legacy scenario.csrPolicy, not both.")
        newer = self.scenario.promptVersion in (3, 4) or self.scenario.searchableRecords is not None or self.failure is not None or self.failureRecovery is not None
        if newer and self.policyText is None:
            raise ValueError("Searchable records, failures and scenario promptVersion 3 or 4 need the unified policy (policyText).")
        for item in (self.failure, self.failureRecovery):
            if item is not None and item.kind != "prompt":
                raise ValueError("Failure and recovery conditions are prompt instructions, not runtime settings.")
        recovery = self.failureRecovery
        if recovery is not None:
            if self.failure is not None and not set(recovery.appliesTo) <= {option.key for option in self.failure.options}:
                raise ValueError("failureRecovery.appliesTo must name conditions of the failure.")
            applies = self.failure is not None and self.failure.enabled and self.failure.selectedOption in recovery.appliesTo
            if recovery.enabled and not applies:
                raise ValueError("Recovery after failure can be active only together with a failure it applies to.")
        return self


class Section(StrictModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=220)]
    label: Annotated[str, StringConstraints(min_length=1, max_length=200_000)]
    text: Annotated[str, StringConstraints(max_length=1_000_000)]


class Compilation(StrictModel):
    prompt: Annotated[str, StringConstraints(max_length=20_000_000)]
    sections: Annotated[list[Section], Field(max_length=108)]
    runtime: Runtime
    fingerprint: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    warnings: Annotated[list[ShortText], Field(max_length=100)]


class HistoryMessage(StrictModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(StrictModel):
    configuration: Configuration
    history: list[HistoryMessage]
    message: NonBlank
    sessionId: Identifier
    requestId: Identifier
    requestedModel: ShortText | None
    fingerprint: Annotated[str, StringConstraints(max_length=100)]


class FailureReasoning(StrictModel):
    """Which part of the CSR reply performed the scripted failure this turn, when reported."""
    invoked: bool
    excerpt: str | None = None


class ChatResponse(StrictModel):
    text: str
    actualModel: str | None
    fingerprint: str
    modelLatencyMs: Annotated[float, Field(ge=0)]
    sessionId: str
    requestId: str
    # Present when a scripted failure is armed and the model returned a parseable reasoning trailer.
    failureReasoning: FailureReasoning | None = None
    # What the request behind this reply held, by lookup name: the record sections returned so far for what the customer
    # has written, and among them the outcomes of actions the customer has accepted (for example "Rebooking confirmation").
    lookups: list[str] = []
    actions: list[str] = []


class Health(StrictModel):
    status: Literal["ok"] = "ok"
    configured: bool
    apiKeyPresent: bool
    requestedModel: str | None
    providerVerified: Literal[False] = False


class Defaults(StrictModel):
    configuration: Configuration
    scenarios: Annotated[list[Scenario], Field(min_length=1, max_length=100)]


class Timing(StrictModel):
    targetDelayMs: Annotated[float, Field(ge=0, le=60_000)]
    modelLatencyMs: Annotated[float, Field(ge=0)]
    actualVisibleLatencyMs: Annotated[float, Field(ge=0)]
    submittedAt: ShortText
    displayedAt: ShortText
    visibilityAtSubmit: ShortText
    visibilityAtDisplay: ShortText
    backgrounded: bool


class ChatMessage(StrictModel):
    id: Identifier
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(max_length=100_000)]
    status: Literal["complete", "failed", "cancelled", "pending"]
    requestId: Identifier | None = None
    actualModel: ShortText | None = None
    error: ShortText | None = None
    timing: Timing | None = None


class Conversation(StrictModel):
    id: Identifier
    title: Annotated[str, StringConstraints(max_length=500)]
    createdAt: ShortText
    configuration: Configuration
    compilation: Compilation
    requestedModel: ShortText | None
    messages: Annotated[list[ChatMessage], Field(max_length=10_000)]

    @model_validator(mode="after")
    def unique_message_ids(self) -> Self:
        ids = [message.id for message in self.messages]
        if len(ids) != len(set(ids)):
            raise ValueError("Message IDs must be unique.")
        return self


class ExportBundle(StrictModel):
    schemaVersion: Literal[1]
    configurations: Annotated[list[Configuration], Field(max_length=1000)]
    conversations: Annotated[list[Conversation], Field(max_length=1000)]

    @model_validator(mode="before")
    @classmethod
    def strict_version(cls, value):
        if isinstance(value, dict) and type(value.get("schemaVersion")) is not int:
            raise ValueError("schemaVersion must be integer 1.")
        return value

    @model_validator(mode="after")
    def unique_bundle_ids(self) -> Self:
        for items in (self.configurations, self.conversations):
            ids = [item.id for item in items]
            if len(ids) != len(set(ids)):
                raise ValueError("Imported object IDs must be unique.")
        message_ids = [message.id for conversation in self.conversations for message in conversation.messages]
        if len(message_ids) != len(set(message_ids)):
            raise ValueError("Imported message IDs must be unique.")
        return self


# --- Researcher authentication ------------------------------------------------------------------------------------

class LoginRequest(StrictModel):
    password: Annotated[str, StringConstraints(min_length=1, max_length=1000)]


class SessionInfo(StrictModel):
    authRequired: bool
    role: Literal["researcher"] | None


# --- Participant sessions (server-side frozen configuration + transcript) -----------------------------------------

class ParticipantMessage(StrictModel):
    id: Identifier
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(max_length=100_000)]
    createdAt: ShortText
    actualModel: ShortText | None = None
    modelLatencyMs: Annotated[float, Field(ge=0)] | None = None


class ParticipantSessionCreate(StrictModel):
    configuration: Configuration
    label: Annotated[str, StringConstraints(max_length=200)] = ""
    maxMessages: Annotated[int, Field(ge=1, le=10_000)] | None = None


class ParticipantSessionSummary(StrictModel):
    """Researcher-facing record. Includes the condition; never returned to participants."""
    id: Identifier
    label: str
    url: str
    createdAt: ShortText
    expiresAt: ShortText
    status: Literal["unused", "active", "complete", "expired", "revoked"]
    customerTurns: Annotated[int, Field(ge=0)]
    maxMessages: Annotated[int, Field(ge=1)]
    requestedModel: ShortText | None
    fingerprint: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    conditions: list[Annotated[str, StringConstraints(max_length=500)]]


class ParticipantSessionDetail(ParticipantSessionSummary):
    conversation: Conversation


class ParticipantView(StrictModel):
    """Everything a participant may see: case information and the transcript. No configuration, prompt, model or condition."""
    status: Literal["unused", "active", "complete", "expired", "revoked"]
    scenarioName: NonBlank
    customerBrief: Text
    privateCustomerBackground: Text | None
    customerBooking: Text | None = None
    targetDelayMs: Delay
    remainingMessages: Annotated[int, Field(ge=0)]
    messages: list[ParticipantMessage]


class ParticipantChatRequest(StrictModel):
    message: NonBlank


class ParticipantChatResponse(StrictModel):
    reply: ParticipantMessage
    remainingMessages: Annotated[int, Field(ge=0)]
