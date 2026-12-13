import { test, expect, Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
async function inspect(page: Page) {
  await button(page, 'JSON').click()
  const story = JSON.parse(await page.getByLabel('Story JSON', { exact: true }).inputValue())
  await page.getByTitle('Закрыть').click()
  return story
}
async function setNumber(page: Page, name: string, value: string) {
  const input = page.getByRole('spinbutton', { name, exact: true })
  await input.fill(value)
  await input.press('Tab')
}
async function save(page: Page) {
  await page.keyboard.press('Control+s')
  await expect(page.locator('.saving')).toHaveText('Сохранено')
}
async function shot(page: Page, id: string) {
  if (process.env.STUDIO_RECORD === '1') {
    await page.waitForTimeout(600)
    console.log(id, Math.round(await page.evaluate(() => performance.timeOrigin + performance.now())))
  }
  await page.screenshot({ path: test.info().outputPath(id + '.png'), animations: 'disabled' })
}

test('Import, timeline, revision, two actors, storyboard and film', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('dialog', (d) => d.accept())
  await page.goto('/')
  const video = page.getByTestId('film')
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.videoWidth)).toBeGreaterThan(0)
  await expect(page.locator('.shot')).toHaveCount(7)
  await page.evaluate(() => document.fonts.ready)
  await shot(page, 'editor')
  await button(page, 'Проекты').click()
  await expect(page.locator('.projectGrid article')).toHaveCount(5)
  await shot(page, 'projects')
  const path = resolve('../../stories/tram_41.json')
  const raw = JSON.parse(readFileSync(path, 'utf8').replace(/^\uFEFF/, ''))
  await page.getByLabel('Импорт JSON').setInputFiles(path)
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(await inspect(page)).toEqual(raw)
  await setNumber(page, 'Угол', '12')
  const walk = page.locator('[data-group="actions"][data-at="1"]').first()
  const box = (await walk.boundingBox())!
  const drag = async (x: number, dx: number) => {
    await page.mouse.move(x, box.y + 10)
    await page.mouse.down()
    await page.mouse.move(x + dx, box.y + 10, { steps: 5 })
    await page.mouse.up()
  }
  await drag(box.x + box.width / 2, 24)
  const moved = page.locator('[data-group="actions"]').first()
  await expect(moved).not.toHaveAttribute('data-at', '1')
  await button(page, 'Отменить').click()
  await expect(moved).toHaveAttribute('data-at', '1')
  await button(page, 'Повторить').click()
  const next = (await moved.boundingBox())!
  await drag(next.x + next.width - 3, -20)
  const edited = await inspect(page)
  expect(edited.scenes[0].cameras[0].angle).toBe(12)
  const action = edited.scenes[0].actions.find((e: any) => e.do === 'walk')
  expect(action.at).toBeGreaterThan(1)
  expect(action.end - action.at).toBeLessThan(47)
  await save(page)
  await page.reload()
  expect(await inspect(page)).toEqual(edited)
  await button(page, 'Проекты').click()
  await button(page, 'Новый проект').click()
  await page.getByPlaceholder('Название фильма').fill('Встреча в павильоне')
  await page.getByPlaceholder('Коротко о сюжете').fill('Макс показывает Нике путь.')
  await button(page, 'Создать проект').click()
  await expect(page.locator('.projectTitle')).toHaveText('Встреча в павильоне')
  await setNumber(page, 'Кадры', '6')
  await button(page, 'Новая сцена').click()
  await setNumber(page, 'Кадры', '12')
  await button(page, 'Герои').click()
  await page.getByTitle('Добавить Ника').click()
  await shot(page, 'cast')
  await button(page, 'Эмоция').click()
  await button(page, 'Движения').click()
  await expect(page.getByRole('switch', { name: 'Motion Capture' }).first()).toHaveAttribute(
    'aria-checked',
    'true',
  )
  await page.locator('.library select').first().selectOption('max')
  await page.getByTitle('Добавить walk', { exact: true }).click()
  await shot(page, 'motion')
  await page.getByTitle('Добавить point', { exact: true }).click()
  await button(page, 'Голоса').click()
  await button(page, 'Добавить реплику').click()
  await page.getByLabel('Текст реплики').fill('Туда!')
  await shot(page, 'voice')
  await page.getByRole('navigation').getByText('Камеры').click()
  await page.locator('.library .rowOption').filter({ hasText: 'wide' }).first().click()
  await save(page)
  await expect(page.locator('footer')).toContainText('Проект проверен')
  const original = await inspect(page)
  expect(original.fps).toBe(30)
  expect(original.scenes).toHaveLength(2)
  expect(original.scenes[1]).toMatchObject({
    length: 12,
    locomotion: {},
    actions: [
      { at: 1, actor: 'max', do: 'walk' },
      { at: 1, actor: 'max', do: 'point' },
    ],
    emotions: [{ at: 1, actor: 'nika' }],
    dialogue: [{ at: 1, text: 'Туда!' }],
    cameras: [{ at: 1, type: 'wide' }],
  })
  await button(page, 'Сцены').click()
  await button(page, 'Раскадровка').click()
  await expect(page.locator('.tiles button')).toHaveCount(2)
  await page.reload()
  expect(await inspect(page)).toEqual(original)
  expect(errors).toEqual([])
  if (process.env.STUDIO_REAL !== '1') return
  await page.locator('.sceneHead').nth(1).click()
  await button(page, 'Рендер').click()
  const center = page.getByRole('dialog')
  await center.getByLabel('Без реплик и диктора').check()
  const completed = page.locator('article.job[data-state=done]')
  await button(page, 'Свести звук').click()
  await expect(completed).toHaveCount(1, { timeout: 30000 })
  await button(page, 'Собрать .blend').click()
  await expect(completed).toHaveCount(2, { timeout: 120000 })
  await center.getByRole('button', { name: 'Раскадровка' }).click()
  await expect(page.locator('article.job[data-kind=board]')).toHaveCount(1)
  await button(page, 'Кадр 7').click()
  await shot(page, 'waiting')
  await expect(completed).toHaveCount(4, { timeout: 180000 })
  await page.getByTitle('Закрыть').click()
  await expect(page.locator('.monitor img[alt="Рендер кадра 7"]')).toBeVisible()
  await shot(page, 'preview')
  await page.getByTitle('Установить обложку').click()
  await button(page, 'Раскадровка').click()
  await expect(page.locator('.tiles img')).toHaveCount(2)
  await shot(page, 'board')
  await button(page, 'Рендер').click()
  await button(page, 'В очередь рендера').click()
  await shot(page, 'submitted')
  await expect(page.locator('article[data-state=running]')).toHaveCount(1, { timeout: 10000 })
  await expect(page.locator('article[data-state=running] progress')).toHaveAttribute('value', /^[1-9]/, {
    timeout: 120000,
  })
  await shot(page, 'queue')
  await expect(completed).toHaveCount(5, { timeout: 300000 })
  await shot(page, 'complete')
  const [movie] = await Promise.all([page.waitForEvent('download'), center.getByText('Экспорт MP4').click()])
  expect(
    readFileSync(await movie.path())
      .subarray(4, 8)
      .toString(),
  ).toBe('ftyp')
  await button(page, 'Смотреть MP4').first().click()
  await expect
    .poll(() =>
      page
        .locator('.inspectMedia video')
        .first()
        .evaluate((v: HTMLVideoElement) => v.videoWidth),
    )
    .toBe(640)
  await page.getByTitle('Закрыть').click()
  await expect(video).toBeVisible()
  await page.getByLabel('Скорость воспроизведения').selectOption('0.5')
  await page.getByTitle('Воспроизведение · Пробел').click()
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeGreaterThan(0.45)
  await shot(page, 'film')
  const result = (await (await page.request.get('/api/jobs')).json()).find((j: any) => j.kind === 'render')
  expect(result.done).toBe(18)
  expect(result.average).toBeGreaterThan(0)
  console.log('Verified render', result.folder, result.done)
  await page.reload()
  expect(await inspect(page)).toEqual(original)
  await button(page, 'Фильм').click()
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.videoWidth)).toBe(640)
  expect(errors).toEqual([])
})

test('Draft extensions, camera cuts, movement controls, sound and revisions', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('dialog', (d) => d.accept())
  await page.goto('/')
  const raw = JSON.parse(readFileSync(resolve('../../stories/tram_41.json'), 'utf8').replace(/^\uFEFF/, ''))
  raw.future = { colors: ['rose', 'gold'] }
  raw.scenes[0].actions[0].extension = { ease: 0.4 }
  await button(page, 'Проекты').click()
  await page.getByLabel('Импорт JSON').setInputFiles({
    name: 'extended.json',
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify(raw)),
  })
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByRole('alert')).toContainText('future')
  await setNumber(page, 'Угол', '22')
  await save(page)
  await button(page, 'JSON').click()
  const [saved] = await Promise.all([page.waitForEvent('download'), button(page, 'Экспорт JSON').click()])
  const output = JSON.parse(readFileSync(await saved.path(), 'utf8'))
  expect(output.future).toEqual(raw.future)
  expect(output.scenes[0].actions).toEqual(raw.scenes[0].actions)
  expect(output.scenes[0].cameras[0].angle).toBe(22)
  delete output.future
  delete output.scenes[0].actions[0].extension
  await page.getByLabel('Story JSON', { exact: true }).fill(JSON.stringify(output))
  await button(page, 'Применить').click()
  await expect(page.locator('[data-group="cameras"]').nth(1)).toHaveAttribute('data-at', '45')
  await page.locator('[data-group="actions"]').first().click()
  await button(page, 'Движения').click()
  const motion = page.locator('.library').getByRole('switch', { name: 'Motion Capture' })
  await motion.click()
  expect((await inspect(page)).scenes[0]).not.toHaveProperty('locomotion')
  await motion.click()
  await setNumber(page, 'Направление', '90')
  await setNumber(page, 'Расстояние', '3')
  expect((await inspect(page)).scenes[0].actions[0].to).toEqual([0.73, 2.1])
  await button(page, 'Голоса').click()
  await page.getByTitle('Прослушать ru_roman').click()
  await expect
    .poll(() => page.locator('.library audio').evaluate((a: HTMLAudioElement) => a.currentTime))
    .toBeGreaterThan(0)
  await button(page, 'Звук').click()
  await page.locator('.library .rowOption').filter({ hasText: 'wav' }).click()
  await page.locator('.inspector input[type=file]').setInputFiles(resolve('../../assets/audio/qa_v2/run.mp3'))
  await expect(page.locator('.inspector audio')).toHaveCount(1)
  await save(page)
  await page.getByTitle('История версий').click()
  await expect(page.locator('.row.history')).toHaveCount(3)
  await page.locator('.row.history').last().getByRole('button', { name: 'Вернуть' }).click()
  expect(await inspect(page)).toEqual(raw)
  await page.reload()
  expect(await inspect(page)).toEqual(raw)
  expect(errors).toEqual([])
})
