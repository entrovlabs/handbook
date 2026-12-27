// The times and texts of night mode. Nothing here touches Claude Code, so each can be tested by itself.
// Times are the laptop's own.
import type { May, Night } from '../types'

const HOUR = 3600_000
const DAY = 24 * HOUR
/** The tool that starts a chat in the desktop app. With a card it waits for a click. */
export const CARD = 'mcp__ccd_session__start_session'
export const OPENING = 'Night mode is on until'
export const TIME_ERROR = 'Type the Time as 13:00'
export const DATE_ERROR = 'New Date. Press Start Again'
export const STORE_ERROR = 'Could Not Save. Try Again'
export const MODE_ERROR = 'Switch to Auto Below the Message Box First'
/** What /night answers about the night text. Claude reads it too, so none of these may sound like an approval. */
export const SAID: Record<Night['step'], string> = {
  next: 'The night text goes out with your next message.',
  way: 'The night text goes out by itself.',
  sent: 'The night text is sent.',
  enter: 'Read the text in the message box, then press Enter.',
  copy: 'Copy the night text from the bar and send it yourself.',
}
const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

const two = (n: number) => String(n).padStart(2, '0')

/** What was typed as a time: "9:05" is "09:05". Anything else is null. */
export function timeIn(typed: string): string | null {
  const found = /^([01]?\d|2[0-3]):([0-5]\d)$/.exec(typed.trim())
  return found ? `${two(Number(found[1]))}:${found[2]}` : null
}

/** The next moment the laptop's clock shows this time, so never more than a day ahead. */
export function nextAt(time: string, now: number): number {
  const [hour = 0, minute = 0] = time.split(':').map(Number)
  const at = new Date(now)
  at.setHours(hour, minute, 0, 0)
  if (at.getTime() <= now) at.setDate(at.getDate() + 1)
  return at.getTime()
}

export function clock(at: number): string {
  const date = new Date(at)
  return `${two(date.getHours())}:${two(date.getMinutes())}`
}

/** "Monday, 28-12-2026" */
export function day(at: number): string {
  const date = new Date(at)
  return `${DAYS[date.getDay()]}, ${two(date.getDate())}-${two(date.getMonth() + 1)}-${date.getFullYear()}`
}

/** "GMT+8" */
export function zone(at: number): string {
  const minutes = -new Date(at).getTimezoneOffset()
  const [hours, rest] = [Math.floor(Math.abs(minutes) / 60), Math.abs(minutes) % 60]
  return `GMT${minutes < 0 ? '-' : '+'}${hours}${rest ? `:${two(rest)}` : ''}`
}

/** The end as the person reads it: "Monday, 28-12-2026, 13:00", or the words for a night that has none. */
export function end(until: number | null, none: string): string {
  return until === null ? none : `${day(until)}, ${clock(until)}`
}

/** True until the end. One without its switches or more than a day ahead is none of ours, such as from a changed file. The hour more is for summer time. */
export function isRunning(night: Night | null | undefined, now: number): night is Night {
  if (!night?.may) return false
  return night.until === null ? Number.isFinite(night.since) : now < night.until && night.until - now <= DAY + HOUR
}

/** One switch pressed. Push needs Commit, so they switch together. */
export function pressed(may: May, which: keyof May): May {
  const is = !may[which]
  if (which === 'commit') return { ...may, commit: is, push: is && may.push }
  if (which === 'push') return { ...may, push: is, commit: is || may.commit }
  return { ...may, next: is }
}

export function allowed(may: May): string {
  return [may.commit && 'Commit', may.push && 'Push and PR', may.next && 'Next Chats'].filter(Boolean).join(', ') || 'No Commits or New Chats'
}

/** What the person reads and sends. The rules count this message as their yes, never anything the mod does. */
export function nightText({ until, may }: Pick<Night, 'until' | 'may'>): string {
  const ship = may.push
    ? "Until then I approve committing, pushing this phase's branch and opening its PR, after the full test suite and any fresh-copy test pass."
    : may.commit
      ? "Until then I approve committing, after the full test suite passes. Don't push or open a PR."
      : "Don't commit, push or open a PR."
  const next = may.next
    ? 'Start the next chats yourself without a card until this phase is complete and pass on this text with the same end and limits.'
    : "Don't start other chats."
  return [
    `${OPENING} ${until === null ? 'I stop it' : `${end(until, '')} (${zone(until)})`}.`,
    ship,
    next,
    "Don't merge unless I already approved that merge in this chat.",
    'Work through the remaining agreed tasks of this phase without asking me questions.',
    'Pick the safest option for small choices and write it down.',
    "If you're blocked, skip to the next independent task.",
    "Every permission question gets a no until the end. Leave that step undone, don't get it done another way and write it on the morning list.",
    'Never force-push, delete anything or touch [ACTUAL] data.',
    'Stop shipping if there is a failing test, a merge conflict or an unexpected change.',
    until === null ? 'When I stop it or this phase is complete, this approval ends.' : 'When the end passes, this approval ends.',
    'Leave me a summary at the end.',
  ].join(' ')
}

/** The person's own draft without this night text. Words that only name night mode are theirs and stay. */
export function draftIn(box: string, text: string): string {
  return box.replace(text, '').trim()
}

/** What Claude reads in place of an answer. */
export function noText(tool: string, { until, may }: Night): string {
  const because = `Night mode is on until ${end(until, 'the user stops it')}, so nobody is there to answer and this gets a no.`
  if (tool === 'AskUserQuestion') {
    return `${because} For a small choice take the safest option yourself and write it down. This is no yes to anything the card asked permission for: leave that undone, write it on the morning list and go on with a task that doesn't need it.`
  }
  if (tool === CARD) {
    return may.next
      ? `${because} If the night text the user sent lets you start chats, start this one without a card. If not, write it on the morning list.`
      : `${because} Don't start this chat. Write it on the morning list and go on with a task that doesn't need it.`
  }
  return `${because} Leave the step undone and don't get the same thing done another way, such as with a script, another tool or a subagent. Write it on the morning list and go on with a task that doesn't need it.`
}

/** What Claude reads when the night is over. */
export function endText({ until }: Night, isStopped: boolean): string {
  return `${isStopped ? 'The user stopped night mode' : `Night mode ended on ${end(until, '')}`}. The approval in the night text ended with it, so ask before each commit, push, PR and new chat again. Permission questions reach the user again.`
}

/** What Claude reads behind an old night text that was sent by hand. The text alone looks like a fresh approval. */
export const LATE = 'Night mode is off in this chat, so the night text that just came in may be an old one sent by accident. Ask the user before you act on its approval.'

/** What Claude reads behind the text of a second night. The line about the end of the first can stand between them. It approves nothing itself. */
export const AGAIN = 'Any stop or end you were told of so far was about an earlier night mode. The night text that just came in is newer and has not been stopped.'

/** What Claude reads in place of a night text that went out when its night was over. */
export const GONE = 'Night mode was over before this message went out. It approves nothing and there is nothing to do.'

/** One line for the list: what was asked, in words the person knows. */
export function nameOf(tool: string, input: unknown, reason = ''): string {
  const given = (input ?? {}) as Record<string, unknown>
  const questions = Array.isArray(given.questions) ? (given.questions as { question?: string }[]) : []
  const detail = String(given.command ?? given.file_path ?? given.url ?? given.description ?? JSON.stringify(given))
  const line =
    tool === 'AskUserQuestion' ? `Question: ${questions.map(({ question }) => question).join(' / ')}`
    : tool === 'ExitPlanMode' ? 'Plan to Approve'
    : tool === CARD ? `New Chat Card: ${given.title ?? ''}`
    : /delete/i.test(reason) ? `Delete: ${detail}`
    : given.command ? `Command: ${detail}`
    : `${tool.replace(/^mcp__.+?__/, '')}: ${detail}`
  const flat = line.replace(/[\s\p{Cc}\p{Cf}]+/gu, ' ').trim() // no line break, terminal colour or hidden direction mark
  return flat.length > 90 ? `${flat.slice(0, 89)}…` : flat
}
