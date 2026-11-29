import shutil
from pathlib import Path


def copy_scaffold(destination: Path) -> None:
    """Copy repository templates without overwriting files in an existing target."""
    source = Path(__file__).resolve().parent.parent / "templates" / "repository"
    if not source.is_dir():
        raise FileNotFoundError(f"Repository template directory is missing: {source}")
    destination = destination.expanduser().resolve()
    if destination.exists() and any(destination.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty destination: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, dirs_exist_ok=True)
