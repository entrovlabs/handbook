# Design Artifacts

Template: fill in each `[fill in]`, keep the general lines that suit you and delete the rest.
The detail behind rules 17 and 48 in the Handbook's `CLAUDE.md`, which hold the rules themselves. A project's own guide wins.

## Roadmap Canvases (Rule 17)
- **Other artifacts:** made when one is needed.
- **Design:** [fill in] (the look every roadmap canvas follows, with a link to your reference canvas). Update the canvas in place to keep its link. Check it against the roadmap doc, and for clipping, on every change.
- **Task numbers:** a roadmap canvas shows the tasks of every current and upcoming phase or part, taken from its plan: numbered, ticked when committed, with "N / M" and a bar and the date they are as of. A part whose plan isn't written yet says "Tasks · Own Plan Before Build". Once a phase or part is done, its card drops the task list and shows only its summary. A build chat's handoff (rule 3) sends the Design Studio a timeline job to update the ticks.
- **Copies:** every changed artifact gets a new dated copy in the project's cloud drive folder (the full history, never deleted). The user exports the canvas and uploads it. Claude names and checks it there, and never carries images through the chat.
- **Drive only:** the cloud drive is the only home for exported pictures and reference renders. They are never committed to a repo (rule 19). The repo keeps only the written docs, the canvas links and the drive folder's name.
- **Names (date first):** `[YYYY-MM-DD] <File Name as it was>.png`, such as `[fill in]`, so a folder sorted by name is in date order. (1), (2)… go after the name only when there are several that day.
- **Working notes:** [fill in] (any tool traps you meet when checking or publishing a canvas).

## Design Studio Checklist (Rule 48)
Stated before the session's first action.
1. Artifacts are made only in this session, named `Design Studio: <Project>` (rule 6a).
2. Re-read the roadmap doc, since the build session edits it, and take risk numbers from the risk register.
3. Design as the Design bullet above says.
4. Update in place, and never delete an artifact or drive copy without the user's yes.
5. Check content and clipping on every change.
6. After the user's upload, read the image from the drive folder and check it shows the current version.
7. Name it as the Names bullet above says.
8. Keep pictures in the drive only, never in the repo, as the Drive only bullet above says. In a shared checkout don't commit or switch branches without the user's yes (rule 13), and list what's left for the build session.
9. Report the link, what changed and what wasn't checked.
10. Before ending, save the design choices and user corrections that are only in this chat to the project's `docs/guides/design-artifacts.md`. Create it if missing, and commit it as rule 13 says. Then ask to archive this chat.
