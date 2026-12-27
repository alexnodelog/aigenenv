import { chromium } from 'playwright-core';
const [url, name] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const page = await browser.newPage({ viewport: { width: 900, height: 700 } });
const shot = (n) => page.screenshot({ path: `${name}-${n}.jpg`, type: 'jpeg', quality: 35 });
await page.goto(url); await page.waitForTimeout(7000); await shot('1');
console.log((await page.innerText('body')).slice(0, 900));
const box = page.locator('[contenteditable=true], textarea').first();
if (await box.count()) { await box.click(); await page.keyboard.type('go'); await page.keyboard.press('Enter'); await page.waitForTimeout(25000); await shot('2'); console.log('AFTER', (await page.innerText('body')).slice(0, 1200)); }
await browser.close();
