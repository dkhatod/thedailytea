# ADR-0144: A source can name the story destination

Status: Draft

## Context

A feed may contain a headline and coverage summary but not the article itself. Body presence is not proof that the article is in the paper: Google News supplies a synthetic body to compose its coverage. Opening that summary in the reader instead of the source's story breaks the reader's expectation. A source-name or URL-host rule would require an engine change for each new feed.

## Decision

An item payload may state `open_at: "source"` when its URL is the place to read the story. The edition entry carries this small fact to the reader. Preview reads it from the payload it already has; a curated edition projects the scalar from the immutable item version without loading article bodies. A missing or unrecognised declaration uses the reader. Video and audio retain their existing platform destination. A source destination requires a valid HTTP or HTTPS URL; otherwise the reader remains in the paper.

Google News declares the source destination because its body is a coverage summary, not the article. Any other source can make the same declaration without adding a source-specific reader branch. This is a destination fact, not a new preference or a composition decision. The stable content hash includes the fact: a source refresh that adds, changes or removes it appends a new item version.

## Consequences

The declaration travels with each immutable item version. A source refresh must create versions with the new declaration before a newly composed edition can use it. Old development editions and item versions are not migrated. The reader retains the existing common open action for headline, keyboard and other surfaces. A broken or missing URL does not open a new tab.

## Evidence required

The source test proves the declaration on a real feed fixture. Edition tests cover preview and curated projection, absent and invalid declarations. A second source uses the same fact without source-specific reader code. Reader tests cover source, reader, media and invalid URLs. A new version must be ingested and a new edition opened in the real reader before claiming the complete Google News path is proved.
