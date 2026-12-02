import argparse
import sys

from reqs_asistant.ai.engine import AIEngine, OllamaEngine
from reqs_asistant.config import Settings
from reqs_asistant.core.gherkin_generator import GherkinGenerator
from reqs_asistant.errors import ReqsAsistantError
from reqs_asistant.persistence.database import connect
from reqs_asistant.persistence.repository import RequirementRepository
from reqs_asistant.persistence.traceability import TraceabilityMatrix


def main(engine: AIEngine = None) -> int:
    parser = argparse.ArgumentParser(description="Reqs-Asistant CLI")
    parser.add_argument("--ids", nargs="+", help="List of requirement IDs to process")
    args = parser.parse_args()

    if not args.ids:
        parser.error("The --ids argument is required for CLI mode.")

    settings = Settings.from_env()
    conn = connect(settings.db_path)
    repository = RequirementRepository(conn)
    matrix = TraceabilityMatrix(conn, repository)

    if engine is None:
        engine = OllamaEngine(settings.ai_model, settings.ai_base_url, settings.ai_timeout)

    try:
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
