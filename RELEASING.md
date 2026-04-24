# Releasing `cli-anything-atas`

## 1. Version bump

- `pyproject.toml` → `project.version`
- `registry-entry.json` → `version` (if user-visible)

## 2. Green tests

```bash
pip install -e ".[dev]"
pytest tests/test_core.py -v       # must be 36/36 green
ATAS_E2E=1 pytest tests/test_full_e2e.py -v   # only if a VM is reachable
```

## 3. Build + publish

```bash
pip install --upgrade build twine
rm -rf dist/ && python -m build && twine check dist/*

# TestPyPI first, then production:
twine upload --repository testpypi dist/*
twine upload dist/*
```

## 4. Git tag

```bash
git tag -a v0.1.0 -m "v0.1.0: initial ATAS harness (10 commands)"
git push --tags
```

## 5. Registry PR

Fork [`HKUDS/CLI-Anything`](https://github.com/HKUDS/CLI-Anything), add
`registry-entry.json` to `registry.json` under the `trading` category,
and open a PR.
