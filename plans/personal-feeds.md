# Personal feeds

1. Move the four scheduled sources into a feed registry with an identity transform by default.
   Keep feedparser, the existing selector, sanitized templates and Resend. Preserve all
   schedules, archive cutoffs, guard variables, idempotency keys and existing state in place.
   Exercise each source without credentials and test acceptance before persistence.
2. Layer optional GitHub Models summaries on selected official HN stories only.
   A third-party digest would change selection. Keep original links, order and comments,
   label unavailable summaries, and never require a model for delivery or tests.
   Verify limits, network isolation, failure paths and an unsent full batch before enabling.
