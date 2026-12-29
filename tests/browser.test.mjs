import { after, before, test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtemp, rm, access } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const root = fileURLToPath(new URL('../', import.meta.url))
const button = (page, name) => page.getByRole('button', { name, exact: true })
const text = (page, value) => page.getByText(value, { exact: true }).waitFor()
let browser

before(async () => {
  await access(join(root, 'dist/index.html'))
  browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge', headless: true })
})
after(() => browser?.close())

// Each case starts from the original seed data, including when run in isolation.
async function openApp(t, mobile = false) {
  const dir = await mkdtemp(join(tmpdir(), 'cockpit-ui-'))
  const child = spawn(process.env.PYTHON || 'python', ['-X', 'utf8', 'run.py', '--port', '0'], {
    cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'inherit'],
    env: { ...process.env, COCKPIT_DB: join(dir, 'test.sqlite3') },
  })
  let context
  t.after(async () => {
    await context?.close()
    if (child.exitCode === null && child.pid && child.signalCode === null) {
      const closed = once(child, 'close')
      child.kill()
      await closed
    }
    await rm(dir, { recursive: true, force: true, maxRetries: 3 })
  })
  const url = await new Promise((resolve, reject) => {
    let output = ''
    const timer = setTimeout(() => reject(new Error('Python 服务启动超时')), 15000)
    child.once('error', error => { clearTimeout(timer); reject(error) })
    child.once('exit', code => { clearTimeout(timer); reject(new Error('Python 已退出 ' + code)) })
    child.stdout.on('data', chunk => {
      output += chunk
      const match = output.match(/http:\/\/127\.0\.0\.1:\d+\//)
      if (match) { clearTimeout(timer); resolve(match[0]) }
    })
  })
  context = await browser.newContext({
    locale: 'zh-CN', isMobile: mobile, hasTouch: mobile,
    viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 960 },
  })
  // A build with a custom API base must never send test writes to another server.
  await context.route(/^https?:\/\//, route =>
    route.request().url().startsWith(url) ? route.continue() : route.abort('blockedbyclient'))
  const errors = []
  context.on('page', p => p.on('pageerror', error => errors.push(error.message)))
  t.after(() => assert.deepEqual(errors, []))
  context.setDefaultTimeout(7000)
  const page = await context.newPage()
  await page.goto(url)
  await text(page, '曜行 S7')
  return page
}

test('车控状态刷新后保留，日志和六组车辆参数可查', async t => {
  const p = await openApp(t)
  const lock = p.locator('.controls button').filter({ hasText: '车锁' })
  await lock.click()
  await text(lock, '已开锁')
  await p.reload()
  await text(lock, '已开锁')
  await button(p, '车辆动态').click()
  await text(p.getByRole('dialog'), '已开锁')
  await button(p, '关闭').click()
  await button(p, '车辆信息').click()
  await text(p, '车架号')
  assert.equal(await p.locator('.spec-grid section').count(), 6)
})

test('一键充电后电量增加，手动停止并生成充电记录', async t => {
  const p = await openApp(t)
  await button(p, '一键充电').click()
  await text(p, '充电中')
  await p.waitForFunction(() => parseFloat(document.querySelector('.charge-ring strong')?.textContent) > 78)
  await button(p, '停止充电').click()
  await text(p, '未充电')
  await text(p.locator('.records article').first(), '已停止')
  await p.reload()
  await text(p.locator('.records article').first(), '已停止')
})

test('切换城市同步独立副屏与七日预报', async t => {
  const p = await openApp(t)
  await button(p, '七日天气').click()
  const opened = p.context().waitForEvent('page')
  await p.getByRole('link', { name: '打开天气副屏' }).click()
  const screen = await opened
  await text(screen.locator('.weather-main'), '天津市')
  await button(p.locator('.city-list'), '北京市').click()
  await text(screen.locator('.weather-main'), '北京市')
  assert.equal(await screen.locator('.forecast-row > div').count(), 7)
  assert.deepEqual(await screen.locator('.forecast-row strong').allTextContents(),
                   await p.locator('.forecast-row strong').allTextContents())
})

test('常规保养可预约，查看详情并取消', async t => {
  const p = await openApp(t)
  await p.getByRole('link', { name: '维保服务' }).click()
  await p.getByLabel('联系人姓名').fill('模拟车主')
  await button(p, '提交预约').click()
  const row = p.locator('.order-row').first()
  await text(row, '已预约')
  await row.click()
  await p.getByRole('dialog').getByText(/模拟车主/).waitFor()
  await button(p, '取消预约').click()
  await button(p, '确认取消').click()
  await text(row, '已取消')
})

test('车辆维修拒绝空签名，手写后模拟支付并回查', async t => {
  const p = await openApp(t)
  await p.getByRole('link', { name: '维保服务' }).click()
  await button(p, '车辆维修').click()
  await p.getByRole('checkbox', { name: /前制动片/ }).check()
  await button(p, '提交预约').click()
  await text(p.locator('.notice'), '请在签名区手写签名')
  const canvas = p.locator('canvas')
  await canvas.scrollIntoViewIfNeeded()
  const { x, y } = await canvas.boundingBox()
  await p.mouse.move(x + 50, y + 30)
  await p.mouse.down()
  await p.mouse.move(x + 140, y + 80, { steps: 12 })
  await p.mouse.move(x + 200, y + 30, { steps: 8 })
  await p.mouse.up()
  await button(p, '提交预约').click()
  await text(p.getByRole('dialog'), '¥ 480')
  await button(p, '确认模拟支付').click()
  const row = p.locator('.order-row').first()
  await text(row, '已预约')
  await p.reload()
  await text(row, '已预约')
  await row.click()
  await p.getByAltText('工单签名').waitFor()
  await text(p.getByRole('dialog'), '车辆维修 · 已预约')
})

test('手机布局可添加车辆和充电桩，空地址使用默认车位', async t => {
  const p = await openApp(t, true)
  await p.getByRole('link', { name: '充电' }).tap()
  await button(p, '添加车辆').tap()
  await p.getByLabel('车辆名称').fill('测试 S3')
  await p.getByLabel('车牌号码').fill('津AD12345')
  await button(p, '确认添加').tap()
  await text(p, '测试 S3')
  await button(p, '添加充电桩').tap()
  await p.getByLabel('充电桩名称').fill('备用桩')
  await button(p, '确认添加').tap()
  await p.locator('.device-row').getByText(/家庭车位/).waitFor()
  await p.reload()
  await text(p, '测试 S3')
  assert.equal(await p.locator('select option:checked').textContent(), '备用桩')
})

test('手机布局五项导航无横向溢出，图表可切换数量与百分比', async t => {
  const p = await openApp(t, true)
  for (const [tab, selector] of [['爱车', '.controls'], ['充电', '.charge-ring'], ['服务', '.booking'],
                                  ['天气', '.forecast-row'], ['分析', '.plot']]) {
    await p.getByRole('link', { name: tab, exact: true }).tap()
    await p.locator(selector).waitFor()
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), tab)
  }
  await text(p.locator('.cohort').last(), '31.3%')
  await button(p, '车辆数').tap()
  await text(p.locator('.cohort').last(), '20 辆')
  await button(p, '查看统计明细').tap()
  await text(p.locator('tbody'), '68.8%')
})

test('断开 API 后缓存可读，禁止写入，重连后恢复', async t => {
  const p = await openApp(t)
  await p.route('**/api/**', route => route.abort())
  await p.reload()
  await p.locator('.offline').waitFor()
  const lock = p.locator('.controls button').filter({ hasText: '车锁' })
  await lock.click()
  await text(p.locator('.notice'), '本地服务离线，暂时无法操作')
  await text(lock, '已上锁')
  await p.unroute('**/api/**')
  await button(p, '重连').click()
  await p.locator('.offline').waitFor({ state: 'hidden' })
  await lock.click()
  await text(lock, '已开锁')
})
