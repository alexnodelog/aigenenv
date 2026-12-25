# Model tiers on this PC

`.aigenenv/model-tiers.local.md` is this PC's own copy and is not committed. Copilot takes a subagent's
model from its definition file, so `set_up_project.py` writes one definition per role and tier that has a
line here (`builder-light`, `builder-standard`, …). After changing this file, run it again.

- A line is `<tier>: <model>`, with `light`, `standard` or `deep` as the tier and the model name shown by `/model`.
- No line for a tier: it runs on the session's model. The table starts empty, because the models an
  account may use differ.
- A tier is never raised automatically. The human raises a builder's tier after a task strikes out, or
  the plan is amended.
