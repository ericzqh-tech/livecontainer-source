# LiveContainer Unified Source

Merged AltStore-style source for LiveContainer.

Subscription URL:
`https://raw.githubusercontent.com/ericzqh-tech/livecontainer-source/main/source.json`

Included: iPadn, One, Kernarium/Andarium, CarWithin, Reloc, GestaltX and HGhubX.

The ryP0 repository is intentionally kept separate.

GitHub Actions rebuilds `source.json` every six hours and can also be run manually from the Actions tab. The builder imports native AltStore source JSON, collects IPA assets from GitHub Releases, inspects each latest IPA for its bundle identifier, retains release history and filters out non-IPA assets.
