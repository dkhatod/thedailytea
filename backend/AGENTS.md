## Layering
- import-linter is the arbiter. Do not add an `ignore_imports` entry to pass the
  check. Move the code or change the design, and discuss the design first.
- Keep routes thin. Put logic in services and persistence in repositories.
- A change to a layer contract or a reserved seam is a `spec` doc trigger.
  Stop and follow the root file.

## Settings
For each backend setting, define and validate its default, then test both the
default and a non-default value. Apply the root configurability rule first.

## Typing and tests
- Test behavior at the consuming surface (the endpoint or the service), not only
  the helper. A helper's unit test cannot detect a missing integration.
- Prove scoping and immutability with tests, not by reading the code.
