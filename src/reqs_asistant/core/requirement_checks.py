"""Deterministic checks of a requirement's wording, run before the AI review.

They catch the defects a word list can catch reliably. Each check names the criterion of the
validator it belongs to and the worst status it implies; the AI can never lower that status.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Words that make a requirement ambiguous or impossible to verify (English and Spanish).
VAGUE_WORDS = (
    "quickly", "fast", "rapidly", "slow", "adequate", "adequately", "appropriate",
    "appropriately", "sufficient", "sufficiently", "reasonable", "normal", "normally",
    "efficient", "efficiently", "user-friendly", "easy", "easily", "flexible", "robust",
    "minimize", "maximize", "optimal", "optimize", "approximately", "several",
    "some", "many", "few", "various", "etc", "and/or", "usually", "generally", "typically",
    "large", "small", "timely", "seamless", "intuitive", "acceptable",
    "rápido", "rápidamente", "lento", "adecuado", "adecuadamente", "apropiado", "suficiente",
    "razonable", "eficiente", "fácil", "fácilmente", "flexible", "robusto", "minimizar",
    "maximizar", "óptimo", "aproximadamente", "varios", "algunos", "muchos", "pocos",
    "normalmente", "generalmente", "aceptable", "intuitivo", "y/o", "etc.",
)
# Clauses that leave the obligation open.
ESCAPE_CLAUSES = (
    "if possible", "as possible", "where possible", "if practical", "where applicable",
    "as appropriate", "as required", "if necessary", "but not limited to", "as needed",
    "si es posible", "en lo posible", "cuando proceda", "si procede", "según sea necesario",
    "entre otros",
)
# A number followed by one of these words, or by nothing, has no unit.
_NOT_A_UNIT = frozenset((
    "", "when", "and", "or", "after", "before", "the", "of", "in", "then", "if", "while",
    "for", "from", "to", "cuando", "y", "o", "tras", "antes", "después", "de", "en", "si",
    "mientras", "para", "desde",
))
_COMPARATIVE = re.compile(
    r"\b(?:less than|more than|greater than|lower than|higher than|within|below|above|"
    r"at least|at most|up to|under|over|exceed(?:s|ing)?|menos de|más de|mayor que|"
    r"menor que|como máximo|como mínimo|hasta|dentro de|por debajo de|por encima de)\s+"
    r"(\d+(?:[.,]\d+)?)\s*([^\s.,;:)]*)",
    re.IGNORECASE,
)
_SHALL = re.compile(r"\b(?:shall|deberá|debe)\b", re.IGNORECASE)
_WEAK = re.compile(r"\b(?:should|may|might|could|will|podrá|debería|puede)\b", re.IGNORECASE)
_TBD = re.compile(r"\bTB[DCRA]\b|<TBD", re.IGNORECASE)


@dataclass(frozen=True)
class Check:
    rule: str
    criterion: str  # id of the validator criterion it belongs to
    status: str  # worst status it implies: FALTA or MEJORABLE
    message: str


def _find_words(text: str, words: tuple[str, ...]) -> list[str]:
    lower = text.lower()
    found = []
    for word in words:
        pattern = rf"(?<![\w/-]){re.escape(word)}(?![\w/-])"
        if re.search(pattern, lower):
            found.append(word)
    return found


def check_requirement(
    text: str, *, derived: bool = False, rationale: str = ""
) -> list[Check]:
    """Checks that fail for ``text``. An empty list means no defect was found."""
    checks: list[Check] = []
    shalls = _SHALL.findall(text)
    if not shalls:
        weak = sorted({word.lower() for word in _WEAK.findall(text)})
        hint = f" (usa '{', '.join(weak)}')" if weak else ""
        checks.append(Check(
            "NO_SHALL", "FORM", "FALTA",
            f"No usa una forma obligatoria como 'shall'{hint}.",
        ))
    elif len(shalls) > 1:
        checks.append(Check(
            "MULTIPLE_SHALL", "ATOMIC", "MEJORABLE",
            f"Contiene {len(shalls)} 'shall': probablemente agrupa varios requisitos.",
        ))

    vague = _find_words(text, VAGUE_WORDS)
    if vague:
        checks.append(Check(
            "VAGUE_TERMS", "UNAMBIGUOUS", "MEJORABLE",
            f"Términos vagos o no medibles: {', '.join(vague)}.",
        ))
    escapes = _find_words(text, ESCAPE_CLAUSES)
    if escapes:
        checks.append(Check(
            "ESCAPE_CLAUSE", "VERIFIABLE", "FALTA",
            f"Cláusulas que dejan abierta la obligación: {', '.join(escapes)}.",
        ))
    if _TBD.search(text):
        checks.append(Check(
            "TBD", "VERIFIABLE", "FALTA",
            "Contiene valores pendientes (TBD/TBC): no se puede verificar todavía.",
        ))
    unitless = [
        number for number, unit in _COMPARATIVE.findall(text)
        if unit.lower().strip("()") in _NOT_A_UNIT
    ]
    if unitless:
        checks.append(Check(
            "MISSING_UNIT", "VERIFIABLE", "MEJORABLE",
            f"Límites sin unidad: {', '.join(unitless)}.",
        ))

    if derived and not rationale.strip():
        checks.append(Check(
            "DERIVED_NO_RATIONALE", "TRACEABILITY", "FALTA",
            "Requisito derivado sin justificación: DO-178C §5.1.1.b pide justificarlo y "
            "comunicarlo al proceso de evaluación de seguridad del sistema.",
        ))
    return checks
