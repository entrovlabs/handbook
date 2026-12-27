/** What the chat may do alone until the end. */
export type May = { commit: boolean; push: boolean; next: boolean }

/**
 * One night. Without an end `until` is null and it runs until Stop. `since` is the moment of its Start, which tells it from another one.
 * `step` is where the night text is: it goes out with the person's next message, it is on its way, it waits in the message box, it is there
 * to be copied by hand, or it is sent. `isAgain`: this chat had a night before, so Claude may have read of its end.
 */
export type Night = { until: number | null; since?: number; may: May; step: 'next' | 'way' | 'enter' | 'copy' | 'sent'; isAgain?: boolean }

export type Skipped = { at: number; what: string }

/** The list. `gone` is what was removed since the last message, one entry for each press, so Undo can bring it back. */
export type List = { rows: Skipped[]; gone?: Skipped[][] }

declare module 'claude-code' {
  interface PluginState {
    'night-mode': {
      night: Night | null
      skipped: List
      setup: { time: string; isNoEnd: boolean; may: May; error: string; isTextShown: boolean } | null
      view: { isListOpen: boolean; isHintOpen: boolean; page: number }
      usage: { usd: number; last: number; limit: { percent: number; resets: number } | null } | null
    }
  }
}
