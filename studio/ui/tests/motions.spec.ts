import { test, expect } from '@playwright/test'
import { readFileSync } from 'node:fs'

test('Inspect an imported motion and export a real editorial timeline', async ({ page }) => {
  test.skip(process.env.STUDIO_BANK !== '1', 'Requires local CMU import and OTIO')
  await page.goto('/')
  await page.getByRole('button', { name: 'Движения', exact: true }).click()
  await page.locator('.motionBank summary').click()
  await page.getByLabel('Локальный клип').selectOption({ index: 1 })
  await expect(page.locator('.motionBank svg line')).toHaveCount(19)
  await page.locator('.motionBank').getByText('Пауза').click()
  await page.locator('.motionBank').getByText('Спереди').click()
  await page.screenshot({path: test.info().outputPath('motion.png')})
  await page.getByRole('button', {name:'JSON',exact:true}).click()
  const [file] = await Promise.all([page.waitForEvent('download'), page.getByText('Монтаж OTIO').click()])
  const timeline = JSON.parse(readFileSync(await file.path(), 'utf8'))
  expect(timeline.OTIO_SCHEMA).toContain('Timeline')
  expect(timeline.tracks.children[0].children.length).toBeGreaterThan(0)
})
