/** What the chat may do alone until the end. `merge` holds for one night, in the chat where it was switched on and the ones that chat starts. It is never remembered. */
export type May = { commit: boolean; push: boolean; next: boolean; merge?: boolean }

/**
 * One night. Without an end `until` is null and it runs until Stop. `since` is the moment of its Start, which tells it from another one.
 * `step` is where the night text is: it goes out with the person's next message, it is on its way, it waits in the message box, it is there
 * to be copied by hand, or it is sent. `isAgain`: this chat had a night before, so Claude may have read of its end.
 * `chat` is the one that has Merge, so a fork goes on without it. `isPassed`: it came from the chat that started this one, so it goes no further.
 * `isShared`: one Stop ends it in all its chats. That stays when a chat loses Merge. A night that 1.3.5 saved doesn't have it.
 */
export type Night = { until: number | null; since?: number; may: May; step: 'next' | 'way' | 'enter' | 'copy' | 'sent'; isAgain?: boolean; chat?: string; isPassed?: boolean; isShared?: boolean }

export type Skipped = { at: number; what: string }

/** The list. `gone` is what was removed since the last message, one entry for each press, so Undo can bring it back. */
export type List = { rows: Skipped[]; gone?: Skipped[][] }

/** What Set Up and Edit hold while they are open. `openedAt` is the moment they opened. */
export type Form = { time: string; isNoEnd: boolean; may: May; isPassed?: boolean; error: string; openedAt?: number }

declare module 'claude-code' {
  interface PluginState {
    'night-mode': {
      night: Night | null
      skipped: List
      setup: Form | null
      view: { isListOpen: boolean; isHintOpen: boolean; page: number }
      usage: { usd: number; last: number; limit: { percent: number; resets: number } | null } | null
    }
  }
}
