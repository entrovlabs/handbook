# Design Artifacts

Template: fill in each `[fill in]`, keep the general lines that suit you and delete the rest.
The detail behind rules 17 and 48 in the Handbook's `CLAUDE.md`, which hold the rules themselves. A project's own guide wins.

## Roadmap Canvases (Rule 17)
- **Other artifacts:** made when one is needed.
- **Design:** [fill in] (the look every roadmap canvas follows, with a link to your reference canvas). Update the canvas in place to keep its link. Check it against the roadmap doc, and for clipping, on every change.
- **Task numbers:** a roadmap canvas shows the tasks of every current and upcoming phase or part, taken from its plan: numbered, ticked when committed, with "N / M" and a bar and the date they are as of. A part whose plan isn't written yet says "Tasks · Own Plan Before Build". Once a phase or part is done, its card drops the task list and shows only its summary. A build chat's handoff (rule 3) sends the Design Studio a timeline job to update the ticks.
- **Copies:** Design Studio draws the picture of every page it updates, looks at it and files it in the project's cloud drive folder without asking. The user never has to export one. Every change gets a new dated copy (the full history, never deleted). Claude copies the file into the drive's folder on the laptop and never carries images through the chat.
- **Drawing a picture:** [tools/draw_artifact.py](tools/draw_artifact.py), installed as `~/.claude/guides/tools/draw_artifact.py`, draws a board of a canvas or a plain page with Microsoft Edge:
    - **Save first:** the live version's own files, outside the repo: each board (`project/<Name>.dc.html`, often only `Main`) or a plain page's `index.html`. Then every picture in it. The connector's `read_file` with `paths` and `read_asset` save them where the script finds them. Only an SVG comes back as text, so save it yourself beside the page as `<id>.svg`.
    - **Then run, once per board:** `python "$HOME/.claude/guides/tools/draw_artifact.py" <page> <picture.png>`
    - **When it stops:** it draws nothing and says why, such as a picture that isn't saved, a font that didn't load, content that is larger than its board or a loop that only claude.ai can fill in. Fix the page and draw it again. So write a canvas out in full with its sizes in px and keep `{{holes}}` for its colours. Keep a plain page in one file.
    - **Look before filing:** does it show the current version, is nothing cut off and is the text in its own font? Look at a tall picture in parts.
- **Drive only:** the cloud drive is the only home for these pictures and for reference renders. They are never committed to a repo (rule 19). The repo keeps only the written docs, the canvas links and the drive folder's name.
- **Names (date first):** `[YYYY-MM-DD] <File Name as it was>.png`, such as `[fill in]`, so a folder sorted by name is in date order. The first picture of a new page takes the page's title. (1), (2)… go after the name only when there are several that day.
- **Working notes:** [fill in] (any tool traps you meet when checking or publishing a canvas).

## Design Studio Checklist (Rule 48)
Stated before the session's first action.
1. Artifacts are made only in this session, named `Design Studio: <Project>` (rule 6a).
2. Re-read the roadmap doc, since the build session edits it, and take risk numbers from the risk register.
3. Design as the Design bullet above says.
4. Update in place, and never delete an artifact or drive copy without the user's yes.
5. Check content and clipping on every change.
6. Draw the picture of each page you updated and look at it before it is filed, as the bullets above say.
7. Name it as the Names bullet above says and copy it into the drive folder without asking.
8. Keep pictures in the drive only, never in the repo, as the Drive only bullet above says. In a shared checkout don't commit or switch branches without the user's yes (rule 13), and list what's left for the build session.
9. Report the link, what changed and what wasn't checked.
10. Before ending, save the design choices and user corrections that are only in this chat to the project's `docs/guides/design-artifacts.md`. Create it if missing, and commit it as rule 13 says. Then ask to archive this chat.
