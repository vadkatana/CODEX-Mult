import { MotionBank } from './MotionBank'
import { useEffect, useRef, useState } from 'react'
import {
  Plus,
  ChevronRight,
  ChevronDown,
  Trash2,
  ArrowUp,
  ArrowDown,
  Camera,
  Clapperboard,
  Search,
  Check,
  Mic2,
  Play,
  Box,
  Settings2,
  MapPin,
  Volume2,
  Film,
  PersonStanding,
} from 'lucide-react'
import { useStudio, offset, size, tc, label, pad, sceneFor, presets, voiceNames, isAuto, Data } from './model'

export function Avatar({ id }: { id: string }) {
  const { story } = useStudio()
  return <img className="avatar" alt="" src={'/art/' + (story.characters[id]?.preset || id) + '.webp'} />
}
export const panelNames = {
  scenes: 'Сцены',
  cast: 'Персонажи',
  movement: 'Движения',
  cameras: 'Камеры',
  voice: 'Голоса',
  set: 'Среда',
  sound: 'Звуки',
}
export function MotionSwitch() {
  const { story, scene, edit, notify } = useStudio()
  if (story.version !== 2) return null
  return (
    <button
      role="switch"
      aria-checked={!!scene.locomotion}
      className="motionSwitch"
      onClick={() => {
        if (scene.locomotion && scene.actions?.some((e) => e.capture)) {
          notify('Сначала снимите назначения клипов MoCap в инспекторе.')
          return
        }
        if (scene.locomotion && scene.actions?.some((e) => ['brisk', 'sprint'].includes(e.do))) {
          notify('Для Brisk и Sprint нужен Motion Capture. Выберите шаг или бег.')
          return
        }
        edit((_, s) => {
          if (s.locomotion) delete s.locomotion
          else s.locomotion = {}
        })
      }}
    >
      <PersonStanding />
      Motion Capture <i />
    </button>
  )
}
function Scenes() {
  const {
    story,
    scene,
    si,
    check,
    select,
    seek,
    sel,
    replace,
    notify,
    project,
    dirty,
    still,
    setMode,
    fps,
    base,
  } = useStudio()
  const [expanded, expand] = useState(true)
  const auto = isAuto(story, scene)
  const rows = scene.cameras || []
  const reference = !dirty && project.reference
  const shots = check.shots.filter((v) => v.scene === si + 1)
  function navigate(i: number, d = story) {
    seek(offset(d, i) + 1)
    select('scene')
    expand(true)
    setMode('scene')
  }
  function change(i: number, j?: number) {
    const d = structuredClone(story)
    if (j === undefined) {
      if (d.scenes.length === 1) {
        notify('Оставьте хотя бы одну сцену')
        return
      }
      if (!confirm('Удалить сцену ' + (i + 1) + ' и её клипы?')) return
      d.scenes.splice(i, 1)
    } else d.scenes.splice(j, 0, ...d.scenes.splice(i, 1))
    d.duration = size(d) / fps
    replace(d)
    navigate(j ?? Math.min(i, d.scenes.length - 1), d)
  }
  function append() {
    const role = Object.keys(story.characters)[0]
    if (!role) {
      notify('Добавьте героя')
      return
    }
    const d = structuredClone(story)
    d.scenes.push(sceneFor(role, d.version, 4 * fps))
    d.duration = size(d) / fps
    replace(d)
    navigate(d.scenes.length - 1, d)
  }
  function shotRow(v: Data, i: number) {
    const index = v.source ?? rows.indexOf(v as any)
    const generated = index < 0,
      at = base + v.at,
      next = v.last ?? base + (rows[i + 1]?.at || scene.length + 1) - 1
    const middle = Math.round((at + next) / 2)
    const src =
      still(Math.floor((at + next) / 2)) ||
      still(middle) ||
      (reference ? '/art/shot' + (i + 1) + '.webp' : undefined)
    const active = !generated && sel.kind === 'cameras' && sel.index === index
    return (
      <button
        className={'shot ' + (active ? 'active' : '')}
        key={i}
        onClick={() => {
          seek(middle)
          if (!generated) select('cameras', index, v.actor)
          else {
            select('scene')
            setMode('board')
          }
        }}
      >
        <div className="shotPic">
          {src ? <img alt="" src={src} /> : <Camera />}
          <small>{pad(i + 1)}</small>
        </div>
        <div>
          <strong>{label(v.type)}</strong>
          <small>
            {tc(at - 1, fps).slice(3)} · {label(v.actor)}
          </small>
        </div>
      </button>
    )
  }
  return (
    <>
      <div className="panelTitle">
        <Clapperboard />
        <b>Сцены</b>
        <span className="count">{story.scenes.length}</span>
        <div className="spacer" />
        <button title="Добавить сцену" aria-label="Добавить сцену" onClick={append}>
          <Plus />
        </button>
      </div>
      <div className="scroll pad">
        {story.scenes.map((sc, i) => (
          <div key={i} className={'sceneRow ' + (si === i ? 'current' : '')}>
            <button className="sceneHead" onClick={() => (si === i ? select('scene') : navigate(i))}>
              <span>{pad(i + 1)}</span>
              <strong>{label(sc.location)}</strong>
              <small>{+(sc.length / fps).toFixed(2)} с</small>
            </button>
            {si === i && (
              <>
                <div className="sceneActions">
                  <button title="Параметры сцены" onClick={() => select('scene')}>
                    <Settings2 />
                    Сцена
                  </button>
                  <div className="spacer" />
                  <button title="Сцену вверх" disabled={i === 0} onClick={() => change(i, i - 1)}>
                    <ArrowUp />
                  </button>
                  <button
                    title="Сцену вниз"
                    disabled={i === story.scenes.length - 1}
                    onClick={() => change(i, i + 1)}
                  >
                    <ArrowDown />
                  </button>
                  <button
                    title="Удалить сцену"
                    disabled={story.scenes.length === 1}
                    onClick={() => change(i)}
                  >
                    <Trash2 />
                  </button>
                </div>
                <div className="subhead">
                  <button onClick={() => expand(!expanded)}>
                    {expanded ? <ChevronDown /> : <ChevronRight />}Планы{' '}
                    <span>{shots.length || rows.length}</span>
                  </button>
                  <div className="spacer" />
                  <button
                    title="Открыть раскадровку"
                    onClick={() => {
                      select('scene')
                      setMode('board')
                    }}
                  >
                    <Film />
                  </button>
                </div>
                {expanded && (
                  <div className="shots">
                    {(shots.length ? shots : rows).map(shotRow)}
                    {!rows.length && !shots.length && (
                      <p>Выберите камеру или включите автоматический монтаж.</p>
                    )}
                    {auto && rows.length > 0 && shots.length !== rows.length && (
                      <button className="lineButton" onClick={() => setMode('board')}>
                        Все планы · {shots.length}
                      </button>
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        ))}
      </div>
      <button className="footButton" onClick={append}>
        <Plus />
        Новая сцена
      </button>
    </>
  )
}
const intervals: Record<string, [number, number]> = {
  idle: [1, 12],
  walk: [13, 67],
  brisk: [68, 88],
  run: [89, 130],
  sprint: [131, 166],
  stop: [255, 267],
  turn: [190, 225],
  hit: [271, 282],
  fall: [277, 296],
  rise: [304, 328],
  talk: [331, 366],
  reach: [355, 388],
}
function Sample({ kind }: { kind: string }) {
  const ref = useRef<HTMLVideoElement>(null)
  const [a, b] = intervals[kind]
  useEffect(() => {
    const video = ref.current!
    let id = 0
    function tick() {
      if (video.currentTime >= b / 30) video.currentTime = (a - 1) / 30
      id = requestAnimationFrame(tick)
    }
    tick()
    return () => cancelAnimationFrame(id)
  }, [a, b])
  return (
    <div className="sample">
      <video
        key={kind}
        ref={ref}
        src="/art/movement.mp4"
        autoPlay
        playsInline
        muted
        onLoadedMetadata={(e) => (e.currentTarget.currentTime = (a - 1) / 30)}
      />
      <div>
        <strong>{label(kind)}</strong>
        <small>Animation Lab · 30 FPS</small>
        <button onClick={() => (ref.current?.paused ? ref.current.play() : ref.current?.pause())}>
          <Play />
          Пауза / пуск
        </button>
      </div>
    </div>
  )
}
export function Library() {
  const { catalog, story, scene, actor, edit, add, select, panel, notify, sel } = useStudio()
  const [query, find] = useState(''),
    [sample, preview] = useState('walk')
  const sound = useRef<HTMLAudioElement>(null)
  useEffect(() => {
    find('')
  }, [panel])
  if (panel === 'scenes')
    return (
      <aside className="library">
        <Scenes />
      </aside>
    )
  const v2 = story.version === 2,
    st = catalog.studio,
    ci = catalog.cinema
  function list(k: string): string[] {
    if (k === 'locations') return [...Object.keys(st.locations), ...(v2 ? ci.locations : [])]
    return v2 && k === 'cameras' ? ci.cameras : [...st[k], ...(v2 ? ci[k] || [] : [])]
  }
  const match = (s: string) =>
    [s, label(s), voiceNames[s]].join(' ').toLowerCase().includes(query.toLowerCase())
  function addActor(preset: string, existing?: string) {
    const actors = Object.keys(scene.cast)
    if (!existing && Object.keys(story.characters).length >= 12) {
      notify('Предел — 12 ролей')
      return
    }
    let key = existing || presets[preset] || preset
    for (let i = 2; !existing && key in story.characters; i++) key = presets[preset] + i
    edit((d, sc) => {
      if (!existing)
        d.characters[key] = {
          preset,
          ...(v2 ? { voice: ['courier', 'scout'].includes(preset) ? 'ru_ekaterina' : 'ru_roman' } : {}),
        }
      sc.cast[key] = [
        actors.length % 2 ? 2.45 * Math.ceil(actors.length / 2) : -2.45 * Math.ceil(actors.length / 2),
        0,
        actors.length % 2 ? -15 : 15,
      ]
    })
    select('role', 0, key)
  }
  function roleOption(k: string) {
    return (
      <button
        key={k}
        className={'roleItem ' + (actor === k && sel.kind === 'role' ? 'chosen' : '')}
        onClick={() => (scene.cast[k] ? select('role', 0, k) : addActor(story.characters[k].preset, k))}
      >
        <Avatar id={k} />
        <span>
          <b>{label(k)}</b>
          <small>
            {story.characters[k].preset} · {story.characters[k].voice || 'по умолчанию'}
          </small>
        </span>
        {!scene.cast[k] && <Plus />}
      </button>
    )
  }
  const rows = (options: string[], fn: (k: string) => void) =>
    options.filter(match).map((k: string) => (
      <button key={k} className="rowOption" onClick={() => fn(k)}>
        {panel === 'cameras' ? <Camera /> : panel === 'set' ? <Box /> : <Volume2 />}
        <span>{label(k)}</span>
        {label(k) !== k && <small>{k}</small>}
        <Plus />
      </button>
    ))
  return (
    <aside className="library">
      <div className="panelTitle">
        <b>{panelNames[panel]}</b>
      </div>
      <div className="scroll pad">
        <label className="search">
          <Search />
          <input placeholder="Поиск" value={query} onChange={(e) => find(e.target.value)} />
        </label>
        {panel !== 'cast' && panel !== 'set' && panel !== 'sound' && (
          <label className="field">
            <span>Персонаж</span>
            <select value={actor} onChange={(e) => select('role', 0, e.target.value)}>
              {Object.keys(scene.cast).map((k) => (
                <option key={k} value={k}>
                  {label(k)}
                </option>
              ))}
            </select>
          </label>
        )}
        {panel === 'cast' && (
          <>
            <h4>Роли проекта</h4>
            {Object.keys(story.characters).map(roleOption)}
            <h4>Добавить в сцену</h4>
            <div className="castGrid">
              {Object.keys(st.characters)
                .filter(match)
                .map((k) => (
                  <button key={k} title={'Добавить ' + label(k)} onClick={() => addActor(k)}>
                    <img alt={label(k)} src={'/art/' + k + '.webp'} />
                    <span>
                      {label(k)}
                      <Plus />
                    </span>
                  </button>
                ))}
            </div>
          </>
        )}
        {panel === 'movement' && (
          <>
            <MotionSwitch />
            {v2 && <MotionBank match={match} />}
            {intervals[sample] && <Sample kind={sample} />}
            <h4>Действия · {list('actions').length}</h4>
            {list('actions')
              .filter(match)
              .map((k) => (
                <div key={k} className={'moveRow ' + (sample === k ? 'chosen' : '')}>
                  <button
                    className="rowOption"
                    onClick={() => (intervals[k] ? preview(k) : add('actions', { do: k }))}
                  >
                    {intervals[k] ? <Play /> : <PersonStanding />}
                    <span>{label(k)}</span>
                    <small>{k}</small>
                  </button>
                  <button title={'Добавить ' + k} onClick={() => add('actions', { do: k })}>
                    <Plus />
                  </button>
                </div>
              ))}
            <h4>Эмоции</h4>
            {rows(st.emotions, (k) => add('emotions', { name: k }))}
          </>
        )}
        {panel === 'cameras' && (
          <>
            <h4>Камеры · {list('cameras').length}</h4>
            {rows(list('cameras'), (type) => add('cameras', { type }))}
          </>
        )}
        {panel === 'voice' && (
          <>
            <button className="lineButton" onClick={() => add('dialogue', {})}>
              <Plus />
              Добавить реплику
            </button>
            <audio ref={sound} controls hidden />
            <h4>
              {v2 ? 'Silero CPU' : 'Windows SAPI'} · {(v2 ? catalog.voices : Object.keys(st.voices)).length}
            </h4>
            {[...(v2 ? catalog.voices : Object.keys(st.voices))]
              .sort((a, b) => Number(!!catalog.samples[b]) - Number(!!catalog.samples[a]))
              .filter(match)
              .map((k) => (
                <div className="moveRow" key={k}>
                  <button
                    title="Назначить голос"
                    className="rowOption"
                    onClick={() => {
                      edit((d) => (d.characters[actor].voice = k))
                      select('role', 0, actor)
                    }}
                  >
                    {story.characters[actor]?.voice === k ? <Check className="hot" /> : <Mic2 />}
                    {voiceNames[k] || k}
                  </button>
                  {catalog.samples[k] && (
                    <button
                      title={'Прослушать ' + k}
                      onClick={() => {
                        const a = sound.current!
                        if (!a.paused && a.src.endsWith(encodeURIComponent(catalog.samples[k]))) {
                          a.pause()
                          return
                        }
                        a.src = '/api/audio?file=' + encodeURIComponent(catalog.samples[k])
                        a.play().catch(() => notify('Не удалось воспроизвести образец'))
                      }}
                    >
                      <Play />
                    </button>
                  )}
                </div>
              ))}
          </>
        )}
        {panel === 'sound' && (
          <>
            <button
              className="lineButton"
              onClick={() => add('audio', { type: 'narrator', voice: v2 ? 'ru_bogdan' : 'pavel' })}
            >
              <Mic2 />
              Закадровый голос
            </button>
            <h4>Звуки и музыка</h4>
            {rows([...st.sounds, 'wav'], (type) => add('audio', { type }))}
          </>
        )}
        {panel === 'set' && (
          <>
            <button className="lineButton" onClick={() => select('scene')}>
              <Settings2 />
              Свет и сцена
            </button>
            <h4>Локации</h4>
            {list('locations')
              .filter(match)
              .map((k) => (
                <button
                  key={k}
                  className={'rowOption ' + (scene.location === k ? 'chosen' : '')}
                  onClick={() => {
                    edit((_, s) => (s.location = k))
                    select('scene')
                  }}
                >
                  <MapPin />
                  {label(k)}
                </button>
              ))}
            <h4>Объекты сцены</h4>
            {scene.props?.map((p, i) => (
              <button className="rowOption" key={i} onClick={() => select('props', i)}>
                <Box />
                {p[0]} · {i + 1}
              </button>
            ))}
            <h4>Добавить реквизит</h4>
            {rows(list('props'), (type) => add('props', { type }))}
            <h4>Эффекты</h4>
            {rows(st.effects, (type) => add('effects', { type }))}
          </>
        )}
      </div>
    </aside>
  )
}
