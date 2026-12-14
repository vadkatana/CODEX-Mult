import { useEffect, useRef, useState } from 'react'
import {
  LayoutGrid,
  Maximize2,
  Minimize2,
  SkipBack,
  SkipForward,
  Play,
  Pause,
  Volume2,
  VolumeX,
  StepBack,
  StepForward,
  Image,
  Film,
  Box,
  Clapperboard,
  Camera,
  Star,
  SquarePlay,
  LoaderCircle,
} from 'lucide-react'
import { api, useStudio, label, pad, tc, clamp, moving } from './model'
import { Avatar } from './Library'

function Stage() {
  const { scene, local, select, actor, si, edit } = useStudio()
  return (
    <div className="stage">
      <small>СХЕМА · ВИД СВЕРХ</small>
      {scene.props?.map(([kind, x, y], i) => (
        <button
          key={i}
          style={{ left: clamp(50 + x * 5, 5, 95) + '%', top: clamp(50 - y * 6, 7, 93) + '%' }}
          className="prop"
          onClick={() => select('props', i)}
        >
          {kind}
        </button>
      ))}
      {Object.entries(scene.cast).map(([k, p]) => {
        let [x, y, a] = p
        for (const ev of scene.actions || []) {
          if (ev.actor !== k || ev.at > local) continue
          const t = clamp((local - ev.at) / Math.max(1, (ev.end || 0) - ev.at), 0, 1)
          if (moving.includes(ev.do) && ev.to) {
            x += (ev.to[0] - x) * t
            y += (ev.to[1] - y) * t
          }
          if (ev.do === 'turn') a += ev.angle * t
        }
        return (
          <button
            key={k}
            className={'pin ' + (actor === k ? 'focus' : '')}
            onClick={() => select('role', 0, k)}
            onPointerDown={(e) => {
              if (e.button) return
              const rect = e.currentTarget.parentElement!.getBoundingClientRect()
              const obj = e.currentTarget
              const startX = e.clientX,
                startY = e.clientY
              const move = (ev: PointerEvent) => {
                obj.style.left = clamp(((ev.clientX - rect.x) / rect.width) * 100, 5, 95) + '%'
                obj.style.top = clamp(((ev.clientY - rect.y) / rect.height) * 100, 8, 90) + '%'
              }
              const up = (ev: PointerEvent) => {
                window.removeEventListener('pointermove', move)
                if (Math.hypot(ev.clientX - startX, ev.clientY - startY) > 3) {
                  edit((d, s) => {
                    s.cast[k] = [
                      +((parseFloat(obj.style.left) - 50) / 5).toFixed(2),
                      +((50 - parseFloat(obj.style.top)) / 6).toFixed(2),
                      p[2],
                    ]
                  })
                  select('role', 0, k)
                }
              }
              window.addEventListener('pointermove', move)
              window.addEventListener('pointerup', up, { once: true })
            }}
            title={'Начальная позиция · ' + label(k)}
            style={{ left: clamp(50 + x * 5, 5, 95) + '%', top: clamp(50 - y * 6, 8, 90) + '%' }}
          >
            <Avatar id={k} />
            <span>{label(k)}</span>
            <i style={{ transform: 'rotate(' + a + 'deg)' }} />
          </button>
        )
      })}
      <em>
        {label(scene.location)} · {pad(si + 1)}
      </em>
    </div>
  )
}
function Board() {
  const { check, launch, seek, setMode, project, dirty, still, film, fps, jobs } = useStudio()
  const j = jobs.find(
    (j) =>
      j.kind === 'board' && j.project === project.id && j.revision === project.revision && j.state === 'done',
  )
  const rows = (!dirty && j?.shots) || check.shots
  return (
    <div className="board scroll">
      <div className="row">
        <strong>Планы · {rows.length}</strong>
        <div className="spacer" />
        <button className="standard" onClick={() => launch('board')}>
          <Clapperboard />
          Собрать кадры
        </button>
      </div>
      <div className="tiles">
        {rows.map((r: any, i: number) => {
          const f = Math.floor((r.first + r.last) / 2)
          const src = still(f) || (project.reference && !dirty ? '/art/shot' + (i + 1) + '.webp' : '')
          return (
            <button
              key={i}
              onClick={() => {
                seek(f)
                setMode(still(f) ? 'frame' : film ? 'film' : 'scene')
              }}
            >
              <div>
                {src ? <img alt="" src={src} /> : <Camera />}
                <small>{pad(i + 1)}</small>
              </div>
              <b>
                {label(r.type)} · {label(r.actor)}
              </b>
              <small>
                {tc(r.first - 1, fps)} — {tc(r.last - 1, fps)} · {r.cut || 'cut'}
              </small>
            </button>
          )
        })}
      </div>
    </div>
  )
}
const modes = [
  ['scene', 'Сцена', Box],
  ['board', 'Раскадровка', LayoutGrid],
  ['animatic', 'Аниматик', Clapperboard],
  ['frame', 'Кадр', Image],
  ['film', 'Фильм', Film],
] as const
export function Monitor() {
  const ctx = useStudio()
  const {
    mode,
    setMode,
    frame,
    seek,
    play,
    playing,
    film,
    still,
    launch,
    total,
    fps,
    project,
    jobs,
    ready,
    notify,
    base,
    dirty,
  } = ctx
  const ref = useRef<HTMLVideoElement>(null),
    box = useRef<HTMLElement>(null)
  const [silent, mute] = useState(false),
    [full, expand] = useState(false),
    [rate, speed] = useState(1)
  const [zoom, scale] = useState(1)
  const scope = jobs.filter((j) => j.project === project.id && j.revision === project.revision && !dirty)
  const shot = scope.find((j) => j.kind === 'scene' && j.state === 'done' && j.frames[0] === base + 1)
  const locked = scope.find((j) => ['running', 'queued'].includes(j.state))
  const clip = mode === 'film' && film
  const real = mode === 'frame' ? still?.(frame) : mode === 'scene' && shot ? still?.(frame) : undefined
  const rows = scope.find((j) => j.kind === 'board' && j.state === 'done')?.shots || ctx.check.shots
  const index = rows.findIndex((r: any) => r.first <= frame && frame <= r.last)
  const cut = rows[index]
  const panel = mode === 'animatic' && cut && !dirty &&
    (still(Math.floor((cut.first + cut.last) / 2)) || (project.reference ? '/art/shot' + (index + 1) + '.webp' : ''))
  const current = useRef(frame)
  current.current = frame
  const stop = () => {
    if (playing) play()
  }
  useEffect(() => {
    const video = ref.current
    const start = current.current
    if (clip && video) {
      video.playbackRate = rate
      if (!playing) {
        video.pause()
        return
      }
      video.play().catch((e) => {
        if (e.name !== 'AbortError') {
          stop()
          notify('Не удалось воспроизвести это видео')
        }
      })
      let id: number
      const tick = () => {
        const f = Math.min(total, Math.floor(video.currentTime * fps + 0.001) + 1)
        if (f !== current.current) seek(f)
        id = requestAnimationFrame(tick)
      }
      id = requestAnimationFrame(tick)
      return () => {
        cancelAnimationFrame(id)
        video.pause()
      }
    }
    if (!playing) return
    const t = performance.now()
    let id: number
    const tick = () => {
      const f = start + Math.floor(((performance.now() - t) * fps * rate) / 1000)
      if (f >= total) {
        seek(total)
        stop()
        return
      }
      if (f !== current.current) seek(f)
      id = requestAnimationFrame(tick)
    }
    id = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(id)
  }, [playing, clip, rate, total, fps])
  useEffect(() => {
    const video = ref.current
    if (video && clip && (!playing || Math.abs(video.currentTime - (frame - 1) / fps) > 0.12))
      video.currentTime = (frame - 1) / fps
  }, [frame, playing, clip, fps])
  useEffect(() => {
    const f = () => expand(!!document.fullscreenElement)
    document.addEventListener('fullscreenchange', f)
    return () => document.removeEventListener('fullscreenchange', f)
  }, [])
  const go = (f: number) => {
    stop()
    seek(f)
  }
  async function cover() {
    const job = ready || scope.find((j) => j.previews?.includes(frame))
    if (!job) return
    try {
      await api('jobs/' + job.id + '/cover?frame=' + frame, 'POST')
      notify('Обложка обновлена')
    } catch (e: any) {
      notify(e.message)
    }
  }
  return (
    <section className="monitor" ref={box}>
      <div className="monitorHead">
        {modes.map(([k, name, I]) => (
          <button
            key={k}
            title={name}
            className={mode === k ? 'tab active' : 'tab'}
            onClick={() => setMode(k)}
          >
            <I />
            {name}
          </button>
        ))}
        <div className="spacer" />
        {mode !== 'board' && (
          <select
            aria-label="Масштаб кадра"
            className="fit"
            value={zoom}
            onChange={(e) => scale(+e.target.value)}
          >
            <option value="1">По размеру</option>
            <option value=".75">75%</option>
            <option value="1.25">125%</option>
            <option value="1.5">150%</option>
          </select>
        )}
        <button
          title="Полный экран"
          onClick={() => (full ? document.exitFullscreen() : box.current?.requestFullscreen())}
        >
          {full ? <Minimize2 /> : <Maximize2 />}
        </button>
      </div>
      <div className="screen">
        {mode === 'board' ? (
          <Board />
        ) : (
          <div className="picture" style={{ transform: 'scale(' + zoom + ')' }}>
            {mode === 'animatic' ? (
              panel ? (
                <img alt={'Аниматик · план ' + (index + 1)} src={panel} onClick={play} />
              ) : (
                <div className="empty">
                  <Clapperboard />
                  <strong>Нет раскадровки для этого плана</strong>
                  <button className="standard" onClick={() => launch('board')}>Собрать кадры</button>
                </div>
              )
            ) : clip ? (
              <video
                key={film}
                ref={ref}
                data-testid="film"
                playsInline
                src={film}
                muted={silent}
                onClick={play}
                onLoadedMetadata={(e) => (e.currentTarget.currentTime = (current.current - 1) / fps)}
                onEnded={() => {
                  stop()
                  seek(total)
                }}
              />
            ) : real ? (
              <img alt={'Рендер кадра ' + frame} src={real} />
            ) : mode === 'scene' ? (
              <Stage />
            ) : (
              <div className="empty">
                {mode === 'frame' ? <Image /> : <Film />}
                <strong>{mode === 'frame' ? 'Кадр ' + frame : 'Фильм ещё не собран'}</strong>
                <button
                  className="primary"
                  onClick={() => (mode === 'frame' ? launch('preview') : ctx.setModal('render'))}
                >
                  {mode === 'frame' ? 'Получить кадр Blender' : 'Настроить рендер'}
                </button>
              </div>
            )}
          </div>
        )}
        {mode !== 'board' && (
          <div className="monitorFloat">
            {locked && (
              <button className="work" onClick={() => ctx.setModal('render')}>
                <LoaderCircle className="spin" />
                {label(locked.stage || locked.kind)}{' '}
                {locked.total > 0 && (locked.done || 0) + ' / ' + locked.total}
              </button>
            )}
            {mode === 'scene' && !shot && (
              <button className="floatBtn" onClick={() => launch('scene')}>
                <SquarePlay />
                Просчёт сцены
              </button>
            )}
            {((mode === 'frame' && real) || (clip && ready)) && (
              <button title="Установить обложку" onClick={cover}>
                <Star />
              </button>
            )}
          </div>
        )}
        {mode === 'animatic' && panel && (
          <small className="mutedBadge">План {index + 1} · {cut.last - cut.first + 1} к · без звука</small>
        )}
        {clip && ready?.muted === 1 && <small className="mutedBadge">Без реплик</small>}
      </div>
      <div className="transport">
        <strong>{tc(frame - 1, fps)}</strong>
        <small> / {tc(total, fps)}</small>
        <div className="controls">
          <button title="В начало" onClick={() => go(1)}>
            <SkipBack />
          </button>
          <button title="Предыдущий кадр" onClick={() => go(frame - 1)}>
            <StepBack />
          </button>
          <button className="play" title="Воспроизведение · Пробел" onClick={play}>
            {playing ? <Pause /> : <Play />}
          </button>
          <button title="Следующий кадр" onClick={() => go(frame + 1)}>
            <StepForward />
          </button>
          <button title="В конец" onClick={() => go(total)}>
            <SkipForward />
          </button>
        </div>
        <div className="spacer" />
        <select aria-label="Скорость воспроизведения" value={rate} onChange={(e) => speed(+e.target.value)}>
          {[0.25, 0.5, 1, 1.5, 2].map((n) => (
            <option key={n} value={n}>
              {n}×
            </option>
          ))}
        </select>
        <button disabled={!clip} title="Звук фильма" onClick={() => mute(!silent)}>
          {silent ? <VolumeX /> : <Volume2 />}
        </button>
        <button title="Рендер текущего кадра" onClick={() => launch('preview')}>
          <Camera />
        </button>
      </div>
    </section>
  )
}
