"""Exceptions raised by reqs-asistant."""


class ReqsAsistantError(Exception):
    """Base class for every error reported by reqs-asistant."""


class AIEngineError(ReqsAsistantError):
    """The AI engine (Gemma via Ollama) could not produce an answer."""


class RepositoryError(ReqsAsistantError):
    """A requirement could not be stored or violates the HLR/LLR rules."""


class ElicitationError(ReqsAsistantError):
    """Requirements could not be elicited from the input or the AI answer."""


class GherkinGenerationError(ReqsAsistantError):
    """The AI answer does not contain valid Gherkin scenarios."""


class ScaffoldError(ReqsAsistantError):
    """A Python project could not be scaffolded."""


class ExecutionError(ReqsAsistantError):
    """Robot Framework suites could not be executed."""


class ChatError(ReqsAsistantError):
    """A chat message could not be processed or the AI answer is not valid.

    Part of the chat module exceptions, raised when handling user messages
    in the web interface's /chat endpoint.
    """


class AgentError(ReqsAsistantError):
    """The generation agent could not produce the requested artifacts."""


class ValidationError(ReqsAsistantError):
    """A requirement could not be validated or the AI answer is not valid."""


class KpiError(ReqsAsistantError):
    """The KPIs of a data source could not be computed."""
