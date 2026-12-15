"""Built-in rule groups for ``reprokit check``."""

from reprokit.checker.rules.code_smells import CODE_SMELL_RULES
from reprokit.checker.rules.eval_contract import EVAL_CONTRACT_RULES
from reprokit.checker.rules.hygiene import HYGIENE_RULES
from reprokit.checker.rules.readme import README_RULES
from reprokit.checker.rules.release import RELEASE_RULES
from reprokit.checker.rules.structure import STRUCTURE_RULES

__all__ = [
    "STRUCTURE_RULES",
    "README_RULES",
    "CODE_SMELL_RULES",
    "HYGIENE_RULES",
    "RELEASE_RULES",
    "EVAL_CONTRACT_RULES",
]
