# LiveContainer Unified Source

Merged AltStore-style source for LiveContainer.

Subscription URL:
`https://raw.githubusercontent.com/ericzqh-tech/livecontainer-source/main/source.json`

Included: iPadn, One, Kernarium/Andarium, CarWithin, Reloc, GestaltX and HGhubX.

The ryP0 repository is intentionally kept separate.

GitHub Actions checks upstream sources hourly and can also be run manually; changes to the builder or workflow trigger an immediate run. GitHub may delay scheduled runs during busy periods, so hourly scheduling is best-effort rather than an exact publish-time guarantee. The builder retries transient network failures, validates source responses, preserves last-known-good records when an individual upstream is unavailable, and refuses to overwrite the source if every upstream fails. Output is written atomically after JSON validation. GitHub Releases are inspected for IPA assets; non-IPA assets such as `.tipa` are excluded.
