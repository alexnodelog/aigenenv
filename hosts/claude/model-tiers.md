# Model tiers on this PC

`.aigenenv/model-tiers.local.md` is this PC's own copy and is not committed. Skill `orchestrate` reads it
before every spawn and passes the value for the spawn's tier as the model.

- Values are Claude Code model aliases: one lowercase word. An alias moves to the newer model of its
  family by itself. A full model id is not passed.
- Delete a line to run that tier on the session's model.
- A tier is never raised automatically. The human raises a builder's tier after a task strikes out, or
  the plan is amended.

light: haiku
standard: sonnet
deep: opus
