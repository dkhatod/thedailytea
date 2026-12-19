# STATE — lane/ci-land-78-reds-1

- Started from origin/land/final5 = 746ebe584 (land-78). Fix CI-only reds:
  1. verify-changed selected `make tests` inner TIMEOUT 600 vs owner-tests step cap 1200.
  2. Four land-suite CI failures: picture_slice cheap pass, land_precheck seven stages, static_changed nearer merge base, static_changed no claim far base.
- Next command: build CI-like fresh clone and reproduce the 4 nodeids with tracebacks.
- Last thing that worked: read brief + HEAD.md, recon of verify_changed/land_check/Makefile/tests.
- Open question: root cause of CI parity failures (suspect git default branch / shallow refs / env).
