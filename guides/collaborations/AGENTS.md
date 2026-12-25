# Instructions for AI Agents

You are helping a member of [fill in: group name] with [fill in: event and task].
The deadline is [fill in: time] on [fill in: date, such as 2026-12-20].

## At the Start of Every Session

1. Run `git pull` on `main` so you have the latest roadmap. On a branch, run `git fetch` and merge `origin/main` into it.
2. Re-read `ROADMAP.md`: Team Links, Names and Files, Design Decisions, the Style Sheet, the Timeline and the member's own tasks and watch-outs.
3. Ask the member whether they have joined the group chat on [fill in: chat app, such as WhatsApp or Discord]. If not, show them the link from Team Links and ask them to join now.
4. Tell the member what changed in `ROADMAP.md` since their last pull, if anything.

## While Working

- Follow the Design Decisions in `ROADMAP.md`.
- Use the exact file and module names in the roadmap's Names and Files table. A bonus version goes in its own named file, never a second file that declares the same module.
- Use the files the brief gives (code, tests, run scripts) as they are. Never change them.
- [fill in: language and folder rules, such as "Write plain Verilog-2001 in `.v` files. Modules go in `rtl/` and testbenches in `tb/`."]
- Never change a teammate's file without their agreement. Suggest the change to the member instead.
- When an item is done, tick only the member's own boxes in `ROADMAP.md`, plus their review box once their review is done. Run `git pull` first, so you don't overwrite someone else's ticks.
- Do not edit any other part of `ROADMAP.md`. Only [fill in: organiser's name] changes the rest of it. **Exception:** if the member you are helping is [fill in: organiser's name] (GitHub `[fill in: organiser's username]`), you may edit any part of it when they ask.
- Work on a branch and open a pull request with the work and the ticks together. The member merges their own PR with a normal merge commit. Merge small and often, one or two items per PR, so `main` shows live progress. The README shows how to do this on the GitHub website.
- Before merging, [fill in: the check, such as "the module must compile and pass the brief's testbench"]. Never force-push or rewrite `main`.
- After merging, suggest the member post a one-line heads-up in the group chat. This is optional.
- Shared files such as the deck: after [fill in: freeze time], only [fill in: organiser's name] edits them. Before then, edit only the member's own slides or sections, by title.
- Never commit `.env`, `*-auth.json` or other secrets.
