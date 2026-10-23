from pathlib import Path


def pytest_configure(config):
    # All test project files remain inside the authorized workspace.
    (Path(__file__).resolve().parents[1] / '.lab' / 'data').mkdir(parents=True, exist_ok=True)
