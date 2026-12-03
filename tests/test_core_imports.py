import importlib

import pytest


@pytest.mark.parametrize(
    "module",
    [
        "reqs_asistant.cli",
        "reqs_asistant.core",
        "reqs_asistant.core.elicitation",
        "reqs_asistant.core.gherkin_generator",
        "reqs_asistant.core.kpis",
        "reqs_asistant.core.libraries",
        "reqs_asistant.core.project_scaffolder",
        "reqs_asistant.core.requirement_validator",
        "reqs_asistant.core.robot_generator",
        "reqs_asistant.core.robot_request",
        "reqs_asistant.core.sandbox_manager",
        "reqs_asistant.core.standard_assistant",
        "reqs_asistant.core.test_case_base",
    ],
)
def test_module_imports(module):
    importlib.import_module(module)
