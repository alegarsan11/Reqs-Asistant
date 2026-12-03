import argparse
import sys
from pathlib import Path

from reqs_asistant.ai.engine import AIEngine, OllamaEngine
from reqs_asistant.config import Settings
from reqs_asistant.core.compliance_review import export_csv, review_requirements, to_markdown
from reqs_asistant.core.gherkin_generator import GherkinGenerator
from reqs_asistant.core.requirement_validator import RequirementValidator
from reqs_asistant.errors import ReqsAsistantError
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix
from reqs_asistant.persistence.validations import ValidationHistory


def main(engine: AIEngine = None) -> int:
    parser = argparse.ArgumentParser(description="Reqs-Asistant CLI")
    parser.add_argument("--ids", nargs="+", help="List of requirement IDs to process")
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Review the requirements (--ids, or all) against DO-178C and write a report",
    )
    parser.add_argument(
        "--report",
        default="sandbox/compliance_report.md",
        help="Markdown report path for --validate (a .csv is written next to it)",
    )
    args = parser.parse_args()

    if not args.ids and not args.validate:
        parser.error("The --ids argument is required for CLI mode.")

    settings = Settings.from_env()
    conn = connect(settings.db_path)
    repository = RequirementRepository(conn)
    matrix = TraceabilityMatrix(conn, repository)

    if engine is None:
        engine = OllamaEngine(
            settings.ai_model,
            settings.ai_base_url,
            settings.ai_timeout,
            settings.ai_num_ctx,
            settings.ai_think,
        )

    try:
        if args.validate:
            return _validate(args, settings, repository, engine, ValidationHistory(conn))
        return _generate_tests(
            args=args,
            settings=settings,
            repository=repository,
            matrix=matrix,
            engine=engine,
        )
    except ReqsAsistantError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()

def _generate_tests(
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
    for requirement in requirements:
        path = gherkin.generate_tests(requirement)
        print(f"{requirement.id}: Robot Framework tests generated at {path}")
    return 0


def _validate(args, settings, repository, engine, history) -> int:
    """Exit code 1 if any requirement does not comply, so it can gate a CI pipeline."""
    validator = RequirementValidator(engine, settings.standard_path)
    results = review_requirements(repository, validator, history, args.ids)
    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(to_markdown(results), encoding="utf-8")
    export_csv(results, report.with_suffix(".csv"))
    for result in results:
        verdict = result.report.verdict if result.report else f"ERROR {result.error}"
        print(f"{result.requirement.id}: {verdict}")
    print(f"Report: {report}")
    failed = [r for r in results if r.report is None or r.report.verdict == "NO_CUMPLE"]
    return 1 if failed else 0
