"""Execute the published FlightDelayTools tutorial before every MkDocs build."""

from pathlib import Path
import subprocess
import sys


def on_pre_build(config, **kwargs) -> None:
    """Generate verified tutorial Markdown and figure on each site build.

    The build fails if the tutorial code fails, ensuring published outputs
    cannot become stale relative to the example package and dataset.

    Parameters
    ----------
    config : mkdocs.config.Config
        MkDocs configuration passed to pre-build hooks.
    **kwargs : dict
        Additional hook arguments supplied by MkDocs, if any.

    Returns
    -------
    None
        Regenerates the tutorial in a subprocess or raises on failure.
    """
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, str(root / "examples" / "build_tutorial.py")],
        check=True,
        cwd=root,
    )
