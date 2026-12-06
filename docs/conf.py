"""Sphinx configuration for the MASHA AI documentation.

Build with warnings as errors:

    sphinx-build -W docs docs/_build/html
"""

project = "MASHA AI"
author = "Aleksandr Dergachev"
copyright = "2026, Aleksandr Dergachev"
release = "0.1.0"

extensions: list[str] = []

exclude_patterns = ["_build", "examples"]

html_theme = "furo"
html_title = "MASHA AI"
