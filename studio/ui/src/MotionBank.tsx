import { useEffect, useMemo, useState } from 'react'
import { api, Data, label, useStudio } from './model'

// Orthographic inspection of the actual source joints in leg-length units.
function Skeleton({ clip }: { clip: Data }) {
  const [frame, seek] = useState(0)
  const [side, rotate] = useState(true)
  const [running, play] = useState(true)
  const n = clip.preview.length
  useEffect(() => {
    if (!running) return
    const id = setInterval(() => seek((i) => (i + 1) % n), (1000 * clip.seconds) / n)
    return () => clearInterval(id)
  }, [running, n, clip])
  const p = clip.preview[frame]
  const bones = Object.keys(clip.parents)
  const project = (v: number[], j: number) => [side ? v[j]*.35 - v[j+1]*.94 : v[j], -v[j+2]]
  const view = useMemo(() => {
    const points = clip.preview.flatMap((v: number[]) => bones.map((_, i) => project(v, 3*i)))
    const xs = points.map((v: number[]) => v[0]), ys = points.map((v: number[]) => v[1])
    const x = Math.min(...xs), y = Math.min(...ys)
    const w = Math.max(...xs) - x, h = Math.max(...ys) - y
    return { x: x + w/2, y: y + h/2, scale: Math.min(179 / (w || 1), 116 / (h || 1)) }
  }, [clip, side])
  const xy = (name: string) => {
    const j = bones.indexOf(name) * 3
    const [x, y] = project(p, j)
    return { x: 100 + view.scale * (x - view.x), y: 68 + view.scale * (y - view.y) }
  }
  return (
    <>
      <svg viewBox="0 0 200 138" aria-label="Скелет источника" style={{ width: '100%', height: 130 }}>
        {bones.map((name) => {
          const a = xy(clip.parents[name] || name)
          const b = xy(name)
          const color = name.endsWith('.L') ? '#ffce47' : name.endsWith('.R') ? '#81bdff' : '#cdd2db'
          return (
            <g key={name}>
              <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={color} strokeWidth={2.2} />
              <circle cx={b.x} cy={b.y} r={name === 'head' ? 6 : 2.5} fill={color} />
            </g>
          )
        })}
      </svg>
      <input type="range" min={0} max={n - 1} value={frame} aria-label="Отсчёт движения"
        style={{ width: '100%' }} onChange={(e) => { play(false); seek(+e.target.value) }} />
      <div className="row tools">
        <button className="standard" onClick={() => play(!running)}>{running ? 'Пауза' : 'Пуск'}</button>
        <button className="standard" onClick={() => rotate(!side)}>{side ? 'Спереди' : 'Сбоку'}</button>
      </div>
    </>
  )
}

const categories: Record<string, string> = {
  walk_style: 'Походка', run_style: 'Стили бега', strike: 'Удары и серии', stance: 'Стойки',
  interact: 'Взаимодействия', block: 'Блоки', dodge: 'Уклонения', roll: 'Перекаты',
  brake: 'Торможение', accelerate: 'Разгон', react: 'Реакции', daily: 'Быт',
  emotion: 'Эмоции', gesture: 'Жесты',
}
const title = (category: string) => categories[category] || label(category)

export function MotionBank({ match }: { match: (s: string) => boolean }) {
  const { scene, edit } = useStudio()
  const [bank, list] = useState<Data>({ items: [], errors: [] })
  const [filter, category] = useState('')
  const [clip, show] = useState<Data>()
  const [key, choose] = useState('')
  const [error, report] = useState('')
  useEffect(() => {
    api('motions').then(list).catch((e) => report(e.message))
  }, [])
  useEffect(() => {
    let current = true
    show(undefined)
    if (key) api('motions/' + key).then((r) => current && show(r)).catch((e) => current && report(e.message))
    return () => { current = false }
  }, [key])
  const shown = bank.items.filter(({metadata: m}: Data) =>
    (!filter || m.category === filter) && match([m.category, title(m.category), m.name, m.take, m.license].join(' ')))
  const row = bank.items.find((x: Data) => x.key === key)
  return (
    <details className="motionBank">
      <summary>Локальные клипы · {bank.items.length}</summary>
      {!bank.items.length && <small>Импортируйте записи через scripts/motion_bank.py</small>}
      {bank.items.length > 0 && (
        <>
        <select value={filter} aria-label="Категория клипа" onChange={(e) => { category(e.target.value); choose('') }}>
          <option value="">Все категории</option>
          {bank.categories.filter((c: string) => bank.items.some((x: Data) => x.metadata.category === c))
            .map((c: string) => <option key={c} value={c}>{title(c)}</option>)}
        </select>
        <select value={key} aria-label="Локальный клип" onChange={(e) => choose(e.target.value)}>
          <option value="">Выбрать клип · {shown.length}</option>
          {bank.items.filter((x: Data) => x.key === key || shown.includes(x))
            .map((x: Data) => <option key={x.key} value={x.key}>{title(x.metadata.category)} · {x.metadata.name}</option>)}
        </select>
        </>
      )}
      {row && (
        <>
          <small title={row.metadata.source}>{row.seconds.toFixed(2)} с · {row.metadata.license}</small>
          {clip && <Skeleton key={key} clip={clip} />}
          {bank.gaits.includes(row.metadata.category) ? (
            <button className="standard" onClick={() => edit((_, s) => {
              const kind = row.metadata.category
              s.locomotion ??= {}
              const options = s.locomotion
              options.clips ??= {}
              if (options.clips[kind] === key) {
                delete options.clips[kind]
                if (!Object.keys(options.clips).length) delete options.clips
              } else options.clips[kind] = key
            })}>
              {scene.locomotion?.clips?.[row.metadata.category] === key
                ? 'Вернуть стандартный цикл' : 'Назначить цикл сцене'}
            </button>
          ) : <small>{bank.upper.includes(row.metadata.category)
            ? 'Назначьте в инспекторе поверх Idle, речи или реакции'
            : 'Разовое действие · только просмотр в Studio'}</small>}
          {row.quality && <small>{row.quality.review ? 'Проверить позу' : 'Автопроверка'} · путь {row.quality.root_path} длин ноги · опоры оценочные</small>}
          <small>Контакты в исходнике · {row.metadata.fps} FPS</small>
          <small>{row.metadata.contacts?.map((e: Data) => e.joint + ' ' + e.frame).join(' / ') || 'Нет меток'}</small>
        </>
      )}
      {(error || bank.errors.length > 0) && <div className="warning">{error || bank.errors[0]}</div>}
    </details>
  )
}

export function ActionCapture({ item, assign }: { item: Data; assign: (key: string) => void }) {
  const [bank, list] = useState<Data>()
  const [error, report] = useState('')
  useEffect(() => {
    api('motions').then(list).catch((e) => report(e.message))
  }, [])
  if (error) return <div className="warning">{error}</div>
  if (!bank) return null
  const gait = bank.gaits.includes(item.do)
  const choices = bank.items.filter(({ metadata: m }: Data) =>
    gait ? m.category === item.do : bank.overlays.includes(item.do) && bank.upper.includes(m.category))
  if (!choices.length && !item.capture) return null
  return (
    <label className="field">
      <span>Клип MoCap</span>
      <select aria-label="Клип MoCap" value={item.capture || ''} onChange={(e) => assign(e.target.value)}>
        <option value="">{gait ? 'Цикл сцены' : 'Без наложения'}</option>
        {item.capture && !choices.some((x: Data) => x.key === item.capture) &&
          <option value={item.capture} disabled>Клип недоступен</option>}
        {choices.map((x: Data) =>
          <option key={x.key} value={x.key}>{x.metadata.name} · {x.seconds.toFixed(2)} с</option>)}
      </select>
    </label>
  )
}
