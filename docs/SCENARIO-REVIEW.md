# Scenario review and source provenance

Blinky keeps scenarios created from the Knowledge Library linked to their originating document and chunk.

Before a scenario with origin `knowledge` or `ai_generated` can be marked ready or used in a simulation, the API verifies that:

- Both source document and source chunk identifiers are present.
- The referenced chunk still exists.
- The chunk belongs to the referenced document.
- The document still exists and has completed extraction.

If the source has been removed, replaced, or is no longer available, Blinky blocks the ready transition and run creation. Review the scenario against current knowledge or recreate it from a valid source. This prevents a previously generated scenario from silently becoming an unsupported test after its source is deleted.

Manually authored scenarios and curated security-library scenarios do not require a knowledge-source link. All scenarios still require an explicit review and `ready` status before they can be queued.

These checks validate source linkage and processing state, not whether the source itself is accurate, current, or complete. Human review remains necessary.
