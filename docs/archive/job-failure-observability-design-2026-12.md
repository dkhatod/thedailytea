# Job failure observability

## Intent

Make failed paper jobs discoverable and diagnosable without putting secrets or item content in logs. Operators can inspect structured logs. A later interface can show a reader their own recent failures.

## Agreed scope

- Emit structured, correlated worker events for paper jobs, including job ID, job kind, stage, outcome and duration where available. Keep standard output as the log destination.
- For unexpected failures, record a safe exception type and stack locations. Do not record exception messages, source lines, local variables, SQL parameters, article content, credentials or private URLs. Diagnostics are for operators; they are not part of the reader API.
- Provide a bounded, authenticated, user-scoped API for recent failed paper jobs, including scheduled jobs. Return stable error codes and enough safe context to associate a failure with its paper. Never expose other users' jobs.
- Retain the existing single-job status endpoint and onboarding retry behavior. Add tests at the logging, worker and API boundaries, including malicious exception messages and formatted logging arguments, and cross-account isolation.
- Document the available evidence and how an operator can investigate. The new logs help with future failures; they cannot reconstruct exception details omitted from old logs.

## Safety and limits

A full traceback can contain sensitive values even if only an operator can read it. Do not emit raw exception messages or source lines. Treat log arguments and third-party messages as untrusted; pattern redaction alone cannot prove arbitrary text contains no private content. The implementation must avoid logging unsafe content rather than rely on redaction. Preserve existing stable client-facing error codes unless a reviewed, safe code adds useful detail.

An error log is not a notification. External alerting, log retention infrastructure, acknowledgement workflows, failure-notice UI, and a general retry-management system are outside this scope. The separate onboarding navbar change comes after the compose investigation.

## Acceptance

A worker failure produces a useful, correlated diagnostic without secrets or item content. An authenticated user can retrieve a bounded list of only their own recent failed paper jobs. Tests demonstrate both properties. A real compose failure is then investigated using safe evidence; the outcome is reported without assuming the earlier failures have the same cause.
