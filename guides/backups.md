# Backup Guide

Read this before building or changing a backup or a restore (rule 25).
It is for any project that keeps data nobody can make again.
The points come from one of our own products and some from a real miss there.

## Making a Backup
- **Another drive:** never only the drive that the data is on, since the copy would die with it.
- **Room first:** begin only when there is room for a copy as large as the last one. When it shares a drive with the live data, leave room for that data too, since a full disk stops the database.
- **A temporary name:** write to a name such as `.part` and rename it when it is done. A copy that was cut off then never passes for a good one.
- **One bad file:** a file that is locked or can't be read is left out, counted and named at the end. The rest is still copied. A full disk does stop it.
- **A drive that goes away:** look for the drive again after every file that fails and after every list of files. When it is gone, stop and say so. Otherwise the rest counts as damaged or as not there. Try it once with a spare drive and a throwaway database [TEST]: pull the drive out in the middle of a backup and of a restore.
- **A minimum number:** say how many copies always stay, also when they take too much room. Count days and not tries. Otherwise one day of failed tries pushes out the older days.
- **Key files:** they are not in the backup. A person keeps their copy apart from it by hand and Claude never opens them (rule 23). Write down which files these are and what is lost without them.

## Trying a Restore
A backup that nobody has restored is only a hope.
- **When:** before anyone relies on it, after each change to the database's structure or to the backup and at each audit (check 7 in `~/.claude/guides/audits.md`).
- **How:** restore into a throwaway database [TEST] and never over the Real data. Compare the number of rows and files with the original and open a few.
- **With one bad file:** damage one file and lock another. The restore leaves them out, names them and brings back the rest.
- **On another computer:** try the whole way back once, with only the backup, the key files and the written steps.
- **For real:** a restore over the Real data is [ACTUAL], so it needs its own yes (rule 20). Keep the data that was there beside it until someone has checked the result.
