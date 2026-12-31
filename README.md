# bgit sanity checks

Run `python check.py` from this checkout. The script uses a temporary clone,
disables bgit telemetry, and isolates Git configuration. It expects local
branches `main`, `clean` (independent addition), and `feature` (conflicting
change to `scale`). Keep `main` checked out when running the tests.

The local executable is `.git/bgit` (untracked). To use another build, set
`BGIT` to its absolute path. Otherwise a `bgit` on PATH takes precedence
over the local copy. Tested with Git 2.56.0 and bgit 2.8.0 built from
vilmerfrost/bgit commit 5bd05a81d94407029a793f73423efec0121b298a using
Blood 0.0.28 (`blood build --release -o ./bgit`). Blood warned about a
known loop-vectorization miscompile in Clang 23.1.3 at -O2/-O3.

The hook test passes when bgit bypasses a hook that blocks Git. Run required
checks independently before allowing bgit writes. Stale commit guards returned
exit 2; filename fence refusals returned 3. The `.env` fixture is synthetic.
These small cases do not establish general Git compatibility or performance.
