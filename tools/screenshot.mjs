// Drive the console in a real browser to capture screenshots of signed-in pages.
// Used to verify what a reviewer actually sees, not what the API returns.
//
//   node tools/screenshot.mjs <username> <password> [lang]
//
// Requires puppeteer-core and a locally installed Chrome.

import puppeteer from 'puppeteer-core'
import fs from 'node:fs'

const [username, password, lang = 'en'] = process.argv.slice(2)
if (!username || !password) {
  console.error('usage: node tools/screenshot.mjs <username> <password> [lang]')
  process.exit(1)
}

const BASE = 'http://127.0.0.1:8000'
const OUT = '/downloads'

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/google-chrome',
  headless: 'new',
  args: ['--no-sandbox', '--disable-gpu', '--hide-scrollbars']
})

try {
  const page = await browser.newPage()
  await page.setViewport({ width: 1440, height: 1100 })

  await page.goto(`${BASE}/?lang=${lang}`, { waitUntil: 'networkidle2' })
  await page.waitForSelector('input', { timeout: 15000 })
  const inputs = await page.$$('input')
  await inputs[0].type(username)
  await inputs[1].type(password)
  await page.click('button[type=submit]')
  await page.waitForFunction(() => document.body.innerText.includes('PatrolLens') && !!document.querySelector('nav.tabs'), { timeout: 20000 })
  await new Promise((r) => setTimeout(r, 1500))

  // Seed the sample data so the queue is not empty.
  const seeded = await page.evaluate(async () => {
    const res = await fetch('/api/demo/seed', { method: 'POST', credentials: 'same-origin' })
    return res.ok
  })
  console.log('seeded:', seeded)

  // Queue
  await page.reload({ waitUntil: 'networkidle2' })
  await new Promise((r) => setTimeout(r, 2000))
  await page.screenshot({ path: `${OUT}/shot-queue-${lang}.png`, fullPage: true })
  console.log('queue shot done')

  // Open a domain detail through the queue row
  const opened = await page.evaluate(() => {
    const row = Array.from(document.querySelectorAll('tr.clickable')).find((r) => r.innerText.includes('kavipay-secure-login.in'))
    if (row) { row.click(); return true }
    return false
  })
  if (opened) {
    await new Promise((r) => setTimeout(r, 2500))
    await page.screenshot({ path: `${OUT}/shot-detail-${lang}.png`, fullPage: true })
    console.log('detail shot done')
    await page.evaluate(() => { window.location.hash = '' })
    await new Promise((r) => setTimeout(r, 1200))
  }

  // Infrastructure tab: capture the reference set, then screenshot the clusters
  await page.evaluate(() => {
    const tab = Array.from(document.querySelectorAll('button.tab')).find((b) => /Infrastructure|கட்டமைப்பு/.test(b.innerText))
    if (tab) tab.click()
  })
  await new Promise((r) => setTimeout(r, 1200))

  // Press the page's own button, the way a presenter would.
  const pressed = await page.evaluate(() => {
    const button = Array.from(document.querySelectorAll('button')).find((b) =>
      /Capture reference set|குறிப்புத் தொகுப்பைப் பதிவு செய்/.test(b.innerText)
    )
    if (!button) return false
    button.click()
    return true
  })
  console.log('pressed capture button:', pressed)
  await page.waitForFunction(() => !!document.querySelector('.banner.ok'), { timeout: 150000 })
  await new Promise((r) => setTimeout(r, 1500))
  await page.screenshot({ path: `${OUT}/shot-infrastructure-${lang}.png`, fullPage: true })
  console.log('infrastructure shot done')

  // Monitoring tab
  await page.evaluate(() => {
    const tab = Array.from(document.querySelectorAll('button.tab')).find((b) => /Monitoring|எச்சரிக்கை/.test(b.innerText))
    if (tab) tab.click()
  })
  await new Promise((r) => setTimeout(r, 1500))
  await page.screenshot({ path: `${OUT}/shot-monitoring-${lang}.png`, fullPage: true })
  console.log('monitoring shot done')
} finally {
  await browser.close()
}

for (const name of fs.readdirSync(OUT).filter((f) => f.startsWith('shot-'))) {
  const size = fs.statSync(`${OUT}/${name}`).size
  console.log(name, size)
}
