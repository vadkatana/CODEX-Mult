import { test, expect } from '@playwright/test'

test('Inspect a saved pair, navigate surface warnings and edit the next revision', async ({page})=>{
  const role = (actor:string,side:string)=>({actor,side,key:'test',sample:45})
  const beat = {kind:'block',at:16,lead:role('a','R'),reply:role('b','L')}
  const row = {id:'Open',first:61,last:105,dialogue_ru:[],beats:[beat],hasContacts:true,handReport:[]}
  const frame = {hands:{a:'R',b:'L'},axial_mm:111,frame:76,phase:'hold',target_mm:0,surface_mm:3.25,overlap:false,
    steps:{a:{foot:'L',travel_mm:120,lift_mm:0,drift_mm:0,sole_slip_mm:0.001}}}
  const data = {revision:'demo',shots:[row],roles:[{id:'a',name:'A'},{id:'b',name:'B'}],
    title:'Проба',images:[],clips:[],status:{},notes:{},changes:{},windows:{},zones:[]}
  let requested = false
  await page.route('**/api/production',r=>r.fulfill({json:{sources:[],projects:['Example']}}))
  await page.route('**/api/production/Example',r=>{
    if(r.request().method()==='POST') {
      expect(r.request().postDataJSON()).toMatchObject({task:'hands',shot:'Open',revision:'demo'})
      requested = true
      return r.fulfill({json:{status:'starting'}})
    }
    const handReport = requested ? [frame,{...frame,frame:77,surface_mm:0,overlap:true}] : []
    return r.fulfill({json:{...data,shots:[{...row,handReport}]}})
  })
  await page.route('**/api/production/Example/beats',r=>{
    expect(r.request().postDataJSON().beats[0]).toMatchObject({spacing_mm:123,arc_mm:52,prepare:14,lead:{step_mm:120,foot:"L"},reply:{step_mm:-100}})
    return r.fulfill({json:{contacts:[{}]}})
  })
  await page.goto('/')
  await page.getByRole('button',{name:'Production',exact:true}).click()
  await page.getByText('Парные движения · 1').click()
  await page.getByText('Проверить кисти без рендера').click()
  await expect(page.getByText('Удержание · кадр 76')).toBeVisible()
  await expect(page.getByText('Скольжение опоры · 0.001 мм')).toBeVisible()
  await page.getByText('К замечанию · 1').click()
  await expect(page.getByText('Пересечение сеток')).toBeVisible()
  await page.getByLabel('Цели IK, мм').fill('123')
  await page.getByLabel('Шаг ведущего').fill('120')
  await page.getByLabel('Стопа ведущего').selectOption('L')
  await page.getByLabel('Шаг партнёра').fill('-100')
  await page.getByLabel('Подготовка').fill('14')
  await page.getByLabel('Прогиб, мм').fill('52')
  await expect(page.getByLabel('Замер контакта')).toHaveCount(0)
  await page.getByText('Проверить связку').click()
  await expect(page.getByText('Открыть новую ревизию')).toBeVisible()
})

test('Preview a directed duet and invalidate it after changing the pause', async ({page})=>{
  const row = {duet:true,id:'Night',first:1,last:330,dialogue_ru:[],beats:[]}
  const data = {revision:'demo',shots:[row],roles:[{id:'max',name:'Макс'},{id:'nika',name:'Ника'}],
    title:'Проба',images:[],clips:[],status:{},notes:{},changes:{},windows:{},zones:[]}
  await page.route('**/api/production',r=>r.fulfill({json:{sources:[],projects:['Example']}}))
  await page.route('**/api/production/Example',r=>r.fulfill({json:data}))
  await page.route('**/api/production/Example/beats',r=>{
    expect(r.request().postDataJSON()).toMatchObject({beats:[],save:false,
      cinematic:{reverse:true,text:'Ника пугается.',pause:12}})
    const cuts=[{at:1,end:330,lens:38,reason:'nika · fear'}]
    return r.fulfill({json:{contacts:[],direction:{shots:{Night:{cuts}}}}})
  })
  await page.goto('/')
  await page.getByRole('button',{name:'Production',exact:true}).click()
  await page.getByText('Парные движения · 0').click()
  await page.getByRole('checkbox',{name:'Сценарий дуэта'}).check()
  await page.getByRole('textbox',{name:'Сценарий дуэта'}).fill('Ника пугается.')
  await page.getByLabel('Поменять стороны').check()
  await page.getByText('Построить карту').click()
  await expect(page.getByText('1–330 · nika · fear · 38 мм')).toBeVisible()
  await page.getByLabel('Пауза в кадрах').press('ArrowRight')
  await expect(page.getByText('Открыть новую ревизию')).toHaveCount(0)
})
