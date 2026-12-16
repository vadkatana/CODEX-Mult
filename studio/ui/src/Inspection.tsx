import { useEffect, useMemo, useRef, useState } from 'react'

type Finding = { frame: number; kind: string; subject: string | string[]; value?: number }
type Shot = { id: string; first: number; last: number }
type Probe = { samples: number; missing: number; max_mm?: number; max_slip_mm: number }
type Report = {
  contract?: { contacts?: Shot[] }
  contacts?: Record<string, Probe>
  first: number
  last: number
  fps: number
  shots: Shot[]
  issues: Finding[]
  scene_sha256: string
}
const labels: Record<string, string> = {
  axis: 'Смена стороны камеры',
  cut_step_mm: 'Скачок позиции',
  cut_turn_deg: 'Поворот на склейке',
  anchor_drift_mm: 'Смещение захвата',
  joint_deg: 'Поворот сустава',
  visibility: 'Видимость',
  deformation_mm: 'Деформация',
  topology: 'Изменилась сетка',
  missing_surface: 'Нет поверхности',
  gap_mm: 'Разрыв контакта',
  clearance_mm: 'Малая дистанция',
  intersection: 'Пересечение',
  missing_actor: 'Нет геометрии роли',
}

function parse(raw: string): Report {
  const d = JSON.parse(raw)
  if (
    !Number.isSafeInteger(d.first) ||
    !Number.isSafeInteger(d.last) ||
    d.last < d.first ||
    !Number.isFinite(d.fps) ||
    d.fps <= 0 ||
    !Array.isArray(d.shots) ||
    !Array.isArray(d.issues) ||
    typeof d.scene_sha256 !== 'string'
  )
    throw Error()
  let next = d.first
  for (const s of d.shots) {
    if (s.first !== next || !Number.isSafeInteger(s.last) || s.last < s.first || typeof s.id !== 'string')
      throw Error()
    next = s.last + 1
  }
  if (next !== d.last + 1) throw Error()
  for (const i of d.issues) {
    if (
      !Number.isInteger(i.frame) ||
      i.frame < d.first ||
      i.frame > d.last ||
      typeof i.kind !== 'string' ||
      !(
        typeof i.subject === 'string' ||
        (Array.isArray(i.subject) && i.subject.every((x: unknown) => typeof x === 'string'))
      ) ||
      (i.value !== undefined && !Number.isFinite(i.value))
    )
      throw Error()
  }
  if (d.contract?.contacts !== undefined) {
    if (!Array.isArray(d.contract.contacts)) throw Error()
    for (const c of d.contract.contacts) {
      if (
        typeof c.id !== 'string' ||
        !Number.isInteger(c.first) ||
        !Number.isInteger(c.last) ||
        c.first < d.first ||
        c.last > d.last ||
        c.first > c.last
      )
        throw Error()
      const stats = d.contacts?.[c.id]
      if (
        !stats ||
        !Number.isFinite(stats.max_slip_mm) ||
        !Number.isInteger(stats.samples) ||
        !Number.isInteger(stats.missing) ||
        (stats.samples > 0 && !Number.isFinite(stats.max_mm))
      )
        throw Error()
    }
  }
  return d
}

export function Inspection() {
  const [report, load] = useState<Report>()
  const [error, warn] = useState('')
  const [media, setMedia] = useState('')
  const [duration, measure] = useState(0)
  const [frame, setFrame] = useState(1)
  const [speed, rate] = useState(1)
  const [anchor, repeat] = useState<number>()
  const [kind, filter] = useState('')
  const [page, go] = useState(0)
  const [selected, focus] = useState<number>()
  const video = useRef<HTMLVideoElement>(null)
  const revision = useRef(0)
  useEffect(
    () => () => {
      if (media) URL.revokeObjectURL(media)
    },
    [media],
  )
  const ready =
    !!report && duration > 0 && Math.abs(duration * report.fps - (report.last - report.first + 1)) < 0.5
  function seek(f: number) {
    repeat(undefined)
    setFrame(f)
    focus(f)
    const v = video.current
    if (v && ready && report) {
      v.pause()
      v.currentTime = (f - report.first + 0.5) / report.fps
    }
  }
  useEffect(() => {
    const v = video.current
    if (!v || !ready || !report) return
    const { first, last, fps } = report
    v.currentTime =
      anchor === undefined ? (frame - first + 0.5) / fps : (Math.max(first, anchor - 10) - first) / fps
    v.playbackRate = speed
    let token = 0
    function tick() {
      if (!v) return
      const f = first + Math.floor(v.currentTime * fps)
      if (anchor !== undefined && (f > Math.min(last, anchor + 10) || v.ended)) {
        v.currentTime = (Math.max(first, anchor - 10) - first) / fps
        if (v.paused) void v.play().catch(() => repeat(undefined))
      }
      setFrame(Math.min(last, f))
      token = requestAnimationFrame(tick)
    }
    tick()
    return () => cancelAnimationFrame(token)
  }, [ready, report, media, anchor])
  async function read(file?: File) {
    if (!file) return
    const id = ++revision.current
    video.current?.pause()
    load(undefined)
    repeat(undefined)
    warn('')
    filter('')
    go(0)
    try {
      if (file.size > 32 * 1024 ** 2) throw Error()
      const d = parse(await file.text())
      if (revision.current !== id) return
      load(d)
      setFrame(d.first)
      focus(d.first)
    } catch {
      if (revision.current === id) warn('Нужен корректный отчёт ensemble_review в JSON до 32 МиБ.')
    }
  }
  const findings = useMemo(() => report?.issues.filter((i) => !kind || i.kind === kind) || [], [report, kind])
  const kinds = useMemo(() => [...new Set(report?.issues.map((i) => i.kind))], [report])
  const shot = report?.shots.find((s) => s.first <= frame && frame <= s.last)
  return (
    <>
      <div className="pfBar secondary inspectionFiles">
        <label>
          Отчёт JSON <input type="file" accept=".json" onChange={(e) => void read(e.target.files?.[0])} />
        </label>
        <label>
          Видео дубля{' '}
          <input
            type="file"
            accept="video/*"
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) {
                measure(0)
                repeat(undefined)
                setMedia(URL.createObjectURL(file))
              }
            }}
          />
        </label>
        <small>Файлы остаются в браузере</small>
      </div>
      {error && (
        <p role="alert" className="warning">
          {error}
        </p>
      )}
      <div className="pfGrid inspection">
        <aside className="pfSide">
          <h3>Монтаж</h3>
          {report?.shots.map((s) => (
            <button key={s.first} className={shot === s ? 'active' : ''} onClick={() => seek(s.first)}>
              {s.id} · {s.first}–{s.last}
            </button>
          ))}
          {!!report?.contract?.contacts?.length && <h3>Контакты</h3>}
          {report?.contract?.contacts?.map((c) => {
            const stats = report.contacts![c.id]
            return (
              <button
                key={c.id}
                className={c.first <= frame && frame <= c.last ? 'active' : ''}
                onClick={() => seek(c.first)}
              >
                <b>
                  {c.id} · {c.first}–{c.last}
                </b>
                {stats.samples > 0 && <small>Макс. зазор {stats.max_mm!.toFixed(2)} мм</small>}
                {stats.missing > 0 && <small>Без поверхности · {stats.missing}</small>}
              </button>
            )
          })}
        </aside>
        <div className="pfMain">
          <div className="pfScreen">
            {media ? (
              <video
                ref={video}
                key={media}
                src={media}
                controls
                preload="metadata"
                onLoadedMetadata={(e) => measure(e.currentTarget.duration)}
                onError={() => measure(-1)}
              />
            ) : (
              <p>Выберите отчёт проверки и полное видео той же ревизии для покадрового просмотра.</p>
            )}
          </div>
          {duration < 0 && <p role="alert">Браузер не открыл видео.</p>}
          {duration > 0 && report && !ready && (
            <p role="alert" className="warning">
              Длительность видео и отчёта различается. Переходы отключены.
            </p>
          )}
          {report && (
            <>
              <div className="pfBar">
                <strong>Кадр {frame}</strong>
                <button disabled={frame <= report.first} onClick={() => seek(frame - 1)}>
                  −1
                </button>
                <button disabled={frame >= report.last} onClick={() => seek(frame + 1)}>
                  +1
                </button>
                <select
                  aria-label="Скорость просмотра"
                  value={speed}
                  onChange={(e) => {
                    rate(+e.target.value)
                    if (video.current) video.current.playbackRate = +e.target.value
                  }}
                >
                  {[0.25, 0.5, 1].map((n) => (
                    <option key={n} value={n}>
                      {n}×
                    </option>
                  ))}
                </select>
                <button
                  disabled={!ready}
                  aria-pressed={anchor !== undefined}
                  onClick={() => {
                    const v = video.current
                    if (!v) return
                    if (anchor !== undefined) {
                      v.pause()
                      repeat(undefined)
                      return
                    }
                    repeat(frame)
                    v.currentTime = (Math.max(report.first, frame - 10) - report.first) / report.fps
                    void v.play().catch(() => repeat(undefined))
                  }}
                >
                  {anchor === undefined ? 'Повтор ±10 кадров' : 'Остановить повтор'}
                </button>
              </div>
              <p>
                Сцена {report.scene_sha256.slice(0, 12)} · {report.fps} кадр/с · {report.first}–{report.last}
              </p>
              <small>Проверяется длительность. Сверьте версию видео с исходной сценой.</small>
            </>
          )}
        </div>
        <aside className="pfSide pfInfo">
          <h3>Замечания · {findings.length}</h3>
          {report && (
            <select
              aria-label="Вид замечания"
              value={kind}
              onChange={(e) => {
                filter(e.target.value)
                go(0)
              }}
            >
              <option value="">Все виды</option>
              {kinds.map((k) => (
                <option key={k} value={k}>
                  {Object.hasOwn(labels, k) ? labels[k] : k}
                </option>
              ))}
            </select>
          )}
          {report && !report.issues.length && <p>По заданным условиям замечаний нет.</p>}
          {findings.length > 60 && (
            <div className="pfBar">
              <button disabled={!page} onClick={() => go(page - 1)}>
                Назад
              </button>
              <small>
                {page + 1} / {Math.ceil(findings.length / 60)}
              </small>
              <button disabled={60 * (page + 1) >= findings.length} onClick={() => go(page + 1)}>
                Далее
              </button>
            </div>
          )}
          {findings.slice(page * 60, page * 60 + 60).map((i, n) => (
            <button key={n} className={selected === i.frame ? 'active' : ''} onClick={() => seek(i.frame)}>
              <b>
                {i.frame} · {Object.hasOwn(labels, i.kind) ? labels[i.kind] : i.kind}
              </b>
              <small>
                {[i.subject].flat().join(' / ')}{' '}
                {i.value !== undefined && i.value.toFixed(2) + (i.kind.endsWith('_mm') ? ' мм' : '°')}
              </small>
            </button>
          ))}
        </aside>
      </div>
    </>
  )
}
