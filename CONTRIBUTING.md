# How to contribute

First of all, thank you for considering contributing to this project! It's people like you that make it a reality and help me keep it alive and updated.

If you are unsure about anything, feel free to ask me. I am here to help you.

Any bug report, feature request, or code contribution is welcome. Here are some guidelines to help you get started.

## Development setup

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e '.[test]'
```

The `test` extra installs pytest, httpx, fastapi and uvicorn.

## Running the tests

```bash
pytest
```

The unit tests in `tests/test_*.py` do not call the WhatsApp API. CI runs the same command on Python 3.10–3.13 (see `.github/workflows/tests.yml`).

Live smoke tests in `tests/manual/` call the real Cloud API and need credentials. They are not run by `pytest`; see [tests/manual/README.md](tests/manual/README.md).

## Checking examples

The scripts in `examples/` and `tests/manual/` must at least compile:

```bash
python -m py_compile examples/*.py tests/manual/*.py
```

## Submitting changes

Please open a [Pull Request](https://github.com/filipporomani/whatsapp-python/pull/new/master) with a list of what you've done (read more about [pull requests](http://help.github.com/pull-requests/)). Make sure, if possible, that all of your commits are atomic (one feature per commit).

Always write a clear log message for your commits. One-line messages are fine for small changes, but bigger changes should look like this:

    $ git commit -m "feat: a brief summary of the commit
    > 
    > A paragraph describing what changed and its impact."


  * This is an open source software. Keep in mind to make your code readable to others. It's sort of like driving a car: perhaps you love doing donuts when you're alone, but with passengers the goal is to make the ride as smooth as possible.

There isn't any other particular guideline, feel free to contribute!

## Releasing

Publishing is triggered by creating a GitHub Release. The `Upload Python Package` workflow first runs ruff, mypy and pytest (`test` job), then builds and uploads (`deployment`), then installs the released version from PyPI in a clean virtualenv and checks that it imports and exposes the webhook routes (`verify`).

The upload currently uses the `PYPI_API_TOKEN` secret. PyPI "Trusted Publishers" (OIDC) avoid long-lived tokens: add this repository, the workflow `python-publish.yml` and the `publish` environment as a trusted publisher in the PyPI project settings, then replace the `user`/`password` inputs of `pypa/gh-action-pypi-publish` with `permissions: id-token: write` on the `deployment` job.

## Coverage and dependency audit

Coverage (branch coverage of `whatsapp`, configured in `pyproject.toml`):

```bash
pip install -e '.[test]'
pytest --cov --cov-report=term-missing --cov-report=xml
```

Vulnerability audit of the installed dependencies (same as the CI `audit` job):

```bash
pip install -e '.[server,redis]' pip-audit
pip-audit
```
