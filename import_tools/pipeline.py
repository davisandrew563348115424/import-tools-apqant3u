"""Pipeline module - chains import, validation, normalization, and reporting.

Design principles:
  * Each stage is wrapped so that ANY exception is caught, labelled with
    the stage name, and re-raised as PipelineError with the original
    exception chained.
  * The pipeline never silently swallows errors.  If ``fail_fast=False``,
    stage errors are recorded in ImportResult and processing continues
    with the remaining stages, but the final result still reports every
    failure.
"""

from __future__ import annotations

import logging
from typing import Callable

from import_tools.exceptions import (
    ImportResult,
    ImportToolsError,
    PipelineError,
)

logger = logging.getLogger(__name__)

Stage = Callable[[ImportResult], ImportResult]


class ImportPipeline:
    """A configurable chain of import processing stages.

    Usage::

        result = (
            ImportPipeline(initial_result)
            .add_stage("validate_required", lambda r: require_fields(r, ["id", "name"]))
            .add_stage("normalize_dates", lambda r: coerce_date(r, ["created_at"]))
            .run()
        )
    """

    def __init__(self, result: ImportResult, *, fail_fast: bool = True) -> None:
        self._result = result
        self._fail_fast = fail_fast
        self._stages: list[tuple[str, Stage]] = []

    def add_stage(self, name: str, stage: Stage) -> "ImportPipeline":
        self._stages.append((name, stage))
        return self

    def run(self) -> ImportResult:
        for name, stage in self._stages:
            logger.info("Pipeline: running stage '%s'", name)
            try:
                self._result = stage(self._result)
            except ImportToolsError as exc:
                if self._fail_fast:
                    raise PipelineError(
                        f"Pipeline failed at stage '{name}': {exc}",
                        stage=name,
                        cause=exc,
                    ) from exc
                self._result.add_error(f"Stage '{name}': {exc}")
                logger.warning("Pipeline: stage '%s' failed: %s", name, exc)
            except Exception as exc:
                raise PipelineError(
                    f"Unexpected error in stage '{name}': {exc}",
                    stage=name,
                    cause=exc,
                ) from exc

        return self._result


def run_import(
    source_loader: Callable[[], ImportResult],
    stages: list[tuple[str, Stage]],
    *,
    fail_fast: bool = True,
) -> ImportResult:
    """Convenience function to load data and run it through a pipeline.

    ``source_loader`` is a zero-arg callable that returns an ImportResult
    (e.g. ``lambda: read_csv("data.csv")``).  Errors during loading are
    wrapped in PipelineError with stage="load".
    """
    try:
        result = source_loader()
    except ImportToolsError as exc:
        raise PipelineError(
            f"Pipeline failed at stage 'load': {exc}",
            stage="load",
            cause=exc,
        ) from exc
    except Exception as exc:
        raise PipelineError(
            f"Unexpected error during load: {exc}",
            stage="load",
            cause=exc,
        ) from exc

    pipeline = ImportPipeline(result, fail_fast=fail_fast)
    for name, stage in stages:
        pipeline.add_stage(name, stage)
    return pipeline.run()
