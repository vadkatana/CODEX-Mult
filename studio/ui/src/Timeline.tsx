import React, { useEffect, useLayoutEffect, useRef, useState } from 'react'
import {
  Camera,
  PersonStanding,
  Smile,
  Mic,
  Music,
  AudioLines,
  ChevronDown,
  Plus,
  Minus,
  Magnet,
  Scan,
  Timer,
  Trash2,
  Film,
  Sparkles,
} from 'lucide-react'
import { useStudio, Group, EventData, label, pad, tc, offset, clamp, Shot, isAuto } from './model'
import { Avatar } from './Library'

type Clip = {
  group: Exclude<Group, 'props'>
  idx: number
  order: number
  next?: number
  si: number
  at: number
  end: number
  base: number
  e: EventData
  actor?: string
  name: string
  generated?: boolean
}
type Lane = {
  label: string
  icon: typeof Camera
  key: string
  group: Clip['group']
  actor?: string
  clips: Clip[]
}
type Drag = { clip: Clip; at: number; end: number }

function lanes(story: ReturnType<typeof useStudio>['story'], shots: Shot[]) {
  const actors = Object.keys(story.characters)
  const all: Lane[] = []
  function track(
    key: string,
    group: Clip['group'],
    name: string,
    icon: typeof Camera,
    actor?: string,
    filter = (e: EventData) => true,
  ) {
    const lane: Lane = { key, label: name, group, icon, actor, clips: [] }
    let base = 0
    story.scenes.forEach((s, si) => {
      const plan = group === 'cameras' ? shots.filter((e) => e.scene === si + 1) : []
      const events = plan.length ? plan : s[group] || []
      events.forEach((e, i) => {
        const generated = plan.length > 0 && e.source == null
        const idx = plan.length ? e.source : i
        const next = plan.length ? plan[i + 1]?.source : i + 1
        if ((actor && actor !== e.actor) || !filter(e)) return
        const end = group === 'cameras' ? (events[i + 1]?.at || s.length + 1) - 1 : (e.end ?? s.length)
        const name =
          group === 'dialogue' || e.type === 'narrator'
            ? e.text?.replaceAll('+', '') || 'WAV'
            : label(e.do || e.name || e.type)
        lane.clips.push({
          e,
          si,
          idx,
          order: i,
          next,
          base,
          group,
          generated,
          actor: e.actor,
          at: e.at,
          end,
          name,
        })
      })
      base += s.length
    })
    all.push(lane)
  }
  track('cameras', 'cameras', 'Камеры', Camera)
  actors.forEach((k) => track('act-' + k, 'actions', label(k), PersonStanding, k))
  track('emotions', 'emotions', 'Эмоции', Smile)
  track('dialogue', 'dialogue', 'Диалоги', Mic)
  track(
    'sounds',
    'audio',
    'Эффекты звука',
    AudioLines,
    undefined,
    (e) => !['music', 'narrator'].includes(e.type || ''),
  )
  track('music', 'audio', 'Музыка', Music, undefined, (e) => e.type === 'music')
  track('narrator', 'audio', 'Закадровый голос', Mic, undefined, (e) => e.type === 'narrator')
  track('effects', 'effects', 'Эффекты сцены', Sparkles)
  return all
}
function pack(clips: Clip[]) {
  const out: Clip[][] = []
  for (const c of [...clips].sort((a, b) => a.base + a.at - b.base - b.at)) {
    let row = out.find((r) => r.at(-1)!.base + r.at(-1)!.end < c.base + c.at)
    if (!row) {
      row = []
      out.push(row)
    }
    row.push(c)
  }
  return out.length ? out : [[]]
}

export function Timeline() {
  const {
    story,
    check,
    project,
    frame,
    fps,
    total,
    seek,
    sel,
    select,
    si,
    edit,
    remove,
    dirty,
    playing,
    play,
    add,
    setMode,
    still,
    notify,
  } = useStudio()
  const [snap, setSnap] = useState(true),
    [zoom, zoomTo] = useState(1),
    [width, measure] = useState(900),
    [drag, setDrag] = useState<Drag>()
  const [collapse, toggle] = useState<string[]>([]),
    [height, resize] = useState<number>()
  const scroll = useRef<HTMLDivElement>(null)
  const labelW = 174
  const px = (width * zoom) / total
  const [ruler, setRuler] = useState(false)
  const all = lanes(story, check.shots)
  useLayoutEffect(() => {
    const obs = new ResizeObserver(([e]) => measure(Math.max(100, e.contentRect.width - labelW - 1)))
    obs.observe(scroll.current!)
    return () => obs.disconnect()
  }, [])
  useEffect(() => {
    const el = scroll.current!
    if (!playing || zoom === 1) return
    if ((frame - 1) * px > el.scrollLeft + width - 1 || (frame - 1) * px < el.scrollLeft)
      el.scrollLeft = (frame - 1) * px
  }, [frame, playing, px])
  function timeAt(e: React.PointerEvent | PointerEvent) {
    const el = scroll.current!
    return clamp(
      Math.floor((e.clientX - el.getBoundingClientRect().left - labelW + el.scrollLeft) / px) + 1,
      1,
      total,
    )
  }
  function scrub(e: React.PointerEvent) {
    if (e.button) return
    if (playing) play()
    seek(timeAt(e))
    const move = (e: PointerEvent) => seek(timeAt(e))
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', () => window.removeEventListener('pointermove', move), {
      once: true,
    })
  }
  function insert(l: Lane) {
    switch (l.group) {
      case 'cameras':
        add('cameras', { type: 'medium' })
        break
      case 'actions':
        if (!story.scenes[si].cast[l.actor!]) {
          notify('Добавьте эту роль в текущую сцену')
          return
        }
        add('actions', { actor: l.actor, do: 'idle' })
        break
      case 'emotions':
        add('emotions', { name: 'smile' })
        break
      case 'audio':
        add('audio', {
          type: l.key === 'sounds' ? 'bell' : l.key,
          ...(l.key === 'narrator' ? { voice: story.version === 2 ? 'ru_bogdan' : 'pavel' } : {}),
        })
        break
      case 'effects':
        add('effects', { type: 'light', position: [0, 0, 4], amount: 18 })
        break
      default:
        add(l.group, {})
    }
  }
  function grab(ev: React.PointerEvent, c: Clip) {
    if (ev.button) return
    ev.stopPropagation()
    if (playing) play()
    const where = (ev.target as HTMLElement).dataset.edge
    const x = ev.clientX
    const sc = story.scenes[c.si]
    const camera = c.group === 'cameras'
    seek(c.base + c.at)
    if (c.generated) {
      select('scene')
      setMode('board')
      return
    }
    select(c.group, c.idx, c.actor)
    const start = c.at,
      end = c.end
    const marks = all.flatMap((l) =>
      l.clips.filter((v) => v.si === c.si && v !== c).flatMap((v) => [v.at, v.end + 1]),
    )
    let a = start,
      b = end,
      changed = false
    const move = (e: PointerEvent) => {
      if (Math.abs(e.clientX - x) < 3 && !changed) return
      changed = true
      let delta = Math.round((e.clientX - x) / px)
      const origin = where === 'end' ? end + 1 : start
      const nearest = marks.reduce(
        (v, t) => (Math.abs(t - origin - delta) < Math.abs(v - origin - delta) ? t : v),
        Infinity,
      )
      if (snap && !e.altKey && Math.abs(nearest - origin - delta) * px < 5) delta = nearest - origin
      if (camera) {
        // Move the cue by the displayed delta, retaining the J/L cut offset.
        const list = sc.cameras!,
          origin = list[c.idx].at
        if (where === 'end' && c.next != null && list[c.next]) {
          const to = list[c.next].at
          b = clamp(
            end + delta,
            Math.max(start, end + origin + 1 - to),
            Math.min(sc.length - 1, end + (list[c.next + 1]?.at || sc.length + 1) - 1 - to),
          )
        }
        if (where !== 'end' && (c.idx > 0 || isAuto(story, sc))) {
          a = clamp(
            start + delta,
            Math.max(1, start + (list[c.idx - 1]?.at || 0) + 1 - origin),
            Math.min(end, start + (list[c.idx + 1]?.at || sc.length + 1) - 1 - origin),
          )
        }
      } else {
        const min = ['actions', 'dialogue'].includes(c.group) || c.e.type === 'narrator' ? 1 : 0
        if (where === 'start') a = clamp(start + delta, 1, b - min)
        else if (where === 'end') b = clamp(end + delta, a + min, sc.length)
        else {
          a = clamp(start + delta, 1, sc.length - (end - start))
          b = a + (end - start)
        }
      }
      setDrag({ clip: c, at: a, end: b })
    }
    const done = () => {
      window.removeEventListener('pointermove', move)
      setDrag(undefined)
      if (a === start && b === end) return
      let index = c.idx
      edit((d) => {
        const rows = d.scenes[c.si][c.group]!,
          entry = rows[c.idx]
        if (camera) {
          entry.at += a - start
          if (b !== end && c.next != null) rows[c.next].at += b - end
        } else {
          entry.at = a
          if (entry.end !== undefined || where || end === sc.length) entry.end = b
          if (c.group === 'actions') {
            rows.sort((l, r) => l.at - r.at)
            index = rows.indexOf(entry)
          }
        }
      })
      seek(c.base + a)
      select(c.group, index, c.actor)
    }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', done, { once: true })
  }
  const interval =
    [1, 2, 5, 10, 15, 24, 30, 60, 90, 120, 240, 480, 900, 1800, 3600]
      .filter((n) => n < fps || n % fps === 0)
      .find((n) => px * n > 74) || Math.ceil(100 / px)
  const ticks = Array.from({ length: Math.ceil(total / interval) }, (_, i) => i * interval)
  const head = (frame - 1) * px
  function changeZoom(n: number) {
    const next = clamp(n, 1, 24)
    zoomTo(next)
    requestAnimationFrame(() => {
      if (scroll.current) scroll.current.scrollLeft = ((frame - 1) * width * next) / total - width / 2
    })
  }
  return (
    <section className="timeline" style={height ? { height } : undefined}>
      <div
        className="splitter"
        onPointerDown={(e) => {
          const y = e.clientY,
            h = e.currentTarget.parentElement!.offsetHeight
          const move = (ev: PointerEvent) => resize(clamp(h + y - ev.clientY, 125, window.innerHeight - 365))
          window.addEventListener('pointermove', move)
          window.addEventListener('pointerup', () => window.removeEventListener('pointermove', move), {
            once: true,
          })
        }}
      />
      <div className="timelineHead">
        <Film />
        <b>Таймлайн</b>
        <span className="sep" />
        <button
          className={snap ? 'toggled' : ''}
          title="Привязка клипов · Alt временно отключает"
          onClick={() => setSnap(!snap)}
        >
          <Magnet />
        </button>
        <button title="Удалить клип" disabled={['role', 'scene'].includes(sel.kind)} onClick={remove}>
          <Trash2 />
        </button>
        <span className="sep" />
        <button className="mono" title="Переключить шкалу" onClick={() => setRuler(!ruler)}>
          <Timer />
          {ruler ? 'Кадры' : 'Таймкод'}
        </button>
        <div className="spacer" />
        <span className="mono quiet">
          Кадр {frame} / {total}
        </span>
        <span className="sep" />
        <button title="Уменьшить" onClick={() => changeZoom(zoom / 1.5)}>
          <Minus />
        </button>
        <input
          type="range"
          min="1"
          max="24"
          step=".1"
          aria-label="Масштаб таймлайна"
          value={zoom}
          onChange={(e) => changeZoom(+e.target.value)}
        />
        <button title="Увеличить" onClick={() => changeZoom(zoom * 1.5)}>
          <Plus />
        </button>
        <button title="Вписать" onClick={() => changeZoom(1)}>
          <Scan />
        </button>
      </div>
      <div className="lanes" ref={scroll}>
        <div className="sheet" style={{ width: labelW + total * px }}>
          <div className="ruler">
            <div className="laneLabel">
              <span className="mono">{tc(frame - 1, fps)}</span>
            </div>
            <div
              className="rulerBody"
              onPointerDown={scrub}
              style={{ backgroundSize: (interval * px) / 5 + 'px 5px' }}
            >
              {ticks.map((n) => (
                <span key={n} style={{ left: px * n }}>
                  {ruler ? n + 1 : tc(n, fps).slice(3)}
                </span>
              ))}
              <i style={{ left: head }} />
            </div>
          </div>
          {all.map((l) => {
            const lines = pack(l.clips)
            const closed = collapse.includes(l.key)
            return (
              <div
                key={l.key}
                className={'lane ' + l.key}
                style={{
                  height: closed
                    ? 24
                    : l.group === 'cameras'
                      ? 42
                      : lines.length > 1
                        ? lines.length * 23 + 4
                        : 30,
                }}
              >
                <div className="laneLabel">
                  {l.actor ? <Avatar id={l.actor} /> : <l.icon />}
                  <button
                    title="Свернуть дорожку"
                    onClick={() =>
                      toggle(closed ? collapse.filter((x) => x !== l.key) : [...collapse, l.key])
                    }
                  >
                    {l.label}
                    {lines.length > 1 && <ChevronDown />}
                  </button>
                  <div className="spacer" />
                  <button title={'Добавить · ' + l.label} onClick={() => insert(l)}>
                    <Plus />
                  </button>
                </div>
                <div
                  className="line"
                  onPointerDown={scrub}
                  style={{ backgroundSize: interval * px + 'px 100%' }}
                >
                  {lines.map((r, y) =>
                    r.map((c) => {
                      const active =
                        sel.kind === c.group && sel.index === c.idx && si === c.si && !c.generated
                      const match = drag?.clip.e === c.e
                      const a = match ? drag.at : c.at,
                        b = match ? drag.end : c.end
                      const w = (b - a + 1) * px
                      const src =
                        l.key === 'cameras' &&
                        (still?.(Math.floor((a + b) / 2) + c.base) ||
                          (project.reference && !dirty ? '/art/shot' + (c.order + 1) + '.webp' : undefined))
                      return (
                        <div
                          key={c.si + '-' + c.order}
                          role="button"
                          aria-label={l.label + ' · ' + c.name + ' · ' + c.at}
                          data-group={c.group}
                          data-at={c.at}
                          data-scene={c.si}
                          className={
                            'clip ' +
                            (active ? 'active ' : '') +
                            (match ? 'moving ' : '') +
                            (closed ? 'collapsed' : '')
                          }
                          style={{
                            left: (c.base + a - 1) * px,
                            width: Math.max(w - 1, 2),
                            top: closed ? 8 : 2 + y * (lines.length > 1 ? 23 : 0),
                            height: closed ? 7 : lines.length > 1 ? 21 : undefined,
                          }}
                          onPointerDown={(e) => grab(e, c)}
                          title={c.name + ' · ' + a + '–' + b + (c.generated ? ' · Автомонтаж' : '')}
                        >
                          {!c.generated && w > 12 && <i data-edge="start" />}
                          {src && w > 56 && <img alt="" src={src} />}
                          {w > 23 && !closed && (
                            <span>
                              {l.key === 'cameras' ? pad(c.order + 1) + '  ' : ''}
                              {c.name}
                            </span>
                          )}
                          {!c.generated && w > 12 && (l.key !== 'cameras' || c.next != null) && (
                            <i data-edge="end" />
                          )}
                        </div>
                      )
                    }),
                  )}
                </div>
              </div>
            )
          })}
          {story.scenes.slice(1).map((_, i) => (
            <div className="sceneBoundary" key={i} style={{ left: labelW + offset(story, i + 1) * px }} />
          ))}
          <div className="cursor" style={{ left: labelW + head }} />
        </div>
      </div>
    </section>
  )
}
