import { useState, useEffect } from 'react'
import { Boxes, Film, Download, X, Clapperboard, Check } from 'lucide-react'
import { api } from './model'
import { Inspection } from './Inspection'
import { PairEditor } from './PairEditor'
import './production.css'

type Row = {
  id: string
  zone: string
  first: number
  last: number
  status: string
  coverage: string
  action_ru: string
  camera_ru: string
  audio_ru: string
  dialogue_ru: string[]
  still?: number
}
type Pack = {
  revision: string
  title: string
  shots: Row[]
  roles: { id: string; name: string; ready: boolean }[]
  images: string[]
  status: { task: string; status: string; error?: string; updated: number }
  notes: Record<string, string>
  changes: Record<string, { distance: number; elevation: number }>
  stage: boolean
  mix: boolean
  archive: boolean
  zones: string[]
  total: number
  done: number
  clips: string[]
  windows: Record<string, string[]>
}
const views = [
  'Front',
  'Three quarter',
  'Side',
  'Rear',
  'Doubt',
  'Anger',
  'Fear',
  'Smile',
  'Walk',
  'Fold',
  'Sheet',
]
const labels = [
  'Анфас',
  '3/4',
  'Профиль',
  'Спина',
  'Сомнение',
  'Гнев',
  'Страх',
  'Улыбка',
  'Шаг',
  'Поза',
  'Лист',
]
const taskName: Record<string, string> = {
  hands: 'Проверка кистей',
  build: 'Сборка',
  board: 'Раскадровка',
  lab: 'Character Lab',
  samples: 'Тесты',
  rebuild: 'Пересборка',
  export: 'Экспорт',
}
const stateName: Record<string, string> = {
  starting: 'Запуск',
  running: 'В работе',
  done: 'Готово',
  interrupted: 'Прервано',
  failed: 'Ошибка',
  stopped: 'Остановлено',
}
const time = (f: number) =>
  [Math.floor(f / 1800), Math.floor(f / 30) % 60, f % 30].map((n) => ('0' + n).slice(-2)).join(':')

export function Production({ onClose }: { onClose: () => void }) {
  const [index, setIndex] = useState<{ sources: string[]; projects: string[] }>({ sources: [], projects: [] })
  const [source, selectSource] = useState(''),
    [project, selectProject] = useState('')
  const [data, setData] = useState<Pack>(),
    [position, seek] = useState(0)
  const [note, write] = useState(''),
    [distance, dolly] = useState(1),
    [elevation, tilt] = useState(0)
  const [inspecting, inspect] = useState(false)
  const [tab, open] = useState('Планы'),
    [part, choose] = useState(0),
    [angle, view] = useState(1)
  const [message, notify] = useState(''),
    [waiting, pending] = useState(false)
  const path = 'production/' + project
  const url = (s: string) => '/api/' + path + '/media/' + s + '?v=' + data?.revision
  const row = data?.shots[position],
    role = data?.roles[part],
    clip = data?.clips[part]
  const busy = waiting || ['starting', 'running'].includes(data?.status.status || '')
  const ready = data?.shots.filter((r) => r.still).length
  function go(k: string) {
    setData(undefined)
    seek(0)
    choose(0)
    open('Планы')
    selectProject(k)
  }
  useEffect(() => {
    api('production')
      .then((a) => {
        setIndex(a)
        selectSource(a.sources[0] || '')
        go(a.projects[0] || '')
      })
      .catch((e) => notify(e.message))
  }, [])
  useEffect(() => {
    if (!project) return
    let alive = true
    const refresh = () =>
      api<Pack>(path)
        .then((value) => {
          if (alive) setData(value)
        })
        .catch((e) => {
          if (alive) notify(e.message)
        })
    refresh()
    const id = setInterval(refresh, 3500)
    return () => {
      alive = false
      clearInterval(id)
    }
  }, [project])
  useEffect(() => {
    if (row && data) {
      write(data.notes[row.id] || '')
      dolly(data.changes[row.id]?.distance ?? 1)
      tilt(data.changes[row.id]?.elevation ?? 0)
    }
  }, [project, row?.id, data?.revision])
  async function run(task: string) {
    pending(true)
    notify('')
    try {
      if (task === 'import') {
        const { key } = await api('production/import', 'POST', { source })
        setIndex(await api('production'))
        go(key)
        setData(await api('production/' + key))
        notify('Пакет импортирован')
      } else {
        await api(path, 'POST', { task, revision: data?.revision, shot: row?.id, note, distance, elevation })
        setData(await api(path))
        notify(
          task === 'note'
            ? 'Комментарий сохранён'
            : task === 'cancel'
              ? 'Запрошена остановка'
              : 'Задание принято',
        )
      }
    } catch (e) {
      notify((e as Error).message)
    } finally {
      pending(false)
    }
  }
  const action = (task: string, label: string, disabled = false) => (
    <button disabled={busy || disabled} onClick={() => run(task)}>
      {label}
    </button>
  )
  const show = (t: string, i = 0) => {
    open(t)
    choose(i)
  }
  const clipName = (s: string) =>
    s === 'all_tests' ? 'Все фрагменты' : data?.windows[s]?.join(' · ') || s.replace('take_', 'Дубль ')
  return (
    <div className="veil">
      <section role="dialog" aria-modal="true" aria-label="Production" className="productionPanel">
        <div className="pfBar">
          <Clapperboard />
          <strong>Production</strong>
          <select
            aria-label="Пакет для импорта"
            value={source}
            onChange={(e) => selectSource(e.target.value)}
          >
            {index.sources.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          {action('import', 'Импортировать', !source)}
          {index.projects.length > 1 && (
            <select
              aria-label="Активная сцена"
              value={project}
              disabled={busy}
              onChange={(e) => go(e.target.value)}
            >
              {index.projects.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          )}
          <span className="pfSpace" />
          <button aria-pressed={inspecting} onClick={()=>inspect(!inspecting)}>
            {inspecting?'Вернуться к пакету':'Контроль дубля'}
          </button>
          <small>STANDARD · 1280 × 720 · 30 FPS · Eevee / 8</small>
          <button aria-label="Закрыть Production" onClick={onClose}>
            <X />
          </button>
        </div>
        {inspecting ? <Inspection/> : data && row ? (
          <>
            <div className="pfBar secondary">
              {['Планы', 'Персонажи', 'Референсы', 'Превью'].map((t) => (
                <button key={t} className={tab === t ? 'active' : ''} onClick={() => show(t)}>
                  {t}
                </button>
              ))}
              <span className="pfSpace" />
              {action('lab', 'Character Lab')}
              {action(
                'build',
                'Собрать сцену',
                data.shots.some((s) => s.status === 'unmapped'),
              )}
              {action('samples', 'Анимировать тесты', ready !== data.shots.length || !data.total)}
              {action('export', 'Собрать ZIP', !data.stage)}
              {data.archive && (
                <a href={url('export/scene.zip')}>
                  <Download /> Скачать ZIP
                </a>
              )}
            </div>
            <div className="pfGrid">
              <div className="pfSide">
                <h3>
                  {tab} <small>{tab === 'Планы' && ready + ' / ' + data.shots.length}</small>
                </h3>
                {tab === 'Планы' &&
                  data.shots.map((s, i) => (
                    <button className={i === position ? 'active' : ''} key={s.id} onClick={() => seek(i)}>
                      {s.still ? <img loading="lazy" src={url('board/' + s.still)} alt="" /> : <Film />}
                      <span>
                        {s.id} {data.notes[s.id] ? '•' : ''}
                        <small>{time(s.first - 1)}</small>
                      </span>
                    </button>
                  ))}
                {tab === 'Персонажи' &&
                  data.roles.map((a, i) => (
                    <button key={a.name} className={part === i ? 'active' : ''} onClick={() => choose(i)}>
                      <Boxes />
                      {a.name} {a.ready && <Check />}
                    </button>
                  ))}
                {tab === 'Референсы' &&
                  data.images.map((name, i) => (
                    <button key={name} className={part === i ? 'active' : ''} onClick={() => choose(i)}>
                      <img src={url('ref/' + i)} alt="" />
                      <span>{name.split('/').pop()}</span>
                    </button>
                  ))}
                {tab === 'Превью' &&
                  data.clips.map((c, i) => (
                    <button key={c} className={part === i ? 'active' : ''} onClick={() => choose(i)}>
                      <Film />
                      {clipName(c)}
                    </button>
                  ))}
              </div>
              <div className="pfMain">
                <h3>{data.title}</h3>
                <div className="pfScreen">
                  {tab === 'Планы' &&
                    (row.still ? (
                      <img alt={row.id} src={url('board/' + row.still)} />
                    ) : (
                      <p>
                        {row.status === 'unmapped'
                          ? 'Нет постановочной карты. Добавьте её в production/direction и повторите импорт.'
                          : 'Соберите сцену, чтобы увидеть раскадровку.'}
                      </p>
                    ))}
                  {tab === 'Персонажи' &&
                    (role?.ready ? (
                      <img alt={role.name} src={url(role.id + '/' + views[angle])} />
                    ) : (
                      <p>Запустите Character Lab</p>
                    ))}
                  {tab === 'Референсы' && data.images[part] && (
                    <img alt={data.images[part]} src={url('ref/' + part)} />
                  )}
                  {tab === 'Превью' &&
                    (clip ? (
                      <video
                        controls
                        preload="metadata"
                        key={clip + data.status.updated}
                        src={url('clip/' + clip)}
                      />
                    ) : (
                      <p>После проверки раскадровки запустите анимированные тесты</p>
                    ))}
                </div>
                {tab === 'Персонажи' && (
                  <div className="pfAngles">
                    {labels.map((v, i) => (
                      <button className={angle === i ? 'active' : ''} key={v} onClick={() => view(i)}>
                        {v}
                      </button>
                    ))}
                  </div>
                )}
                {tab === 'Планы' && (
                  <div className="pfMeta">
                    <b>{row.id}</b> {row.first} – {row.last} · {row.zone} · {row.status}
                    {data.clips.map((c, i) =>
                      data.windows[c]?.includes(row.id) || c === 'take_' + row.id ? (
                        <button key={c} onClick={() => show('Превью', i)}>
                          ▶ {clipName(c)}
                        </button>
                      ) : null,
                    )}
                  </div>
                )}
                {tab === 'Планы' && (
                  <div className="pfScript">
                    {row.action_ru}
                    <p>
                      {row.camera_ru} · {row.audio_ru}
                    </p>
                    {row.dialogue_ru.map((v, i) => (
                      <b key={i}>{v} </b>
                    ))}
                  </div>
                )}
              </div>
              <div className="pfSide pfInfo">
                {tab === 'Планы' && (
                  <>
                    <PairEditor key={project+data.revision+row.id} path={path} revision={data.revision}
                      row={row} roles={data.roles} locked={busy} probe={()=>run('hands')} refresh={async ()=>{setData(await api(path)); notify('Открыта новая ревизия')}} />
                    <h3>Правки · {row.id}</h3>
                    <p>{row.coverage}</p>
                    <textarea
                      aria-label="Комментарий к плану"
                      value={note}
                      onChange={(e) => write(e.target.value)}
                      placeholder="Что изменить в этом плане?"
                      maxLength={4000}
                    />
                    <small>Комментарий для команды. Текст не исполняется.</small>
                    <button onClick={() => run('note')} disabled={waiting}>
                      Сохранить комментарий
                    </button>
                    <h3>Камера нового дубля</h3>
                    <label>
                      Дистанция · {Math.round(distance * 100)}%
                      <input
                        type="range"
                        min=".65"
                        max="1.6"
                        step=".05"
                        value={distance}
                        onChange={(e) => dolly(+e.target.value)}
                      />
                    </label>
                    <label>
                      Высота цели · {Math.round(elevation * 100)} см
                      <input
                        type="range"
                        min="-.45"
                        max=".45"
                        step=".01"
                        value={elevation}
                        onChange={(e) => tilt(+e.target.value)}
                      />
                    </label>
                    {action('rebuild', 'Пересобрать ' + row.id, !data.stage || row.last - row.first >= 900)}
                    <small>Отдельный дубль в «Превью». Исходная сборка сохраняется.</small>
                  </>
                )}
                <h3>Ресурсы</h3>
                {data.roles.map((a) => (
                  <p key={a.name}>
                    {a.name} · {a.ready ? <a href={url(a.id + '/model')}>PROXY .blend</a> : 'ожидает сборки'}
                  </p>
                ))}
                <p>
                  {data.zones.length} зон · {data.images.length} референсов
                </p>
                <div className="pfLinks">
                  {data.stage && <a href={url('export/stage.blend')}>Сцена Blender</a>}
                  {data.mix && <a href={url('export/mix.wav')}>Звук WAV</a>}
                  <a href={url('export/edit.csv')}>Монтажная карта CSV</a>
                  <a href={url('export/audit.md')}>Аудит планов</a>
                  <a href={url('export/story.json')}>Story V2</a>
                </div>
              </div>
            </div>
            <div className="pfBar pfBottom" role="status">
              <small>
                {data.shots.length} планов · {data.shots.at(-1)?.last} кадров
              </small>
              {data.status.task && (
                <b>
                  {taskName[data.status.task]} · {stateName[data.status.status]}
                </b>
              )}
              {data.total > 0 && (
                <small>
                  Тесты {data.done} / {data.total}
                </small>
              )}
              <span className="pfSpace" />
              <span title={data.status.error}>{data.status.error || message}</span>
              {busy && (
                <button disabled={waiting} onClick={() => run('cancel')}>
                  Остановить
                </button>
              )}
            </div>
          </>
        ) : (
          <div className="pfMain">
            <h3>Локальные пакеты</h3>
            <p>
              Поместите каталог со сценарием, персонажами, окружением и папкой references в production/ и
              выберите «Импортировать».
            </p>
            {message}
          </div>
        )}
      </section>
    </div>
  )
}
