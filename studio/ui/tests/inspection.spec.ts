import { test, expect } from '@playwright/test'
import { execFileSync } from 'node:child_process'

test('Inspect a local take without uploading, then reject mismatched timing', async ({ page }, info) => {
  const movie = info.outputPath('preview.mp4')
  execFileSync('ffmpeg', [
    '-v',
    'error',
    '-f',
    'lavfi',
    '-i',
    'testsrc2=size=320x180:rate=30:duration=2',
    '-c:v',
    'libx264',
    '-pix_fmt',
    'yuv420p',
    movie,
  ])
  const report = {
    first: 101,
    last: 160,
    fps: 30,
    scene_sha256: 'a'.repeat(64),
    shots: [
      { id: 'A', first: 101, last: 130 },
      { id: 'B', first: 131, last: 160 },
    ],
    contract: { contacts: [{ id: 'Grip', first: 117, last: 124 }] },
    contacts: { Grip: { samples: 8, missing: 0, max_mm: 6.25, max_slip_mm: 1 } },
    issues: [
      { frame: 121, kind: 'gap_mm', subject: 'Grip', value: 6.25 },
      { frame: 141, kind: 'intersection', subject: ['A', 'B'] },
    ],
  }
  const attach = (data: unknown) =>
    page.getByLabel('Отчёт JSON').setInputFiles({
      name: 'inspection.json',
      mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify(data)),
    })
  await page.goto('/')
  await page.getByRole('button', { name: 'Production', exact: true }).click()
  await page.getByRole('button', { name: 'Контроль дубля' }).click()
  const posted: string[] = []
  page.on('request', (req) => {
    if (req.method() === 'POST') posted.push(req.url())
  })
  await attach(report)
  await page.getByLabel('Видео дубля').setInputFiles(movie)
  const loop = page.getByText('Повтор ±10 кадров')
  await expect(loop).toBeEnabled()
  await page.getByText('Grip · 117–124').click()
  await expect(page.getByText('Кадр 117', { exact: true })).toBeVisible()
  await page.getByText('121 · Разрыв контакта').click()
  await expect(page.getByText('Кадр 121', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '+1', exact: true }).click()
  await expect(page.getByText('Кадр 122', { exact: true })).toBeVisible()
  await page.getByLabel('Скорость просмотра').selectOption('0.5')
  await loop.click()
  const video = page.locator('.inspection video')
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(false)
  expect(await video.evaluate((v: HTMLVideoElement) => v.playbackRate)).toBe(0.5)
  await page.getByText('Остановить повтор').click()
  await page.getByLabel('Вид замечания').selectOption('intersection')
  await expect(page.getByText('121 · Разрыв контакта')).toHaveCount(0)
  await page.getByText('141 · Пересечение').click()
  await expect(page.getByText('Кадр 141', { exact: true })).toBeVisible()
  await page.screenshot({ path: info.outputPath('review.png') })
  await attach({ ...report, fps: 24 })
  await expect(page.getByText(/Длительность видео и отчёта/)).toBeVisible()
  await expect(loop).toBeDisabled()
  await attach({ ...report, issues: [{ frame: 9999, kind: 'test', subject: 'A' }] })
  await expect(page.getByText(/Нужен корректный отчёт/)).toBeVisible()
  expect(posted).toEqual([])
})
