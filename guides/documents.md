# Document Style

Template: fill in each `[fill in]` with your own look, keep the general lines that suit you and delete the rest.
The look for proposals, budgets, Q&As and similar documents made for anyone in your company, in any project. Read it before making or changing one (rule 58). Ask before departing from it. It lives in the Handbook repo (`guides/documents.md`) and changes there by PR, then `install.py` copies it here. Emails have their own guide: `~/.claude/guides/emails.md`.
A project's own details live in its `CLAUDE.md` and roadmap: its readers' short forms, its model files, its folders and its status wording.

## Files and Copies
- **File names:** [fill in] (for example `[Company] <Document> for <Organisation> [DD-MM-YYYY].docx`, with `.xlsx` for a budget). Private ones add "(Private)". Other files follow rule 57.
- **Short forms:** an organisation's own short form when it has one. The project's `CLAUDE.md` lists those it uses.
- **One copy:** [fill in] (for example: proposals, Q&As and budgets keep a single current copy, updated in place. Replaced copies go to the Recycle Bin, never a permanent delete, rule 67).
- **Sent copies:** a copy already sent stays exactly as sent, Word and PDF. Changes go into the unsent copies only.
- **Shared by link:** a file shared as a cloud drive link is updated in place. Overwrite the same file and rename that same file when its name changes. Never delete it and upload a new one, so the link and its version history keep working.
- **Folders:** [fill in] (for example: proposals sit in a `proposals` folder beside the budget). Folder names follow rule 57.
- **Budgets:** [fill in] (for example: an `.xlsx` with every total as a formula referring to the inputs, never a typed result).
- **Word open:** never write to a file Word has open. Check for its `~$` lock file first.
- **Hidden properties:** every document and spreadsheet made or changed for the user is saved without personal properties: no author, last modified by, title, subject, keywords, description, category, company or manager, and no custom properties. Dates and the save counter stay. A copy already sent is left as sent. Word puts "Last modified by" back whenever the user saves, so clear it again before sending.

## Page and Type
- **Page:** [fill in] (for example A4, 1 inch margins).
- **Type:** [fill in] (for example Times New Roman throughout, body 11 pt, line spacing 1.15, 8 pt after paragraphs, left aligned).

## Cover Page
[fill in] (for example: every document has one, on a page of its own, as one bordered table with the logo, the title, then Purpose, Document Type, Prepared For, Recipient, Date and Version).
- **Signature blocks:** names, roles, emails and LinkedIn come from `~/.claude/team.md`, whoever is writing the document (rule 59). Unknown details are placeholders in square brackets, never guessed.
- **Logo:** your logo: `[brand/your-logo.png]`, added to `COPIED` in `install.py`.

## Body
- **Headings:** [fill in] (for example 16 pt bold, numbered by Word's own list, never typed numbers).
- **Tables:** [fill in] (for example full width, thin borders, header row bold and repeating, Title Case in the header row per rule 40).
- **Lists:** [fill in] (for example a bold lead-in and a colon, then the sentence, in real Word bullets).
- **No hanging tables:** a table never starts at the foot of a page with only its header. Blank lines are never used to push one.
- **Scientific names:** in italics (rule 40).
- **Sources:** every figure and claim is linked to its source.
- **Money figures:** never round. Show every amount in full, to the cent, in documents, decks, forms and emails. The rows add up exactly to the total. Sent copies stay as sent.
- **Wording:** no joining commas (rule 66). No semicolons (rule 64). [fill in your spelling, such as British or American].

## Checks
- **See it before the user does:** check every document, deck or spreadsheet made or changed, and say what the check showed. Work on a copy: the check changes nothing in the user's file. Where each tool is installed is in the person's own `~/.claude/CLAUDE.md`. If one is missing, say so.
    - **With Microsoft Office:** where it is installed, check in the app the readers will use (Word, PowerPoint or Excel), since LibreOffice draws some fonts at different widths. A title that fits on one line there can wrap in Office. Open the copy hidden and close the app when done. Opening a desktop app still needs the user's OK (rule 28).
    - **Without Office:** LibreOffice (`soffice --headless`) recalculates a spreadsheet's formulas and reports errors. It also converts a file to PDF. Poppler's `pdftoppm` turns PDF pages into pictures to look at. Say that fonts may differ in Office.
    - **How, in PowerShell:** drive the app through COM from a `.ps1` run in its own process.
        - PowerPoint: `New-Object -ComObject PowerPoint.Application`, then `$pres = $app.Presentations.Open($copy, -1, -1, 0)` (read only, untitled, no window) and `$pres.Slides.Item($n).Export($png, 'PNG', 1920, 1080)`.
        - Word: `$app.Documents.Open($copy)`, then `$doc.ExportAsFixedFormat($pdf, 17)` and `pdftoppm` for pictures.
        - Excel: `$app.Workbooks.Open($copy)`, then `$app.Calculate()`, look for error cells and `$book.ExportAsFixedFormat(0, $pdf)`.
        - Traps: a `.ps1` with non-ASCII text needs UTF-8 with a byte-order mark in Windows PowerShell 5.1. Collections need `.Item(n)`, not `[n]`. Font sizes need a `[single]` cast. `Quit()` alone may leave the app running. Release the COM objects (`[Runtime.InteropServices.Marshal]::ReleaseComObject`) and stop only the process the check started, by its ID, never every copy of the app.
- **Corrections carry over:** when the user corrects how a document describes itself, check the cover, summary, headings and requests for the same slip in that reply.
- **Full review:** when asked, read one copy from cover to appendix, then check every other copy against it for each reader.
