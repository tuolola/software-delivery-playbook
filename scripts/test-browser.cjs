// Optional local browser checks. Only test our loopback demo with throwaway data.
const assert = require('node:assert/strict')
const fs = require('node:fs/promises')
const os = require('node:os')
const path = require('node:path')
const { createRequire } = require('node:module')
const { spawn } = require('node:child_process')
const { once } = require('node:events')
const { createInterface } = require('node:readline')
const root = path.resolve(__dirname, '..')
const local = createRequire(path.resolve(process.env.RENDER_DEPS || root, 'package.json'))
const { chromium } = local('playwright-core')
const projectMode = process.argv[2] === '--junit'
const output = projectMode ? undefined : process.env.BOOKING_SHOTS
const forms = [
  ['desktop', 1280, 900], ['tablet', 820, 980], ['mobile', 390, 844], ['narrow', 320, 720]
]

async function snapshot(page, name) {
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name)
  if (output && ['desktop', 'mobile', 'confirmed', 'narrow'].includes(name)) {
    await fs.mkdir(output, { recursive: true })
    await page.screenshot({ path: path.join(output, 'booking-' + name + '.png'), fullPage: true })
  }
}

async function verify(browser, url) {
  const errors = []
  const page = await browser.newPage({ locale: 'zh-CN', reducedMotion: 'reduce' })
  page.setDefaultTimeout(5000)
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/*', route => {
    const here = new URL(route.request().url()).origin === url
    if (!here) errors.push('unexpected origin')
    return here ? route.continue() : route.abort()
  })
  const waitForText = text => page.getByText(text, { exact: true }).waitFor()
  const slot = page.getByRole('radio', { name: /周六上午/ })
  const confirm = page.getByRole('button', { name: '确认预约' })
  const cancel = page.getByRole('button', { name: '取消这次预约' })
  const state = await (await page.request.get(url + '/api/state')).json()
  await page.goto(url)
  await slot.waitFor()
  assert.equal(await page.getByRole('radio').count(), 4)
  assert(await page.getByRole('radio', { name: /周日上午/ }).isDisabled())
  assert(await confirm.isDisabled())
  for (const [name, width, height] of forms) {
    await page.setViewportSize({ width, height })
    await snapshot(page, name)
  }
  // A08: keyboard-only flow, including reload and cancellation.
  await page.keyboard.press('Tab')
  assert(await slot.evaluate(e => e === document.activeElement))
  await page.keyboard.press('Space')
  await page.keyboard.press('Tab')
  assert(await confirm.evaluate(e => e === document.activeElement))
  await page.keyboard.press('Enter')
  await waitForText('预约成功')
  await page.reload()
  await waitForText('预约成功')
  await page.setViewportSize({ width: 390, height: 844 })
  await snapshot(page, 'confirmed')
  const other = await browser.newPage()
  await other.goto(url)
  await other.getByRole('radio', { name: /周六上午/ }).waitFor({ timeout: 5000 })
  assert(await other.getByRole('radio', { name: /周六上午/ }).isDisabled())
  assert.equal(await other.getByText('预约成功').count(), 0)
  await other.close()
  await cancel.click()
  await waitForText('这次预约已取消。')
  await slot.check()
  // A07: persist a real write, drop its response and the first read, then restore.
  let reads = 0
  let writes = 0
  await page.route('**/api/book', async route => {
    writes += 1
    const response = await route.fetch()
    assert.equal(response.status(), 200)
    await route.abort()
  })
  await page.route('**/api/state', route => ++reads === 1 ? route.abort() : route.continue())
  await confirm.click()
  await waitForText('预约状态待确认')
  assert(!await confirm.isVisible())
  await page.getByRole('button', { name: '重新查询预约' }).click()
  await waitForText('预约成功')
  assert.equal(writes, 1)
  assert.equal(reads, 2)
  await cancel.click()
  await slot.waitFor()
  assert(await slot.isEnabled())
  await page.unroute('**/api/state')
  // The zero-availability case uses a controlled response, separate from real persistence.
  await page.route('**/api/state', async route => {
    const response = await route.fetch()
    const state = await response.json()
    state.slots.forEach(s => { s.free = 0 })
    await route.fulfill({ json: state })
  })
  await page.reload()
  await waitForText('本周时段已约满，可稍后刷新查看余位。')
  assert.equal(await page.locator('input[disabled]').count(), 4)
  assert.deepEqual(errors, [])
  if (output) {
    const report = {
      version: state.version, browser: 'Chromium ' + browser.version(), desktopAndEmulatedWidths: forms,
      keyboardAt320: true, reloadPreserved: true, secondVisitorIsolated: true, cancelRestored: true,
      afterLoss: { serverReceivedWrites: writes, firstReadDropped: true, recoveredOriginal: true },
      soldOutAll: 'simulated response', errors
    }
    await fs.writeFile(path.join(output, 'browser.json'), JSON.stringify(report, null, 2) + '\n')
  }
  console.log('PASS: 4 widths, keyboard, reload, second visitor, cancel, dropped write response, retry, simulated sold-out.')
}

async function main() {
  assert(process.argv.length === 2 || (projectMode && process.argv.length === 4), 'Expected --junit <file>')
  let service = path.join(root, 'examples/booking')
  if (projectMode) {
    const plan = JSON.parse(await fs.readFile('docs/context/PLAN.json', 'utf8'))
    assert.equal(plan.profile, 'booking')
    service = path.resolve('studio')
  }
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'studio-browser-'))
  const server = spawn(process.env.PYTHON || 'python', ['-B', 'server.py',
    '--db', path.join(directory, 'studio.sqlite3')], { cwd: service, stdio: ['ignore', 'pipe', 'inherit'] })
  const closed = once(server, 'close')
  const lines = createInterface({ input: server.stdout })
  let browser
  try {
    const { value: url } = await lines[Symbol.asyncIterator]().next()
    assert.match(url || '', /^http:\/\/127\.0\.0\.1:\d+$/)
    browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
    await verify(browser, url)
    if (projectMode) {
      await fs.writeFile(process.argv[3],
        '<testsuite tests="1"><testcase name="A08_keyboard_and_narrow_view"/></testsuite>\n',
        { flag: 'wx' })
    }
  } finally {
    lines.close()
    if (browser) await browser.close()
    server.kill()
    await closed
    await fs.rm(directory, { recursive: true, force: true })
  }
}

main().catch(error => { console.error(error); process.exitCode = 1 })
