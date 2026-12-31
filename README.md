# LiveContainer Unified Source

Merged AltStore-style source for LiveContainer.

Subscription URL:
`https://raw.githubusercontent.com/ericzqh-tech/livecontainer-source/main/source.json`

Included: iPadn, One, Kernarium/Andarium, CarWithin, Reloc, GestaltX and HGhubX.

The ryP0 repository is intentionally kept separate.

GitHub Actions polls the configured upstream GitHub Releases every 10 minutes and runs a full source build when a published release or its assets change. The poller tracks release IDs and asset fingerprints, so assets uploaded after a release is published are detected too. It uses the repository's `GITHUB_TOKEN` for authenticated API requests, retries transient failures, and checks only the nine configured release repositories (about 54 API requests per hour at the normal polling cadence), comfortably below GitHub's standard authenticated REST API limit. The hourly schedule has been replaced by this 10-minute check; manual runs and changes to the builder, poller, or workflow still trigger an immediate build. GitHub may delay scheduled runs during busy periods, so polling is best-effort rather than an exact publish-time guarantee. The builder validates source responses, preserves last-known-good records when an individual upstream is unavailable, and refuses to overwrite the source if every upstream fails. Output is written atomically after JSON validation. GitHub Releases are inspected for IPA assets; non-IPA assets such as `.tipa` are excluded.
