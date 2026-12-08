Conventions for Python files and `pyproject.toml`.

## Scope and dependencies
- **Python used as repo tooling is stdlib-only.** No install step means hooks and CI run it anywhere `python3` exists; reach for it for regex-over-text work, bash for glue.
- **Tooling scripts live in `tool/`, with a module docstring stating purpose and usage.**
- **Declare the minimum supported version (`requires-python` or a stated floor) and write to it.** Hook helpers target a conservative floor such as 3.9, so no `match`, no `X | Y` annotations at runtime without `from __future__ import annotations`.
- **Application packages declare dependencies in `pyproject.toml` with a committed lock.** Dev-only dependencies sit in a separate group.
- **Every added third-party dependency is justified against the standard library.** Prefer a small hand-written helper to a heavy package for one function.

## Code
- **Annotate public functions and run a type checker in CI where the project is more than scripts.** Closed sets are `Literal` or `Enum`, not bare strings.
- **Use `pathlib.Path`, not string paths.** Open text files with an explicit `encoding="utf-8"`.
- **Run subprocesses with an argument list, `check=True` and a timeout; never `shell=True` with interpolated input.** Failures then raise rather than pass silently.
- **Catch specific exceptions only; no bare `except:`.** An error handler that swallows hides the failing check.
- **Scripts expose `main()` behind `if __name__ == "__main__":`, return an exit code, and write diagnostics to stderr.** That keeps them importable and testable.
- **Never trust a library's defaults for behaviour a script depends on.** Probe it in a fresh interpreter and pin it with a test.

## Formatting and lint
- **Ruff formats and lints (check-only in hooks and CI); line width 100, Ruff's default double quotes, 4-space indent.** Settings live in `pyproject.toml`.
- **Generated files are excluded from format and lint and are never hand-edited.**

## Testing
- **Helper scripts are tested with stdlib `unittest` in isolated mode: `python3 -I -m unittest discover -s <dir> -p 'test_*.py'`.** `-I` ignores the working directory and user site, so a stray `json.py` cannot shadow the standard library.
- **A test must be able to fail: remove the guarded behaviour once and watch it go red.** No mock frameworks; use real temporary directories (`tempfile`) and real files.
- **Do not test the language or the standard library.** Test the decision the script makes.
- **Heavy or tool-dependent tests skip with a message naming the missing tool, and always run in CI.**

## Safety
- **Parse untrusted input with the safe loader (`yaml.safe_load`, `json`), never `pickle` or `eval`.** Paths read from untrusted data are checked against an allowed root.
- **Secrets come from the environment or a secret store, never from source.** The secret scanner in hooks and CI enforces it.
