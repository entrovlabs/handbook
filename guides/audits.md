# Audit Guide

Read this when an audit is due or the user asks for one (rule 75).
An audit looks for what is wrong and changes nothing. The user picks what gets fixed.
Written on 2026-12-27 from the first full round on one of our own products: a structured audit, an OWASP audit, a threat model, the fixes and a recheck.

## When One Is Due
Claude says when one of these has come. The user chooses the scope.

| When | What to Audit |
|---|---|
| Before anyone outside the team first uses it | Everything |
| Before it goes public or commercial | Everything not audited since it last changed and all of `~/.claude/guides/releasing.md` |
| After a phase that changes sign-in, saving, updates or payments | What the phase changed and every path through it |
| 6 months after the last audit, while people use it | What changed since, the old fixes and check 5 below |

When an audit ends, write the next date in the roadmap's Later section (rule 56).

## The Checks
Every project goes through the same 17. Most are not part of one audit: each has its own moment.
A check that is skipped gets a reason and a trigger to look again, in the roadmap. "No time" is not a reason.

### While Building

| # | Check | When | How | Done Looks Like | May Be Skipped |
|---|---|---|---|---|---|
| 1 | Tests | Before each commit | As rule 43 says | All pass. A failure is told | Only as rule 43 says |
| 2 | Security review | Before merging a change to sign-in, secrets, input, files, updates or payments | `/security-review` on the branch, then a reviewer who did not write it | Each high and medium finding is fixed or answered | The change touches none of these |
| 3 | Package scan | Before each release and each month, as rule 68 says | `pip-audit`, `npm audit` or osv.dev, on what really ships and on what our laptops run. Look up each flaw's CVE number on KEV (rule 68). These tools go by package name, so also ask which libraries are packed inside a package | Each known flaw is fixed in the time rule 68 gives or has a reason why it can't be reached. One that stays open has its own reminder (rule 56) | The project has no packages |
| 4 | Founder accounts | When the project gets its first repo or outside service, then every 6 months | List each account that can change or release the product. Check its second sign-in step, its recovery and who else can open it | No account has only a password and each can be recovered | Never |
| 5 | Repeat checks | Every 6 months while people use it | Run 4 (founder accounts) and 7 (clean computer) again. Check that the monthly package scan (3) was really done. Go through what stays open | Each has a new date | Nobody uses it yet |

### Before Anyone Outside Uses It

| # | Check | When | How | Done Looks Like | May Be Skipped |
|---|---|---|---|---|---|
| 6 | Structured audit | As the table above says | "Run a Structured Audit" below | A ranked report and the user's pick | Never |
| 7 | Clean computer | Before the first install and when the installer changes | Install, update, uninstall and restore a backup on a computer that never had it | Each was really done. The restored data was compared | Nothing is installed. A restore is still tried wherever data is kept |
| 8 | Threat model | Before the OWASP audit and when a new way in is added | One page: what we protect, where trust changes, who could attack, what stops them and what is left | Each defence was read in the code and says Built, Not Proven, Planned or Accepted | It has no users, no secrets and no network |
| 9 | OWASP audit | After the structured audit's fixes | The latest OWASP Top 10 and ASVS Levels 1 and 2. It gets its own plan | Every ASVS check has an answer: Pass, Fail, Not Applicable or Not Proven | It has no sign-in, no outside input and no personal data |
| 10 | Network and devices | Before it runs outside our laptops | List every open port, every address it calls and every device that can reach it | The list matches the project's port doc (rule 21) and nothing else answers | It runs only on our laptops |
| 11 | Privacy, licences and contracts | Before going public or holding someone's data | Rule 62 and `~/.claude/guides/releasing.md`. A lawyer reads any contract | The register is complete and the notice matches what is really collected | It holds no outside data and stays private |
| 12 | Real users and accessibility | Before launch and after a big redesign | Watch someone new use it without help. Try it by keyboard only, in large text and in both themes | Where they got stuck is written down and picked from | It has no screens |
| 13 | Model accuracy | Before a model's answers are shown and after each new model | Measure on data from the real setting (rule 28a) | The number, its data and its date are known. No screen claims more | It has no model |
| 14 | Incident plan | Before the first outside user | One page: who does what when a key leaks, data is lost or a release is bad. Then practise one case | The practice was done and its gaps are fixed | Never |

### Once People Depend on It

| # | Check | When | How | Done Looks Like | May Be Skipped |
|---|---|---|---|---|---|
| 15 | Long run | Before the first user who relies on it daily | Leave it running for at least a week with real load. Watch memory, disk, logs and connections | Nothing grows without a limit | It never runs for longer than a day |
| 16 | Penetration test | When it is open to the internet or a customer asks | An outside tester with a written scope and the owner's permission | Their findings are fixed and tested again by them | It can't be reached from outside. OWASP comes first |
| 17 | SOC 2 | When a customer asks for it | An outside auditor. It costs real money and months, so ask the user first | The auditor's report | No customer has asked |

## Run a Structured Audit

### 1. Agree the Scope First
Show the user this list before reading any code. Mark each part deep, light or skipped with a reason.
A scope made from memory once missed a whole app. It then grew twice and the findings had to be renumbered.

**Always:**
- Every app, page and route with who may use it. Internal tools count too.
- Bugs, data loss, slow spots and real load. Write down the load you assume. Risky code without a test is a finding too.
- The data's journey from import to processing to export and what goes wrong at each hand-over.
- **The database itself:** does each copy have the structure its files say? Does the stored data contradict itself? Is it still fast with a year of data? What only grows?
- What happens when something is cut short: power, connection, disk or a second click.
- Recovery with a restore really tried.
- **The written commands:** read each one in the README and the guides as somebody who pastes it. What would it do to real data?
- The last audit's findings: do the fixes still hold?

**Picked per audit:**
- Code, screens and packages that could go: unused, repeated or more than the job needs.
- Cosmetics on real screens, as "Run a Cosmetic Check" below says. Always picked before anyone outside first uses it and after a big redesign, unless it has no screens.
- Search and AI visibility (SEO, GEO and AEO). Always picked before a public website launches. Do the pages answer the questions people really ask, does each claim have a source and a date and does the structured data match the page? Two weeks after launch, check Search Console and ask a few AI tools what the company does.
- Two people at once.
- Time, time zones and wrong clocks.
- Results that claim more than was seen or measured. That covers AI answers and a green "all fine" while some part was never looked at.
- A first-time user.
- Accessibility.
- Temporary values still in the code.
- Finding a fault's cause from the logs.
- Running for weeks.
- Tests and docs that no longer match the code.
- **Our own promises:** read the pitch, the preview, the proposal and the website beside the code. Which sentence is no longer true, which finding can an outsider meet today and can we measure what we promised?

### 2. Plan the Chats
- **One audit per chat:** a main audit filled one chat. Cosmetics and OWASP each need their own.
- **The order:** structured audit, its fixes, threat model, OWASP audit, its fixes, recheck.
- **OWASP:** gets a spec and a plan first. The threat model tells it where to look hardest. Use a chat that has not seen earlier security findings and compare the lists afterwards.
- **A second audit:** offer one when a full audit matters most, such as before the first outside user. A fresh chat that built none of the code does the same audit again and saves its own findings before it opens the first report. Then it says which of the first findings hold, what each audit missed and what the first got wrong. New findings go on from the first report's last number. Our first one found 17 more after a report of 20 and 4 of them were Must Fix.

### 3. Look and Change Nothing
- **Read only:** no fix, however small. Note the commit the audit ran on.
- **Throwaway data:** made-up people, random keys and a database of its own (rules 20 and 33). Never open real data, key files or `.env`.
- **Follow whole paths:** from the screen to the database and back. Press the buttons and read the network list, since a list of routes made from the code misses some.
- **Try it:** running the real program in a temporary folder settles in a minute what its documentation can't.
- **Random runs:** for anything with many steps or states let a small script play hundreds of made-up histories through the real code. It checks what must always hold: nothing lost, nothing doubled and nothing under another name. Before a rewrite replaces the old code, compare both on the same made-up data.
- **Unused code:** search for each name in the whole repo first. Names built while the program runs give false hits.
- **Shortcut notes:** a `shortcut:` comment in the code names a known limit. It is a finding only once that limit is reached.
- **Big folders:** leave data and model folders out of searches.
- **The laptop:** check free memory and disk before a big test suite. With other large programs open, run the suite in one part. Running out of memory fails tests for a false reason.

### 4. Write the Report
It goes in `docs/project/audit-<date>.md`, such as `audit-2026-11-02.md`, and stays as written. Status goes in the roadmap.

- **At most 20 ranked findings:** Must Fix, Should Fix and Nice to Have. Smaller points go in a short list.
- **Numbers never change** once the user has seen them.
- **Each finding has:** what this is, the problem as a real case, its place as `file:line`, the fix, what happens if we skip it and how sure Claude is.
- **How sure:** Run (seen happening), Run with a Stand-in (one part was faked) or Read (from the code only).
- **A second look:** open the code of every finding again and run the serious ones from a clean start. Some fall away.
- **Try a suggested fix** before it goes in the report or mark it "not tried".
- **Look for an older decision** in git and the old plans before suggesting a change. One audit suggested two things the user had already decided the other way.
- **Also list** what was checked and sound and how sure you are of each. A second audit found holes in two things that the first had called sound. Then list what was not checked and why.

## Run a Cosmetic Check
Part of check 6, in a chat of its own. Our first one found 22 cosmetic findings and 3 real screen bugs that the main audit had missed.

- **Set up:** real screens on throwaway data, as in "Look and Change Nothing" above.
- **Try:** every page and dialog at 1024, 1280, 1440, 1500 (UI 23) and 1920 px wide, in light and dark. Add phone width where people use it on a phone. Fill them with no data, normal data and very full data. Sweep all widths too, every 4 px on phones and every 20 px above, since faults sit between the usual sizes. Repeat it on a phone zoomed to 240 px and with text at 150% and 200%.
- **Look for:** things that overlap, get cut off or don't line up. Also small text, small touch areas, weak contrast and two names or date formats for the same thing.
- **Compare with** the project's UI rules and name the rule each finding breaks.
- **Report:** real bugs (S1, S2) apart from cosmetic findings (C1, C2). Each has its screen, width, theme and place in the code. Then list what was not seen.
- **After the fixes:** look at the same screens again. Add a test where one can hold the fix, such as the smallest text size.

## After the Audit
1. **The user picks.** Nothing is fixed before that. Say which ones must come before the next release or install.
2. **Plan the fixes.** Group them by cause, since one change can close several. Each fix starts with a test that fails.
3. **Review each risky fix** as hard as the finding. A fix can bring its own hole.
4. **Recheck in one new chat** that built none of the fixes. It tries every finding again and one step to the side of it. It starts with code that was changed because of a review, since nobody has reviewed that code yet. Our first recheck found four new holes in fixes that a reviewer had passed. When a part keeps bringing new findings, go on until a random run finds none. First check that the run finds the known faults in the old code. In one of ours 76 of 314 histories went wrong before the last fixes and none of 431 after.
5. **What the recheck fixes** gets a reviewer of its own.
6. **Keep one list of what stays open,** in the project's security doc (What Stays Open in its template) or roadmap. Each line has why, who accepted it, the date and when to look again. Ask about accepted risks once more after the fixes, since many turn out to be easy by then.
7. **Write down the lessons** in the fixes plan: which findings were wrong, which fixes changed and what the audit missed. One that fits every project comes here by PR (rule 54).

## Questions to Ask
Each one comes from a real miss.

### About the Code
- **What can the attacker choose?** A limit per name is no limit when anyone can make up names. Count by something they can't choose.
- **What can grow and who can make it grow?** Rows, files, memory, connections and messages. Think of a whole week and not only one request.
- **What if it goes silent or finds nothing?** A check that can stop running needs an alarm for its silence, not only for a bad answer. A folder that can't be read, a drive that is gone and a check that ran on nothing all look like a clean result. So let each one say how much it looked at.
- **What if many come at once?** Test every limit with requests side by side. A record that is read, acted on and only then saved lets them all through.
- **What can change between the check and the use?** A file, a session or a program behind a port.
- **What does the folder it runs in bring along?** Windows starts a program lying in the current folder before the real one. Git starts programs that the folder's own git settings name.
- **What if the second half fails?** Make it fail in a test. Reading doesn't show which steps save by themselves.
- **What if it hangs and doesn't fail?** Test with a server that sends one byte at a time, a database that never answers and a drive that stalls. One that refuses at once shows nothing. Then run a made-up job as large as the largest real one from start to end, since a time limit can cut it off for good.
- **What if the clock is wrong?** Ask it of every date that a check trusts.
- **Who proves they sent this?** Holding a key is not the same as being the customer.
- **What can a thief open and what can they pretend?** Ask both for every key.
- **Can a false alarm hide a real one?** First ask who may raise it at all.
- **Who can write where a stronger account writes?** Not only who can read.
- **What does an error say?** A log of errors can leak what the log of changes keeps out.
- **Does the test data match the real case?** Use the customer's own kind of data. A check set up for one kind held the data of another, so nobody saw a Must Fix.
- **Is the past shown as it was saved?** A record that is worked out again with today's settings changes although nobody touched it.
- **Can one bad file stop a whole backup or restore?** Lock one file and damage another, then try both (`~/.claude/guides/backups.md`).
- **Do two programs that share a rule also share its memory?** Ask of each lock, switch and used code where the other program reads it.
- **What does each route do with odd input, in the address too?** One test that sends every odd value to every route found faults that reading had missed.

### About Each Fix
- **Does it reach people who already have the product,** or only a new install?
- **Where else is the same cause?** A finding names one folder or route. Look for all of them.
- **Which older promise could it break?** Keep a test for each.
- **What else did the removed step do?** It may also have written the log.
- **Does it work on every system** the finding names?
- **Do backup, restore, update and uninstall still work?**
- **Is the stand-in as strict as the real service?** Read the service's limits page and build them in.
- **Do the two halves work joined?** Each can be right alone.
- **Has anyone looked at what the person sees?** Press the button and scan the code.
- **If it now stops when it fails, how do people get out?** The way out can't depend on the thing that broke.
- **Would a test notice if it broke?** Break the safety lines one at a time and see.
- **Can we stop it at the root?** The user's plain questions twice led to a better fix than the one offered.
