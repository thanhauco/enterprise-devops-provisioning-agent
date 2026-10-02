from pathlib import Path
import shutil


def copy_scaffold(destination: Path) -> None:
    source = Path(__file__).resolve().parent.parent / "templates" / "repository"
    shutil.copytree(source, destination, dirs_exist_ok=True)
