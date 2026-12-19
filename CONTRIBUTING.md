# Contributing

Thanks for your interest in contributing to agent-observability.

## Development setup

```bash
git clone https://github.com/jonandonigv/agent-observability.git
cd agent-observability
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Running tests

```bash
pytest
```

## Submitting changes

1. Fork the repo and create a branch.
2. Make your changes and add tests.
3. Run `pytest` and ensure all tests pass.
4. Open a pull request against `master`.

## Code style

- Follow existing patterns in the codebase.
- Keep changes focused and minimal.
- Add tests for new functionality.