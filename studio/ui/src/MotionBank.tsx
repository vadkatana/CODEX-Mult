import { useEffect, useMemo, useState } from 'react'
import { api, Data, label, useStudio } from './model'

// Orthographic inspection of the actual source joints in leg-length units.
function Skeleton({ clip, onSeek }: { clip: Data; onSeek?: (frame:number)=>void }) {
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
        style={{ width: '100%' }} onChange={(e) => { play(false); seek(+e.target.value); onSeek?.(+e.target.value+1) }} />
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

function Capture({ saved }: { saved: (key: string) => Promise<void> }) {
  const [file, pick] = useState<File>()
  const [original, confirm] = useState(false)
  const [name, rename] = useState('Моя запись')
  const [category, select] = useState('gesture')
  const [depth, setDepth] = useState(0)
  const [passes, filter] = useState(1)
  const [draft, setDraft] = useState<Data>()
  const [busy, wait] = useState(false)
  const [error, report] = useState('')
  const [changes, change] = useState<Data[]>([])
  const [fix, adjust] = useState({frame:1, joint:'hand.R', radius:4, shift:[0,0,0]})
  async function run(task: () => Promise<void>) {
    wait(true)
    report('')
    try { await task() }
    catch (e: any) { report(e.message) }
    finally { wait(false) }
  }
  function detect() {
    run(async () => {
      const row = await api('capture?original=true&depth='+depth+'&passes='+passes,'POST',file)
      setDraft(row)
      change([])
      adjust({...fix,frame:1})
    })
  }
  function review(changes: Data[], save=false) {
    run(async () => {
      const result = await api('capture/review','POST',{ticket:draft?.ticket, name, category, changes, save, original})
      if (save) {
        await saved(result.key)
        setDraft(undefined)
        confirm(false)
      } else {
        setDraft({...draft,...result})
        change(changes)
      }
    })
  }
  return <section className="videoMotion">
    <strong>Захват из видео · CPU</strong>
    <small>Один исполнитель, камера неподвижна. MP4 / MOV до 30 с и 64 МиБ. Проверьте условия модели до выпуска.</small>
    <fieldset disabled={busy}>
      <input type="file" aria-label="Видеозапись" accept=".mov,.mp4" onChange={e=>{
        pick(e.target.files?.[0]); confirm(false); setDraft(undefined); report('')
      }}/>
      <label><input type="checkbox" checked={original} onChange={e=>confirm(e.target.checked)}/> Моя запись, согласие есть, коммерческие права на видео подтверждаю</label>
      <label>Путь в глубину (длин ноги)
        <input type="number" step={.1} min={-5} max={5} value={depth}
          onChange={e=>{setDepth(+e.target.value); setDraft(undefined)}}/></label>
      <label>Сглаживание<input type="number" min={0} max={3} value={passes}
        onChange={e=>{filter(+e.target.value); setDraft(undefined)}}/></label>
      <button className="standard" disabled={!original || !file} onClick={detect}>Распознать видео</button>
      {draft && <>
        <small>Распознано {draft.detected} / {draft.preview.length} · 30 FPS</small>
        <small>Восстановлены суставы и кадры · {draft.missing.map(([j,a,b]:number[])=>j+' ('+a+'–'+b+')').join(', ') || 'нет'}</small>
        <small>Проверить глубину · {draft.depth_review.join(', ') || 'скачков нет'}</small>
        <Skeleton key={draft.ticket+':'+changes.length} clip={draft} onSeek={frame=>adjust({...fix,frame})} />
        <select aria-label="Исправить сустав" value={fix.joint} onChange={e=>adjust({...fix,joint:e.target.value})}>
          {Object.keys(draft.parents).filter(k=>!/^(clavicle|spine|chest)/.test(k)).map(k=><option key={k}>{k}</option>)}
        </select>
        <label>Кадр<input type="number" value={fix.frame} min={1} max={draft.preview.length}
          onChange={e=>adjust({...fix,frame:+e.target.value})}/></label>
        <label>Радиус, кадров<input type="number" min={0} max={60} value={fix.radius}
          onChange={e=>adjust({...fix,radius:+e.target.value})}/></label>
        <small>Смещение X / Y / Z в длинах ноги</small>
        <div className="row tools">{fix.shift.map((x,i)=><input key={i} aria-label={'Смещение '+'XYZ'[i]}
          type="number" step={.02} min={-2} max={2} value={x} onChange={e=>adjust({...fix,
            shift:fix.shift.map((y,j)=>j===i?+e.target.value:y)})}/>)}</div>
        <button className="standard" disabled={!original || !fix.shift.some(Boolean)} onClick={()=>review([...changes,fix])}>Применить сдвиг</button>
        {changes.length>0 && <button className="standard" onClick={()=>review(changes.slice(0,-1))}>Отменить · {changes.length}</button>}
        <input aria-label="Имя записи" value={name} onChange={e=>rename(e.target.value)}/>
        <select aria-label="Тип записи" value={category} onChange={e=>select(e.target.value)}>
          {['gesture','emotion','talk','daily','interact','react','dodge','stance'].map(k=><option value={k} key={k}>{title(k)}</option>)}
        </select>
        <button className="standard" disabled={!original} onClick={()=>review(changes,true)}>Добавить в библиотеку</button>
      </>}
    </fieldset>
    {busy && <small>Обработка на CPU…</small>}
    {error && <div className="warning">{error}</div>}
  </section>
}

function ExportAction({ id }: { id: string }) {
  const [busy, wait] = useState(false)
  const [error, report] = useState('')
  async function save() {
    report('')
    wait(true)
    try {
      const r = await fetch('/api/motions/'+id+'/action',{method:'POST',headers:{'X-Toon-Studio':'1'},body:''})
      if (!r.ok) throw Error((await r.json()).detail)
      const a = document.createElement('a')
      a.href = URL.createObjectURL(await r.blob())
      a.download = 'motion-'+id.slice(0,12)+'.blend'
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),30000)
    } catch (e:any) { report(e.message) }
    finally { wait(false) }
  }
  return <>
    <button className="standard" disabled={busy} onClick={save}>{busy?'Blender…':'Экспорт Action .blend'}</button>
    {error && <div className="warning">{error}</div>}
  </>
}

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
      <Capture saved={async id=>{ list(await api('motions')); category(''); choose(id) }} />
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
            : 'Разовое действие · полный слой в Blender'}</small>}
          <ExportAction id={key} />
          {row.metadata.backend && <small>Видеозахват · проверьте глубину и права на модель</small>}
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
