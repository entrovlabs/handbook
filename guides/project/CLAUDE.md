# [fill in: Project]: rules for this project

[fill in: one or two sentences on what the project is and who it is for.]

**These add to the Handbook:** the rule numbers match the Handbook's `CLAUDE.md`, so a number missing here is in that file. A rule here wins where they differ. Never renumber one. A rule only for this project goes here, under the Handbook number it adds to. A rule idea for every project goes to the Handbook's owner (rule 54).

**Direction:** [fill in: what the project is working towards now]. Status: the Now section of `docs/project/roadmap.md`.

**Safety:** until their safety rules are agreed in `docs/project/risks.md`, no code runs real pumps, motors, valves or other physical equipment. The same holds for code that doses or moves real money or goods, simulator included. [fill in: or "This project has no physical equipment or money."]

## Setup
53. **Setup:** [fill in: repo `<owner>/<repo>`, private or public], in `[fill in: folder]`.
    - Environment: [fill in: such as "own `.venv`, Python 3.13, always `.venv\Scripts\python.exe`"].
    - Worktree folders (rule 30): [fill in: the git-ignored folders a new worktree needs, such as "link `models/`, install `node_modules/` fresh", or "none"].
    - Database: [fill in: such as "container `<project>-db-1`, Docker Desktop must be running", or "none"].
    - Traps: [fill in: anything that has caught someone out, or "none yet"].

## Git and Docs
4. **Plans:** `docs/phases/phase-<N>-<topic>-plan.md`.
14. **Docs:** the roadmap is `docs/project/roadmap.md` and the risk register is `docs/project/risks.md`. Security and what stays open are in `docs/project/security.md` (rules 24 and 68). [fill in: as affected, `docs/project/licences.md` (rule 62) once it exists.]
43. **Fresh check:** [fill in: such as "`scripts/test_fresh.py`, with no PR or merge unless it passes", or "none yet"].

## Ports
21. **Ports:** [fill in: this project's own block, `xx6x` everyday, `xx7x` for a second copy and `xx9x` for Claude's checks, each bound to 127.0.0.1. Choose an `xx` the team settings don't list yet and have it added there].

## Security
18. **Google Drive:** [fill in: this project's Drive folder, or "none"].
19. **Never in git:** `.env` [fill in: and any key or auth files].
23. **Secrets:** [fill in: the secret files Claude must never read].
