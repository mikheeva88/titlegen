"""Точка входа: запуск генератора видеотитров TitleGen."""

import sys
from pathlib import Path

# чтобы пакеты core и gui находились при запуске из любой папки
sys.path.insert(0, str(Path(__file__).resolve().parent))

from gui.main_window import run  # noqa: E402

if __name__ == "__main__":
    run()
