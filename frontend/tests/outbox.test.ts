import { beforeEach, describe, expect, it } from 'vitest'
import { createOutbox, failure, type Job, type Outcome } from '../app/utils/outbox'

const answer = (id: string): Job => ({
  kind: 'answer', id, givenAt: 0, answer: { collection: 'c', question: `${id}:card`, marks: ['right'] },
})
const undo = (id: string): Job => ({ kind: 'undo', id })

let saved: Record<string, string>
let sent: string[]
let reply: (job: Job) => Outcome | Promise<Outcome>
const store = {
  get: (key: string) => saved[key] ?? null,
  set: (key: string, value: string) => {
    saved[key] = value
    return true
  },
}

const make = (using = store) => createOutbox(using, async (job) => {
  sent.push(`${job.kind} ${job.id}`)
  return reply(job)
}, () => {})

beforeEach(() => {
  saved = {}
  sent = []
  reply = () => 'sent'
})

describe('outbox', () => {
  it('sends in order, including what is added on the way', async () => {
    const box = make()
    box.add(answer('a'))
    const done = box.flush()
    box.add(answer('b'))
    expect(await done).toBe(true)
    expect(sent).toEqual(['answer a', 'answer b'])
    expect(box.waiting()).toBe(0)
  })

  it('stops at a failure and keeps the rest for next time, even after a reload', async () => {
    reply = () => 'retry'
    const box = make()
    box.add(answer('a'))
    box.add(answer('b'))
    expect(await box.flush()).toBe(false)
    expect(sent).toEqual(['answer a'])
    reply = () => 'sent'
    expect(await make().flush()).toBe(true)
    expect(sent).toEqual(['answer a', 'answer a', 'answer b'])
  })

  it('drops what was refused and carries on', async () => {
    reply = job => job.id === 'a' ? 'refused' : 'sent'
    const box = make()
    box.add(answer('a'))
    box.add(answer('b'))
    expect(await box.flush()).toBe(true)
    expect(sent).toEqual(['answer a', 'answer b'])
  })

  it('does not send an answer that was undone first', () => {
    const box = make()
    box.add(answer('a'))
    box.add(undo('a'))
    expect(box.waiting()).toBe(0)
  })

  it('sends the undo if the answer may have arrived', async () => {
    reply = () => 'retry'
    const box = make()
    box.add(answer('a'))
    await box.flush()
    box.add(undo('a'))
    reply = () => 'sent'
    await box.flush()
    expect(sent.slice(1)).toEqual(['answer a', 'undo a'])
  })

  it('sends the undo if the answer is on its way', async () => {
    let arrive = (_: Outcome) => {}
    reply = job => job.kind === 'undo' ? 'sent' : new Promise(resolve => arrive = resolve)
    const box = make()
    box.add(answer('a'))
    const done = box.flush()
    box.add(undo('a'))
    arrive('sent')
    await done
    expect(sent).toEqual(['answer a', 'undo a'])
  })

  it('works without storage', async () => {
    const box = make({ get: () => null, set: () => false })
    box.add(answer('a'))
    box.add(answer('b'))
    expect(box.waiting()).toBe(2)
    expect(await box.flush()).toBe(true)
    expect(sent).toEqual(['answer a', 'answer b'])
  })
})

it.each([
  [undefined, 'retry'], [500, 'retry'], [503, 'retry'], [401, 'retry'], [429, 'retry'],
  [404, 'refused'], [409, 'refused'], [422, 'refused'],
])('status %s means %s', (status, expected) => {
  expect(failure(status)).toBe(expected)
})
