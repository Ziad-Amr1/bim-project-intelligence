# Community & Marketing Drafts (Not Posted)

These drafts are provided for the project owner to review, personalize, and publish manually.

## Before posting anywhere

- **Check each community's self-promotion rules.** Subreddits such as r/bim, r/Revit, r/ifc, or buildingSMART forums often restrict promotional links or require specific flairs/days. Read and follow them; do not cross-post the same link to many subreddits on the same day.
- **Disclose affiliation.** Always state that you are the creator/maintainer of the project.
- **Do not exaggerate maturity.** REKA is a pre-release MVP (`0.2.x-alpha`), runs without authentication by default, and uses a codename. Overselling it to a technical BIM audience will backfire — lead with the engineering and be explicit about limitations.
- **Use real numbers only.** Benchmarks cited in these drafts come from measured runs (15,598 elements from a 115 MB IFC2x3 file: ~17.1 s isolated parse, ~834 MB peak working set). Do not round these into marketing superlatives.
- **Attach verified release links.** Replace `<RELEASE_URL>` with the actual GitHub Release URL once the owner publishes the draft pre-release, and include the real SHA-256 checksum from the release assets.

## Draft files

1. [01-project-introduction.md](./01-project-introduction.md) — General open-source introduction (GitHub Discussions, dev.to / personal blog).
2. [02-technical-architecture-deep-dive.md](./02-technical-architecture-deep-dive.md) — Engineering deep dive on Clean Architecture, IFC ingestion, idempotency, and storage hardening.
3. [03-bim-workflow-problem-post.md](./03-bim-workflow-problem-post.md) — BIM practitioner-focused problem discussion (tailor to forum format; minimize link count).
4. [04-contributor-invitation.md](./04-contributor-invitation.md) — Specific areas where external contributors can help.
5. [05-pre-release-testing-announcement.md](./05-pre-release-testing-announcement.md) — Short release announcement template with checksum block.
