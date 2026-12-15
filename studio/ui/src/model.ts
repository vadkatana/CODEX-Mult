import { createContext, useContext } from 'react'

export type Group = 'actions' | 'emotions' | 'dialogue' | 'cameras' | 'audio' | 'effects' | 'props'
export type Panel = 'scenes' | 'cast' | 'movement' | 'cameras' | 'voice' | 'set' | 'sound'
export type Mode = 'board' | 'animatic' | 'scene' | 'frame' | 'film'
export type Modal = 'notes' | 'production' | 'projects' | 'new' | 'json' | 'history' | 'render' | 'settings' | null
export type Selection = { kind: Group | 'scene' | 'role'; index: number; actor?: string }
export type Data = Record<string, any>
export interface EventData extends Data {
  at: number
  end?: number
  actor?: string
  type?: string
}
export interface Scene extends Data {
  length: number
  location: string
  cast: Record<string, number[]>
  auto?: boolean
  cameras?: EventData[]
  actions?: EventData[]
  emotions?: EventData[]
  dialogue?: EventData[]
  audio?: EventData[]
  effects?: EventData[]
  props?: [string, number, number, number][]
}
export interface Story extends Data {
  version: 1 | 2
  title: string
  id: string
  duration: number
  fps?: number
  characters: Record<string, Data>
  scenes: Scene[]
}
export interface Project {
  id: string
  title: string
  description: string
  revision: number
  modified: number
  cover: string | null
  origin: string | null
  archived: number
  story: Story
  history: { revision: number; stamp: number }[]
  reference: boolean
}
export type Job = {
  id: string
  kind: string
  project: string
  state: string
  frames: number[]
  revision: number
  total: number
  title: string
  created: number
  folder: string
  muted: number
} & Data
export type Shot = EventData & { first: number; last: number; scene: number; type: string; actor: string }
export type Catalog = {
  studio: Data
  cinema: Data
  voices: string[]
  samples: Record<string, string>
  tools: Record<string, boolean>
}
export type Check = { valid: boolean; draftable?: boolean; error?: string; shots: Shot[] }
export type AppState = {
  project: Project
  story: Story
  catalog: Catalog
  dirty: boolean
  check: Check
  jobs: Job[]
  frame: number
  fps: number
  total: number
  si: number
  scene: Scene
  base: number
  local: number
  sel: Selection
  panel: Panel
  mode: Mode
  playing: boolean
  modal: Modal
  setPanel: (p: Panel) => void
  setMode: (v: Mode) => void
  setModal: (m: Modal) => void
  seek: (frame: number) => void
  select: (kind: Selection['kind'], i?: number, actor?: string) => void
  edit: (fn: (draft: Story, scene: Scene) => void) => void
  replace: (s: Story) => void
  add: (kind: Group, data: Data, at?: number) => void
  remove: () => void
  play: () => void
  retake: () => void
  launch: (kind: string, muted?: boolean) => Promise<void>
  save: () => Promise<Project>
  notify: (s: string) => void
  choose: (p: Project) => void
  open: (id: string) => Promise<void>
  muted: boolean
  setMuted: (b: boolean) => void
  refresh: () => Promise<void>
  film?: string
  still: (n: number) => string | undefined
  ready?: Job
  errors: string
  actor: string
}
export const Context = createContext<AppState>(null!)
export const useStudio = () => useContext(Context)
export async function api<T = any>(url: string, method = 'GET', data?: any): Promise<T> {
  const res = await fetch('/api/' + url, {
    method,
    headers: {
      'X-Toon-Studio': '1',
      'Content-Type': data instanceof Blob ? 'application/octet-stream' : 'application/json',
    },
    body: data instanceof Blob ? data : data === undefined ? undefined : JSON.stringify(data),
  })
  const out = await res.json().catch(() => ({ detail: 'Сервер недоступен' }))
  if (!res.ok) throw Error(typeof out.detail === 'string' ? out.detail : 'Проверьте значения полей')
  return out
}
export function download(story: Story) {
  saveText(story.id + '.json', JSON.stringify(story, null, 2))
}
export function saveText(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}
export const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(max, n))
export const pad = (n: number) => String(n).padStart(2, '0')
export const tc = (f: number, fps: number) =>
  [Math.floor(f / 3600 / fps), Math.floor(f / 60 / fps) % 60, Math.floor(f / fps) % 60, f % fps]
    .map(pad)
    .join(':')
export const size = (s: Story) => s.scenes.reduce((n, sc) => n + sc.length, 0)
export const offset = (s: Story, i: number) => s.scenes.slice(0, i).reduce((n, sc) => n + sc.length, 0)
export const locate = (s: Story, f: number) => {
  let b = 0
  for (let i = 0; i < s.scenes.length; i++) {
    b += s.scenes[i].length
    if (f <= b) return i
  }
  return Math.max(0, s.scenes.length - 1)
}
export const names: Record<string, string> = {
  hero: 'Макс',
  courier: 'Ника',
  guard: 'Охранник',
  worker: 'Рабочий',
  scout: 'Разведчица',
  boss: 'Босс',
  eve: 'Ева',
  max: 'Макс',
  nika: 'Ника',
  empty: 'Павильон',
  warehouse: 'Склад',
  office: 'Офис',
  day_street: 'Дневная улица',
  night_street: 'Ночная улица',
  living_room: 'Гостиная',
  animation_lab: 'Animation Lab',
  forest_path: 'Лесная тропа',
  SheenChair: 'Кресло · CC0',
  GlassVaseFlowers: 'Ваза с цветами · CC0',
  ToyCar: 'Игрушечная машина · CC0',
  Lantern: 'Переносной фонарь · CC0',
  WaterBottle: 'Бутылка · CC0',
  BoomBox: 'Магнитола · CC0',
  BuildingGarage: 'Автосервис · CC0',
  BuildingSmallA: 'Дом с аркой · CC0',
  BuildingSmallB: 'Городской дом B · CC0',
  BuildingSmallC: 'Городской дом C · CC0',
  BuildingSmallD: 'Городской дом D · CC0',
  GrassTreesTall: 'Высокие деревья · CC0',
  PavementFountain: 'Фонтан · CC0',
  RoadStraightLightposts: 'Улица с фонарями · CC0',
  RoadIntersection: 'Перекрёсток · CC0',
  RoadStraight: 'Проезжая часть · CC0',
  VehicleTruckRed: 'Красный грузовик · CC0',
  VehicleTruckGreen: 'Зелёный грузовик · CC0',
  VehicleMotorcycle: 'Мотоцикл · CC0',
  idle: 'Ожидание',
  walk: 'Ходьба',
  brisk: 'Быстрый шаг',
  run: 'Бег',
  sprint: 'Спринт',
  stop: 'Остановка',
  turn: 'Поворот',
  look: 'Взгляд',
  talk: 'Разговор',
  point: 'Указать',
  cross: 'Скрестить руки',
  sit: 'Сесть',
  stand: 'Встать',
  fall: 'Падение',
  rise: 'Подъём',
  reach: 'Дотянуться',
  jump: 'Прыжок',
  hit: 'Реакция на удар',
  punch: 'Удар',
  dodge: 'Уклонение',
  neutral: 'Нейтрально',
  smile: 'Улыбка',
  anger: 'Злость',
  fear: 'Испуг',
  sad: 'Грусть',
  surprise: 'Удивление',
  confident: 'Уверенность',
  doubt: 'Сомнение',
  squint: 'Прищур',
  blink: 'Моргание',
  establishing: 'Общий план',
  wide: 'Широкий план',
  full: 'В полный рост',
  medium: 'Средний план',
  mcu: 'Средне-крупный',
  close: 'Крупный план',
  extreme: 'Деталь',
  over: 'Из-за плеча',
  reverse: 'Обратный план',
  low: 'Нижний ракурс',
  high: 'Верхний ракурс',
  top: 'Строго сверху',
  dutch: 'Голландский угол',
  pov: 'От первого лица',
  track: 'Слежение',
  dolly_in: 'Наезд',
  dolly_out: 'Отъезд',
  orbit: 'Облёт',
  crane: 'Кран',
  reveal: 'Раскрытие',
  push: 'Приближение',
  pull: 'Отдаление',
  whip: 'Панорама',
  rack: 'Перевод фокуса',
  handheld: 'С рук',
  static: 'Статичный',
  shake: 'Тряска',
  cut: 'Склейка',
  match: 'По совпадению',
  action: 'По движению',
  fade_in: 'Из затемнения',
  fade_out: 'В затемнение',
  dissolve: 'Наплыв',
  dip: 'Через чёрный',
  j_cut: 'J-cut',
  l_cut: 'L-cut',
  ambience: 'Атмосфера',
  steps: 'Шаги',
  music: 'Музыка',
  swish: 'Взмах',
  bell: 'Звонок',
  rumble: 'Гул',
  power: 'Энергия',
  alarm: 'Сирена',
  splash: 'Всплеск',
  click: 'Щелчок',
  wav: 'Аудиофайл',
  narrator: 'Закадровый голос',
  scene: 'Сцена',
  role: 'Персонаж',
  actions: 'Действие',
  emotions: 'Эмоция',
  cameras: 'Камера',
  dialogue: 'Реплика',
  audio: 'Звук',
  effects: 'Эффект',
  props: 'Реквизит',
  day: 'День',
  night: 'Ночь',
  cool: 'Холодный',
  sunset: 'Закат',
  L: 'Слева',
  R: 'Справа',
  rain: 'Дождь',
  snow: 'Снег',
  smoke: 'Дым',
  fog: 'Туман',
  fire: 'Огонь',
  sparks: 'Искры',
  dust: 'Пыль',
  speed: 'Скорость',
  flash: 'Вспышка',
  impact: 'Удар',
  light: 'Свет',
  dramatic: 'Драматичный',
  backlight: 'Контровой',
  queued: 'В очереди',
  running: 'Выполняется',
  failed: 'Ошибка',
  done: 'Готово',
  interrupted: 'Прервано',
  cancelled: 'Отменено',
  created: 'Подготовка',
  preview_ready: 'Кадр готов',
  board: 'Раскадровка',
  build: 'Сборка сцены',
  preview: 'Предпросмотр',
  render: 'Рендер',
  export: 'Экспорт',
  complete: 'Завершено',
  built: 'Сцена собрана',
  audio_ready: 'Звук готов',
}
export const label = (k?: string) => (k ? (Object.hasOwn(names, k) ? names[k] : k) : '—')
export const title = (p: Project) =>
  p.origin && p.title.includes('· проба V2')
    ? 'Последний трамвай' +
      (p.origin === 'tram_41' ? ' 4.1' : '') +
      (p.title.includes('копия') ? ' · копия' : '')
    : p.origin === 'animation_lab' && p.title.startsWith('Пластика ·')
      ? 'Animation Lab'
      : p.title
export const poster = (origin?: string | null) =>
  origin ? '/art/' + (origin === 'tram_v2' || origin === 'tram' ? 'shot1' : origin) + '.webp' : undefined
export const media = (j: Job, name: string) => '/api/jobs/' + j.id + '/media/' + name
export const stillName = (f: number, where = 'previews') => where + '/' + String(f).padStart(6, '0') + '.png'
export const voiceNames: Record<string, string> = {
  ru_roman: 'Роман',
  ru_ekaterina: 'Екатерина',
  ru_igor: 'Игорь',
  ru_dmitriy: 'Дмитрий',
  ru_bogdan: 'Богдан',
  ru_karina: 'Карина',
}
export const presets: Record<string, string> = {
  hero: 'max',
  courier: 'nika',
  guard: 'guard',
  worker: 'worker',
  scout: 'scout',
}
export const moving = ['walk', 'brisk', 'run', 'sprint']
export const tracks: Group[] = ['actions', 'emotions', 'dialogue', 'cameras', 'audio', 'effects', 'props']
export function sceneFor(actor: string, version: number, length = 120): Scene {
  return {
    location: 'empty',
    length,
    cast: { [actor]: [0, 0, 0] },
    actions: [],
    emotions: [],
    dialogue: [],
    audio: [],
    effects: [],
    props: [],
    cameras: version === 2 ? [] : [{ at: 1, type: 'wide', actor }],
    ...(version === 2 ? { auto: true, locomotion: {}, lighting: { scheme: 'cool' } } : {}),
  }
}
export function newStory(title: string) {
  return {
    version: 2,
    id: 'film_' + crypto.randomUUID().slice(0, 8),
    title,
    fps: 30,
    duration: 4,
    profile: 'fast',
    auto: true,
    orientation: 'landscape',
    characters: { max: { preset: 'hero', voice: 'ru_roman' } },
    scenes: [sceneFor('max', 2)],
  } as Story
}
export function isAuto(s: Story, sc: Scene) {
  return s.version === 2 && (sc.auto ?? s.auto ?? !sc.cameras?.length)
}
export function resetAction(e: Data, kind: string, sc: Scene, fps: number) {
  for (const p of ['to', 'angle', 'point', 'target', 'capture', 'capture_side', 'palm']) delete e[p]
  e.do = kind
  if (moving.includes(kind)) {
    const [x, y] = startXY(sc, e)
    const heading = ((sc.cast[e.actor]?.[2] || 0) * Math.PI) / 180
    const steps = ({ walk: 2.55, brisk: 4.25, run: 6.6, sprint: 9.6 } as Record<string, number>)[kind]
    const length = steps * ((e.end - e.at + 1) / fps)
    e.to = [+(x + Math.sin(heading) * length).toFixed(3), +(y - Math.cos(heading) * length).toFixed(3)]
  }
  if (['brisk', 'sprint'].includes(kind)) sc.locomotion ??= {}
  if (['turn', 'look'].includes(kind)) e.angle = kind === 'turn' ? 90 : 25
  if (kind === 'punch') e.target = Object.keys(sc.cast).find((k) => k !== e.actor)
  if (kind === 'reach') e.point = [-1.42, -1.34, 4.35]
}
export function setCamera(v: Data, type: string, sc: Scene) {
  v.type = type
  if (['over', 'reverse', 'pov'].includes(type)) v.from = Object.keys(sc.cast).find((k) => k !== v.actor)
  else delete v.from
  if (type === 'rack') v.focus = Object.keys(sc.cast).find((k) => k !== v.actor) || v.actor
}
export function naturalError(s: string) {
  return s
    .replace(/scenes\[(\d+)\]/g, (_, n) => 'Сцена ' + (+n + 1))
    .replace(/scene (\d+)/g, 'Сцена $1')
    .replace(/\.(\w+)\[(\d+)\]/g, (_, key, n) => ' · ' + label(key) + ' ' + (+n + 1))
}

// Base values from engine/cinema/camera.py and engine/studio/lens.py.
// A missing field stays absent on export until the author overrides it.
const cinemaLens: Record<string, [number, number]> = {
  establishing: [16, 32],
  wide: [14, 36],
  full: [12.6, 45],
  medium: [7.5, 49],
  mcu: [5.4, 57],
  close: [3.54, 65],
  extreme: [2.02, 79],
  over: [5.7, 42],
  reverse: [5, 55],
  low: [13, 32],
  high: [14, 39],
  top: [14, 35],
  dutch: [7.8, 44],
  pov: [5.7, 28],
  track: [12.9, 38],
  dolly_in: [13, 42],
  dolly_out: [9, 41],
  orbit: [12, 36],
  crane: [15, 38],
  reveal: [8, 44],
  push: [5.1, 57],
  pull: [5.3, 56],
  whip: [9, 37],
  rack: [7.6, 62],
  handheld: [6.7, 47],
  static: [5.4, 59],
  shake: [12, 35],
}
const studioLens: Record<string, [number, number]> = {
  wide: [14, 35],
  low: [11, 33],
  high: [14, 39],
  medium: [6.6, 49],
  track: [11.9, 38],
  push: [5.2, 54],
  pull: [5.2, 54],
  close: [4.44, 58],
  extreme: [2.24, 70],
  over: [6.3, 42],
  orbit: [11.9, 38],
  shake: [11.7, 36],
}

export function cameraDefaults(type: string, v2: boolean) {
  const [span, lens] = (v2 ? cinemaLens : studioLens)[type] || [6.6, 50]
  const heights: Record<string, number> = { low: -2.24, high: 4.7, over: v2 ? 0.64 : 0.73, top: 10 }
  const motion: Record<string, number> = {
    orbit: v2 ? 54 : 66,
    crane: 5.4,
    reveal: 28,
    whip: 48,
    handheld: 0.042,
    shake: 0.09,
  }
  return {
    span,
    lens,
    height: heights[type] ?? 0.18,
    amount: motion[type],
    tilt: type === 'dutch' ? -11 : 0,
    aperture: type === 'rack' ? 0.24 : 22,
  }
}

export function startXY(sc: Scene, e: Data): number[] {
  let origin = sc.cast[e.actor] || [0, 0]
  for (const event of sc.actions || []) {
    if (event.actor === e.actor && moving.includes(event.do) && event.to && event.at < e.at) origin = event.to
  }
  return origin
}

export function framingMessage(w: Data) {
  const issues: Record<string, string> = {
    'face outside': 'лицо за кадром',
    'face near edge': 'лицо у края',
    'feet cropped': 'обрезаны стопы',
    'camera near mesh': 'камера рядом с объектом',
  }
  return [
    w.frame ? 'Кадр ' + w.frame : '',
    w.actor ? label(w.actor) : '',
    issues[w.issue] || w.issue || JSON.stringify(w),
  ]
    .filter(Boolean)
    .join(' · ')
}
