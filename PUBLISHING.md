# Publishing to PyPI

The package is called `python-750-plc` on PyPI and is imported as `wg750xxx`.

1. Make sure that all tests pass.
2. Set the version. `bumpver update --patch` changes it in `pyproject.toml`, commits, creates the tag and pushes both. If the version is already right, create and push the tag by hand, for example `0.3.0`.
3. The workflow `create-release.yml` creates a release on GitHub for every tag.
4. The workflow `publish-pypi.yml` uploads published releases to PyPI. GitHub does not start it for releases created by another workflow with the default token. In this case create the release by hand on GitHub.

To look at the package without publishing it:

```bash
python -m build
python -m twine check dist/*
```
