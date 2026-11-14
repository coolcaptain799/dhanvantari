# Batch 3 Windows SQLite handle fix

## Defect
The Batch 3 database tests used SQLite connection context managers as though they closed connections. Python's sqlite3 connection context manager commits or rolls back transactions but does not close the connection. On Windows, TemporaryDirectory cleanup therefore raised PermissionError [WinError 32].

## Correction
Updated `test_backend_batch3.py` to wrap all three test-owned SQLite connections with `contextlib.closing`, ensuring handles are closed before temporary-directory cleanup.

## Verification in the available build environment
- Targeted Batch 3 tests: 8 passed
- Full pytest: 721 passed, 26 subtests passed
- Full unittest: 712 tests OK

Note: The available build environment is not Windows. The correction addresses the Windows file-handle lifetime defect directly; the user should rerun the suites on Windows to confirm locally.
