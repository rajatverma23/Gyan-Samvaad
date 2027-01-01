// Drives the real Linux app through WebDriver (tauri-driver and WebKitWebDriver), against a real
// app server. Run by e2e/linux.sh inside the build image; it takes screenshots into e2e/shots/.
import { mkdirSync, writeFileSync } from 'node:fs'

const DRIVER = 'http://127.0.0.1:4444'
const APP = '/cache/target/release/gyan-samvaad'
const SERVER = process.env.SERVER ?? 'http://127.0.0.1:8110'
const EMAIL = `e2e-${Date.now()}@example.test`
const SHOTS = new URL('./shots/', import.meta.url).pathname
const ELEMENT = 'element-6066-11e4-a52e-4f735466cecc'
mkdirSync(SHOTS, { recursive: true })

let session
const results = []

async function wd(method, path, body) {
  const response = await fetch(`${DRIVER}/session${session ? `/${session}` : ''}${path}`, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body && JSON.stringify(body),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(`${method} ${path}: ${JSON.stringify(data.value)}`)
  return data.value
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const run = (script, ...args) => wd('POST', '/execute/sync', { script, args })

/** Wait until the script returns something true, and return it. */
async function until(what, script, seconds = 30, ...args) {
  const end = Date.now() + seconds * 1000
  for (;;) {
    const value = await run(script, ...args).catch(() => null)
    if (value) return value
    if (Date.now() > end) throw new Error(`timed out: ${what}`)
    await sleep(250)
  }
}

async function find(css) {
  const found = await wd('POST', '/element', { using: 'css selector', value: css })
  return found[ELEMENT] ?? Object.values(found)[0]
}
async function click(css) {
  await wd('POST', `/element/${await find(css)}/click`, {})
}
async function type(css, text) {
  await wd('POST', `/element/${await find(css)}/value`, { text })
}

/** Empty the address box, which may hold the public server's address. */
async function clearAddress() {
  await run(`const box = document.querySelector('input[type="url"]');
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(box, '');
    box.dispatchEvent(new Event('input', { bubbles: true }))`)
}

/** The button whose accessible label or text is exactly this. */
async function press(label) {
  await until(`button "${label}"`, `return [...document.querySelectorAll('button')].some(b =>
    !b.disabled && (b.getAttribute('aria-label') === arguments[0] || b.textContent.trim() === arguments[0]))`, 30, label)
  await run(`[...document.querySelectorAll('button')].find(b =>
    !b.disabled && (b.getAttribute('aria-label') === arguments[0] || b.textContent.trim() === arguments[0])).click()`, label)
}
const text = () => run('return document.body.innerText')

async function shot(name) {
  writeFileSync(`${SHOTS}${name}.png`, Buffer.from(await wd('GET', '/screenshot'), 'base64'))
}

async function step(name, body) {
  const started = Date.now()
  try {
    await body()
    results.push(`ok    ${name} (${((Date.now() - started) / 1000).toFixed(1)} s)`)
  } catch (error) {
    results.push(`FAIL  ${name}: ${error.message}`)
    await shot(`failed-${name.replace(/\W+/g, '-')}`).catch(() => {})
    throw error
  }
}

async function ask(question, expect) {
  const before = await run(`return document.querySelectorAll('.answer').length`)
  await type('textarea', question + '\uE007')
  await until(`an answer to "${question}"`, `return document.querySelectorAll('.answer').length > arguments[0]`, 120, before)
  const answer = await run(`const all = document.querySelectorAll('.answer'); return all[all.length - 1].innerText`)
  if (!expect.test(answer)) throw new Error(`unexpected answer: ${answer.slice(0, 200)}`)
  return answer
}

try {
  session = null
  const created = await wd('POST', '', { capabilities: { alwaysMatch: { 'tauri:options': { application: APP } } } })
  session = created.sessionId

  await step('first start asks for the server', async () => {
    await until('the server screen', `return document.body.innerText.includes('Connect to a server')`)
    await sleep(1500) // the first paint, with the fonts
    await shot('1-server-screen')
    const offered = await run(`return document.querySelector('input[type="url"]').value`)
    console.log(`  offered address: ${offered || '(none)'}`)
    await clearAddress()
    await type('input[type="url"]', 'http://example.org')
    await press('Connect')
    await until('the https rule', `return document.body.innerText.includes('must start with https://')`)
    await clearAddress()
    await type('input[type="url"]', SERVER)
    await press('Connect')
    await until('the welcome screen', `return document.body.innerText.includes('Ask about yoga')`)
    await shot('2-welcome-light')
  })

  await step('an English question is answered with its reference', async () => {
    const answer = await ask('How to do Shavasana?', /Śloka \d+/)
    if (!/Haṭha Yoga Pradīpikā/.test(answer)) throw new Error('no book in the reference')
    await shot('3-answer-en')
  })

  await step('a Hindi question is answered in Hindi', async () => {
    await press('हिन्दी')
    await ask('शवासन कैसे करते हैं?', /श्लोक \d+/)
    await shot('4-answer-hi')
    await press('English')
  })

  await step('an answer is read aloud', async () => {
    await run(`window.__played = false; const play = HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play = function () { window.__played = true; return play.call(this) }`)
    await run(`const all = document.querySelectorAll('button.listen'); all[0].click()`)
    await until('the answer to play', `return window.__played && [...document.querySelectorAll('button.listen')].some(b => b.textContent.includes('Stop'))`, 600)
    await shot('5-listening')
    await run(`document.querySelector('button.listen[aria-pressed="true"]')?.click()`)
  })

  await step('a spoken question is written down', async () => {
    await press('Ask by voice')
    await until('recording', `return document.body.innerText.includes('Listening…')`, 20)
    await sleep(3000)
    await press('Stop recording')
    // The fake microphone plays a tone, not words: the server either writes something down or says
    // it heard nothing. Either way the recording went to the server and came back.
    const outcome = await until('the written words', `const box = document.querySelector('textarea');
      if (box.value) return 'words: ' + box.value;
      if (document.body.innerText.includes('Nothing was heard')) return 'heard nothing';
      if (document.body.innerText.includes('not available')) return 'FAILED';
      return null`, 300)
    if (outcome === 'FAILED') throw new Error('voice failed')
    results.push(`      recording outcome: ${outcome.slice(0, 80)}`)
    await run(`const box = document.querySelector('textarea');
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(box, '');
      box.dispatchEvent(new Event('input', { bubbles: true }))`)
  })

  await step('an answer is rated', async () => {
    await run(`document.querySelector('.votes button').click()`)
    await until('the rating to be saved', `return document.querySelector('.votes button[aria-pressed="true"]')`)
  })

  await step('creating an account keeps the guest chats', async () => {
    await press('Sign in')
    await press('Create account')
    await type('input[type="email"]', EMAIL)
    await type('input[type="password"]', 'correct horse battery')
    await run(`document.querySelector('input[name="keep"]').click()`)
    await shot('6-create-account')
    await run(`document.querySelector('dialog button[type="submit"]').click()`)
    await until('signed in', `return document.querySelector('button.account.signed-in')`)
    const tokens = await run(`return [localStorage.getItem('accountToken') !== null, localStorage.getItem('guestToken') === null]`)
    if (!tokens.every(Boolean)) throw new Error(`tokens: ${tokens}`)
  })

  await step('the history shows the chat', async () => {
    await press('History')
    await until('a past chat', `return document.querySelectorAll('.chat-title').length >= 1`)
    await shot('7-history')
    await press('Close')
  })

  await step('dark theme, at phone and laptop sizes', async () => {
    await press('Switch to dark theme')
    await sleep(300)
    await shot('8-answer-dark-phone')
    await wd('POST', '/window/rect', { width: 360, height: 740 })
    await sleep(500)
    await shot('8b-answer-dark-narrow-phone')
    await wd('POST', '/window/rect', { width: 1100, height: 760 })
    await sleep(500)
    await shot('9-answer-dark-laptop')
    await press('Switch to light theme')
    await sleep(300)
    await shot('10-answer-light-laptop')
    await wd('POST', '/window/rect', { width: 420, height: 800 })
  })

  await step('signing out', async () => {
    await run(`document.querySelector('button.account').click()`)
    await press('Sign out')
    await until('signed out', `return !document.querySelector('button.account.signed-in') && localStorage.getItem('accountToken') === null`)
    await until('the chat cleared', `return document.body.innerText.includes('Ask about yoga')`)
    await wd('POST', '/window/rect', { width: 360, height: 740 })
    await sleep(500)
    await shot('11-guest-narrow-phone')
    const fits = await run(`return document.querySelector('header').scrollWidth <= document.querySelector('header').clientWidth`)
    if (!fits) throw new Error('the header does not fit at 360 px')
  })
} catch (error) {
  console.error(error.message)
  process.exitCode = 1
} finally {
  if (session) await wd('DELETE', '').catch(() => {})
  console.log(results.join('\n'))
  console.log(`account used: ${EMAIL}`)
}
