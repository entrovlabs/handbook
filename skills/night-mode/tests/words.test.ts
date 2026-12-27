import { expect, test } from 'claude-code/testing'

import { AGAIN, allowed, CARD, clock, day, draftIn, endText, GONE, isRunning, LATE, nameOf, nextAt, nightText, noText, pressed, SAID, timeIn, zone } from '../hooks/words'

const at = (...parts: [number, number, number, number, number]) => new Date(...parts).getTime()
const EVENING = at(2026, 11, 27, 23, 5)
const ONE = at(2026, 11, 28, 13, 0)
const ALL = { commit: true, push: true, next: true }
const NONE = { commit: false, push: false, next: false }

test('a time is read, anything else is not', () => {
  expect(['13:00', '9:05', ' 07:30 ', '0:00', '23:59'].map(timeIn)).toEqual(['13:00', '09:05', '07:30', '00:00', '23:59'])
  expect(['', '13', '1300', '13.00', '24:00', '12:60', '13:00 tomorrow', 'off'].map(timeIn)).toEqual(Array(8).fill(null))
})

test('the end is the next moment the clock shows that time', () => {
  expect(nextAt('13:00', EVENING)).toBe(ONE)
  expect(nextAt('23:30', EVENING)).toBe(at(2026, 11, 27, 23, 30))
  expect(nextAt('23:05', EVENING)).toBe(at(2026, 11, 28, 23, 5))
  expect(nextAt('06:00', at(2026, 11, 31, 22, 0))).toBe(at(2027, 0, 1, 6, 0))
})

test('dates look as the team settings say', () => {
  expect(`${day(ONE)}, ${clock(ONE)}`).toBe('Monday, 28-12-2026, 13:00')
  expect(zone(ONE)).toMatch(/^GMT[+-]\d{1,2}(:\d\d)?$/)
})

test('a night runs until its end and never longer than a day', () => {
  const night = { until: ONE, may: ALL, step: 'sent' } as const
  expect([EVENING, ONE - 1, ONE, ONE + 1].map(now => isRunning(night, now))).toEqual([true, true, false, false])
  expect(isRunning({ ...night, until: at(2027, 5, 1, 13, 0) }, EVENING)).toBe(false)
  expect([null, undefined].map(none => isRunning(none, EVENING))).toEqual([false, false])
  // whatever else stands where a night should be, such as from a changed file
  const odd = ['x', 7, true, [], { until: ONE }, { until: 'soon', may: ALL }, { until: NaN, may: ALL }, { until: Infinity, may: ALL }, { until: null, may: ALL }, { may: ALL }]
  expect(odd.filter(value => isRunning(value as never, EVENING))).toEqual([])
})

test('a night without an end runs on', () => {
  expect([EVENING, at(2028, 0, 1, 0, 0)].map(now => isRunning({ until: null, since: EVENING, may: ALL, step: 'sent' }, now))).toEqual([true, true])
})

test('push and commit switch together, next chats by themselves', () => {
  expect(pressed(NONE, 'push')).toEqual({ commit: true, push: true, next: false })
  expect(pressed(ALL, 'commit')).toEqual({ commit: false, push: false, next: true })
  expect(pressed(ALL, 'push')).toEqual({ commit: true, push: false, next: true })
  expect(pressed(ALL, 'next')).toEqual({ commit: true, push: true, next: false })
  expect([ALL, NONE].map(allowed)).toEqual(['Commit, Push and PR, Next Chats', 'No Commits or New Chats'])
})

test('the night text is the one the owner approved', () => {
  expect(nightText({ until: ONE, may: ALL })).toBe(
    `Night mode is on until Monday, 28-12-2026, 13:00 (${zone(ONE)}). Until then I approve committing, pushing this phase's branch and opening its PR, after the full test suite and any fresh-copy test pass. Start the next chats yourself without a card until this phase is complete and pass on this text with the same end and limits. Don't merge unless I already approved that merge in this chat. Work through the remaining agreed tasks of this phase without asking me questions. Pick the safest option for small choices and write it down. If you're blocked, skip to the next independent task. Every permission question gets a no until the end. Leave that step undone, don't get it done another way and write it on the morning list. Never force-push, delete anything or touch [ACTUAL] data. Stop shipping if there is a failing test, a merge conflict or an unexpected change. When the end passes, this approval ends. Leave me a summary at the end.`,
  )
})

test('without an end the text says what ends it: Stop, or the phase', () => {
  const [timed, open] = [ONE, null].map(until => nightText({ until, may: ALL }))
  expect(open).toBe(
    timed!.replace(`until Monday, 28-12-2026, 13:00 (${zone(ONE)}).`, 'until I stop it.').replace('When the end passes, this approval ends.', 'When I stop it or this phase is complete, this approval ends.'),
  )
  expect(open).toMatch(/^Night mode is on until I stop it\. Until then I approve committing.+When I stop it or this phase is complete, this approval ends\. Leave me a summary at the end\.$/)
})

test('a switch that is off approves nothing', () => {
  const none = nightText({ until: ONE, may: NONE })
  expect(none).toContain("Don't commit, push or open a PR. Don't start other chats.")
  expect(none).not.toContain('I approve')
  const commit = nightText({ until: ONE, may: { ...NONE, commit: true } })
  expect(commit).toContain("I approve committing, after the full test suite passes. Don't push or open a PR.")
})

test('a draft in the box stays whole, only the night text goes', () => {
  const text = nightText({ until: ONE, may: ALL })
  expect(draftIn('fix the header first', text)).toBe('fix the header first')
  expect(draftIn(`fix the header first\n\n${text}`, text)).toBe('fix the header first')
  expect(draftIn(`${text} And check the links.`, text)).toBe('And check the links.')
  expect([text, '', '  '].map(box => draftIn(box, text))).toEqual(['', '', ''])
  const named = 'It said "Night mode is on until Monday" all night. Leave me a summary at the end. Then go on.'
  expect(draftIn(named, text)).toBe(named)
})

test('what Claude reads beside the night text never sounds like an approval', () => {
  for (const said of [...Object.values(SAID), GONE, LATE, AGAIN]) expect(said).not.toMatch(/you may|still counts|without asking|I approve/i)
  expect(GONE).toContain('It approves nothing')
})

test('the no never invites another way and never reads as a yes', () => {
  const night = { until: ONE, may: ALL, step: 'sent' } as const
  expect(noText('Bash', night)).toContain("don't get the same thing done another way")
  expect(noText('AskUserQuestion', night)).toContain('This is no yes to anything the card asked permission for')
  expect(noText(CARD, night)).toContain('start this one without a card')
  expect(noText(CARD, { ...night, may: NONE })).toContain("Don't start this chat")
  for (const tool of ['Bash', 'AskUserQuestion', 'ExitPlanMode', CARD]) {
    expect(noText(tool, night)).toContain('until Monday, 28-12-2026, 13:00')
    expect(noText(tool, { ...night, until: null })).toContain('Night mode is on until the user stops it, so nobody is there')
  }
})

test('the end takes the approval back', () => {
  const night = { until: ONE, may: ALL, step: 'sent' } as const
  expect(endText(night, false)).toContain('Night mode ended on Monday, 28-12-2026, 13:00. The approval in the night text ended with it')
  expect(endText(night, true)).toContain('The user stopped night mode. The approval in the night text ended with it')
  expect(endText({ ...night, until: null }, true)).toBe(endText(night, true))
})

test('the list says what was asked in plain words', () => {
  const names: [string, unknown, string?][] = [
    ['Bash', { command: 'rm -rf old-build' }, 'This may delete something (rule 67).'],
    ['PowerShell', { command: 'git  push\n--force' }],
    ['AskUserQuestion', { questions: [{ question: 'Which colour?' }, { question: 'Which size?' }] }],
    ['ExitPlanMode', { plan: '# A long plan' }],
    [CARD, { title: 'C4 Leaf Health: Tasks 5-7', initiation: 'offer' }],
    ['Edit', { file_path: 'C:/x/notes.md', old_string: 'a', new_string: 'b' }],
    ['mcp__drive__trash_file', { id: 7 }, 'This may delete something'],
    ['mcp__ccd_directory__request_directory', {}],
  ]
  expect(names.map(([tool, input, reason]) => nameOf(tool, input, reason))).toEqual([
    'Delete: rm -rf old-build', 'Command: git push --force', 'Question: Which colour? / Which size?', 'Plan to Approve',
    'New Chat Card: C4 Leaf Health: Tasks 5-7', 'Edit: C:/x/notes.md', 'Delete: {"id":7}', 'request_directory: {}',
  ])
  expect(nameOf('Bash', { command: 'x'.repeat(200) })).toHaveLength(90)
  expect(nameOf('Bash', null)).toBe('Bash: {}')
  // no line break, terminal colour or hidden direction mark reaches the bar
  expect(nameOf('Bash', { command: 'rm \u202Eb\u0007\u001b[31mx\nNight Mode: Off' })).toBe('Command: rm b [31mx Night Mode: Off')
})
