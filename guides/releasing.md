# Release Checklist

Read this before anything goes public or commercial (rule 62).
That covers an open source repo, a public build of a private one, an app, a site and a template that others install.
Work through every item before release day.
Each item gets an answer in the phase plan or "not needed, because ..." with the reason.
A gap becomes a task before release or a dated reminder in the roadmap's Later section if the user accepts it for now (rule 56).
Written on 2026-12-20, after the public Handbook first shipped with no uninstall and no way to stop updates.

## Getting In
- **Install:** every step from nothing to working is in the README. Test it on a clean machine or a new account, not only your own.
- **Requirements:** list what must already be installed or signed in. When one is missing, the product says so in plain words. It never fails silently.

## Staying Current
- **How updates arrive:** say whether users pull them, the product fetches them or a store pushes them.
- **How users learn of one:** the product tells them, since nobody checks by hand. List each way that check can fail, such as offline, signed out or a missing tool. Make each failure say so. Test each one.
- **Opting out:** say how someone keeps their version as it is. Also say how they rejoin later.
- **Breaking changes:** say how a change that needs the user to act is announced. Tag each release with a version number.

## Leaving
- **Uninstall:** anything that installs files or changes settings on someone's machine has one command or button that undoes exactly what the install did. It asks first, keeps the person's own settings and deletes nothing it can move instead (rule 67). Test it: install, add settings of your own, uninstall, then check yours are unchanged.
- **Deleting an account:** an app with accounts lets users delete their account and data themselves, from inside the app. Say what is kept, why and for how long, such as backups, logs and legal records. Test it like any other feature. Check the data is gone from every copy that you didn't name as kept: older backups, copies made by hand, exports, half-written files, other databases and the server. Say "deleted" only once each of them was opened and the data wasn't there.
- **Export:** users can take their data with them in a common format, such as CSV or JSON, before they leave.
- **Shutting down:** if we stop the product, say how users are told and how long they have to export.

## Their Data
- **What is collected:** list each kind of data, why it is needed and where it is stored.
- **Privacy notice:** before launch, check which privacy laws apply where the users are. Write the notice from that check. Never guess what a law says.
- **Secrets:** nothing secret is in the release (rules 19 and 23). A build from private sources runs its leak check before every publish.

## Checks That Already Exist
- **Licences and the name:** rule 62.
- **Packages:** rule 68.
- **Sign-in and ports:** rules 24, 21 and 27.
- **Equipment and money:** the Safety line at the top of the Handbook.
- **Threat model, incident plan and a clean computer:** the checks in `~/.claude/guides/audits.md` (rule 75).

## After Release
- **Support:** say where people report problems and who answers.
- **Republishing:** a fix in the private source reaches the public copy through a reminder in the roadmap's Later section with its trigger (rule 56).
