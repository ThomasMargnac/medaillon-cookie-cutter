import importlib
import logging
import time

logger = logging.getLogger(__name__)


def configure_logging(level: int = logging.INFO) -> None:
    """
    Configure root logging for pipeline runs.

    Parameters
    ----------
    level : int, optional
        Logging level. Default is logging.INFO.

    Returns
    -------
    None
    """
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


def run_modules(modules: list[str]) -> None:
    """
    Import and run table modules in order.

    Each module must expose a `run()` function callable without arguments.
    Execution stops at the first failure, so downstream tables are never
    built from a failed upstream table.

    Parameters
    ----------
    modules : list[str]
        Fully qualified module names, in dependency order.

    Returns
    -------
    None

    Raises
    ------
    AttributeError
        If a module has no `run()` function.
    Exception
        Any exception raised by a module's `run()` is re-raised after logging.
    """
    configure_logging()

    if not modules:
        logger.warning("No module registered: nothing to run.")
        return

    for name in modules:
        module = importlib.import_module(name)
        run = getattr(module, "run", None)
        if not callable(run):
            raise AttributeError(f"Module {name} has no run() function")

        logger.info("Running %s", name)
        start = time.perf_counter()
        try:
            run()
        except Exception:
            # Any error from a table stops the run: log it with its traceback
            # and re-raise, so downstream tables are never built on it.
            logger.exception("Failed %s", name)
            raise
        else:
            logger.info("Done %s in %.1fs", name, time.perf_counter() - start)
