# Releasing

1. Check that the `Source` and `Issues` links in `pyproject.toml` open publicly.
2. Set `__version__` in `src/wisen_heatmapguard/__init__.py` and date the entry in `CHANGELOG.md`.
3. Test and build from a clean checkout, with no old files in `dist/`:

   ```bash
   python -m pip install -e ".[dev]"
   python -m ruff check .
   python -m pytest --cov
   python -m build
   python -m twine check --strict dist/*
   ```

4. Try TestPyPI first, then install from it in a new virtual environment:

   ```bash
   python -m twine upload --repository testpypi dist/*
   python -m pip install --index-url https://test.pypi.org/simple/ \
       --extra-index-url https://pypi.org/simple/ wisen-heatmapguard
   ```

   The extra index is needed because Matplotlib is not on TestPyPI.

5. Publish:

   ```bash
   python -m twine upload dist/*
   ```

Twine asks for an API token. PyPI and TestPyPI use separate accounts and tokens. Never commit
a token. A version number cannot be uploaded twice, so a fix after publishing needs a new
version.
