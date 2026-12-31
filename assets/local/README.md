# Operator-curated assets

Drop images here with a `.license.yaml` sidecar per file:

```yaml
# stacks.jpg.license.yaml
license: operator-owned        # must be in theme.assets.allowed_licenses
attribution: "Photo: Your Name"
sourceUrl: ""
retrievedAt: "2026-08-31"
```

`asset_fetch` refuses any asset without complete provenance (DEF-0004), and
attribution must reach `publish.json`'s description before an upload is allowed.

The images currently under `render/public/photos/` are generated placeholders
for the visual prototype, not licensed photographs. Replace them before publishing.
