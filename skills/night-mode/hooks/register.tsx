// Night mode: a bar above the message box and /night. Until the end the person sets, or until Stop, it says no to every permission
// question and question card and lists what it refused. Only a new chat that the person approved is left to auto mode's own check, and
// to the app for half a minute. It never says yes, reads no files, runs no programs and uses no
// network. The approval for the night is the night text, one line. The person's own press on Start or Save
// sends it, once. The limits of the night are a note of the mod beside it.
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, SessionAppendInput } from 'claude-code'

import type { Form, List, May, Night, Skipped } from '../types'
import {
  AGAIN, allowed, CARD, CHANGED, clock, COPIED, DATE_ERROR, day, draftIn, end, endText, GONE, handed, isCard, isRunning, LATE, MODE_ERROR, nameOf, nextAt, nightText, noText, OPENING, OVER, pressed,
  rulesText, SAID, STORE_ERROR, TIME_ERROR, timeIn, VERSION, withoutMerge,
} from './words'

const night = atom({ plugin: 'night-mode', key: 'night' } as const, null)
const skipped = atom({ plugin: 'night-mode', key: 'skipped' } as const, { rows: [] })
const DOUBLE_CLICK = 500 // milliseconds, as long as Windows waits for the second click by default
const setup = atom({ plugin: 'night-mode', key: 'setup' } as const, null)
const view = atom({ plugin: 'night-mode', key: 'view' } as const, { isListOpen: false, isHintOpen: false, page: 0 })
const usage = atom({ plugin: 'night-mode', key: 'usage' } as const, null)
const NIGHT = { plugin: 'night-mode', key: 'night' } as const
const MODE = { plugin: 'engine', key: 'mode' } as const

const PERSON = new Set(['AskUserQuestion', 'ExitPlanMode']) // these always wait for the person
// Where the person's own words come from: the terminal, the phone and the app. A plugin, a schedule or another chat is none of these.
// Should the app send a started chat's first message as typed, a /night in it counts too. Who wrote it could put the text there as well.
const TYPED = new Set(['composer', 'bridge', 'sdk'])
const FIRST = { time: '13:00', may: { commit: true, push: true, next: true } }
const PAGE = 5
const KEEP = 100 // rows kept in the list
const MINUTE = 60_000
const PATIENCE = 30_000 // how long the desktop app has to answer for a new chat itself. By day it takes about a tenth of a second
const starting = new Set<string>() // the titles of the chats that Claude is starting right now
const added: string[] = [] // the night texts this mod put into messages of the person, which can wait for minutes before they enter the chat

/** The night that is on, or null. An end that has passed is closed here, so it never depends on a timer alone. */
async function current($: EngineInterface): Promise<Night | null> {
  const { value } = await $.state.get(NIGHT)
  const isInTime = isRunning(value, await $.clock.now())
  if (isInTime && (await isOpen($, value))) return value.may.merge ? ownMerge($, value) : value
  if (value) await finish($, isInTime ? 'stopped' : 'over') // still in time and yet closed: a Stop in another chat
  return value === undefined ? pickUp($) : null
}

/** A night that one Stop ends in all its chats: one without an end, and one that began with Merge, so no chat goes on merging after a Stop in another. */
function hasOneStop({ until, isShared }: Night): boolean {
  return isShared ?? until === null
}

/** A shared night runs until a Stop in one of its chats. A store that can't be read ends nothing. */
async function isOpen($: EngineInterface, tonight: Night): Promise<boolean> {
  return !hasOneStop(tonight) || $.store.get(`open:${tonight.since}`).then(Boolean, () => true)
}

/** This chat's id in the desktop app. A chat that Claude starts from its shell inherits it. */
async function appId($: EngineInterface): Promise<string | undefined> {
  return $.env.get('CLAUDE_CODE_HOST_SESSION_ID')
}

/** What only this chat has: Claude Code's own id, which a resumed chat keeps and a fork gets new, and the app's beside it. */
async function chatId($: EngineInterface): Promise<string | undefined> {
  const own = await $.session.id().catch(() => undefined)
  return own && `${(await appId($)) ?? 'terminal'} ${own}`
}

/** Merge holds only in the chat where the person switched it on and the ones that chat started, each by its own id. A fork takes the whole night along and goes on without it. So does a chat without an id. */
async function ownMerge($: EngineInterface, tonight: Night): Promise<Night> {
  const isMine = tonight.chat !== undefined && tonight.chat === (await chatId($))
  if (isMine && tonight.isShared !== undefined) return tonight
  // the text of a night that 1.3.5 saved approves merges in this chat alone
  const rest: Night = isMine ? { ...tonight, isPassed: true, isShared: tonight.until === null } : { ...tonight, may: withoutMerge(tonight.may) }
  const { version } = await $.state.get(NIGHT)
  const { isSet } = await $.state.set(NIGHT, rest, { ifVersion: version, lasts: 'transcript' })
  if (isSet && !isMine) await tell($, COPIED)
  return rest
}

/** What the store holds. A file that can't be read counts as an empty one, so night mode still starts. */
async function stored($: EngineInterface, key: string): Promise<unknown> {
  return $.store.get(key).catch(() => undefined)
}

/** A chat that another one started at night finds that night in the store, under its own id. A note only says no: it never brings a text to send. */
async function pickUp($: EngineInterface): Promise<Night | null> {
  const id = await appId($)
  const left = id ? ((await stored($, `chat:${id}`)) as Night | undefined) : undefined
  if (!isRunning(left, left?.since ?? (await $.clock.now()))) return null // none, or one that somebody made up
  // A copy that Claude starts from its shell has the app's id too and can read the note first. current() takes Merge out where there is no chat
  const isOwn = left.isPassed && left.may.merge && !(await $.env.get('CLAUDE_CODE_CHILD_SESSION'))
  const chat = isOwn ? await chatId($) : undefined
  await keep($, { ...left, may: left.isPassed ? left.may : withoutMerge(left.may), step: 'sent', isAgain: false, chat })
  await surely($, () => $.store.delete(`chat:${id}`))
  const tonight = await current($)
  if (tonight) await tell($, rulesText(tonight)) // the text can stand in this chat's first message, from before this note
  return tonight // closed above when it is over by now, so Claude hears of it
}

/** Writes to the store. While another chat holds it that fails. Then it is tried again each minute and costs nothing else. */
async function surely($: EngineInterface, write: () => Promise<unknown>) {
  await write().catch(() => $.clock.after(MINUTE, () => void surely($, write)))
}

/** A night begins here. A form that is still open belongs to what was before it. */
async function keep($: EngineInterface, tonight: Night) {
  await update($, night, () => tonight, { lasts: 'transcript' })
  await update($, setup, () => null)
}

/** Where the night text is now. A night that was stopped or replaced in the meantime stays as it is. */
async function move($: EngineInterface, { since }: Night, step: Night['step']) {
  await update($, night, was => (was && was.since === since ? { ...was, step } : was), { lasts: 'transcript' })
}

/** Closes the night that is on. `changed`: the one in `to` takes its place in the same write, so no question slips through. True when it did. */
async function finish($: EngineInterface, how: 'stopped' | 'over' | 'changed', to: Night | null = null): Promise<boolean> {
  const { value, version } = await $.state.get(NIGHT)
  if (!value) return false
  const { isSet } = await $.state.set(NIGHT, to, { ifVersion: version, lasts: 'transcript' })
  if (!isSet) return false // somebody else closed it at the same moment
  if (how !== 'changed') {
    await tell($, endText(value, how === 'stopped'))
    await update($, setup, () => null) // an open Edit has nothing left to change
  } else if (value.step !== 'next') await tell($, CHANGED) // a text that never went out needs no word about it
  try {
    const text = nightText(value)
    const { text: box } = await $.prompt.read()
    if (box.includes(text)) await $.prompt.fill({ text: draftIn(box, text) }) // an unsent night text goes with its night
  } catch {}
  if (hasOneStop(value)) await surely($, () => $.store.delete(`open:${value.since}`)) // its other chats end with it
  return true
}

/** A line for Claude that starts no answer. Claude Code puts it behind the next message or tool result, in the order they were told. */
async function tell($: EngineInterface, text: string) {
  await $.session.append({ message: { type: 'user', content: [{ type: 'text', text }] } })
}

/** A chat without a message has no task yet, so a night text alone would start on anything. Commands such as /model don't count. */
async function isNew($: EngineInterface): Promise<boolean> {
  return (await $.session.messages()).every(({ role, text }) => role === 'user' && text.startsWith('<command-name>'))
}

/** Start: the no is on from here. `typed` is the time, or null for no end. `drawn` is when Set Up was drawn. `isPassed`: Merge came from another chat. Returns the night, or what is wrong. */
async function begin($: EngineInterface, typed: string | null, may: May, drawn?: number, isPassed?: boolean): Promise<Night | string> {
  const time = typed === null ? null : timeIn(typed)
  if (typed !== null && time === null) return TIME_ERROR
  if ((await $.state.get(MODE)).value !== 'auto') return MODE_ERROR
  const now = await $.clock.now()
  const until = time === null ? null : nextAt(time, now)
  if (time !== null && drawn !== undefined && nextAt(time, drawn) !== until) return DATE_ERROR // that time went by while Set Up was open
  const before = await current($)
  // one that is replaced before its text went out leaves nothing that Claude has read of
  const isAgain = before?.step === 'next' ? before.isAgain : (await $.state.get(NIGHT)).value !== undefined
  const isFirst = await isNew($) // before the line about the change, which is no message
  const since = Math.max(now, (before?.since ?? 0) + 1) // tells it from the one before, also at the same moment
  const chat = may.merge ? await chatId($) : undefined
  const own = chat === undefined ? withoutMerge(may) : may
  const isShared = until === null || Boolean(own.merge)
  try {
    if (isShared) await $.store.set(`open:${since}`, true) // shortcut: stays there if nobody ever presses Stop, about 20 characters
  } catch {
    return STORE_ERROR // without its mark it would end at once
  }
  const tonight: Night = { until, since, may: own, step: isFirst ? 'next' : 'way', isAgain, chat, isPassed: (own.merge && isPassed) || undefined, isShared: isShared || undefined }
  const isReplaced = await finish($, 'changed', tonight) // one that still runs ends here, so its text and its other chats end too
  await surely($, async () => $.store.set('last', { time: time ?? (await last($)).time, may: withoutMerge(may) }))
  await forget($)
  if (isReplaced) await update($, setup, () => null)
  else await keep($, tonight)
  return tonight
}

/**
 * Sends the night text as the person's own message. Claude Code counts it as theirs only when their press or typed command calls this before
 * it is over, so nothing may be awaited ahead of the submit. It waits for the end of Claude's answer. What is refused goes into the box.
 */
async function send($: EngineInterface, tonight: Night) {
  if (tonight.step !== 'way') return
  const text = nightText(tonight)
  const isSent = await $.prompt.submit({ text, asUser: true, consent: 'Started night mode' }).then(({ drop }) => drop === undefined, () => false)
  const { value } = await $.state.get(NIGHT)
  if (isSent || value?.since !== tonight.since || value?.step !== 'way') return // sent, or stopped in the meantime
  let isFilled = false
  try {
    const { text: box } = await $.prompt.read()
    const draft = draftIn(box, text)
    // append where the box reads as empty: a draft the app didn't tell about stays too
    isFilled = (await $.prompt.fill(box ? { text: draft ? `${draft}\n\n${text}` : text } : { text, mode: 'append' })).isFilled
  } catch {}
  await move($, tonight, isFilled ? 'enter' : 'copy')
}

/** Adds one line to the list. A line that can't be named or written must not cost the no. */
async function note($: EngineInterface, tool: string, input: unknown, reason?: string) {
  try {
    const [at, what] = [await $.clock.now(), nameOf(tool, input, reason)]
    await list($, was => ({ ...was, rows: [...was.rows, { at, what }].slice(-KEEP) }))
  } catch {}
}

async function list($: EngineInterface, change: (was: List) => List) {
  await update($, skipped, change, { lasts: 'transcript' })
}

/** What was removed from the list can't come back from here on. One that is empty then closes, so the next line doesn't open it. */
async function forget($: EngineInterface) {
  const { rows, gone } = await read($, skipped)
  if (gone?.length) await list($, was => ({ rows: was.rows }))
  if (!rows.length) await update($, view, was => ({ ...was, isListOpen: false }))
}

/** A new chat that the person approved for tonight, without a card. In the desktop app a hook or a rule asks about each one and auto mode's own check decides it. */
function mayStart({ may, step }: Night, tool: string, input: unknown): boolean {
  return tool === CARD && !isCard(tool, input) && Boolean(may.next) && step === 'sent'
}

/** The title of the chat that a call would start. */
function titleOf(input: unknown): string {
  return String((input as { title?: unknown } | null)?.title)
}

/** True for the message that Start sends. */
function isOurs({ origin }: SessionAppendInput): boolean {
  return origin.kind === 'plugin' && 'name' in origin && origin.name === 'night-mode'
}

/** True when this mod put a night text into this message of the person. */
function inAdded(text: string): boolean {
  return added.some(one => text.includes(one))
}

/** The same row without the approval that this mod sent or added. The person's own words stay. */
function without(e: SessionAppendInput): SessionAppendInput {
  const content: SessionAppendInput['message']['content'] = isOurs(e) ? [{ type: 'text', text: GONE }]
    : e.message.content.map(block => (block.type === 'text' && inAdded(String(block.text)) ? { ...block, text: added.reduce((text, one) => text.replace(one, ''), String(block.text)).trim() } : block))
  return { ...e, message: { ...e.message, content } }
}

async function last($: EngineInterface): Promise<{ time: string; may: May }> {
  const { time, may } = ((await stored($, 'last')) as typeof FIRST | undefined) ?? FIRST
  return { time, may: withoutMerge(may) }
}

async function measure($: EngineInterface, isTurnOver: boolean) {
  const { cost, rateLimits } = await $.session.usage()
  const usd = cost?.usd ?? 0
  const five = rateLimits.find(({ kind }) => kind === 'five_hour')
  const limit = five ? { percent: Math.round(five.percentUsed), resets: five.resetsAt ? Date.parse(five.resetsAt) : 0 } : null
  await update($, usage, before => ({ usd, last: isTurnOver && before ? Math.max(0, usd - before.usd) : (before?.last ?? 0), limit }))
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await $.command.register({ name: 'night', description: 'Night mode: every question gets a no until the time you type, or until you stop it', argumentHint: '13:00, on or off', immediate: true })
    // Each minute for as long as this process runs: the end, a Stop in another chat and a night that another chat leaves here. All of them
    // are looked at whenever something asks, too. This is for a chat in which nothing does
    $.clock.every(MINUTE, () => void current($))
    // after the command, so nothing that fails here can cost it
    const tonight = await current($)
    if (tonight?.step === 'way') await move($, tonight, 'copy') // what waited for the end of an answer is lost with the restart
    await measure($, false)
    return started
  })

  on('command.run', { command: 'night' }, async ($, e) => {
    if (!TYPED.has(e.origin.kind)) return { text: 'Night mode starts and stops only when you press or type it yourself.' }
    const word = e.args.trim().toLowerCase()
    if (word === 'off') {
      await finish($, 'stopped')
      return { text: 'Night Mode Is Off' }
    }
    if (!word) return { text: `${(await current($)) ? 'Night Mode Is On' : 'Night Mode Is Off'}. Type /night 13:00, /night on or /night off.` }
    const begun = await begin($, word === 'on' ? null : word, (await last($)).may)
    if (typeof begun === 'string') return { text: begun }
    await send($, begun) // from here it comes back at once, queued or refused
    const step = (await current($))?.step ?? 'copy'
    const until = `Night Mode Until ${end(begun.until, 'You Stop It')}.`
    // Claude can read this answer too, so the text itself stands here only for a phone, which shows neither the bar nor the box
    if (e.origin.kind === 'bridge' && (step === 'enter' || step === 'copy')) {
      return { text: `${until} Nothing is approved yet. Send this text yourself:\n\n${nightText(begun)}`, isTextDisplayOnly: true }
    }
    return { text: `${until} ${SAID[step]}` }
  })

  // The first line: a question that a hook, a rule or a mod raised, or one that always waits for the person. Any other
  // "ask" still goes to auto mode's own check, so it is left alone.
  on('tool.check', async ($, e, next) => {
    const verdict = await next(e)
    // Only a call of Claude's own can wait for the person. What a settings hook or another mod calls runs without a question.
    // A no there could make somebody else's guard fail, and a guard that fails lets the command through.
    if (!e.tool_use_id || next.origin.plugin !== 'engine') return verdict
    const hasCard = isCard(e.tool, e.input)
    const isAsked = verdict.decision === 'ask' && (Boolean(verdict.hook ?? verdict.rule ?? verdict.plugin) || PERSON.has(e.tool))
    const tonight = verdict.decision !== 'deny' && (hasCard || isAsked) ? await current($) : null
    if (!tonight || mayStart(tonight, e.tool, e.input)) return verdict
    await note($, e.tool, e.input, verdict.reason)
    return { decision: 'deny', reason: noText(e.tool, tonight, hasCard) }
  })

  // The catch-all: Claude Code raises this when a question goes to the person or to the app.
  // A start that the person approved gets its no only when nobody has answered by then, since the app can answer at the same time as this
  // hook. The yes is the app's, never this mod's.
  on('classic.PermissionRequest', async ($, e, next) => {
    const title = titleOf(e.tool_input)
    const isStarting = starting.has(title) // first: the app can answer before the next line is done
    let tonight = await current($)
    if (tonight && isStarting && mayStart(tonight, e.tool_name, e.tool_input)) {
      await $.clock.sleep(PATIENCE)
      if (!starting.has(title)) return next(e) // answered: the call is over, and what comes back here counts for nothing
      tonight = await current($)
    }
    if (!tonight) return next(e)
    await note($, e.tool_name, e.tool_input)
    return { decision: { behavior: 'deny', message: noText(e.tool_name, tonight, isCard(e.tool_name, e.tool_input)) } }
  })

  on('tool.call', { tool: CARD }, async ($, e, next) => {
    const tonight = await current($) // before the call, so a Stop while it runs reaches the new chat too
    const title = titleOf(e)
    starting.add(title)
    const answer = await next(e).finally(() => starting.delete(title))
    const id = /session_id: (local_[\w-]+)/.exec(JSON.stringify(answer.result ?? ''))?.[1]
    // shortcut: a note that no chat picks up stays in the store, about 100 characters each
    if (tonight?.may.next && id) {
      const goes = tonight.step === 'sent' ? handed(tonight) : { may: withoutMerge(tonight.may) } // no Merge before the person's yes is there
      await surely($, () => $.store.set(`chat:${id}`, { ...tonight, chat: undefined, isPassed: undefined, ...goes, step: 'sent' }))
    }
    return answer
  })

  on('prompt.submit', async ($, e, next) => {
    const tonight = await current($)
    if (e.isMeta || !TYPED.has(e.origin.kind)) return next(e) // not the person's own words
    await forget($)
    const text = tonight ? nightText(tonight) : ''
    // From the message box or pasted, also when it was shortened first. A chat's first message can just name night mode, so there all of it counts
    const isIn = e.text.includes(tonight?.step === 'next' ? text : OPENING)
    const isCarrier = tonight?.step === 'next' && !isIn && !e.command
    if (!tonight || !(isIn || isCarrier)) return next(e)
    if (isCarrier) added.push(text)
    await move($, tonight, 'sent') // ahead of `next`, so a message that comes in meanwhile doesn't carry it too
    const entered = await next(isCarrier ? { ...e, text: `${e.text}\n\n${text}` } : e)
    if (entered.drop !== undefined) await move($, tonight, tonight.step)
    return entered
  })

  // Every night text as it enters the chat. That can be long after the press or Enter, and Claude Code has no way to take a message back.
  // So what this mod sent or added is taken out here once its night is over, or when this check fails.
  on('session.append', { door: ['prompt', 'delivery'] }, async ($, e, next) => {
    const text = e.message.content.map(block => (block.type === 'text' ? block.text : '')).join('')
    if (!isOurs(e) && !text.includes(OPENING)) return next(e)
    const tonight = await current($)
    if (tonight && (isOurs(e) ? text === nightText(tonight) : text.includes(nightText(tonight)))) {
      if (tonight.isAgain) await tell($, AGAIN)
      await tell($, rulesText(tonight)) // before the text goes in: if this fails, what the mod sent is taken out
      if (isOurs(e)) await move($, tonight, 'sent') // the mod never hears its own prompt.submit
      return next(e)
    }
    // Sent by hand: the words stay and Claude is warned. null: night mode was on in this chat and is over. In a new chat it was never
    // on, and its note may still be on the way
    const isByHand = !isOurs(e) && !inAdded(text)
    if (isByHand && tonight) await tell($, rulesText(tonight)) // shortened first, or from an earlier night
    if (isByHand && (await $.state.get(NIGHT)).value === null) await tell($, LATE)
    return next(without(e))
  }).catch(($, e, next) => next(without(e))) // what has entered already isn't touched by this

  // A compaction can lose the rules, or the word that a night is over, while the person's line stays in the summary
  on('session.compact', async ($, e, next) => {
    const compacted = await next(e)
    if (e.agentId !== undefined || e.trigger === 'precompute' || compacted.skip !== undefined) return compacted
    const tonight = await current($)
    if (tonight?.step === 'sent') await tell($, rulesText(tonight))
    else if (tonight?.isAgain) await tell($, CHANGED) // the text of an earlier night can stand in the summary
    else if ((await $.state.get(NIGHT)).value === null) await tell($, OVER)
    return compacted
  })

  on('turn.complete', async ($, e, next) => {
    if (e.agentId === undefined) await measure($, true)
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)
    const { Box, Button, Input, Text } = $.ui.resolve(e)
    const now = await $.clock.now()
    const kept = await read($, night)
    const tonight = isRunning(kept, now) ? kept : null
    const { rows, gone = [] } = await read($, skipped)
    const { isListOpen, isHintOpen, page } = await read($, view)
    const form: Form | null = await read($, setup)
    const figures = await read($, usage)
    const isAuto = (await $.state.get(MODE)).value === 'auto'
    const count = `${rows.length}${rows.length === KEEP ? '+' : ''} Skipped`
    // The desktop app gives a row less height than its buttons need. That uses up the step "xs", so rows of buttons need a larger one.
    const [near, room] = e.surface === 'terminal' ? [0, 0] as const : ['md', 'lg'] as const
    const row = { gap: 'sm', rowGap: near, flexWrap: 'wrap', alignItems: 'center' } as const // a narrow window breaks it in two
    const right = { ...row, flexGrow: 1, justifyContent: 'flex-end' } as const // the end of a row, at the right edge also when it breaks
    // The font of Windows stands low in its line, a Mac's doesn't. About 3 pixels under the text level the room above and below it.
    const isLow = e.surface === 'desktop' && (await $.session.info()).platform === 'windows'
    const level = isLow ? { paddingBottom: 0.3 } : {}
    const label = (text: string) => <Box minWidth={13}><Text color="subtle">{text}</Text></Box>

    const main = tonight ? 'Save' : 'Start'
    // Takes the form off the screen and starts or saves with it: the newest, so a switch pressed just before counts, and once, also at a double click
    const start = async () => {
      const taken = { form: null as Form | null }
      const pressedAt = await $.clock.now()
      // Start appears where Set Up was, so the second press of a double click would land on it. Math.abs: a clock that is set back blocks nothing
      await update($, setup, was => (was && Math.abs(pressedAt - (was.openedAt ?? 0)) < DOUBLE_CLICK ? was : ((taken.form = was), null)))
      if (!taken.form) return
      const { time, isNoEnd, may, isPassed } = taken.form
      if (tonight) {
        const running = await current($)
        if (!running) return // stopped or over in the meantime: Save changes a night and never starts one
        const at = timeIn(time)
        const until = isNoEnd ? null : at && nextAt(at, now)
        if ((isNoEnd || at) && until === running.until && allowed(may, isPassed) === allowed(running.may, running.isPassed)) return // nothing changed, so there is nothing to send
      }
      const begun = await begin($, isNoEnd ? null : time, may, now, isPassed)
      if (typeof begun === 'string') await update($, setup, () => taken.form && { ...taken.form, error: begun })
      else void send($, begun) // not awaited: it comes back only after Claude's answer
    }
    /** Set Up and Edit. The second press on Edit closes it. */
    const open = async () => {
      const [running, { time, may }] = [await current($), await last($)]
      const fresh = { time: running?.until ? clock(running.until) : time, isNoEnd: running?.until === null, may: running?.may ?? may, isPassed: running?.isPassed, error: '', openedAt: await $.clock.now() }
      await update($, setup, was => (was && running ? null : fresh))
    }
    const flip = (which: keyof May, name: string) => (
      <Button key={which} label={`${name}: ${form?.may[which] ? 'On' : 'Off'}`} dimColor={!form?.may[which]}
        onPress={() => update($, setup, was => was && { ...was, may: pressed(was.may, which), isPassed: which !== 'merge' && was.isPassed })}>
        {form?.may[which] ? `✓ ${name}` : name}
      </Button>
    )

    const plan = figures?.limit && (
      <Text color={figures.limit.percent >= 80 ? 'warning' : 'subtle'}>
        5-Hour Limit: {figures.limit.percent}%{figures.limit.resets ? ` (Resets ${clock(figures.limit.resets)})` : ''}
      </Text>
    )
    const money = figures && (
      <Box gap="sm" rowGap="xs" flexWrap="wrap">
        <Text color="subtle">≈ ${figures.usd.toFixed(2)} (Last ${figures.last.toFixed(2)})</Text>
        <Button key="hint" label="About These Figures" plain onPress={() => update($, view, was => ({ ...was, isHintOpen: !was.isHintOpen }))}>?</Button>
        {plan}
      </Box>
    )

    const removed = gone.flat().length
    const isOpen = isListOpen && rows.length + removed > 0
    const pages = Math.max(1, Math.ceil(rows.length / PAGE))
    const shown = Math.min(page, pages - 1) // the list can get shorter while a later page is open
    const turn = (by: number) => () => update($, view, was => ({ ...was, page: Math.min(pages - 1, Math.max(0, shown + by)) }))
    const remove = (isMeant: (line: Skipped) => boolean) => () => list($, was => {
      const away = was.rows.filter(isMeant)
      return away.length ? { rows: was.rows.filter(line => !isMeant(line)), gone: [...(was.gone ?? []), away] } : was
    })
    const undo = () => list($, ({ rows, gone = [] }) => ({ rows: [...rows, ...(gone.at(-1) ?? [])].sort((a, b) => a.at - b.at), gone: gone.slice(0, -1) }))
    const opener = (rows.length > 0 || isOpen) && (
      <Button key="skipped" label={count} onPress={() => update($, view, was => ({ ...was, isListOpen: !was.isListOpen, page: 0 }))}>
        <Text color={rows.length ? 'warning' : 'subtle'}>{count}</Text>
      </Button>
    )
    const lines = isOpen && (
      <Box flexDirection="column" gap={near}>
        {rows.slice(shown * PAGE, shown * PAGE + PAGE).map(({ at, what }, i) => (
          <Box key={`row${i}`} gap="sm" justifyContent="space-between">
            <Box gap="sm" overflow="hidden"><Text color="subtle">{clock(at)}</Text><Text>{what}</Text></Box>
            <Button key={`remove${i}`} label="Remove This Line" plain onPress={remove(line => line.at === at && line.what === what)}>×</Button>
          </Box>
        ))}
        <Box {...row}>
          {pages > 1 && <Button key="earlier" label="Earlier" dimColor={shown === 0} onPress={turn(-1)} />}
          {pages > 1 && <Text color="subtle">{shown + 1} / {pages}</Text>}
          {pages > 1 && <Button key="later" label="Later" dimColor={shown === pages - 1} onPress={turn(1)} />}
          <Box {...right}>
            {removed > 0 && <Text color="subtle">{removed} Removed</Text>}
            {removed > 0 && <Button key="undo" label="Undo" onPress={undo} />}
            <Button key="clear" label="Clear All" dimColor={!rows.length} onPress={remove(() => true)} />
            <Button key="close" label="Close" onPress={() => update($, view, was => ({ ...was, isListOpen: false }))} />
          </Box>
        </Box>
      </Box>
    )

    const panel = (form: Form) => {
      const time = timeIn(form.time)
      const until = form.isNoEnd ? null : time ? nextAt(time, now) : undefined // undefined: no time yet
      // Set beside the empty field changes nothing while No End is on
      const type = (typed: string, error: string) =>
        update($, setup, was => was && (was.isNoEnd && !typed.trim() ? was : { ...was, time: typed, isNoEnd: false, error }))
      return (
        <Box flexDirection="column" gap={room} {...(tonight ? {} : { padding: room && 'xs' })}>
          {tonight?.may.next && hasOneStop(tonight) && <Text color="subtle">Save Also Stops Night Mode in Its Other Chats</Text>}
          <Box {...row}>
            {label('Until:')}
            <Input key="until" placeholder="Time" value={form.isNoEnd ? '' : form.time} submitLabel="Set"
              onInput={typed => type(typed, '')} onSubmit={typed => type(timeIn(typed) ?? typed, timeIn(typed) ? '' : TIME_ERROR)} />
            <Button key="noend" label={`No End: ${form.isNoEnd ? 'On' : 'Off'}`} dimColor={!form.isNoEnd}
              onPress={() => update($, setup, was => was && { ...was, isNoEnd: !was.isNoEnd, error: '' })}>
              {form.isNoEnd ? '✓ No End' : 'No End'}
            </Button>
            {until === undefined ? <Text color={form.error === TIME_ERROR ? 'warning' : 'subtle'}>{TIME_ERROR}</Text>
              : <Text>{until === null ? 'Until You Press Stop' : day(until)}</Text>}
            {(form.error === DATE_ERROR || form.error === STORE_ERROR) && <Text color="warning">{form.error.replace('Start', main)}</Text>}
            <Box {...right}>
              {isAuto ? <Text color="subtle">Mode: ✓ Auto</Text> : <Text color="warning" bold={form.error === MODE_ERROR}>{MODE_ERROR}</Text>}
            </Box>
          </Box>
          <Box {...row}>
            {label('May Do Alone:')}
            <Box {...row} gap={room && 'xs'}>{flip('commit', 'Commit')}{flip('push', 'Push and PR')}{flip('merge', 'Merge')}{flip('next', form.may.merge && !form.isPassed ? 'Start Next Chats with Merge' : 'Start Next Chats')}</Box>
            <Box {...right}>
              <Button key="cancel" label="Cancel" onPress={() => update($, setup, () => null)} />
              <Button key="start" label={main} variant="primary" onPress={start} />
            </Box>
          </Box>
        </Box>
      )
    }
    if (form && !kept) return panel(form)
    const edited = tonight && form

    // The bar stands right above the message box, so it grows upwards: what opens stands above it and what was pressed keeps its place.
    // In a narrow window its text breaks into rows. Its buttons stay beside them, in the middle.
    return (
      <Box flexDirection="column" gap={edited ? room : near}>
        {edited && panel(edited)}
        {!edited && lines}
        {tonight?.step === 'copy' && !edited && <Text color="subtle">{nightText(tonight)}</Text>}
        {isHintOpen && <Text color="subtle">≈ is an estimate at Anthropic's list price and not a bill. The limit is your own plan's.</Text>}
        <Box gap="sm" alignItems="center" justifyContent="space-between">
          <Box gap="sm" rowGap="xs" flexWrap="wrap" {...level}>
            <Box gap="sm">
              <Text color={tonight ? 'success' : 'subtle'}>●</Text>
              <Text>{tonight ? `Night Mode Until ${end(tonight.until, 'You Press Stop')}` : 'Night Mode: Off'}</Text>
            </Box>
            {tonight && (tonight.step === 'enter' ? <Text color="warning">Read the Text Below, Then Press Enter</Text>
              : tonight.step === 'copy' ? <Text color="warning">Copy the Night Text and Send It Yourself</Text>
              : tonight.step === 'next' ? <Text color="warning">The Night Text Goes Out With Your Next Message</Text>
              : tonight.step === 'way' ? <Text color="subtle">{e.props.isWorking ? 'The Night Text Goes Out After This Answer' : 'The Night Text Is Going Out'}</Text>
              : <Text color="subtle">{allowed(tonight.may, tonight.isPassed)}</Text>)}
            <Text color="subtle">v{VERSION}</Text>
            {money}
          </Box>
          <Box gap="sm" flexShrink={0}>
            {!edited && opener}
            {tonight?.step === 'copy' && !edited && <Button key="copy" label="Copy" variant="primary" onPress={press => $.ui.copy({ text: nightText(tonight), surface: press.surface })} />}
            {tonight && <Button key="stop" label="Stop" onPress={() => finish($, 'stopped')} />}
            {/* Edit stands where Start was, so a double click on Start opens it and never stops the night */}
            {tonight ? <Button key="edit" label="Edit" onPress={open} /> : <Button key="setup" label="Set Up" onPress={open} />}
          </Box>
        </Box>
      </Box>
    )
  })
}
