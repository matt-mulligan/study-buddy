import type { AttemptRequest } from '../types'

/** Something to tell the backend. Kept until it has been received. */
export type Job = { /** Who gave the answer. */ user?: string } & (
  | { kind: 'answer', id: string, givenAt: number, answer: Omit<AttemptRequest, 'id' | 'secondsAgo'> }
  | { kind: 'undo', id: string }
)

/** What became of a job: it arrived, it is worth trying again, or it can never work. */
export type Outcome = 'sent' | 'retry' | 'refused'

interface Store {
  get: (key: string) => string | null
  set: (key: string, value: string) => boolean
}

/** What a failed request means. No status means there was no reply at all. */
export function failure(status?: number): Outcome {
  return !status || status >= 500 || [401, 408, 429].includes(status) ? 'retry' : 'refused'
}

/**
 * Sends answers one at a time and in order, so that each builds on the one before.
 * They are also kept on the device, in case the page is closed before they are sent.
 * People can share a device, so `mine` says which to send. The rest wait for whoever gave them.
 */
export function createOutbox(
  store: Store,
  mine: (job: Job) => boolean,
  send: (job: Job) => Promise<Outcome>,
  changed: (waiting: number) => void,
) {
  let memory: Job[] = []
  let stored = true
  let sending: Job | undefined
  let running: Promise<boolean> | undefined

  // Another tab may have changed the list, so read it every time.
  function read(): Job[] {
    if (!stored) return memory
    try {
      const saved = JSON.parse(store.get('outbox') ?? '[]')
      return Array.isArray(saved) ? saved : []
    }
    catch {
      return []
    }
  }

  function write(jobs: Job[]) {
    memory = jobs
    stored = store.set('outbox', JSON.stringify(jobs))
    changed(jobs.filter(mine).length)
  }

  function same(a: Job, b?: Job) {
    return a.id === b?.id && a.kind === b.kind
  }

  function add(job: Job) {
    const jobs = read()
    const unsent = jobs.find(j => j.kind === 'answer' && j.id === job.id)
    if (job.kind === 'undo' && unsent && !same(unsent, sending) && !tried.has(job.id)) {
      write(jobs.filter(j => j !== unsent))
    }
    else {
      write([...jobs, job])
    }
  }

  // An answer that got no reply may still have been saved, so undoing it has to be sent too.
  const tried = new Set<string>()

  async function run() {
    for (let job = read().find(mine); job; job = read().find(mine)) {
      sending = job
      tried.add(job.id)
      const outcome = await send(job).catch(() => 'retry' as const)
      const finished = sending
      sending = undefined
      if (outcome === 'retry') return false
      write(read().filter(j => !same(j, finished)))
    }
    return true
  }

  /** Sends everything. False if something is still waiting. */
  function flush(): Promise<boolean> {
    running ??= run().finally(() => running = undefined)
    return running
  }

  return { add, flush, waiting: () => read().filter(mine).length, isEmpty: () => !read().length }
}
