"""Command-line interface: ``reqs-asistant <command>``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from reqs_asistant.ai.engine import AIEngine, OllamaEngine
from reqs_asistant.config import Settings
from reqs_asistant.core.elicitation import RequirementElicitationModule
from reqs_asistant.core.gherkin_generator import GherkinGenerator
from reqs_asistant.core.robot_generator import RobotFrameworkGenerator
from reqs_asistant.errors import ReqsAsistantError
from reqs_asistant.execution.runner import TestExecutionEngine
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reqs-asistant",
        description="AI-assisted DO-178C requirements engineering with Gemma 4.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    elicit = commands.add_parser("elicit", help="elicit HLR/LLR from a text with the AI engine")
    elicit.add_argument("input", help="text file with stakeholder needs or design info ('-' = stdin)")
    elicit.add_argument("--level", choices=["HLR", "LLR"], default="HLR")
    elicit.add_argument("--parent", help="HLR refined by the new LLRs (required with --level LLR)")

    commands.add_parser("list", help="list the stored requirements")

    generate = commands.add_parser(
        "generate", help="generate the Gherkin feature and Robot Framework suite of requirements"
    )
    generate.add_argument("ids", nargs="+", help="requirement ids, e.g. HLR-001")

    run = commands.add_parser("run", help="execute the generated suites and record the results")
    run.add_argument("ids", nargs="*", help="requirement ids (default: every generated suite)")

    trace = commands.add_parser("trace", help="show the traceability matrix")
    trace.add_argument("--csv", type=Path, help="also export the matrix to this CSV file")
    web = commands.add_parser("web", help="launch the web-based chatbot interface")
    return parser


def main(argv: list[str] | None = None, engine: AIEngine | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings.from_env()
    conn = connect(settings.db_path)
    try:
        repository = RequirementRepository(conn)
        matrix = TraceabilityMatrix(conn, repository)

        def ai() -> AIEngine:
            return engine or OllamaEngine(
                settings.ai_model, settings.ai_base_url, settings.ai_timeout
            )

        if args.command == "elicit":
            return _elicit(args, RequirementElicitationModule(ai(), repository, matrix))
        if args.command == "list":
            return _list(repository)
        if args.command == "generate":
            return _generate(args, settings, repository, matrix, ai())
        if args.command == "run":
            return _run(args, settings, matrix)
        if args.command == "web":
            from reqs_asistant.web import run_web_app
            run_web_app()
            return 0
        return _trace(args, matrix)
    except (ReqsAsistantError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()


def _elicit(args: argparse.Namespace, module: RequirementElicitationModule) -> int:
    text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    for requirement in module.elicit(text, level=args.level, parent_id=args.parent):
        print(f"{requirement.id}\t{requirement.title}")
    return 0


def _list(repository: RequirementRepository) -> int:
    for requirement in repository.list_all():
        refines = f" (refines {requirement.parent_id})" if requirement.parent_id else ""
        print(f"{requirement.id}\t{requirement.title}{refines}")
    return 0


def _generate(
    args: argparse.Namespace,
    settings: Settings,
    repository: RequirementRepository,
    matrix: TraceabilityMatrix,
    engine: AIEngine,
) -> int:
    requirements = []
    for requirement_id in args.ids:
        requirement = repository.get(requirement_id)
        if requirement is None:
            raise ReqsAsistantError(f"Unknown requirement {requirement_id}")
        requirements.append(requirement)

    gherkin = GherkinGenerator(engine, matrix, settings.output_dir / "features")
    robot = RobotFrameworkGenerator(matrix, settings.output_dir / "robot")
    for requirement in requirements:
        feature = gherkin.generate(requirement)
        suite = robot.generate(feature)
        print(
            f"{requirement.id}: {len(feature.scenarios)} scenario(s) -> "
            f"{gherkin.feature_path(requirement.id)}, {suite}"
        )
    return 0


def _run(args: argparse.Namespace, settings: Settings, matrix: TraceabilityMatrix) -> int:
    robot_dir = settings.output_dir / "robot"
    if args.ids:
        suites = [robot_dir / f"{requirement_id}.robot" for requirement_id in args.ids]
    else:
        suites = sorted(robot_dir.glob("*.robot"))
    records = TestExecutionEngine(matrix, settings.output_dir / "results").run(suites)
    for record in records:
        print(f"{record.test_id}\t{record.status}")
    return 1 if any(record.status == "FAIL" for record in records) else 0


def _trace(args: argparse.Namespace, matrix: TraceabilityMatrix) -> int:
    print(matrix.to_markdown())
    if args.csv:
        print(f"\nCSV written to {matrix.export_csv(args.csv)}")
    gaps = matrix.compliance_gaps()
    if gaps:
        ids = ", ".join(row.requirement_id for row in gaps)
        print(f"\n{len(gaps)} HLR not verified (DO-178C DAL-D): {ids}")
    return 1 if args.strict and gaps else 0
