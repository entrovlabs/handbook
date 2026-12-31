import type { On } from 'claude-code'
import { expect, mock, test as kit } from 'claude-code/testing'
import type { Engine, Plugin, TestBody, TestOptions } from 'claude-code/testing'

import type { May, Night } from '../types'
import { CARD, CHANGED, COPIED, GONE, nightText, OVER as ENDED, rulesText, VERSION } from '../hooks/words'

const at = (...parts: [number, number, number, number, number]) => new Date(...parts).getTime()
const EVENING = at(2026, 11, 27, 23, 5)
const ONE = at(2026, 11, 28, 13, 0)
const HOUR = 3600_000
const MINUTE = 60_000
const LATE = ONE - 2 * MINUTE // for a night that ends in the test: the mod looks every minute and a whole night has 835 of them
const ALL: May = { commit: true, push: true, next: true }
const TEXT = nightText({ until: ONE, may: ALL })
const OPEN_TEXT = nightText({ until: null, may: ALL })
/** A night without an end that began three days ago in another chat. It runs while this key is in the store. */
const SINCE = EVENING - 72 * HOUR
const OPEN: Night = { until: null, since: SINCE, may: ALL, step: 'sent' }
const KEY = `open:${SINCE}`
const BAR = {
  plugin: 'night-mode', component: 'AbovePrompt', surface: 'desktop',
  props: { bodyColumns: 120, maxRows: 12, isWorking: false, hasSurvey: false, isCollapsed: false, scroll: { offset: 0, bodyRows: 12 }, view: {} },
} as const
const DELETE = { tool: 'Bash', input: { command: 'rm -rf old-build' }, tool_use_id: 't1' }
const OURS = { kind: 'plugin', name: 'night-mode', asUser: true }
const YOURS = { kind: 'unclassified' } // how Claude Code marks the person's own message as it enters
const PICTURE = { type: 'image', source: { type: 'base64', media_type: 'image/png', data: 'iVBORw0KGgo=' } }
/** A chat that is under way. */
const TALK = [{ role: 'user', text: 'Build the header.', toolUses: [] }, { role: 'assistant', text: 'Done.', toolUses: [] }]

type World = {
  now?: number; kept?: Night; mode?: string; box?: string; isBoxHidden?: boolean; isFilled?: boolean; isListBroken?: boolean; isUsageBroken?: boolean; isBoxBroken?: boolean
  list?: object; isStoreBroken?: boolean; isRefused?: boolean; isHeld?: boolean; isBlocked?: (text: string) => boolean; isSlow?: boolean; isLocked?: boolean; isQuick?: boolean; openedAt?: number; isCompactSkipped?: boolean; during?: () => Promise<unknown>; atRead?: () => Promise<unknown>; only?: string; rows?: object[]; platform?: string; verdict?: object; store?: Record<string, unknown>; id?: string; isChild?: boolean; session?: string | null; started?: string; usage?: object[]
}

/** The kit stops a test after 5 seconds. On a busy computer the first one, which also loads the mod, took longer, so here each gets 30. */
const test = (name: string, body: TestBody, options: TestOptions = {}) => kit(name, { timeoutMs: 30_000, ...options }, body)

/** Stands for Claude Code beneath the mod. Returns what the mod did to it. */
function world(on: On, given: World = {}) {
  const seen = {
    box: given.box ?? '', fills: 0, copied: '', commands: [] as string[], store: new Map(Object.entries(given.store ?? {})),
    sent: [] as { text: string; origin: object }[], isStateBroken: false, answer: () => {}, clear: () => {}, resume: (_: unknown) => {},
  }
  const held = new Promise<void>(resolve => { seen.answer = resolve })
  const usages = [...(given.usage ?? [])]
  const clock = mock.clock(on, { now: given.now ?? EVENING })
  const session = mock.session(on)
  mock.env(on, { ...(given.id && { CLAUDE_CODE_HOST_SESSION_ID: given.id }), ...(given.isChild && { CLAUDE_CODE_CHILD_SESSION: '1' }) })
  on('session.id', () => (given.session === null ? { deny: 'no answer' } : { value: given.session ?? 'session-first' }))
  on('store.get', (_, e) => (given.isStoreBroken ? { deny: 'no answer' } : { value: seen.store.get(e.key) }))
  on('store.set', (_, e) => { if (given.isLocked) return { deny: 'another chat holds it' }; seen.store.set(e.key, e.value); return { value: undefined } })
  on('store.delete', (_, e) => { if (given.isStoreBroken || given.isLocked) return { deny: 'no answer' }; seen.store.delete(e.key); return { value: undefined } })
  on('state.get', { plugin: 'engine' }, () => ({ value: { value: given.mode ?? 'auto', version: 1 } }))
  /** What a restart brings back. As in Claude Code a write counts only when nobody wrote in between. A bar that is already drawn doesn't notice it. */
  const bringBack = (key: 'night', kept: unknown) => {
    let held = { value: kept, version: 1 }
    seen.resume = value => { held = { value, version: held.version + 1 } }
    seen.clear = () => seen.resume(undefined)
    on('state.get', { plugin: 'night-mode', key }, () => ({ value: held }) as never)
    on('state.set', { plugin: 'night-mode', key }, (_, e) => {
      const isSet = e.ifVersion === undefined || e.ifVersion === held.version
      if (isSet) held = { value: e.value, version: held.version + 1 }
      return { value: { isSet, version: held.version } } as never
    })
  }
  if (given.kept) bringBack('night', given.kept)
  if (given.list) bringBack('skipped' as never, given.list)
  on('state.get', { plugin: 'night-mode', key: 'night' }, (_, e, next) => seen.isStateBroken ? ({ deny: 'no answer' }) : next(e))
  if (given.isListBroken) on('state.set', { plugin: 'night-mode', key: 'skipped' }, () => ({ deny: 'no room' }))
  // The clock stands still in a test, so a person who takes their time has opened Set Up long ago
  if (!given.isQuick) on('state.set', { plugin: 'night-mode', key: 'setup' }, (_, e, next) => next(e.value ? { ...e, value: { ...(e.value as object), openedAt: given.openedAt ?? 0 } } as never : e))
  on('prompt.read', async () => { await given.atRead?.(); return given.isBoxBroken ? Promise.reject(new Error('no answer')) : ({ value: { text: given.isBoxHidden ? '' : seen.box, cursor: 0 } }) })
  on('prompt.fill', (_, e) => {
    if (given.isFilled === false) return { isFilled: false, refusal: 'no_composer' }
    seen.fills++
    seen.box = e.mode === 'append' ? seen.box + e.text : e.text
    return { isFilled: true }
  })
  on('prompt.submit', async (_, e) => {
    if (e.origin.kind === 'plugin') {
      seen.sent.push({ text: e.text, origin: e.origin })
      const isMeant = !given.only || e.text === given.only
      if (given.isHeld && isMeant) await held
      if (given.isRefused && isMeant) return { drop: 'not now' }
    } else if (given.isSlow) await held // the person's own hooks take their time
    if (given.isBlocked?.(e.text)) return { drop: 'a hook of the person' }
    return { text: e.text }
  })
  on('session.messages', () => ({ value: given.rows ?? TALK }) as never)
  on('session.info', () => ({ value: { platform: given.platform ?? 'windows' } }) as never)
  on('ui.copy', (_, e) => { seen.copied = e.text; return { value: { isCopied: true } } })
  on('command.register', (_, e) => { seen.commands.push(e.name); return { value: { command: e.name } } })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.usage', () => given.isUsageBroken ? Promise.reject(new Error('no answer')) : ({ value: ((usages.length > 1 ? usages.shift() : usages[0]) ?? { cost: { usd: 0 }, rateLimits: [] }) as never }))
  on('turn.complete', () => ({ text: '' }))
  on('tool.check', () => (given.verdict ?? { decision: 'ask', reason: 'This may delete something (rule 67).', hook: 'PreToolUse' }) as never)
  on('classic.PermissionRequest', () => ({}))
  on('tool.call', async () => { await given.during?.(); return { result: [{ type: 'text', text: given.started ?? '' }] } })
  on('session.compact', (_, e) => (given.isCompactSkipped ? { skip: 'not now' } : { messages: e.messages }) as never)
  const notes = () => session.appended().filter(({ door }) => door === 'note').map(({ message }) => (message.content as unknown as { text: string }[]).map(({ text }) => text).join(''))
  const isRules = (text: string) => text.startsWith('The rules of the user')
  /** What Claude was told, and by itself the rules that go with a night text. */
  const told = () => notes().filter(text => !isRules(text))
  const rules = () => notes().filter(isRules)
  return { clock, seen, told, rules }
}

const typed = ($: Engine, args: string, kind = 'composer') =>
  $.command.run({ command: 'night', args, origin: { kind }, presentation: { isFullscreen: false, columns: 120 } } as never)
const begin = ($: Engine) => $.session.start({ cwd: '/', surface: 'desktop', isInteractive: true })
/** The app lets a message into the chat, which can be long after it was sent. Returns what Claude reads. */
const enter = async ($: Engine, text: string, origin: object = OURS) => {
  const row = await $.session.append({ door: 'prompt', origin, uuid: 'u1', message: { type: 'user', role: 'user', content: [{ type: 'text', text }] } } as never)
  return (row as unknown as { message: { content: { text: string }[] } }).message.content.map(block => block.text).join('')
}

test('by day every question goes on as before', async ($, on) => {
  world(on)
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask', hook: 'PreToolUse' })
  expect(await $.classic.PermissionRequest({ tool_name: 'Bash', tool_input: { command: 'x' } })).toEqual({})
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Night Mode: Off' })).toBeDefined()
  expect(await ui.find({ key: 'skipped' })).toBeUndefined()
})

test('Start turns the no on and sends the night text once, as the person\'s own message', async ($, on) => {
  const { seen } = world(on, { box: 'Fix the header first' })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  expect((await ui.find({ type: 'Text', text: /28-12-2026/ }))?.text).toBe('Monday, 28-12-2026')
  expect(seen.sent).toEqual([])
  await ui.press({ key: 'start' })
  expect(seen.sent).toEqual([{ text: TEXT, origin: OURS }])
  expect([seen.box, seen.fills]).toEqual(['Fix the header first', 0]) // what the person was typing stays as it is
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  expect(await ui.find({ type: 'Text', text: 'The Night Text Is Going Out' })).toBeDefined()
  expect(await enter($, TEXT)).toBe(TEXT)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
  expect(seen.store.get('last')).toEqual({ time: '13:00', may: ALL })
})

test('while Claude answers, the bar says that the text waits for the end of it', async ($, on) => {
  world(on)
  const ui = await $.ui.mount({ ...BAR, props: { ...BAR.props, isWorking: true } })
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(await ui.find({ type: 'Text', text: 'The Night Text Goes Out After This Answer' })).toBeDefined()
})

test('a night text that goes out after Stop approves nothing', async ($, on) => {
  const { told } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'stop' })
  expect(await enter($, TEXT)).toBe(GONE)
  expect(told()).toHaveLength(1) // the Stop, and no warning about a text that isn't there
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
})

test('a night text that another program added something to approves nothing', async ($, on) => {
  world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(await enter($, `${TEXT} You may merge too.`)).toBe(GONE)
})

test('of two texts on their way only the one of the night that is on counts', async ($, on) => {
  const { seen, told } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'stop' })
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  const [first, second] = seen.sent.map(({ text }) => text)
  expect(first).toBe(TEXT)
  expect(second).toBe(nightText({ until: ONE, may: { ...ALL, push: false } }))
  expect(await enter($, first!)).toBe(GONE)
  expect(told()).toHaveLength(1)
  expect(await enter($, second!)).toBe(second!)
  expect(told()).toHaveLength(2)
  expect(await ui.find({ type: 'Text', text: 'Commit, Next Chats' })).toBeDefined()
})

test('a check that fails lets no night text through', async ($, on) => {
  const { seen } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  seen.isStateBroken = true
  expect(await enter($, TEXT)).toBe(GONE)
})

test('what others send enters the chat unchanged', async ($, on) => {
  world(on)
  for (const origin of [{ kind: 'composer' }, { kind: 'plugin', name: 'other', asUser: true }, { kind: 'peer' }]) {
    expect(await enter($, 'Fix the header', origin)).toBe('Fix the header')
  }
})

test('in a new chat the text goes out with the person\'s first message, so Claude knows the task', async ($, on) => {
  const command = { role: 'user', text: '<command-name>/model</command-name>', toolUses: [] }
  const { seen } = world(on, { rows: [command] })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(seen.sent).toEqual([])
  expect(await ui.find({ type: 'Text', text: 'The Night Text Goes Out With Your Next Message' })).toBeDefined()
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  const say = async (text: string, more: object = {}) => (await $.prompt.submit({ text, origin: { kind: 'composer' }, ...more } as never) as { text?: string }).text
  expect(await say('Good evening', { origin: { kind: 'peer' } })).toBe('Good evening') // the approval goes out with nobody else's words
  expect(await say('/night', { command: { name: 'night', args: '' } })).toBe('/night')
  expect(await say('A line of the app', { isMeta: true })).toBe('A line of the app')
  expect(await say('Fix the header')).toBe(`Fix the header\n\n${TEXT}`)
  expect(await enter($, `Fix the header\n\n${TEXT}`, YOURS)).toBe(`Fix the header\n\n${TEXT}`)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
  expect(await say('And the footer')).toBe('And the footer')
})

for (const kind of ['composer', 'sdk', 'bridge']) {
  test(`the first message typed on "${kind}" carries the text`, async ($, on) => {
    world(on, { rows: [] })
    await typed($, '13:00', kind)
    expect(await say($, 'Fix the header', { origin: { kind } })).toMatchObject({ text: `Fix the header\n\n${TEXT}` })
  })
}

test('a message that only names night mode is no night text, whoever wrote it', async ($, on) => {
  world(on, { rows: [] })
  await typed($, '13:00')
  const ui = await $.ui.mount(BAR)
  const asked = 'Night mode is on until I stop it, right? Fix the header.'
  expect(await say($, asked, { origin: { kind: 'peer' } })).toMatchObject({ text: asked })
  expect(await ui.find({ type: 'Text', text: 'The Night Text Goes Out With Your Next Message' })).toBeDefined()
  expect(await say($, asked)).toMatchObject({ text: `${asked}\n\n${TEXT}` })
  expect(await say($, 'And the footer')).toMatchObject({ text: 'And the footer' })
})

test('the night text from another chat is not the person\'s: the bar still asks for it', async ($, on) => {
  world(on, { isRefused: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await say($, TEXT, { origin: { kind: 'peer' } })
  expect(await ui.find({ type: 'Text', text: 'Read the Text Below, Then Press Enter' })).toBeDefined()
})

test('while a slow hook still holds the first message, a second one carries no text', async ($, on) => {
  const { seen } = world(on, { rows: [], isSlow: true })
  await typed($, '13:00')
  const ui = await $.ui.mount(BAR)
  const first = say($, 'Fix the header')
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
  const second = say($, 'And the footer')
  seen.answer()
  expect(await first).toMatchObject({ text: `Fix the header\n\n${TEXT}` })
  expect(await second).toMatchObject({ text: 'And the footer' })
})

test('a first message that holds a night text already gets no second one', async ($, on) => {
  world(on, { rows: [] })
  await typed($, '13:00')
  expect(await say($, `Go on with the header.\n\n${TEXT}`)).toMatchObject({ text: `Go on with the header.\n\n${TEXT}` })
  expect(await say($, 'And the footer')).toMatchObject({ text: 'And the footer' })
})

for (const [when, after] of [['Stop', 'Night Mode: Off'], ['Stop and a new Start', 'The Night Text Goes Out With Your Next Message']] as const) {
  test(`${when} while a message with the text is still on its way: it enters without the text`, async ($, on) => {
    const { clock, seen, told } = world(on, { rows: [], isSlow: true })
    const ui = await $.ui.mount(BAR)
    await ui.press({ key: 'setup' })
    await ui.press({ key: 'start' })
    const sent = say($, 'Fix the header')
    await ui.press({ key: 'stop' })
    if (when !== 'Stop') {
      await clock.advance(1000)
      await ui.press({ key: 'setup' })
      await ui.press({ key: 'push' })
      await ui.press({ key: 'start' })
    }
    expect(await enter($, `Fix the header\n\n${TEXT}`, YOURS)).toBe('Fix the header')
    expect(told()).toEqual([expect.stringContaining('The user stopped night mode')]) // no warning about a text that isn't there
    seen.answer()
    await sent
    expect(await ui.find({ type: 'Text', text: after })).toBeDefined()
  })
}

for (const [where, message] of [['message', { type: 'user' }], ['message that waited behind an answer', { type: 'attachment', name: 'queued_command' }]] as const) {
  test(`taking the text out of a ${where} leaves everything else in it`, async ($, on) => {
    world(on, { rows: [] })
    await typed($, '13:00')
    await say($, 'Fix the header')
    await typed($, 'off')
    const others = [{ type: 'text', text: 'as in this file' }, ...(message.type === 'user' ? [PICTURE] : [])]
    const content = (text: string) => [{ type: 'text', text }, ...others]
    const row = await $.session.append({
      door: message.type === 'user' ? 'prompt' : 'delivery', origin: YOURS, uuid: 'u1', message: { ...message, role: 'user', content: content(`Fix the header\n\n${TEXT}`) },
    } as never) as unknown as { message: { content: object[] } }
    expect(row.message.content).toEqual(content('Fix the header'))
  })
}

test('a check that fails takes the text out of a message too, and never costs the message', async ($, on) => {
  const { seen } = world(on, { rows: [] })
  await typed($, '13:00')
  await say($, 'Fix the header')
  seen.isStateBroken = true
  expect(await enter($, `Fix the header\n\n${TEXT}`, YOURS)).toBe('Fix the header')
  expect(await enter($, 'And the footer', YOURS)).toBe('And the footer')
})

const WAYS: [string, World][] = [['by itself', {}], ['with the first message', { rows: [] }], ['by hand', { isRefused: true }]]
for (const [how, given] of WAYS) {
  test(`a second night whose text goes out ${how}: Claude reads that the stop was about the one before`, async ($, on) => {
    const { told } = world(on, given)
    const ui = await $.ui.mount(BAR)
    const start = async () => { await ui.press({ key: 'setup' }); await ui.press({ key: 'start' }) }
    const arrive = async () => {
      if (how === 'by itself') return enter($, TEXT)
      if (how === 'by hand') return enter($, TEXT, YOURS)
      await say($, 'Fix the header')
      return enter($, `Fix the header\n\n${TEXT}`, YOURS)
    }
    await start()
    expect(await arrive()).toContain(TEXT)
    expect(told()).toEqual([]) // the first night needs no such line
    await ui.press({ key: 'stop' })
    await start()
    expect(told()).toEqual([expect.stringContaining('The user stopped night mode')])
    expect(await arrive()).toContain(TEXT)
    // Claude Code puts both lines behind the text, in this order. The first alone would read as if the new night was over
    expect(told()).toEqual([expect.stringContaining('The user stopped night mode'), expect.stringContaining('was about an earlier night mode')])
  })
}

test('a text the app refuses is in the box, and only the person sends it', async ($, on) => {
  const { seen } = world(on, { isRefused: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(seen.box).toBe(TEXT)
  expect(await ui.find({ type: 'Text', text: 'Read the Text Below, Then Press Enter' })).toBeDefined()
  await $.prompt.submit({ text: seen.box, origin: { kind: 'composer' } } as never)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
})

test('a text from the box counts as sent, also when the person shortened it first', async ($, on) => {
  const { seen } = world(on, { isRefused: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await say($, seen.box.replace(' Leave me a summary at the end.', ''))
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
})

test('a text the app refuses only after Stop stays out of the box', async ($, on) => {
  const { seen } = world(on, { isHeld: true, isRefused: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'stop' })
  seen.answer()
  expect(await ui.find({ type: 'Text', text: 'Night Mode: Off' })).toBeDefined()
  expect([seen.sent.length, seen.box]).toEqual([1, ''])
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
})

test('a text the app refuses only after a newer night began stays out of the box', async ($, on) => {
  const { clock, seen } = world(on, { isHeld: true, isRefused: true, only: TEXT })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'stop' })
  await clock.advance(1000)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  seen.answer()
  expect(await ui.find({ type: 'Text', text: 'The Night Text Is Going Out' })).toBeDefined()
  expect([seen.sent.length, seen.box]).toEqual([2, ''])
})

test('a message that a slow hook blocks in the end changes nothing in a newer night', async ($, on) => {
  const { clock, seen } = world(on, { isRefused: true, only: TEXT, isSlow: true, isBlocked: text => text === TEXT })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  const sent = say($, TEXT) // from the message box
  await ui.press({ key: 'stop' })
  await clock.advance(1000)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  seen.answer()
  expect(await sent).toEqual({ drop: 'a hook of the person' })
  expect(await ui.find({ type: 'Text', text: 'The Night Text Is Going Out' })).toBeDefined()
})

test('a text the app refuses after the person sent it by hand stays out of the box too', async ($, on) => {
  const { seen } = world(on, { isHeld: true, isRefused: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await say($, TEXT)
  seen.answer()
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
  expect(seen.box).toBe('')
})

test('a box that cannot be read: the text is there to copy, and the next night starts all the same', async ($, on) => {
  world(on, { isRefused: true, isBoxBroken: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(await ui.find({ key: 'copy' })).toBeDefined()
  expect((await typed($, '9:05')).text).toContain('Night Mode Until Monday, 28-12-2026, 09:05.')
  expect((await $.tool.check(DELETE)).reason).toContain('until Monday, 28-12-2026, 09:05')
})

test('a first message that a hook blocks does not use the text up', async ($, on) => {
  world(on, { rows: [], isBlocked: text => text.startsWith('My password') })
  await typed($, '13:00')
  const say = (text: string) => $.prompt.submit({ text, origin: { kind: 'composer' } } as never)
  expect(await say('My password is 1234')).toEqual({ drop: 'a hook of the person' })
  expect(await say('Fix the header')).toMatchObject({ text: `Fix the header\n\n${TEXT}` })
})

test('after a restart a text that was still on its way is there to copy', async ($, on) => {
  world(on, { kept: { until: ONE, may: ALL, step: 'way' } })
  await begin($)
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ key: 'copy' })).toBeDefined()
})

test('No End runs until Stop', async ($, on) => {
  const { clock, seen, told } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'noend' })
  await ui.press({ key: 'start' })
  expect(seen.sent.map(({ text }) => text)).toEqual([OPEN_TEXT])
  expect(await ui.find({ type: 'Text', text: 'Night Mode Until You Press Stop' })).toBeDefined()
  await clock.advance(5 * MINUTE)
  const no = await $.tool.check(DELETE)
  expect([no.decision, no.reason]).toEqual(['deny', expect.stringContaining('Night mode is on until the user stops it')])
  expect(told()).toEqual([])
  await ui.press({ key: 'stop' })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  expect(told()).toEqual([expect.stringContaining('The user stopped night mode')])
  expect([...seen.store.keys()]).toEqual(['last'])
})

test('Set Up: No End and a time take each other\'s place', async ($, on) => {
  world(on)
  const ui = await $.ui.mount(BAR)
  const look = async () => [(await ui.find({ key: 'noend' }))?.text, (await ui.find({ key: 'until' }))?.props.value, (await ui.find({ type: 'Text', text: /12-2026$|^Until You/ }))?.text]
  await ui.press({ key: 'setup' })
  expect(await look()).toEqual(['No End', '13:00', 'Monday, 28-12-2026'])
  await ui.press({ key: 'noend' })
  expect(await look()).toEqual(['✓ No End', '', 'Until You Press Stop'])
  await ui.input({ key: 'until', text: '', kind: 'submit' }) // Set beside the empty field
  expect(await look()).toEqual(['✓ No End', '', 'Until You Press Stop'])
  await ui.press({ key: 'noend' })
  expect(await look()).toEqual(['No End', '13:00', 'Monday, 28-12-2026'])
  await ui.press({ key: 'noend' })
  await ui.input({ key: 'until', text: '7:30', kind: 'change' })
  expect(await look()).toEqual(['No End', '7:30', 'Monday, 28-12-2026'])
})

test('/night on is No End, and the next night offers the last time again', async ($, on) => {
  const { seen } = world(on)
  await typed($, '9:05')
  await typed($, 'off')
  expect((await typed($, 'on')).text).toBe('Night Mode Until You Stop It. Read the text in the message box, then press Enter.')
  expect(seen.box).toBe(OPEN_TEXT)
  expect(seen.store.get('last')).toEqual({ time: '09:05', may: ALL })
  await typed($, 'off')
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  expect((await ui.find({ key: 'noend' }))?.text).toBe('No End')
})

test('No End runs on after days, and a Stop in another chat ends it here within a minute', async ($, on) => {
  const { clock, seen, told } = world(on, { kept: OPEN, store: { [KEY]: true } })
  await begin($)
  await clock.advance(3 * MINUTE)
  expect(told()).toEqual([])
  seen.store.delete(KEY) // what a Stop in the other chat does
  await clock.advance(MINUTE)
  expect(told()).toEqual([expect.stringContaining('The user stopped night mode')])
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  await clock.advance(3 * MINUTE)
  expect(told()).toHaveLength(1)
})

test('whatever asks first after a Stop elsewhere already asks as usual', async ($, on) => {
  world(on, { kept: OPEN })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
})

test('Stop here ends No End for its other chats too', async ($, on) => {
  const { seen } = world(on, { kept: OPEN, store: { [KEY]: true } })
  await typed($, 'off')
  expect(seen.store.has(KEY)).toBe(false)
})

test('a store that cannot be read ends nothing', async ($, on) => {
  const { told } = world(on, { kept: OPEN, isStoreBroken: true })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  expect(told()).toEqual([])
})

test('Stop with a store that fails: it is over here and Claude knows', async ($, on) => {
  const { told } = world(on, { kept: OPEN, isStoreBroken: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'stop' }).catch(() => {})
  expect(told()).toEqual([expect.stringContaining('The user stopped night mode')])
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
})

test('Stop while another chat holds the store still reaches the other chats', async ($, on) => {
  const given: World = { kept: OPEN, store: { [KEY]: true } }
  const { clock, seen, told } = world(on, given)
  given.isLocked = true
  await typed($, 'off')
  await clock.advance(MINUTE)
  expect([told().length, seen.store.has(KEY)]).toEqual([1, true])
  given.isLocked = false
  await clock.advance(MINUTE)
  expect([told().length, seen.store.has(KEY)]).toEqual([1, false])
})

test('a store that another chat holds costs no night with a time', async ($, on) => {
  const { seen } = world(on, { isLocked: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(seen.sent).toHaveLength(1)
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
})

test('a store file that nobody can read costs neither the figures nor a night with a time', async ($, on) => {
  world(on, { isStoreBroken: true, id: 'local_1', usage: [{ cost: { usd: 3 }, rateLimits: [] }] })
  const ui = await $.ui.mount(BAR)
  await begin($)
  expect(await ui.find({ type: 'Text', text: '≈ $3.00 (Last $0.00)' })).toBeDefined()
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  await ui.press({ key: 'stop' })
  expect((await typed($, '13:00')).text).toContain('Night Mode Until Monday, 28-12-2026, 13:00.')
})

test('No End needs the store: it says so and leaves the night that is on', async ($, on) => {
  const given: World = {}
  const { told } = world(on, given)
  await typed($, '13:00')
  given.isLocked = true
  expect(await typed($, 'on')).toEqual({ text: 'Could Not Save. Try Again' })
  expect((await $.tool.check(DELETE)).reason).toContain('until Monday, 28-12-2026, 13:00')
  expect(told()).toEqual([])
  await typed($, 'off')
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'noend' })
  await ui.press({ key: 'start' })
  expect((await ui.find({ type: 'Text', text: 'Could Not Save. Try Again' }))?.props.color).toBe('warning')
  given.isLocked = false
  await ui.press({ key: 'start' })
  expect(await ui.find({ type: 'Text', text: 'Night Mode Until You Press Stop' })).toBeDefined()
})

test('a new night ends the one before, also in the chats that one started', async ($, on) => {
  const { seen, told } = world(on, { kept: OPEN, store: { [KEY]: true } })
  await typed($, '13:00')
  expect(seen.store.has(KEY)).toBe(false)
  expect(told()).toEqual([expect.stringContaining('The user changed night mode')])
  expect((await $.tool.check(DELETE)).reason).toContain('until Monday, 28-12-2026, 13:00')
})

test('a second No End at the same moment runs on', async ($, on) => {
  const { seen } = world(on)
  await typed($, 'on')
  await typed($, 'on')
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  expect([...seen.store.keys()].filter(key => key.startsWith('open:'))).toHaveLength(1)
})

test('a wrong time or another mode starts nothing and says what to do', async ($, on) => {
  const { seen } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.input({ key: 'until', text: '25:00', kind: 'change' })
  await ui.press({ key: 'start' })
  expect((await ui.find({ type: 'Text', text: 'Type the Time as 13:00' }))?.props.color).toBe('warning')
  expect([seen.box, seen.sent]).toEqual(['', []])
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  await ui.input({ key: 'until', text: '7:30', kind: 'change' })
  expect((await ui.find({ type: 'Text', text: /12-2026/ }))?.text).toBe('Monday, 28-12-2026')
  await ui.press({ key: 'cancel' })
  expect(await ui.find({ key: 'setup' })).toBeDefined()
})

test('Start sends the date that was on the screen. Once that is over it shows the new one first', async ($, on) => {
  const { clock, seen } = world(on, { now: ONE - MINUTE })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  const shown = async () => (await ui.find({ type: 'Text', text: /12-2026$/ }))?.text
  expect(await shown()).toBe('Monday, 28-12-2026')
  await clock.advance(2 * MINUTE)
  await ui.press({ key: 'start' })
  expect(seen.sent).toEqual([])
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  expect(await shown()).toBe('Tuesday, 29-12-2026')
  expect((await ui.find({ type: 'Text', text: 'New Date. Press Start Again' }))?.props.color).toBe('warning')
  await ui.press({ key: 'start' })
  expect(seen.sent.map(({ text }) => text)).toEqual([nightText({ until: ONE + 24 * HOUR, may: ALL })])
})

test('a double click on Start starts one night', async ($, on) => {
  const { seen, told } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await Promise.all([ui.press({ key: 'start' }), ui.press({ key: 'start' })])
  expect(seen.sent).toHaveLength(1)
  expect(told()).toEqual([])
})

test('a switch pressed right before Start counts', async ($, on) => {
  const { seen } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await Promise.all([ui.press({ key: 'push' }), ui.press({ key: 'start' })])
  expect(seen.sent.map(({ text }) => text)).toEqual([nightText({ until: ONE, may: { ...ALL, push: false } })])
})

test('the time field only takes the time over, so one button starts the night', async ($, on) => {
  const { seen } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  const field = async () => (await ui.find({ key: 'until' }))?.props
  expect((await field())?.submitLabel).toBe('Set') // the desktop app draws this word as a button beside the field
  await ui.input({ key: 'until', text: '7:30', kind: 'submit' })
  expect((await field())?.value).toBe('07:30')
  await ui.input({ key: 'until', text: '25:00', kind: 'submit' })
  expect((await ui.find({ type: 'Text', text: 'Type the Time as 13:00' }))?.props.color).toBe('warning')
  expect([seen.box, seen.sent]).toEqual(['', []])
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
})

type Node = { type: string; props?: Record<string, unknown>; children?: (Node | string)[] }
/** The boxes around the element with this key, from the outermost in. */
function around(node: Node, key: string): Node[] | undefined {
  if (node.props?.key === key) return []
  for (const child of node.children ?? []) {
    const inner = typeof child === 'string' ? undefined : around(child, key)
    if (inner) return [node, ...inner]
  }
}
const root = async (ui: { findAll: Function }): Promise<Node> => (await ui.findAll({ type: 'Box' }))[0]
/** The row that a button stands in and the box that holds it there with its neighbours. */
const place = async (ui: { findAll: Function }, key: string) => around(await root(ui), key)!.slice(-2).map(({ props, children }) => ({ ...props, children }) as Record<string, any>) as [Record<string, any>, Record<string, any>]

// near: between rows of buttons that belong together. far: between the two parts of Set Up. close: between rows of text.
// For VS Code Claude Code itself turns a step into lines of text.
for (const [surface, near, far, close, edge] of [['desktop', 'md', 'lg', 'xs', 'xs'], ['vscode', 1, 1, 0, 1], ['terminal', 0, 0, 'xs', 0]] as const) {
  test(`${surface}: rows of buttons keep apart, and the time and the switches share an edge`, async ($, on) => {
    world(on, { isRefused: true, isFilled: false })
    const ui = await $.ui.mount({ ...BAR, surface })
    const boxes = () => ui.findAll({ type: 'Box' })
    const down = ({ props }: { props?: Record<string, unknown> }) => props?.rowGap ?? props?.gap
    expect(down(await root(ui))).toBe(near)
    await ui.press({ key: 'setup' })
    expect(down(await root(ui))).toBe(far)
    const broken = (await boxes()).filter(({ props }) => props.flexWrap)
    expect(broken.length).toBeGreaterThan(3)
    expect([...new Set(broken.map(box => down(box)))]).toEqual([near])
    const labels = (await boxes()).filter(({ props }) => props.minWidth !== undefined)
    expect(labels.map(({ text, props }) => [text, props.minWidth])).toEqual([['Until:', 13], ['May Do Alone:', 13]])
    await ui.press({ key: 'start' })
    await $.tool.check(DELETE)
    await ui.press({ key: 'skipped' })
    expect(down(await root(ui))).toBe(near)
    const list = (await boxes()).filter(({ props, text }) => props.flexDirection === 'column' && text.startsWith('23:05'))
    expect(list.map(box => down(box))).toEqual([near, near]) // the whole bar begins with it
  })

  test(`${surface}: in a narrow window the bar's buttons stay beside its text, which breaks into close rows`, async ($, on) => {
    world(on, { usage: [{ cost: { usd: 3.71 }, rateLimits: [] }] })
    await begin($)
    const ui = await $.ui.mount({ ...BAR, surface })
    const stands = async (key: string) => {
      const [row, buttons] = await place(ui, key)
      expect(row).toMatchObject({ alignItems: 'center', justifyContent: 'space-between' })
      expect([row.flexWrap, buttons.flexShrink]).toEqual([undefined, 0])
      const [says, ...rest] = row.children
      expect(rest).toHaveLength(1)
      expect(says.props).toMatchObject({ flexWrap: 'wrap', rowGap: close })
      const text = JSON.stringify(says)
      expect([text.includes('Night Mode'), text.includes('≈')]).toEqual([true, true])
      // the dot never stands alone in a row
      expect([says.children[0].props?.flexWrap, says.children[0].children.length]).toEqual([undefined, 2])
    }
    await stands('setup')
    await ui.press({ key: 'setup' })
    await ui.press({ key: 'start' })
    await $.tool.check(DELETE)
    await stands('stop')
    await stands('skipped')
  })

  test(`${surface}: where a row breaks, its buttons stay at the right edge, and a long path can't push the × out`, async ($, on) => {
    world(on)
    const ui = await $.ui.mount({ ...BAR, surface })
    const atRight = async (key: string) => {
      const [row, buttons] = await place(ui, key)
      expect(row.flexWrap).toBe('wrap')
      expect(buttons).toMatchObject({ flexGrow: 1, justifyContent: 'flex-end', flexWrap: 'wrap', rowGap: near })
      expect(row.children.at(-1).props).toMatchObject({ flexGrow: 1 })
    }
    await ui.press({ key: 'setup' })
    await atRight('start')
    const mode = (await ui.findAll({ type: 'Box' })).filter(({ text }) => text === 'Mode: ✓ Auto')
    expect(mode.map(({ props }) => [props.flexGrow, props.justifyContent])).toEqual([[1, 'flex-end']])
    await ui.press({ key: 'start' })
    await $.tool.check(DELETE)
    await ui.press({ key: 'skipped' })
    await atRight('close')
    const line = around(await root(ui), 'remove0')!.at(-1)!
    expect((line.children![0] as Node).props).toMatchObject({ overflow: 'hidden' })
  })

  test(`${surface}: only Set Up has room on all four sides`, async ($, on) => {
    world(on, { isRefused: true, isFilled: false })
    const ui = await $.ui.mount({ ...BAR, surface })
    const inside = async () => { const { padding, paddingX } = (await root(ui)).props!; return padding ?? paddingX ?? 0 }
    expect(await inside()).toBe(0)
    await ui.press({ key: 'setup' })
    expect(await inside()).toBe(edge)
    await ui.press({ key: 'start' })
    expect(await inside()).toBe(0)
  })
}

test('what opens stands above the bar, so the pressed ? and the buttons keep their place', async ($, on) => {
  world(on, { isRefused: true, isFilled: false, usage: [{ cost: { usd: 3.71 }, rateLimits: [] }] })
  await begin($)
  const ui = await $.ui.mount(BAR)
  const all = async () => (await ui.findAll({ type: 'Box' }))[0]!.text
  await ui.press({ key: 'hint' })
  expect((await all()).indexOf('≈ is an estimate')).toBe(0)
  await ui.press({ key: 'hint' })
  expect(await all()).not.toContain('≈ is an estimate')
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect((await all()).indexOf(TEXT)).toBe(0) // the text to copy
})

for (const [surface, platform, room] of [['desktop', 'windows', 0.3], ['desktop', 'macos', undefined], ['vscode', 'windows', undefined], ['terminal', 'windows', undefined]] as const) {
  test(`${surface} on ${platform}: the text of the bar ${room ? 'has a little room under it, so it stands level' : 'needs no room under it'}`, async ($, on) => {
    world(on, { platform, usage: [{ cost: { usd: 3.71 }, rateLimits: [] }] })
    await begin($)
    const ui = await $.ui.mount({ ...BAR, surface })
    /** The boxes with room under them, each by how its text begins. */
    const lifted = async () => (await ui.findAll({ type: 'Box' })).filter(({ props }) => props.paddingBottom !== undefined).map(({ text, props }) => [text.slice(0, 5), props.paddingBottom])
    const bar = room ? [['●Nigh', room]] : []
    expect(await lifted()).toEqual(bar)
    await ui.press({ key: 'setup' })
    expect(await lifted()).toEqual([]) // there the labels line up with the field and the buttons beside them
    await ui.press({ key: 'start' })
    expect(await lifted()).toEqual(bar)
  })
}

test('it starts only in Auto', async ($, on) => {
  const { seen } = world(on, { mode: 'default' })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  const missing = async () => (await ui.find({ type: 'Text', text: 'Switch to Auto Below the Message Box First' }))?.props.bold
  expect(await missing()).toBe(false)
  await ui.press({ key: 'start' })
  expect(await missing()).toBe(true)
  expect(await typed($, '13:00')).toEqual({ text: 'Switch to Auto Below the Message Box First' })
  expect([seen.box, seen.sent]).toEqual(['', []])
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
})

test('the switches: push needs commit, and what is off is not approved', async ($, on) => {
  const { seen } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'commit' })
  expect((await ui.find({ key: 'push' }))?.text).toBe('Push and PR')
  await ui.press({ key: 'next' })
  await ui.press({ key: 'start' })
  expect(seen.sent[0]?.text).toBe(nightText({ until: ONE, may: { commit: false, push: false, next: false } }))
})

const ASKED: [string, World['verdict'], object][] = [
  ['the delete check', undefined, DELETE],
  ['a rule', { decision: 'ask', rule: 'Bash(git push:*)' }, { ...DELETE, input: { command: 'git push' } }],
  ['another mod', { decision: 'ask', plugin: 'other' }, DELETE],
  ['a question card', { decision: 'ask' }, { tool: 'AskUserQuestion', input: { questions: [{ question: 'Which colour?' }] }, tool_use_id: 't2' }],
  ['a plan', { decision: 'ask' }, { tool: 'ExitPlanMode', input: {}, tool_use_id: 't3' }],
  ['a new-chat card', { decision: 'allow' }, { tool: CARD, input: { initiation: 'offer', title: 'C4 Leaf Health: Tasks 5-7' }, tool_use_id: 't4' }],
  ['a subagent', undefined, { ...DELETE, agentId: 'a1' }],
]
for (const [who, verdict, asked] of ASKED) {
  test(`at night ${who} gets a no and a line on the list`, async ($, on) => {
    world(on, { verdict })
    await typed($, '13:00')
    const no = await $.tool.check(asked as never)
    expect(no.decision).toBe('deny')
    expect(no.reason).toContain('Night mode is on until Monday, 28-12-2026, 13:00')
    const ui = await $.ui.mount(BAR)
    expect((await ui.find({ key: 'skipped' }))?.text).toBe('1 Skipped')
  })
}

const LEFT: [string, World['verdict'], object][] = [
  ['what auto mode decides itself', { decision: 'ask' }, DELETE],
  ['what is allowed', { decision: 'allow' }, DELETE],
  ['what is refused already', { decision: 'deny', reason: 'a rule' }, DELETE],
  ['a new-chat card that is refused already', { decision: 'deny', reason: 'a rule' }, { tool: CARD, input: { initiation: 'offer' }, tool_use_id: 't6' }],
  ['a chat started without a card', { decision: 'allow' }, { tool: CARD, input: { initiation: 'user_asked' }, tool_use_id: 't5' }],
]
for (const [what, verdict, asked] of LEFT) {
  test(`at night ${what} is left alone`, async ($, on) => {
    world(on, { verdict })
    await typed($, '13:00')
    expect(await $.tool.check(asked as never)).toEqual(verdict)
    const ui = await $.ui.mount(BAR)
    expect(await ui.find({ key: 'skipped' })).toBeUndefined()
  })
}

test('at night the catch-all refuses whatever would still wait', async ($, on) => {
  world(on)
  await typed($, '13:00')
  const no = await $.classic.PermissionRequest({ tool_name: 'WebFetch', tool_input: { url: 'https://example.com' } })
  expect(no).toMatchObject({ decision: { behavior: 'deny' } })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  expect(await ui.find({ type: 'Text', text: 'WebFetch: https://example.com' })).toBeDefined()
})

test('the end takes effect by itself and tells Claude once', async ($, on) => {
  const { clock, told } = world(on, { now: LATE })
  await begin($)
  await typed($, '13:00')
  await clock.advance(ONE - LATE - 1000)
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  expect(told()).toHaveLength(0)
  await clock.advance(2000)
  expect(told()).toHaveLength(1) // before anything asks, so the chat hears of the end also when it does nothing
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  expect(told()).toHaveLength(1)
  expect(told()[0]).toContain('Night mode ended on Monday, 28-12-2026, 13:00')
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Night Mode: Off' })).toBeDefined()
  expect((await ui.find({ key: 'skipped' }))?.text).toBe('1 Skipped')
})

test('after a restart the night goes on and still ends by itself', async ($, on) => {
  const { clock, told } = world(on, { now: LATE, kept: { until: ONE, may: ALL, step: 'sent' } })
  await begin($)
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  await clock.advance(ONE - LATE + 1000)
  expect(told()).toHaveLength(1)
})

test('a chat that /resume opens in a running terminal hears of its end too', async ($, on) => {
  const { clock, seen, told } = world(on, { now: LATE, kept: OPEN })
  seen.clear() // another chat stands there first
  await begin($)
  seen.resume({ until: ONE, since: EVENING, may: ALL, step: 'sent' }) // its night comes back and nothing starts anew
  await clock.advance(ONE - LATE + MINUTE)
  expect(told()).toEqual([expect.stringContaining('Night mode ended on Monday, 28-12-2026, 13:00')])
})

test('an end that passed while the laptop slept is told once, however many ask at that moment', async ($, on) => {
  const { told } = world(on, { now: ONE + HOUR, kept: { until: ONE, may: ALL, step: 'sent' } })
  const answers = await Promise.all([1, 2, 3, 4].map(n => $.tool.check({ ...DELETE, tool_use_id: `t${n}` })))
  expect(answers.map(({ decision }) => decision)).toEqual(['ask', 'ask', 'ask', 'ask'])
  expect(told()).toHaveLength(1)
})

test('Stop and /night off end it, and Claude is told', async ($, on) => {
  const { told } = world(on)
  await typed($, '13:00')
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'stop' })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  expect(told()[0]).toContain('The user stopped night mode')
  await typed($, '13:00')
  expect(await typed($, 'off')).toEqual({ text: 'Night Mode Is Off' })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  expect(told()).toHaveLength(2)
})

for (const kind of ['plugin', 'peer', 'peer-send-message', 'scheduled-trigger', 'channel', 'task-notification', 'coordinator', 'unclassified', 'auto-continuation']) {
  test(`a run from "${kind}" neither starts nor stops it`, async ($, on) => {
    const { seen } = world(on)
    expect(await typed($, '13:00', kind)).toEqual({ text: 'Night mode starts and stops only when you press or type it yourself.' })
    expect([seen.box, seen.sent]).toEqual(['', []])
    expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
    await typed($, '13:00')
    await typed($, 'off', kind)
    expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  })
}

test('the person can type it in the terminal, in the app and on the phone', async ($, on) => {
  world(on)
  for (const kind of ['composer', 'sdk']) {
    expect((await typed($, '13:00', kind)).text).toBe('Night Mode Until Monday, 28-12-2026, 13:00. Read the text in the message box, then press Enter.')
    await typed($, 'off', kind)
  }
  // a phone shows neither the bar nor the box, so the text comes back with the answer. Claude reads that too, so it says what counts
  // and asks Claude Code to keep it out of what Claude reads
  expect(await typed($, '13:00', 'bridge')).toEqual({ text: `Night Mode Until Monday, 28-12-2026, 13:00. Nothing is approved yet. Send this text yourself:\n\n${TEXT}`, isTextDisplayOnly: true })
  expect(await typed($, 'off', 'bridge')).toEqual({ text: 'Night Mode Is Off' })
  expect((await typed($, '')).text).toBe('Night Mode Is Off. Type /night 13:00, /night on or /night off.')
  expect((await typed($, 'tomorrow')).text).toBe('Type the Time as 13:00')
})

test('typed in a new chat, on the phone too: the answer says when the text goes out', async ($, on) => {
  world(on, { rows: [] })
  for (const kind of ['composer', 'bridge']) {
    expect((await typed($, '13:00', kind)).text).toBe('Night Mode Until Monday, 28-12-2026, 13:00. The night text goes out with your next message.')
    await typed($, 'off', kind)
  }
})

test('a box that cannot be filled: the text is there to copy', async ($, on) => {
  const { seen } = world(on, { isFilled: false })
  // the bar has the text. The answer hasn't, since Claude reads it and could take the text for a yes that nobody sent
  expect((await typed($, '13:00')).text).toBe('Night Mode Until Monday, 28-12-2026, 13:00. Copy the night text from the bar and send it yourself.')
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: TEXT })).toBeDefined()
  await ui.press({ key: 'copy' })
  expect(seen.copied).toBe(TEXT)
})

test('a draft in the box stays above the text', async ($, on) => {
  const { seen } = world(on, { box: 'Fix the header first' })
  await typed($, '9:05')
  await typed($, 'off')
  await typed($, '13:00')
  expect(seen.box).toBe(`Fix the header first\n\n${TEXT}`)
})

test('Stop takes an unsent night text out of the box again and leaves the rest', async ($, on) => {
  const { seen } = world(on, { box: 'Fix the header first' })
  await typed($, '13:00')
  await typed($, 'off')
  expect(seen.box).toBe('Fix the header first')
  await typed($, '13:00')
  seen.box = 'My next message' // the text is sent and the person types on
  const { fills } = seen
  await typed($, 'off')
  expect([seen.box, seen.fills]).toEqual(['My next message', fills])
})

for (const how of ['Stop', 'the end']) {
  test(`a draft that only names night mode stays whole at ${how}`, async ($, on) => {
    const { clock, seen, told } = world(on, { now: LATE })
    await begin($)
    await typed($, '13:00')
    const draft = 'The bar said "Night mode is on until Monday" all night. Please change that wording.'
    seen.box = draft
    if (how === 'Stop') await typed($, 'off')
    else await clock.advance(ONE - LATE + MINUTE)
    expect(told()).toHaveLength(1)
    expect(seen.box).toBe(draft)
  })
}

test('a night text sent by hand that enters after the end is no fresh approval', async ($, on) => {
  const { told } = world(on)
  await enter($, TEXT, YOURS) // night mode was never on here, such as in a chat that another one started: its note can come later
  await typed($, '13:00')
  await enter($, TEXT, YOURS)
  expect(told()).toEqual([])
  await typed($, 'off')
  await enter($, 'good morning', YOURS)
  expect(told()).toHaveLength(1)
  expect(await enter($, ` ${TEXT}\n`, YOURS)).toBe(` ${TEXT}\n`) // the person's own words stay as they are
  expect(told()).toHaveLength(2)
  expect(told()[1]).toContain('Ask the user before you act on its approval')
})

test('a draft the app does not tell about stays too', async ($, on) => {
  const { seen } = world(on, { box: 'Fix the header first. ', isBoxHidden: true })
  await typed($, '13:00')
  expect(seen.box).toBe(`Fix the header first. ${TEXT}`)
})

test('a list that cannot be written does not cost the no', async ($, on) => {
  world(on, { isListBroken: true, kept: { until: ONE, may: ALL, step: 'sent' } })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  expect(await $.classic.PermissionRequest({ tool_name: 'Bash', tool_input: {} })).toMatchObject({ decision: { behavior: 'deny' } })
})

test('a card the list cannot name gets its no all the same', async ($, on) => {
  world(on, { verdict: { decision: 'ask' } })
  await typed($, '13:00')
  expect(await $.tool.check({ tool: 'AskUserQuestion', input: { questions: [null] }, tool_use_id: 't1' })).toMatchObject({ decision: 'deny' })
})

test('figures that cannot be read do not cost the command', async ($, on) => {
  const { seen } = world(on, { isUsageBroken: true })
  await begin($)
  expect(seen.commands).toEqual(['night'])
})

test('a night that ended while the app was closed does not cost the command either', async ($, on) => {
  const { seen, told } = world(on, { kept: { until: EVENING - 1, may: ALL, step: 'sent' }, isBoxBroken: true })
  await begin($)
  expect(seen.commands).toEqual(['night'])
  expect(told()).toHaveLength(1)
})

test('a chat it starts gets the same night, and only then', async ($, on) => {
  const started = 'Started session "C4 Leaf Health: Tasks 5-7" (session_id: local_11112222-3333, name: leaf). It runs on its own.'
  const { seen } = world(on, { started, verdict: { decision: 'allow' } })
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect(seen.store.has('chat:local_11112222-3333')).toBe(false)
  await typed($, '13:00')
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect(seen.store.get('chat:local_11112222-3333')).toMatchObject({ until: ONE, since: EVENING, may: ALL, step: 'sent' })
})

test('a chat that No End starts belongs to the same night', async ($, on) => {
  const { seen } = world(on, { kept: OPEN, store: { [KEY]: true }, started: '(session_id: local_1)', verdict: { decision: 'allow' } })
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect(seen.store.get('chat:local_1')).toEqual(OPEN)
})

test('the next chat shows its night within a minute when the note comes after its start, and hears of a Stop', async ($, on) => {
  const { clock, seen, told } = world(on, { id: 'local_new' })
  await begin($)
  seen.store.set(KEY, true)
  seen.store.set('chat:local_new', OPEN)
  await clock.advance(MINUTE)
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Night Mode Until You Press Stop' })).toBeDefined()
  seen.store.delete(KEY)
  await clock.advance(MINUTE)
  expect(told()).toEqual([expect.stringContaining('The user stopped night mode')])
})

test('a Stop while the next chat is being started reaches that one too', async ($, on) => {
  const given: World = { kept: OPEN, store: { [KEY]: true }, started: '(session_id: local_1)', verdict: { decision: 'allow' } }
  const { seen } = world(on, given)
  given.during = () => typed($, 'off')
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect([seen.store.has(KEY), seen.store.get('chat:local_1')]).toEqual([false, OPEN]) // that chat finds its night stopped
})

test('a note that cannot be written at once is written a little later', async ($, on) => {
  const given: World = { kept: OPEN, store: { [KEY]: true }, started: '(session_id: local_1)', verdict: { decision: 'allow' }, isLocked: true }
  const { clock, seen } = world(on, given)
  expect(await $.tool.call({ tool: CARD, title: 'C4' } as never)).toMatchObject({ result: [{ text: '(session_id: local_1)' }] })
  given.isLocked = false
  await clock.advance(MINUTE)
  expect(seen.store.get('chat:local_1')).toEqual(OPEN)
})

test('without Start Next Chats nothing is passed on', async ($, on) => {
  const { seen } = world(on, { started: '(session_id: local_1)', verdict: { decision: 'allow' }, store: { last: { time: '13:00', may: { ...ALL, next: false } } } })
  await typed($, '13:00')
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect([...seen.store.keys()]).toEqual(['last'])
})

test('the next chat finds its night, and Stop there holds', async ($, on) => {
  const { seen } = world(on, { id: 'local_new', store: { 'chat:local_new': { until: ONE, may: ALL, step: 'sent' } } })
  await begin($)
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  expect(seen.store.has('chat:local_new')).toBe(false)
  seen.store.set('chat:local_new', { until: ONE, may: ALL, step: 'sent' })
  await typed($, 'off')
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
})

test('the next chat finds its night also when the note comes after its start', async ($, on) => {
  const { seen } = world(on, { id: 'local_new' })
  await begin($)
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  seen.store.set('chat:local_new', { until: ONE, may: ALL, step: 'sent' })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
})

test('a night from another chat takes the place of an open Set Up', async ($, on) => {
  const { seen } = world(on, { id: 'local_new' })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  seen.store.set('chat:local_new', { until: ONE, may: ALL, step: 'sent' })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
  expect(await ui.find({ key: 'stop' })).toBeDefined()
  expect(await ui.find({ key: 'start' })).toBeUndefined()
})

test('the second night of a chat is the first one of the chat it starts', async ($, on) => {
  const { told } = world(on, { id: 'local_new', store: { 'chat:local_new': { until: ONE, may: ALL, step: 'sent', isAgain: true } } })
  expect(await enter($, TEXT, YOURS)).toBe(TEXT) // passed on by the chat that started this one
  expect(told()).toEqual([])
})

for (const step of ['next', 'way', 'enter', 'copy'] as const) {
  test(`a note says no and nothing else, also one that another program wrote with "${step}" in it`, async ($, on) => {
    const { seen } = world(on, { id: 'local_new', store: { 'chat:local_new': { until: ONE, may: ALL, step } } })
    expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'deny' })
    const ui = await $.ui.mount(BAR)
    expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined() // it asks the person for nothing
    expect(await say($, 'Go on.')).toMatchObject({ text: 'Go on.' }) // no approval that this person never gave
    expect(seen.sent).toEqual([])
  })
}

const OVER: [string, Night, string][] = [
  ['stopped', OPEN, 'The user stopped night mode'], ['over', { until: EVENING - 1, since: EVENING - HOUR, may: ALL, step: 'sent' }, 'Night mode ended on Sunday, 27-12-2026, 23:04'],
]
for (const [what, left, words] of OVER) {
  test(`a chat whose night is already ${what} when it finds the note hears of that: its first message can hold the approval`, async ($, on) => {
    const { seen, told } = world(on, { id: 'local_new', store: { 'chat:local_new': left } })
    expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
    expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
    expect(told()).toEqual([expect.stringContaining(words)])
    expect(seen.store.has('chat:local_new')).toBe(false)
  })
}

test('a made-up note that ends in months is not taken', async ($, on) => {
  const { told } = world(on, { id: 'local_new', store: { 'chat:local_new': { until: EVENING + 90 * 24 * HOUR, since: EVENING, may: ALL, step: 'sent' } } })
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  expect(told()).toEqual([])
})

/** A chat with `n` refused deletes in it, a minute apart: file1, file2 and so on. */
async function skips($: Engine, clock: { advance: (ms: number) => Promise<void> }, n: number) {
  for (let i = 1; i <= n; i++) {
    await $.tool.check({ ...DELETE, input: { command: `rm file${i}` }, tool_use_id: `t${i}` })
    await clock.advance(MINUTE)
  }
}
/** What the list shows: its lines as numbers, the count in the bar and what was removed. */
async function look(ui: { findAll: Function; find: Function }) {
  const lines = (await ui.findAll({ type: 'Text', text: /^Delete: rm file/ })).map(({ text }: { text: string }) => Number(text.replace('Delete: rm file', '')))
  return [lines, (await ui.find({ key: 'skipped' }))?.text, (await ui.find({ type: 'Text', text: /Removed$/ }))?.text]
}
const say = ($: Engine, text: string, more: object = {}) => $.prompt.submit({ text, origin: { kind: 'composer' }, ...more } as never)

test('the list opens above the bar, so what was pressed stays in its place, and turns its pages', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 7)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  expect(await look(ui)).toEqual([[1, 2, 3, 4, 5], '7 Skipped', undefined])
  const all = (await ui.findAll({ type: 'Box' }))[0]!.text
  expect(all.indexOf('rm file5')).toBeLessThan(all.indexOf('Clear All')) // its buttons keep their place too while it gets shorter
  expect(all.indexOf('Clear All')).toBeLessThan(all.indexOf('Night Mode Until'))
  await ui.press({ key: 'later' })
  await ui.press({ key: 'later' })
  expect((await look(ui))[0]).toEqual([6, 7])
  await ui.press({ key: 'skipped' })
  expect(await look(ui)).toEqual([[], '7 Skipped', undefined])
})

test('× removes its own line only, and each Undo brings the last one back to its place', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 4)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  expect((await ui.findAll({ type: 'Button', text: '×' })).map(({ props }) => props.label)).toEqual(Array(4).fill('Remove This Line'))
  await ui.press({ key: 'remove1' })
  expect(await look(ui)).toEqual([[1, 3, 4], '3 Skipped', '1 Removed'])
  await ui.press({ key: 'remove0' })
  expect(await look(ui)).toEqual([[3, 4], '2 Skipped', '2 Removed'])
  await ui.press({ key: 'undo' })
  expect(await look(ui)).toEqual([[1, 3, 4], '3 Skipped', '1 Removed'])
  await ui.press({ key: 'undo' })
  expect(await look(ui)).toEqual([[1, 2, 3, 4], '4 Skipped', undefined])
  expect(await ui.find({ key: 'undo' })).toBeUndefined()
})

test('of two lines from the same moment × removes one', async ($, on) => {
  world(on)
  await typed($, '13:00')
  for (const n of [1, 2]) await $.tool.check({ ...DELETE, input: { command: `rm file${n}` }, tool_use_id: `t${n}` })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  await ui.press({ key: 'remove0' })
  expect(await look(ui)).toEqual([[2], '1 Skipped', '1 Removed'])
})

test('a page whose last line goes gives way to the one before', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 6)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  await ui.press({ key: 'later' })
  await ui.press({ key: 'remove0' })
  expect(await look(ui)).toEqual([[1, 2, 3, 4, 5], '5 Skipped', '1 Removed'])
})

test('the list keeps the last 100 lines and says that there were more', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 101)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  expect(await look(ui)).toEqual([[2, 3, 4, 5, 6], '100+ Skipped', undefined])
})

test('Clear All leaves the list open with one Undo for all, and Close closes it', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 7)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  await ui.press({ key: 'later' })
  await ui.press({ key: 'clear' })
  expect(await look(ui)).toEqual([[], '0 Skipped', '7 Removed'])
  // it stays in its place, or Undo would slide under the pointer and a double click would bring everything back
  expect((await ui.find({ key: 'clear' }))?.props.dimColor).toBe(true)
  await ui.press({ key: 'clear' })
  expect(await look(ui)).toEqual([[], '0 Skipped', '7 Removed'])
  await ui.press({ key: 'undo' })
  expect(await look(ui)).toEqual([[6, 7], '7 Skipped', undefined]) // the same page as before
  await ui.press({ key: 'clear' })
  await ui.press({ key: 'close' })
  expect(await look(ui)).toEqual([[], undefined, undefined])
  expect(await ui.find({ key: 'close' })).toBeUndefined()
})

test('the next message makes it final, and a new line opens no list that is empty or closed', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 2)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  await ui.press({ key: 'remove0' })
  await say($, 'good morning')
  expect(await look(ui)).toEqual([[2], '1 Skipped', undefined])
  await ui.press({ key: 'clear' })
  await say($, 'and now the header')
  expect(await look(ui)).toEqual([[], undefined, undefined])
  await skips($, clock, 1)
  expect(await look(ui)).toEqual([[], '1 Skipped', undefined])
  await ui.press({ key: 'skipped' })
  await skips($, clock, 1)
  expect(await look(ui)).toEqual([[1, 1], '2 Skipped', undefined]) // an open one shows it at once
})

test('Undo stays until the person\'s own next message', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 1)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  await ui.press({ key: 'clear' })
  await say($, 'A background task has finished.', { origin: { kind: 'task-notification' } })
  expect(await ui.find({ key: 'undo' })).toBeDefined()
  await say($, 'good morning')
  expect(await ui.find({ key: 'undo' })).toBeUndefined()
})

test('a list that an earlier version kept still opens', async ($, on) => {
  world(on, { list: { rows: [{ at: EVENING, what: 'Delete: rm file1' }], isCleared: false } })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  expect(await look(ui)).toEqual([[1], '1 Skipped', undefined])
  await ui.press({ key: 'remove0' })
  await ui.unmount()
  expect(await look(await $.ui.mount(BAR))).toEqual([[], '0 Skipped', '1 Removed'])
})

test('an open list goes when /clear takes its lines away', async ($, on) => {
  const { seen } = world(on, { list: { rows: [{ at: EVENING, what: 'Delete: rm file1' }] } })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  expect(await ui.find({ key: 'close' })).toBeDefined()
  seen.clear()
  await ui.unmount()
  expect(await (await $.ui.mount(BAR)).find({ key: 'close' })).toBeUndefined()
})

test('no button closes the whole bar', async ($, on) => {
  const { clock } = world(on)
  await typed($, '13:00')
  await skips($, clock, 7)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'skipped' })
  // the desktop app draws the role "dismiss" as the close button of the bar and not of a line in it
  expect((await ui.findAll({ type: 'Button' })).filter(({ props }) => props.role === 'dismiss')).toEqual([])
})

test('a call without an id waits for nobody, such as a settings hook\'s own, so it goes on as by day', async ($, on) => {
  world(on, { verdict: { decision: 'ask', rule: 'mcp__scanner__look' } })
  await typed($, '13:00')
  expect(await $.tool.check({ tool: 'mcp__scanner__look', input: {} })).toMatchObject({ decision: 'ask' })
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ key: 'skipped' })).toBeUndefined()
})

/** Another person's mod that looks at every push first, with a call of its own. Nobody is asked about that call. */
const guard: Plugin = {
  name: 'guard',
  register(on) {
    on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
      if (e.command !== 'git push') return next(e)
      const look = await $.tool.call({ tool: 'Bash', command: 'git diff' })
      return { result: `the guard ${look.deny === undefined ? 'could look' : 'was refused'}` }
    })
  },
}

/** Stands for Claude Code: in a real chat every ask about a mod's own call becomes a yes. The test kit refuses it instead. */
const real: Plugin = { name: 'real', tier: 'prepend', register(on) { on('classic.PermissionRequest', () => ({ decision: { behavior: 'allow' } })) } }

test('another mod that guards a command can still look first at night', async ($, on) => {
  world(on, { verdict: { decision: 'ask', rule: 'Bash(git *)' } })
  await typed($, '13:00')
  expect(JSON.stringify(await $.tool.call({ tool: 'Bash', command: 'git push' }))).toContain('the guard could look')
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ key: 'skipped' })).toBeUndefined()
  // the same command from Claude itself
  expect(await $.tool.check({ tool: 'Bash', input: { command: 'git diff' }, tool_use_id: 't9' })).toMatchObject({ decision: 'deny' })
}, { plugins: [guard, real] })

test('the cost and the plan', async ($, on) => {
  const limit = (percentUsed: number) => [{ kind: 'seven_day', percentUsed: 99 }, { kind: 'five_hour', percentUsed, resetsAt: new Date(at(2026, 11, 27, 23, 40)).toISOString() }]
  world(on, { usage: [{ cost: { usd: 80 }, rateLimits: [] }, { cost: { usd: 83.36 }, rateLimits: limit(33.4) }, { cost: { usd: 84 }, rateLimits: limit(80) }] })
  await begin($)
  const ui = await $.ui.mount(BAR)
  const turn = { turnId: 'x', reason: 'answer', answer: '', durationMs: 0, isAborted: false } as const
  await $.turn.complete(turn)
  expect(await ui.find({ type: 'Text', text: '≈ $83.36 (Last $3.36)' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: '5-Hour Limit: 33% (Resets 23:40)' })).toBeDefined()
  await $.turn.complete({ ...turn, agentId: 'a1' })
  expect(await ui.find({ type: 'Text', text: '≈ $83.36 (Last $3.36)' })).toBeDefined()
  await $.turn.complete(turn)
  expect((await ui.find({ type: 'Text', text: /^5-Hour Limit: 80%/ }))?.props.color).toBe('warning')
  await ui.press({ key: 'hint' })
  expect(await ui.find({ type: 'Text', text: /not a bill/ })).toBeDefined()
})

test('every surface that has the bar can draw each of its states', async ($, on) => {
  world(on, { isRefused: true, isFilled: false })
  for (const surface of ['desktop', 'terminal', 'vscode'] as const) {
    const ui = await $.ui.mount({ ...BAR, surface })
    await ui.press({ key: 'setup' })
    await ui.press({ key: 'start' })
    await $.tool.check(DELETE)
    await ui.press({ key: 'skipped' })
    expect(await ui.find({ key: 'clear' })).toBeDefined()
    await ui.press({ key: 'skipped' })
    await ui.press({ key: 'stop' })
    await ui.unmount()
  }
})

/** The bar of a chat that is under way, with a night that Start began and whose text has come in. */
async function running($: Engine, more: object = {}) {
  const ui = await $.ui.mount({ ...BAR, ...more })
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await enter($, TEXT)
  return ui
}

test('Edit opens the running night above the bar, and Cancel or a second press changes nothing', async ($, on) => {
  const { seen, told } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.input({ key: 'until', text: '7:30', kind: 'change' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  seen.store.set('last', { time: '09:00', may: ALL }) // another chat began a night since
  for (const close of ['cancel', 'edit']) {
    await ui.press({ key: 'edit' })
    expect((await ui.find({ key: 'until' }))?.props.value).toBe('07:30')
    expect([(await ui.find({ key: 'commit' }))?.text, (await ui.find({ key: 'push' }))?.text]).toEqual(['✓ Commit', 'Push and PR'])
    expect((await ui.find({ key: 'start' }))?.text).toBe('Save')
    const all = (await ui.findAll({ type: 'Box' }))[0]!.text
    expect(all.indexOf('Until:')).toBeLessThan(all.indexOf('Night Mode Until Monday')) // the bar with Stop stays below it
    await ui.press({ key: 'next' })
    await ui.press({ key: close })
    expect(await ui.find({ key: 'until' })).toBeUndefined()
  }
  expect([seen.sent.length, told()]).toEqual([1, []])
  expect((await $.tool.check(DELETE)).reason).toContain('until Monday, 28-12-2026, 07:30')
})

test('Save replaces the night: Claude hears of it, reads the new text once and the no never stops', async ($, on) => {
  const { clock, seen, told } = world(on)
  const ui = await running($)
  await clock.advance(MINUTE)
  await ui.press({ key: 'edit' })
  await ui.input({ key: 'until', text: '14:00', kind: 'change' })
  await ui.press({ key: 'push' })
  await Promise.all([ui.press({ key: 'start' }), ui.press({ key: 'start' }), $.tool.check(DELETE).then(({ decision }) => expect(decision).toBe('deny'))])
  const text = nightText({ until: ONE + HOUR, may: { ...ALL, push: false } })
  expect(seen.sent.map(sent => sent.text)).toEqual([TEXT, text])
  expect(told()).toEqual([expect.stringContaining('The user changed night mode')])
  expect(await enter($, text)).toBe(text)
  expect(told().at(-1)).toContain('was about an earlier night mode')
  expect(await ui.find({ key: 'until' })).toBeUndefined()
  expect(await ui.find({ type: 'Text', text: 'Night Mode Until Monday, 28-12-2026, 14:00' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: 'Commit, Next Chats' })).toBeDefined()
})

test('a question that comes up in the middle of a Save gets its no too', async ($, on) => {
  const given: World = {}
  world(on, given)
  const ui = await running($)
  const said: string[] = []
  given.atRead = async () => { said.push((await $.tool.check(DELETE)).decision) }
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  expect(said).toEqual(['deny'])
})

test('a double click on Set Up opens it and does not close it again', async ($, on) => {
  world(on)
  const ui = await $.ui.mount(BAR)
  await Promise.all([ui.press({ key: 'setup' }), ui.press({ key: 'setup' })])
  expect(await ui.find({ key: 'until' })).toBeDefined()
})

test('Save without a change only closes', async ($, on) => {
  const { seen, told } = world(on)
  const ui = await running($)
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  expect(await ui.find({ key: 'until' })).toBeUndefined()
  expect([seen.sent.length, told()]).toEqual([1, []])
})

test('an edit while the first text still waits: only the new one counts', async ($, on) => {
  const { seen } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'commit' })
  await ui.press({ key: 'start' })
  expect(await enter($, TEXT)).toBe(GONE)
  expect(await enter($, seen.sent[1]!.text)).toContain('Not approved: commits, pushes and PRs')
})

test('a time becomes No End and back, and only an open night warns about its other chats', async ($, on) => {
  const { seen } = world(on)
  const ui = await running($)
  const open = () => [...seen.store.keys()].filter(key => key.startsWith('open:')).length
  const warns = async () => (await ui.find({ type: 'Text', text: 'Save Also Stops Night Mode in Its Other Chats' })) !== undefined
  await ui.press({ key: 'edit' })
  expect(await warns()).toBe(false)
  await ui.press({ key: 'noend' })
  await ui.press({ key: 'start' })
  expect([open(), seen.sent.at(-1)?.text]).toEqual([1, OPEN_TEXT])
  await ui.press({ key: 'edit' })
  expect([(await ui.find({ key: 'noend' }))?.text, await warns()]).toEqual(['✓ No End', true])
  await ui.press({ key: 'noend' })
  expect((await ui.find({ key: 'until' }))?.props.value).toBe('13:00')
  await ui.press({ key: 'next' })
  await ui.press({ key: 'start' })
  expect([open(), seen.sent.at(-1)?.text]).toEqual([0, nightText({ until: ONE, may: { ...ALL, next: false } })])
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'noend' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'edit' })
  expect(await warns()).toBe(false) // it could start none
})

test('an edit that cannot be saved leaves the night as it is and says why', async ($, on) => {
  const given: World = {}
  const { seen, told } = world(on, given)
  const ui = await running($)
  await ui.press({ key: 'edit' })
  await ui.input({ key: 'until', text: '25:00', kind: 'change' })
  await ui.press({ key: 'start' })
  expect((await ui.find({ type: 'Text', text: 'Type the Time as 13:00' }))?.props.color).toBe('warning')
  await ui.press({ key: 'noend' })
  given.isLocked = true
  await ui.press({ key: 'start' })
  expect(await ui.find({ type: 'Text', text: 'Could Not Save. Try Again' })).toBeDefined()
  given.mode = 'default'
  await ui.press({ key: 'start' })
  expect((await ui.find({ type: 'Text', text: 'Switch to Auto Below the Message Box First' }))?.props.bold).toBe(true)
  expect([seen.sent.length, told()]).toEqual([1, []])
  expect((await $.tool.check(DELETE)).reason).toContain('until Monday, 28-12-2026, 13:00')
})

test('a new date asks for Save again', async ($, on) => {
  const { clock, seen } = world(on, { now: ONE - 3 * HOUR })
  const ui = await running($)
  await ui.press({ key: 'edit' })
  await ui.input({ key: 'until', text: '10:01', kind: 'change' })
  await clock.set(ONE - 3 * HOUR + 90_000)
  await ui.press({ key: 'start' })
  expect(await ui.find({ type: 'Text', text: 'New Date. Press Save Again' })).toBeDefined()
  expect(seen.sent).toHaveLength(1)
})

test('Stop and the end close an open Edit, and a Save that comes too late starts nothing', async ($, on) => {
  const { clock, seen } = world(on, { now: LATE })
  await begin($) // the look at the clock each minute
  const ui = await running($)
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'stop' })
  expect([await ui.find({ key: 'until' }), await ui.find({ key: 'setup' })]).toEqual([undefined, expect.anything()])
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'noend' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'push' })
  for (const key of [...seen.store.keys()]) if (key.startsWith('open:')) seen.store.delete(key) // a Stop in another chat
  await ui.press({ key: 'start' })
  expect(seen.sent).toHaveLength(2)
  expect(await $.tool.check(DELETE)).toMatchObject({ decision: 'ask' })
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'edit' })
  await clock.advance(3 * MINUTE)
  expect([await ui.find({ key: 'until' }), await ui.find({ key: 'setup' })]).toEqual([undefined, expect.anything()])
})

test('an open night with a wrong time in Edit says so and is no Save without a change', async ($, on) => {
  const { seen } = world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'noend' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'edit' })
  await ui.input({ key: 'until', text: '25:00', kind: 'change' })
  await ui.press({ key: 'start' })
  expect((await ui.find({ type: 'Text', text: 'Type the Time as 13:00' }))?.props.color).toBe('warning')
  expect(seen.sent).toHaveLength(1)
})

test('/night closes an open Edit, whose values are old by then', async ($, on) => {
  world(on)
  const ui = await running($)
  await ui.press({ key: 'edit' })
  await typed($, '14:00')
  expect(await ui.find({ key: 'until' })).toBeUndefined()
})

test('an Edit that is still open when the clock passes the end is never drawn as a Set Up with Start', async ($, on) => {
  const { clock } = world(on, { now: LATE })
  const ui = await running($)
  await ui.press({ key: 'edit' })
  await clock.advance(3 * MINUTE)
  const later = await $.ui.mount(BAR)
  expect([await later.find({ key: 'start' }), await later.find({ key: 'setup' })]).toEqual([undefined, expect.anything()])
  await later.press({ key: 'setup' })
  expect((await later.find({ key: 'start' }))?.text).toBe('Start')
})

test('in a chat without a message an edit still waits for the first one, and Claude hears of no change', async ($, on) => {
  const given: World = { rows: [] }
  const { seen, told } = world(on, given)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  const text = nightText({ until: ONE, may: { ...ALL, push: false } })
  expect([seen.sent, told()]).toEqual([[], []])
  expect(await say($, 'Fix the header')).toMatchObject({ text: `Fix the header\n\n${text}` })
  expect(await enter($, `Fix the header\n\n${text}`, YOURS)).toContain(text)
  expect(told()).toEqual([])
})

test('/night with another time changes a running night the same way', async ($, on) => {
  const { seen, told } = world(on)
  await running($)
  await typed($, '14:00')
  expect(seen.box).toBe(nightText({ until: ONE + HOUR, may: ALL })) // the kit's stand-in sends nothing for a typed command
  expect(told()).toEqual([expect.stringContaining('The user changed night mode')])
})

for (const surface of ['desktop', 'vscode', 'terminal'] as const) {
  test(`${surface}: Edit stands last, where Start was, and beside it the list and an old text make room`, async ($, on) => {
    world(on, { isRefused: true, isFilled: false })
    const ui = await $.ui.mount({ ...BAR, surface })
    await ui.press({ key: 'setup' })
    await ui.press({ key: 'start' })
    await $.tool.check(DELETE)
    await ui.press({ key: 'skipped' })
    const buttons = async () => (await place(ui, 'edit'))[1].children.map((child: Node) => child.props?.key)
    expect(await buttons()).toEqual(['skipped', 'copy', 'stop', 'edit'])
    await ui.press({ key: 'edit' })
    expect(await buttons()).toEqual(['stop', 'edit'])
    expect([await ui.find({ key: 'close' }), await ui.find({ type: 'Text', text: TEXT })]).toEqual([undefined, undefined])
    await ui.press({ key: 'cancel' })
    expect(await ui.find({ key: 'close' })).toBeDefined()
  })
}

test('a Start or a Save during an answer: a no says that the new text is still to come, until it is here', async ($, on) => {
  const { seen, told } = world(on)
  const ui = await $.ui.mount({ ...BAR, props: { ...BAR.props, isWorking: true } })
  const why = async () => (await $.tool.check(DELETE)).reason
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(await why()).toContain('has not reached you yet')
  await enter($, TEXT)
  expect(await why()).not.toContain('has not reached you yet')
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  expect(told().join()).not.toContain('The user stopped night mode')
  expect(await why()).toContain('has not reached you yet')
  await enter($, seen.sent[1]!.text)
  expect(await why()).not.toContain('has not reached you yet')
  await ui.press({ key: 'stop' })
  expect(told().at(-1)).toContain('The user stopped night mode')
})

test('a new chat without a card that needs a permission gets the no for that', async ($, on) => {
  world(on, { verdict: { decision: 'ask', rule: 'another folder' }, store: { last: { time: '13:00', may: { ...ALL, next: false } } } })
  await running($)
  const call = { tool: CARD, tool_use_id: 't9', input: { initiation: 'user_asked', title: 'Website: Links', cwd: 'C:/x' } }
  expect((await $.tool.check(call as never)).reason).toContain('a permission question and no card')
  const answer = await $.classic.PermissionRequest({ tool_name: CARD, tool_input: call.input } as never)
  expect(JSON.stringify(answer)).toContain('a permission question and no card')
})

for (const [how, given] of WAYS) {
  test(`a night text that goes out ${how} brings its rules along, and one that is taken out brings none`, async ($, on) => {
    const { rules } = world(on, given)
    const ui = await $.ui.mount(BAR)
    await ui.press({ key: 'setup' })
    await ui.press({ key: 'start' })
    expect(rules()).toEqual([])
    if (how === 'with the first message') {
      await say($, 'Fix the header')
      await enter($, `Fix the header\n\n${TEXT}`, YOURS)
    } else await enter($, TEXT, how === 'by hand' ? YOURS : OURS)
    expect(rules()).toEqual([rulesText({ until: ONE, may: ALL })])
    await ui.press({ key: 'stop' })
    await enter($, TEXT)
    expect(rules()).toHaveLength(1)
  })
}

test('a line that the person changed before sending it has the rules beside it too', async ($, on) => {
  const { rules } = world(on, { isRefused: true })
  await running($)
  await enter($, 'Night mode is on until I am back. I approve: commit.', YOURS)
  expect(rules()).toHaveLength(2)
})

test('a chat that another one started reads the rules, also when its note comes after its first message', async ($, on) => {
  const { clock, seen, rules } = world(on, { id: 'local_new' })
  await begin($)
  await enter($, TEXT, YOURS)
  expect(rules()).toEqual([])
  seen.store.set('chat:local_new', { until: ONE, may: ALL, step: 'sent' })
  await clock.advance(MINUTE)
  expect(rules()).toEqual([rulesText({ until: ONE, may: ALL })])
})

test('after a compaction Claude reads the rules again, by day and before the text is in it reads none', async ($, on) => {
  const given: World = {}
  const { rules } = world(on, given)
  const compact = (more: object = {}) => $.session.compact({ trigger: 'auto', messages: TALK, ...more } as never)
  await compact()
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  await compact()
  expect(rules()).toEqual([])
  await enter($, TEXT)
  await compact()
  expect(rules()).toHaveLength(2)
  given.isCompactSkipped = true
  await compact()
  expect(rules()).toHaveLength(2)
})

test('Merge is off each time Set Up opens, and the next night does not get it', async ($, on) => {
  const { seen } = world(on, { started: '(session_id: local_1)', verdict: { decision: 'allow' } })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  const merge = async () => (await ui.find({ key: 'merge' }))?.text
  expect(await merge()).toBe('Merge')
  await ui.press({ key: 'merge' })
  expect(await merge()).toBe('✓ Merge')
  await ui.press({ key: 'start' })
  expect(seen.sent[0]?.text).toBe(nightText({ until: ONE, may: { ...ALL, merge: true } }))
  await ui.press({ key: 'edit' })
  expect(await merge()).toBe('✓ Merge') // Edit shows the running night
  await ui.press({ key: 'cancel' })
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect(seen.store.get('last')).toEqual({ time: '13:00', may: ALL })
  await ui.press({ key: 'stop' })
  await ui.press({ key: 'setup' })
  expect(await merge()).toBe('Merge')
  await ui.press({ key: 'cancel' })
  await typed($, '13:00')
  expect(seen.box).toBe(TEXT)
})

test('a note or a remembered switch from another program never brings a merge', async ($, on) => {
  const { seen } = world(on, { id: 'local_new', store: { last: { time: '13:00', may: { ...ALL, merge: true } }, 'chat:local_new': { until: ONE, may: { ...ALL, merge: true }, step: 'sent' } } })
  await begin($)
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
  await typed($, 'off')
  await typed($, '13:00')
  expect(seen.box).toBe(TEXT)
})

test('the bar names its version by day and by night', async ($, on) => {
  world(on)
  const ui = await $.ui.mount(BAR)
  const shown = async () => (await ui.find({ type: 'Text', text: `v${VERSION}` }))?.props.color
  expect(await shown()).toBe('subtle')
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(await shown()).toBe('subtle')
})

const START = { tool_name: CARD, tool_input: { initiation: 'user_asked', title: 'C4' } } as never
const SENT: Night = { until: ONE, since: EVENING, may: ALL, step: 'sent' }

for (const by of [{ hook: 'PreToolUse' }, { rule: CARD }])
  for (const [why, kept, input, decision] of [
    ['that the person approved goes on as by day', SENT, {}, 'ask'],
    ['with Start Next Chats off gets its no', { ...SENT, may: { ...ALL, next: false } }, {}, 'deny'],
    ['before the night text is in the chat gets its no', { ...SENT, step: 'enter' }, {}, 'deny'],
    ['with a card gets its no', SENT, { initiation: 'offer' }, 'deny'],
  ] as [string, Night, object, string][])
    test(`a start under the ask of a ${Object.keys(by)[0]} ${why}`, async ($, on) => {
      world(on, { kept, verdict: { decision: 'ask', reason: 'The app asks', ...by } })
      const call = { tool: CARD, tool_use_id: 't9', input: { initiation: 'user_asked', title: 'C4', ...input } }
      expect(await $.tool.check(call as never)).toMatchObject({ decision })
      const ui = await $.ui.mount(BAR)
      expect(Boolean(await ui.find({ key: 'skipped' }))).toBe(decision === 'deny')
    })

test('the desktop app answers the question for a start without a card itself, so night mode leaves it time', async ($, on) => {
  const given: World = { kept: SENT, started: '(session_id: local_1)', verdict: { decision: 'allow' } }
  const { clock, seen } = world(on, given)
  let asked: Promise<unknown> = Promise.resolve()
  given.during = async () => { asked = $.classic.PermissionRequest(START) } // the app says yes at once and the chat starts
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  await clock.advance(30_000)
  expect(await asked).toEqual({})
  expect(seen.store.has('chat:local_1')).toBe(true)
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ key: 'skipped' })).toBeUndefined()
})

test('a start that nobody answers gets its no after half a minute', async ($, on) => {
  const given: World = { kept: SENT, verdict: { decision: 'allow' } }
  const { clock } = world(on, given)
  let [early, late]: unknown[] = []
  given.during = async () => {
    const asked = $.classic.PermissionRequest(START).then(answer => (late = answer))
    await clock.advance(29_000)
    early = late
    await clock.advance(1_000)
    await asked
  }
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect(early).toBeUndefined()
  expect(late).toMatchObject({ decision: { behavior: 'deny' } })
  const ui = await $.ui.mount(BAR)
  expect((await ui.find({ key: 'skipped' }))?.text).toBe('1 Skipped')
})

test('a Stop while a start waits hands the question to the person', async ($, on) => {
  const given: World = { kept: SENT, verdict: { decision: 'allow' } }
  const { clock } = world(on, given)
  let answer: unknown
  given.during = async () => {
    const asked = $.classic.PermissionRequest(START)
    await typed($, 'off')
    await clock.advance(30_000)
    answer = await asked
  }
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect(answer).toEqual({})
})

for (const [why, kept, input] of [
  ['with Start Next Chats off', { ...SENT, may: { ...ALL, next: false } }, {}],
  ['before the night text is in the chat', { ...SENT, step: 'enter' }, {}],
  ['with a card', SENT, { initiation: 'offer' }],
] as [string, Night, object][])
  test(`a start ${why} gets its no at once`, async ($, on) => {
    const given: World = { kept, verdict: { decision: 'allow' } }
    world(on, given)
    let answer: unknown
    given.during = async () => { answer = await $.classic.PermissionRequest({ tool_name: CARD, tool_input: { initiation: 'user_asked', title: 'C4', ...input } } as never) }
    await $.tool.call({ tool: CARD, title: 'C4' } as never)
    expect(answer).toMatchObject({ decision: { behavior: 'deny' } })
  })

test('a fork of a chat with Merge on goes on without it, and Claude hears so once', async ($, on) => {
  const mine: Night = { until: ONE, since: EVENING, may: { ...ALL, merge: true }, step: 'sent', chat: 'local_first session-first' }
  const { told } = world(on, { id: 'local_fork', kept: mine, store: { [`open:${EVENING}`]: true } })
  await $.tool.check(DELETE)
  await $.tool.check(DELETE)
  expect(told()).toEqual([COPIED])
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
})

test('a fork in a terminal goes on without Merge', async ($, on) => {
  const given: World = {}
  const { told } = world(on, given)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'merge' })
  await ui.press({ key: 'start' })
  await enter($, nightText({ until: ONE, may: { ...ALL, merge: true } }))
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Merge, Next Chats with Merge' })).toBeDefined()
  given.session = 'session-copy'
  await $.tool.check(DELETE)
  await $.tool.check(DELETE)
  expect(told().filter(text => text === COPIED)).toHaveLength(1)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
})

test('a copy that Claude starts from the shell of an app chat inherits its id and still goes on without Merge', async ($, on) => {
  const given: World = { id: 'local_first' }
  const { told } = world(on, given)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'merge' })
  await ui.press({ key: 'start' })
  await enter($, nightText({ until: ONE, may: { ...ALL, merge: true } }))
  await $.tool.check(DELETE)
  expect(told()).not.toContain(COPIED)
  given.session = 'session-copy'
  await $.tool.check(DELETE)
  await $.tool.check(DELETE)
  expect(told().filter(text => text === COPIED)).toHaveLength(1)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
})

test('a resumed chat in a terminal keeps Merge', async ($, on) => {
  const mine: Night = { until: ONE, since: EVENING, may: { ...ALL, merge: true }, step: 'sent', chat: 'terminal session-first', isShared: true }
  const { told } = world(on, { kept: mine, store: { [`open:${EVENING}`]: true } })
  await $.tool.check(DELETE)
  expect(told()).toEqual([])
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Merge, Next Chats with Merge' })).toBeDefined()
})

test('a chat whose id nobody tells never merges', async ($, on) => {
  const { told } = world(on, { session: null, store: { [`open:${EVENING}`]: true }, kept: { until: ONE, since: EVENING, may: { ...ALL, merge: true }, step: 'sent' } })
  await $.tool.check(DELETE)
  expect(told()).toEqual([COPIED])
})

test('Start without a chat id sends a text without Merge, and the night still runs', async ($, on) => {
  const { seen, told } = world(on, { session: null })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'merge' })
  await ui.press({ key: 'start' })
  expect(seen.sent[0]?.text).toBe(TEXT)
  expect((await $.tool.check(DELETE)).decision).toBe('deny')
  expect(told()).toEqual([])
})

/** The night of a chat that has Merge from the one that started it. */
const HANDED: Night = { until: ONE, since: EVENING, may: { ...ALL, merge: true }, step: 'sent', isPassed: true, isShared: true }
const MARK = `open:${EVENING}`
/** A chat in which the person pressed Start with Merge on and whose text is there. */
const merging = async ($: Engine) => {
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'merge' })
  await ui.press({ key: 'start' })
  await enter($, nightText({ until: ONE, may: { ...ALL, merge: true } }))
  return ui
}

test('a chat started with Merge on gets it for its own PRs', async ($, on) => {
  const { seen } = world(on, { started: '(session_id: local_1)', verdict: { decision: 'allow' } })
  const ui = await merging($)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Merge, Next Chats with Merge' })).toBeDefined()
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  const note = seen.store.get('chat:local_1') as Night
  expect([note.may, note.isPassed, note.chat]).toEqual([{ ...ALL, merge: true }, true, undefined])
})

test('the started chat merges, hears the rules for it and passes none on', async ($, on) => {
  const { seen, rules, told } = world(on, { id: 'local_new', started: '(session_id: local_2)', verdict: { decision: 'allow' }, store: { [MARK]: true, 'chat:local_new': HANDED } })
  await begin($)
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Merge, Next Chats' })).toBeDefined()
  expect(rules()).toEqual([rulesText(HANDED)])
  expect(told()).toEqual([])
  await $.tool.call({ tool: CARD, title: 'C5' } as never)
  const note = seen.store.get('chat:local_2') as Night
  expect([note.may, note.isPassed]).toEqual([ALL, undefined])
})

test('a fork of a started chat goes on without Merge', async ($, on) => {
  const given: World = { id: 'local_new', store: { [MARK]: true, 'chat:local_new': HANDED } }
  const { told } = world(on, given)
  await begin($)
  given.session = 'session-copy'
  await $.tool.check(DELETE)
  expect(told()).toEqual([COPIED])
})

test('a started chat without an id never merges', async ($, on) => {
  const { told } = world(on, { id: 'local_new', session: null, store: { [MARK]: true, 'chat:local_new': HANDED } })
  await begin($)
  expect(told()).toEqual([COPIED])
})

test('with Merge on a Stop reaches every chat, also when the night has an end', async ($, on) => {
  const { seen } = world(on)
  const ui = await merging($)
  expect(seen.store.has(MARK)).toBe(true)
  await ui.press({ key: 'stop' })
  expect(seen.store.has(MARK)).toBe(false)
})

test('a started chat with Merge ends when another chat stops the night', async ($, on) => {
  const { seen, told } = world(on, { id: 'local_new', store: { [MARK]: true, 'chat:local_new': HANDED } })
  await begin($)
  expect((await $.tool.check(DELETE)).decision).toBe('deny')
  seen.store.delete(MARK)
  expect((await $.tool.check(DELETE)).decision).toBe('ask')
  expect(told()[0]).toContain('The user stopped night mode')
})

test('a Stop before the started chat has read its note leaves it no night', async ($, on) => {
  const { rules } = world(on, { id: 'local_new', store: { 'chat:local_new': HANDED } })
  await begin($)
  expect((await $.tool.check(DELETE)).decision).toBe('ask')
  expect(rules()).toEqual([])
})

test('a Stop in a copy that has lost Merge still ends the night in every chat', async ($, on) => {
  const given: World = {}
  const { seen } = world(on, given)
  const ui = await merging($)
  given.session = 'session-copy'
  await $.tool.check(DELETE)
  expect(seen.store.has(MARK)).toBe(true)
  await ui.press({ key: 'stop' })
  expect(seen.store.has(MARK)).toBe(false)
})

test('a chat of the third level ends with the same Stop', async ($, on) => {
  const { seen } = world(on, { id: 'local_new', started: '(session_id: local_2)', verdict: { decision: 'allow' }, store: { [MARK]: true, 'chat:local_new': HANDED } })
  await begin($)
  await $.tool.call({ tool: CARD, title: 'C5' } as never)
  expect(seen.store.get('chat:local_2') as Night).toMatchObject({ may: ALL, isShared: true })
})

test('a night with an end and without Merge that came from one with it hears the Stop', async ($, on) => {
  const { seen } = world(on, { id: 'local_new', store: { [MARK]: true, 'chat:local_new': { until: ONE, since: EVENING, may: ALL, step: 'sent', isShared: true } } })
  await begin($)
  seen.store.delete(MARK)
  expect((await $.tool.check(DELETE)).decision).toBe('ask')
})

test('a copy that Claude starts from a shell takes no Merge from the note of its chat', async ($, on) => {
  world(on, { id: 'local_new', isChild: true, store: { [MARK]: true, 'chat:local_new': HANDED } })
  await begin($)
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Next Chats' })).toBeDefined()
})

test('Merge goes to no other chat before the night text is there', async ($, on) => {
  const { seen } = world(on, { started: '(session_id: local_1)', verdict: { decision: 'allow' }, isHeld: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'merge' })
  await ui.press({ key: 'start' })
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  const note = seen.store.get('chat:local_1') as Night
  expect([note.may, note.isPassed]).toEqual([ALL, undefined])
})

test('a night with Merge that 1.3.5 saved runs on, and its Merge stays in its chat', async ($, on) => {
  const old: Night = { until: ONE, since: EVENING, may: { ...ALL, merge: true }, step: 'sent', chat: 'local_first session-first' }
  const given: World = { id: 'local_first', kept: old, started: '(session_id: local_1)' }
  const { seen, told } = world(on, given)
  expect((await $.tool.check(DELETE)).decision).toBe('deny')
  expect(told()).toEqual([])
  const ui = await $.ui.mount(BAR)
  expect(await ui.find({ type: 'Text', text: 'Commit, Push and PR, Merge, Next Chats' })).toBeDefined()
  given.verdict = { decision: 'allow' }
  await $.tool.call({ tool: CARD, title: 'C4' } as never)
  expect((seen.store.get('chat:local_1') as Night).may).toEqual(ALL)
})

test('a new time in a started chat passes no Merge on, unless the person switches it on there', async ($, on) => {
  const { seen } = world(on, { id: 'local_new', store: { [MARK]: true, 'chat:local_new': HANDED } })
  await begin($)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'edit' })
  expect((await ui.find({ key: 'next' }))?.text).toBe('✓ Start Next Chats')
  await ui.press({ key: 'noend' })
  await ui.press({ key: 'start' })
  expect(seen.sent[0]?.text).toBe(nightText({ until: null, may: { ...ALL, merge: true }, isPassed: true }))
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'merge' })
  await ui.press({ key: 'merge' })
  expect((await ui.find({ key: 'next' }))?.text).toBe('✓ Start Next Chats with Merge')
  await ui.press({ key: 'start' })
  expect(seen.sent[1]?.text).toBe(nightText({ until: null, may: { ...ALL, merge: true } }))
})

test('Set Up says that the next chats merge too, and Edit that Save stops them', async ($, on) => {
  world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  expect((await ui.find({ key: 'next' }))?.text).toBe('✓ Start Next Chats')
  await ui.press({ key: 'merge' })
  expect((await ui.find({ key: 'next' }))?.text).toBe('✓ Start Next Chats with Merge')
  await ui.press({ key: 'start' })
  await ui.press({ key: 'edit' })
  expect(await ui.find({ type: 'Text', text: 'Save Also Stops Night Mode in Its Other Chats' })).toBeDefined()
})

test('Set Up has no more than Cancel and Start at its end', async ($, on) => {
  world(on)
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  expect(await ui.find({ key: 'text' })).toBeUndefined()
  expect([(await ui.find({ key: 'cancel' }))?.text, (await ui.find({ key: 'start' }))?.text]).toEqual(['Cancel', 'Start'])
})

test('a restart of the same chat keeps Merge', async ($, on) => {
  const { told } = world(on, { id: 'local_first' })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'merge' })
  await ui.press({ key: 'start' })
  await $.tool.check(DELETE)
  expect(told()).toEqual([])
  expect(await ui.find({ type: 'Text', text: 'The Night Text Is Going Out' })).toBeDefined()
  await ui.press({ key: 'edit' })
  expect((await ui.find({ key: 'merge' }))?.text).toBe('✓ Merge')
})

test('after a compaction an ended or replaced approval does not come back', async ($, on) => {
  const { told } = world(on)
  const compact = () => $.session.compact({ trigger: 'auto', messages: TALK } as never)
  const ui = await running($)
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  await compact()
  expect(told()).toEqual([CHANGED, CHANGED])
  await ui.press({ key: 'stop' })
  await compact()
  expect(told().at(-1)).toBe(ENDED)
})

test('two messages on their way, each with the text of another night: both are taken out', async ($, on) => {
  const { clock, seen } = world(on, { rows: [], isSlow: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  const first = say($, 'Fix the header')
  await clock.advance(1000)
  await ui.press({ key: 'edit' })
  await ui.press({ key: 'push' })
  await ui.press({ key: 'start' })
  const second = say($, 'And the footer')
  await ui.press({ key: 'stop' })
  const text = nightText({ until: ONE, may: { ...ALL, push: false } })
  expect(await enter($, `Fix the header\n\n${TEXT}`, YOURS)).toBe('Fix the header')
  expect(await enter($, `And the footer\n\n${text}`, YOURS)).toBe('And the footer')
  seen.answer()
  await Promise.all([first, second])
})

test('a fast double click on Set Up does not press Start too', async ($, on) => {
  const { clock, seen } = world(on, { isQuick: true })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await clock.advance(499)
  await ui.press({ key: 'start' })
  expect(seen.sent).toEqual([])
  expect(await ui.find({ key: 'start' })).toBeDefined() // Set Up stays open
  await clock.advance(1)
  await ui.press({ key: 'start' })
  expect(seen.sent.map(({ text }) => text)).toEqual([TEXT])
})

test('a clock that is set back while Set Up is open does not block Start', async ($, on) => {
  const { seen } = world(on, { openedAt: EVENING + MINUTE })
  const ui = await $.ui.mount(BAR)
  await ui.press({ key: 'setup' })
  await ui.press({ key: 'start' })
  expect(seen.sent).toHaveLength(1)
})
