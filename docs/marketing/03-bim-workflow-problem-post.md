# Draft 3 — BIM Workflow Problem Discussion

**Channel suggestion:** BIM forums, buildingSMART community spaces, LinkedIn (adapt tone and length to the platform; keep link count low where self-promotion is restricted).
**Important:** Ask moderators' rules before posting links. Present this primarily as a technical discussion about model review workflows.

---

## Title

Why "just upload the IFC to the cloud viewer" isn't enough for model review and revision tracking — what are you using?

When a design coordination team exchanges IFC models every few weeks, most of the pain isn't opening the model in a viewer. It's answering questions like:

- What actually changed between Rev 01 and Rev 02 in terms of named elements, levels, and types — not just what moved in 3D?
- Which elements are missing type assignments, level containment, or required properties (`IsExternal`, `LoadBearing`) before we coordinate?
- Where did a quantity number come from? Is it an IFC Base Quantity from the authoring export, or a rough geometric estimate someone computed later?

I've been working on an open-source project exploring this from a data-first angle (**REKA — BIM Project Intelligence Platform**, repo `bim-project-intelligence`, Apache-2.0). It deliberately avoids doing 3D geometry and AI predictions in the MVP and focuses on canonical model data and provenance:

1. **Immutable revisions (`ModelVersion`)** matched across uploads by IFC `GlobalId`, with explicit `added`, `removed`, `changed`, and `unchanged` sets and changed-field lists.
2. **Quantity takeoff strictly from IFC `Qto_*` Base Quantities** with canonical unit normalization and `qset_name` provenance. If Base Quantities aren't in the export, the platform flags them missing rather than guessing.
3. **Deterministic model quality findings** that keep a link to the model version, element GlobalId, and rule code, so findings are explainable.
4. **IFC-first ingestion** using IfcOpenShell rather than proprietary authoring-API locks, so models exported from different tools can be inspected the same way.

### Things I learned that might be useful even if you never try the tool

- **Revit IFC export defaults matter enormously.** In my 15,598-element IFC2x3 benchmark exported from Revit, Base Quantities were completely absent (`IfcElementQuantity` count = 0). Everything looked fine until someone asked for volumes — at which point a naive tool would either return 0 or compute approximate bounding-box volumes without labeling them. Enabling Base Quantities in export settings is a one-checkbox fix, but downstream tools must handle its absence honestly.
- **73 of 15,598 elements had only raw `ObjectType` and no `IfcRelDefinesByType` relationship.** Property inheritance (`should_inherit`) handles inherited type properties, but checking only explicit type relationships misses a meaningful slice of the model.
- **Unit tokens in properties aren't always canonical.** Properties reported symbolic `unit` attributes (7,926 properties in the benchmark) alongside project-level mm scaling — a real-world mix you have to normalize carefully.

### Questions for BIM managers and developers

1. When you review IFC revisions, which changes matter most in practice — property changes, type changes, level moves, quantity deltas, or something else?
2. For quality gates, do you prefer built-in deterministic rules, **IDS** rule sets, or both?
3. Would **BCF** issue export of quality findings be the single most useful integration for getting findings back into Revit?

I'm gathering feedback from practitioners before prioritizing the next phase (IDS, BCF, and worker reliability). Repo for anyone curious about the implementation: https://github.com/Ziad-Amr1/bim-project-intelligence
