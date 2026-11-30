# Model tiers on this machine

`project-setup` copies this file into a project as `.claude/model-tiers.local.md` and adds
that path to `.gitignore`, so each machine keeps its own copy and none is committed. Skill
`orchestrate` reads the project's copy before every spawn and passes the value for the
spawn's tier as the model.

- Edit the project's copy to change models for that project on this machine. Edit this
  template to change what new projects get.
- Values are Claude Code model aliases: one lowercase word. An alias moves to the newer
  model of its family by itself, so this file rarely needs editing. A full model id is not
  passed.
- Delete a line, or the whole file, to run that tier on the session's model.
- A tier is never raised automatically. The human raises a builder's tier after a task
  strikes out, or the plan is amended.

light: haiku
standard: sonnet
deep: opus
