import { ReactNode, useState } from 'react'
import {
  SlidersHorizontal,
  Camera,
  Trash2,
  ChevronDown,
  Plus,
  ChevronRight,
  Mic,
  Upload,
  AlertTriangle,
  RotateCcw,
  User,
  Boxes,
  Clapperboard,
} from 'lucide-react'
import {
  useStudio,
  Data,
  Scene,
  Group,
  label,
  pad,
  api,
  clamp,
  isAuto,
  setCamera,
  moving,
  resetAction,
  voiceNames,
  media,
  naturalError,
  cameraDefaults,
  startXY,
  framingMessage,
} from './model'
import { ActionCapture } from './MotionBank'
import { MotionSwitch, Avatar } from './Library'

type Props = { children: ReactNode; name: string; closed?: boolean }
export function Section({ name, closed, children }: Props) {
  const [collapse, fold] = useState(!!closed)
  return (
    <section className="settings">
      <button className="sectionTitle" onClick={() => fold(!collapse)}>
        {collapse ? <ChevronRight /> : <ChevronDown />}
        {name}
      </button>
      {!collapse && <div>{children}</div>}
    </section>
  )
}
export function Num({
  title,
  value,
  min,
  max,
  step = 1,
  unit = '',
  set,
  slider = false,
}: {
  title: string
  value: number
  min?: number
  max?: number
  step?: number
  unit?: string
  set: (v: number) => void
  slider?: boolean
}) {
  const [draft, write] = useState<string>()
  function commit(n: number) {
    if (n !== value && Number.isFinite(n)) set(clamp(step === 1 ? Math.round(n) : n, min ?? -360, max ?? 360))
  }
  return (
    <div className="field">
      <span>{title}</span>
      <div className="number">
        {slider && (
          <input
            type="range"
            min={min}
            max={max}
            step={step}
            value={value}
            aria-label={title + ' · шкала'}
            onChange={(e) => commit(+e.target.value)}
          />
        )}
        <label>
          <input
            type="number"
            step={step}
            min={min}
            max={max}
            aria-label={title}
            style={unit ? { paddingRight: Math.max(23, unit.length * 6 + 13) } : undefined}
            value={draft ?? +Number(value).toFixed(3)}
            onChange={(e) => {
              const s = e.target.value
              write(s)
              if (s !== '' && +s >= (min ?? -360) && +s <= (max ?? 360)) commit(+s)
            }}
            onBlur={() => {
              if (draft !== undefined && draft !== '') commit(+draft)
              write(undefined)
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter') e.currentTarget.blur()
            }}
          />
          {unit && <em>{unit}</em>}
        </label>
      </div>
    </div>
  )
}
export function Pick({
  title,
  value,
  options,
  set,
  show = label,
}: {
  title: string
  value: string
  options: string[]
  set: (s: string) => void
  show?: (s: string) => string
}) {
  return (
    <label className="field">
      <span>{title}</span>
      <select aria-label={title} value={value ?? ''} onChange={(e) => set(e.target.value)}>
        {!options.includes(value) && <option value={value || ''}>{value || 'Выберите…'}</option>}
        {options.map((k) => (
          <option key={k} value={k}>
            {show(k)}
          </option>
        ))}
      </select>
    </label>
  )
}
export function Vector({
  title,
  value,
  set,
  axis = 'XYZ',
}: {
  title: string
  value: number[]
  set: (n: number[]) => void
  axis?: string
}) {
  return (
    <div className="vector">
      <small>{title}</small>
      <div>
        {value.map((n, i) => (
          <Num
            key={i}
            title={axis[i]}
            value={n}
            step={0.1}
            set={(v) => set(value.map((x, j) => (i === j ? v : x)))}
          />
        ))}
      </div>
    </div>
  )
}
function Toggle({ title, on, toggle }: { title: string; on: boolean; toggle: () => void }) {
  return (
    <button className="toggle" role="switch" aria-checked={on} onClick={toggle}>
      {title}
      <i />
    </button>
  )
}
function Color({ title, value, set }: { title: string; value: string; set: (v: string) => void }) {
  return (
    <label className="field">
      <span>{title}</span>
      <span className="color">
        <input type="color" value={'#' + value} onChange={(e) => set(e.target.value.slice(1))} />
        {value.toUpperCase()}
      </span>
    </label>
  )
}
function Environment() {
  const { story, scene, edit, catalog, select, setPanel, fps } = useStudio()
  const v2 = story.version === 2,
    ci = catalog.cinema,
    st = catalog.studio
  const auto = isAuto(story, scene)
  const change = (k: string, v: any) => edit((_, s) => (s[k] = v))
  const light = (k: string, v: any) => edit((_, s) => ((s.lighting ??= {})[k] = v))
  const duration = (n: number) => change('length', Math.max(2, Math.round(n)))
  return (
    <>
      <Section name="Сцена">
        <Pick
          title="Локация"
          options={[...Object.keys(st.locations), ...(v2 ? ci.locations : [])]}
          value={scene.location}
          set={(v) => change('location', v)}
        />
        <Num
          title="Длительность"
          value={scene.length / fps}
          min={0.1}
          max={600}
          step={0.1}
          unit="с"
          set={(v) => duration(v * fps)}
        />
        <Num title="Кадры" value={scene.length} min={2} max={fps * 600} set={duration} />
        <Pick
          title="Переход"
          value={scene.transition || 'cut'}
          options={v2 ? ci.transitions : st.transitions}
          set={(v) => change('transition', v)}
        />
        {v2 && (
          <>
            <Toggle
              title="Автомонтаж"
              on={auto}
              toggle={() =>
                edit((d, s) => {
                  s.auto = !auto
                  if (!s.auto && s.cameras?.[0]?.at !== 1)
                    (s.cameras ??= []).unshift({ actor: Object.keys(s.cast)[0], at: 1, type: 'wide' })
                })
              }
            />
            {auto && (
              <>
                <Num
                  title="Темп"
                  value={scene.tempo ?? 1}
                  min={0.4}
                  max={2}
                  step={0.05}
                  slider
                  set={(v) => change('tempo', v)}
                />
                <Num
                  title="Напряжение"
                  value={scene.tension ?? 0.35}
                  min={0}
                  max={1}
                  step={0.05}
                  slider
                  set={(v) => change('tension', v)}
                />
              </>
            )}
          </>
        )}
      </Section>
      <Section name="Состав">
        {Object.keys(scene.cast).map((k) => (
          <button key={k} className="rowOption" onClick={() => select('role', 0, k)}>
            <Avatar id={k} />
            {label(k)}
            <ChevronRight />
          </button>
        ))}
        <button className="lineButton" onClick={() => setPanel('cast')}>
          <Plus />
          Добавить персонажа
        </button>
      </Section>
      {v2 && (
        <Section name="Движение">
          <MotionSwitch />
          {scene.locomotion && (
            <>
              {Object.entries({
                start: ['Старт', 7],
                change: ['Смена шага', 10],
                turn: ['Поворот', 5],
                brake: ['Торможение', 9],
              }).map(([k, [text, n]]) => (
                <Num
                  key={k}
                  title={String(text)}
                  unit="кадр."
                  min={1}
                  max={120}
                  value={scene.locomotion[k] ?? n}
                  set={(v) => edit((_, s) => (s.locomotion[k] = v))}
                />
              ))}
              <Pick
                title="На склейке"
                options={['auto', 'stop', 'go']}
                value={scene.locomotion.through == null ? 'auto' : scene.locomotion.through ? 'go' : 'stop'}
                show={(k) => ({ auto: 'По движению', stop: 'Остановиться', go: 'Продолжить' })[k]!}
                set={(v) =>
                  edit((_, s) => {
                    if (v === 'auto') delete s.locomotion.through
                    else s.locomotion.through = v === 'go'
                  })
                }
              />
            </>
          )}
        </Section>
      )}
      <Section name="Освещение">
        {v2 && (
          <Pick
            title="Схема"
            value={scene.lighting?.scheme || 'night'}
            options={ci.schemes}
            set={(v) => light('scheme', v)}
          />
        )}
        <Color title="Цвет" value={scene.lighting?.color || 'ffffff'} set={(v) => light('color', v)} />
        {Object.entries({
          strength: 'Сила',
          ...(v2
            ? {
                key: 'Рисующий',
                fill: 'Заполняющий',
                rim: 'Контровой',
                practical: 'Локальный',
                haze: 'Дымка',
              }
            : {}),
        }).map(([k, t]) => (
          <Num
            key={k}
            title={t}
            value={scene.lighting?.[k] ?? 1}
            min={k === 'strength' ? 0.05 : 0}
            max={4}
            step={0.05}
            slider
            set={(v) => light(k, v)}
          />
        ))}
      </Section>
      <Section name="Реквизит">
        {scene.props?.map(([k], i) => (
          <button className="rowOption" key={i} onClick={() => select('props', i)}>
            <Boxes />
            {k}
          </button>
        ))}
        <button className="lineButton" onClick={() => setPanel('set')}>
          <Plus />
          Добавить объект
        </button>
      </Section>
    </>
  )
}
function Voice({ data, set }: { data: Data; set: (k: string, v: any) => void }) {
  const { story, catalog, actor } = useStudio()
  const v2 = story.version === 2
  const source = data.type === 'narrator' ? undefined : story.characters[data.actor || actor]
  const name =
    data.voice || source?.voice || (!v2 ? catalog.studio.characters[source?.preset]?.voice : undefined)
  const sample = catalog.samples[name]
  return (
    <>
      <Pick
        title="Голос"
        value={name}
        options={v2 ? catalog.voices : Object.keys(catalog.studio.voices)}
        show={(k) => voiceNames[k] || k}
        set={(v) => set('voice', v)}
      />
      {sample && (
        <audio
          aria-label="Образец голоса"
          controls
          preload="metadata"
          src={'/api/audio?file=' + encodeURIComponent(sample)}
        />
      )}
      {v2 && (
        <>
          <Num
            title="Скорость"
            min={0.75}
            max={1.35}
            step={0.01}
            unit="×"
            slider
            value={data.speed ?? source?.speed ?? 1}
            set={(v) => set('speed', v)}
          />
          <Num
            title="Пауза"
            min={0}
            max={5000}
            unit="мс"
            value={data.pause_ms ?? source?.pause_ms ?? 0}
            set={(v) => set('pause_ms', v)}
          />
          <Pick
            title="Интонация"
            value={data.intonation || source?.intonation || 'natural'}
            options={['natural', 'question', 'statement', 'emphasis']}
            show={(v) =>
              ({ natural: 'Естественная', question: 'Вопрос', statement: 'Утверждение', emphasis: 'Акцент' })[
                v
              ]!
            }
            set={(v) => set('intonation', v)}
          />
        </>
      )}
    </>
  )
}
function Role() {
  const { story, scene, actor, edit, catalog, add, select, setPanel, notify } = useStudio()
  const profile = story.characters[actor]
  if (!profile) return null
  const st = catalog.studio,
    model = { ...st.characters[profile.preset], ...profile }
  function save(k: string, v: any) {
    edit((d) => (d.characters[actor][k] = v))
  }
  function rename() {
    const id = prompt('Идентификатор роли в Story (a–z, 0–9 и _)', actor)?.trim()
    if (!id || id === actor) return
    if (
      !/^[a-z][a-z0-9_]{0,40}$/.test(id) ||
      ['con', 'prn', 'aux', 'nul', 'com1', 'lpt1'].includes(id) ||
      id in story.characters
    ) {
      notify('Задайте свободный идентификатор, начинающийся с латинской буквы.')
      return
    }
    function renamed<T>(map: Record<string, T>) {
      return Object.fromEntries(Object.entries(map).map(([k, v]) => [k === actor ? id : k, v]))
    }
    edit((d) => {
      d.characters = renamed(d.characters)
      for (const sc of d.scenes) {
        sc.cast = renamed(sc.cast)
        for (const g of ['actions', 'effects', 'dialogue', 'emotions', 'cameras']) {
          for (const v of sc[g] || [])
            for (const field of ['actor', 'from', 'target', 'listener', 'focus'])
              if (v[field] === actor) v[field] = id
        }
      }
    })
    select('role', 0, id)
  }
  function clear() {
    if (Object.keys(scene.cast).length === 1) {
      notify('В сцене нужен хотя бы один персонаж')
      return
    }
    if (!confirm('Убрать персонажа и связанные клипы из этой сцены?')) return
    edit((d, s) => {
      delete s.cast[actor]
      for (const g of ['actions', 'effects', 'dialogue', 'emotions', 'cameras']) {
        if (s[g])
          s[g] = s[g].filter((v: Data) => ![v.actor, v.from, v.target, v.listener, v.focus].includes(actor))
      }
      if (s.cameras?.length) s.cameras[0].at = 1
      else if (!isAuto(d, s)) s.cameras = [{ at: 1, type: 'wide', actor: Object.keys(s.cast)[0] }]
    })
    select('scene')
  }
  return (
    <>
      <Section name="Персонаж">
        <div className="castHead">
          <Avatar id={actor} />
          <div>
            <b>{label(actor)}</b>
            <small>{model.preset}</small>
          </div>
          <div className="spacer" />
          <button title="Переименовать роль" onClick={rename}>
            ID · {actor}
          </button>
        </div>
        <Vector
          title="Начальная позиция и угол"
          axis="XY°"
          value={scene.cast[actor] || [0, 0, 0]}
          set={(v) => edit((_, s) => (s.cast[actor] = v))}
        />
        <Pick
          title="Выражение"
          value={model.expression || 'neutral'}
          options={st.emotions}
          set={(v) => save('expression', v)}
        />
        {story.version === 2 && (
          <Num
            title="Пластика"
            min={0}
            max={2}
            slider
            step={0.05}
            value={model.secondary ?? 1}
            set={(v) => save('secondary', v)}
          />
        )}
        <div className="row">
          <button
            className="standard"
            onClick={() => {
              setPanel('movement')
              add('actions', { actor, do: 'idle' })
            }}
          >
            <Plus />
            Действие
          </button>
          <button className="standard" onClick={() => add('emotions', { actor, name: 'smile' })}>
            <Plus />
            Эмоция
          </button>
        </div>
        <button className="lineButton" onClick={() => add('dialogue', { actor })}>
          <Mic />
          Добавить реплику
        </button>
      </Section>
      <Section name="Голос">
        <Voice data={profile} set={save} />
      </Section>
      {profile.preset === 'hero' ? (
        <p>Внешность главного героя зафиксирована.</p>
      ) : (
        <Section name="Внешность">
          {Object.entries({
            height: 'Рост',
            build: 'Телосложение',
            shoulders: 'Плечи',
            head: 'Голова',
            legs: 'Длина ног',
            arms: 'Длина рук',
          }).map(([k, t]) => (
            <Num
              title={t}
              key={k}
              value={model[k] ?? 1}
              min={0.8}
              max={1.2}
              step={0.01}
              slider
              set={(v) => save(k, v)}
            />
          ))}
          {Object.entries({
            skin: 'Кожа',
            shirt: 'Верх',
            pants: 'Брюки',
            shoes: 'Обувь',
            accent: 'Акцент',
          }).map(([k, t]) => (
            <Color key={k} title={t} value={model[k] || 'ffffff'} set={(v) => save(k, v)} />
          ))}
          <Pick
            title="Одежда"
            options={['tank', 'jacket']}
            value={model.clothes || 'tank'}
            set={(v) => save('clothes', v)}
          />
          <Pick
            title="Аксессуар"
            options={st.accessories}
            value={model.accessory || 'none'}
            set={(v) => save('accessory', v)}
          />
        </Section>
      )}
      <button className="lineButton danger" onClick={clear}>
        <Trash2 />
        Убрать из сцены
      </button>
    </>
  )
}
function Travel({ event, set }: { event: Data; set: (xy: number[]) => void }) {
  const { scene } = useStudio()
  const [x, y] = startXY(scene, event)
  const end = event.to || [x, y]
  const dx = end[0] - x,
    dy = end[1] - y
  const radians = Math.atan2(dx, -dy),
    len = Math.hypot(dx, dy)
  const target = (angle: number, length: number) =>
    set([+(x + Math.sin(angle) * length).toFixed(3), +(y - Math.cos(angle) * length).toFixed(3)])
  return (
    <>
      <Num
        title="Направление"
        unit="°"
        value={len ? (radians * 180) / Math.PI : 0}
        min={-180}
        max={180}
        set={(n) => target((n * Math.PI) / 180, len)}
      />
      <Num title="Расстояние" value={len} min={0} step={0.1} set={(n) => target(radians, n)} />
      <Vector title="Конечная позиция" value={end} set={set} />
    </>
  )
}
function ClipEditor({ item: v, group: g, index: i }: { item: Data; group: Group; index: number }) {
  const { story, scene, base, edit, retake, catalog, select, launch, notify, jobs, project, dirty } =
    useStudio()
  const roles = Object.keys(scene.cast),
    v2 = story.version === 2,
    ci = catalog.cinema,
    st = catalog.studio
  const mutate = (fn: (item: Data, sc: Scene) => void) => edit((_, s) => fn(s[g]![i], s))
  function set(k: string, value: any) {
    mutate((x) => {
      x[k] = value
    })
  }
  const numeric = (
    key: string,
    name: string,
    n: number,
    min: number,
    max: number,
    step = 1,
    unit = '',
    slider = false,
  ) => (
    <Num
      title={name}
      value={v[key] ?? n}
      min={min}
      max={max}
      step={step}
      unit={unit}
      slider={slider}
      set={(x) => set(key, x)}
    />
  )
  const pick = (k: string, t: string, values: string[], def?: string) => (
    <Pick title={t} options={values} value={v[k] || def} set={(x) => set(k, x)} />
  )
  const camera = g === 'cameras',
    defaults = cameraDefaults(v.type, v2)
  const voice = g === 'dialogue' || v.type === 'narrator'
  const end = camera ? (scene.cameras?.[i + 1]?.at || scene.length + 1) - 1 : (v.end ?? scene.length)
  const minLen = g === 'actions' || g === 'dialogue' ? 2 : 1
  const number = (t: string, a: number, l: number, h: number, f: (n: number) => void) => (
    <Num title={t} value={a} min={l} max={h} set={f} />
  )
  const source = jobs.find(
    (j) =>
      !dirty &&
      j.project === project.id &&
      j.revision === project.revision &&
      j.voices?.length &&
      j.state === 'done',
  )
  const stem = source?.voices?.find((x: Data) => (v.id ? x.id === v.id : x.frame === base + v.at))
  async function upload(f?: File) {
    if (!f) return
    if (f.size > 64 * 1024 ** 2) {
      notify('Файл больше 64 МБ')
      return
    }
    try {
      const out = await api('audio', 'POST', f)
      mutate((x) => {
        x.file = out.file
        delete x.text
      })
      notify('Аудио импортировано')
    } catch (e: any) {
      notify(e.message)
    }
  }
  if (g === 'props')
    return (
      <Section name="Объект">
        <Pick
          title="Тип"
          value={v[0]}
          options={[...st.props, ...(v2 ? ci.props : [])]}
          set={(t) => mutate((x) => (x[0] = t))}
        />
        <Vector title="Позиция" value={v.slice(1)} set={(p) => mutate((x) => x.splice(1, 3, ...p))} />
      </Section>
    )
  return (
    <>
      <Section name={camera ? 'Параметры камеры' : label(g)}>
        {camera && (
          <Pick
            title="Тип плана"
            value={v.type}
            options={v2 ? ci.cameras : st.cameras}
            set={(x) => mutate((e, s) => setCamera(e, x, s))}
          />
        )}
        {g === 'actions' && (
          <Pick
            title="Движение"
            options={[...st.actions, ...(v2 ? ci.actions : [])]}
            show={(k) => label(k) + ' · ' + k}
            value={v.do}
            set={(t) => mutate((e, s) => resetAction(e, t, s, story.fps || 30))}
          />
        )}
        {g === 'emotions' && pick('name', 'Эмоция', st.emotions)}
        {g === 'effects' && pick('type', 'Эффект', st.effects)}
        {g === 'audio' && (
          <Pick
            title="Источник"
            value={v.type}
            options={[...st.sounds, 'wav', 'narrator']}
            set={(type) =>
              mutate((e) => {
                e.type = type
                if (type !== 'wav') delete e.file
                if (type === 'narrator') {
                  e.text = 'Привет!'
                  e.end ??= scene.length
                  e.voice = v2 ? 'ru_bogdan' : 'pavel'
                } else
                  for (const k of ['text', 'voice', 'speed', 'pause_ms', 'intonation', 'take', 'id'])
                    delete e[k]
              })
            }
          />
        )}
        {v.actor && (
          <label className="field">
            <span>{camera ? 'Цель' : 'Персонаж'}</span>
            <div className="roleSelect">
              <Avatar id={v.actor} />
              <select
                aria-label={camera ? 'Цель' : 'Персонаж'}
                value={v.actor}
                onChange={(e) => {
                  set('actor', e.target.value)
                  select(g, i, e.target.value)
                }}
              >
                {roles.map((k) => (
                  <option key={k} value={k}>
                    {label(k)}
                  </option>
                ))}
              </select>
            </div>
          </label>
        )}
        {camera &&
          ['over', 'reverse', 'pov'].includes(v.type) &&
          pick(
            'from',
            'От кого',
            roles.filter((k) => k !== v.actor),
          )}
        {g === 'actions' && (
          <>
            {moving.includes(v.do) && <Travel event={v} set={(x) => set('to', x)} />}
            {['turn', 'look'].includes(v.do) && numeric('angle', 'Угол', 0, -360, 360, 1, '°')}
            {['reach', 'point', 'punch', 'talk', 'dodge'].includes(v.do) &&
              pick('side', 'Сторона', ['L', 'R'], 'R')}
            {v.do === 'reach' && (
              <Vector title="Цель кисти" value={v.point || [0, 0, 0]} set={(x) => set('point', x)} />
            )}
            {v.do === 'punch' &&
              pick(
                'target',
                'Цель',
                roles.filter((k) => k !== v.actor),
              )}
            <MotionSwitch />
            {v2 && <ActionCapture item={v} assign={(key) => mutate((e, s) => {
              if (key) {
                s.locomotion ??= {}
                e.capture = key
              } else {
                delete e.capture
                delete e.capture_side
                delete e.palm
              }
            })} />}
            {v2 && v.capture && !moving.includes(v.do) && (
              <>
                <label className="field">
                  <span>Руки в клипе</span>
                  <select value={v.capture_side || 'both'} onChange={(e) => set('capture_side', e.target.value)}>
                    <option value="both">Обе руки</option>
                    <option value="R">Только правая</option>
                    <option value="L">Только левая</option>
                  </select>
                </label>
                {numeric('palm', 'Раскрытие пальцев', 0, 0, 1, 0.05, '', true)}
              </>
            )}
          </>
        )}
        {['actions', 'emotions'].includes(g) && (
          <>
            {numeric('strength', 'Сила', 1, 0, 1, 0.05, '', true)}
            {numeric('blend', 'Смешивание', 5, 0, 999, 1, 'кадр.')}
          </>
        )}
        {g === 'effects' && (
          <>
            {numeric('amount', 'Количество', 1, 0, 200)}
            <Vector title="Позиция" value={v.position || [0, 0, 0]} set={(x) => set('position', x)} />
            <Color title="Цвет" value={v.color || 'ffffff'} set={(x) => set('color', x)} />
          </>
        )}
        {voice && !v.file && (
          <textarea
            className="words"
            aria-label="Текст реплики"
            value={v.text ?? ''}
            onChange={(e) => set('text', e.target.value)}
          />
        )}
        {(voice || v.type === 'wav') && (
          <>
            <label className="lineButton">
              <Upload />
              Загрузить WAV / MP3
              <input type="file" accept=".wav,.mp3" hidden onChange={(e) => upload(e.target.files?.[0])} />
            </label>
            {v.file && (
              <>
                <audio controls src={'/api/audio?file=' + encodeURIComponent(v.file)} />
                {voice && (
                  <button
                    onClick={() =>
                      mutate((x) => {
                        delete x.file
                        x.text = 'Привет!'
                      })
                    }
                  >
                    Вернуть текст
                  </button>
                )}
              </>
            )}
          </>
        )}
        {(voice || g === 'audio') && numeric('gain', 'Громкость', 1, 0, 3, 0.05, '', true)}
        {g === 'audio' && numeric('pan', 'Панорама', 0, -1, 1, 0.05, '', true)}
      </Section>
      {camera && (
        <>
          <Section name="Кадрирование">
            {numeric('angle', 'Угол', 0, -360, 360, 1, '°', true)}
            {numeric('height', 'Высота', defaults.height, -16, 40, 0.01, '', true)}
            {numeric('tilt', 'Наклон', defaults.tilt, -90, 90, 1, '°', true)}
            {numeric('span', 'Ширина', defaults.span, 0.65, 100, 0.01, '', true)}
            {v2 && (
              <>
                {numeric('lens', 'Объектив', defaults.lens, 12, 180, 1, 'мм', true)}
                {numeric('aperture', 'Диафрагма', defaults.aperture, 0.1, 64, 0.01, '', true)}
                {pick('focus', 'Фокус', roles, v.actor)}
                <Vector
                  title="Положение в кадре"
                  value={v.place || [0.5, 0.5]}
                  set={(xy) =>
                    set(
                      'place',
                      xy.map((n) => clamp(n, 0, 1)),
                    )
                  }
                />
              </>
            )}
            {v.center && <Vector title="Центр кадра" value={v.center} set={(xyz) => set('center', xyz)} />}
            <button
              className="lineButton"
              onClick={() =>
                mutate((x) => {
                  for (const k of [
                    'angle',
                    'height',
                    'span',
                    'tilt',
                    'lens',
                    'aperture',
                    'center',
                    'place',
                    'focus',
                  ])
                    delete x[k]
                })
              }
            >
              По умолчанию для плана
            </button>
          </Section>
          <Section name="Монтаж">
            {v2 && (
              <>
                <Toggle
                  title="Автомонтаж"
                  on={isAuto(story, scene)}
                  toggle={() =>
                    mutate((x, s) => {
                      s.auto = !isAuto(story, s)
                      if (!s.auto && s.cameras?.[0]?.at !== 1)
                        s.cameras?.unshift({ actor: roles[0], at: 1, type: 'wide' })
                    })
                  }
                />
                {pick('cut', 'Переход', ci.transitions, 'cut')}
                {numeric('frames', 'Переход, кадров', 6, 1, 120)}
              </>
            )}
            {defaults.amount != null && numeric('amount', 'Размах', defaults.amount, 0, 200, 0.01)}
            {v2 && (
              <>
                {numeric('speed', 'Скорость', 1, 0.1, 5, 0.1)}
                {numeric('ease', 'Сглаживание', 0.82, 0, 1, 0.05)}
              </>
            )}
          </Section>
        </>
      )}
      {voice && (
        <Section name="Голос">
          {!v.file && <Voice data={v} set={set} />}
          {v2 &&
            g === 'dialogue' &&
            roles.length > 1 &&
            pick(
              'listener',
              'Слушатель',
              roles.filter((k) => k !== v.actor),
              roles.find((k) => k !== v.actor),
            )}
          {v2 && g === 'dialogue' && numeric('importance', 'Важность', 0.4, 0, 1, 0.05, '', true)}
          {stem && source && <audio controls src={media(source, stem.wav)} />}
          <button className="lineButton" onClick={() => launch('audio', false)}>
            <Mic />
            Собрать речь
          </button>
          {v2 && !v.file && (
            <button className="lineButton" onClick={retake}>
              <RotateCcw />
              Новый дубль реплики
            </button>
          )}
        </Section>
      )}
      <Section name="Время · кадры сцены">
        {number('Начало', v.at, camera ? (scene.cameras?.[i - 1]?.at ?? 0) + 1 : 1, end - minLen + 1, (n) =>
          set('at', n),
        )}
        {(!camera || scene.cameras?.[i + 1]) && (
          <>
            {number(
              'Конец',
              end,
              v.at + minLen - 1,
              camera ? (scene.cameras?.[i + 2]?.at || scene.length + 1) - 2 : scene.length,
              (n) => (camera ? mutate((_, s) => (s.cameras![i + 1].at = n + 1)) : set('end', n)),
            )}
            {number('Длина', end - v.at + 1, minLen, scene.length - v.at + 1, (n) =>
              camera ? mutate((_, s) => (s.cameras![i + 1].at = v.at + n)) : set('end', n + v.at - 1),
            )}
          </>
        )}
        <small>
          Таймлайн · {base + v.at}–{base + end}
        </small>
      </Section>
    </>
  )
}
export function Inspector() {
  const { sel, scene, si, errors, remove, actor, select, jobs, project, dirty } = useStudio()
  const g = sel.kind
  const item = g === 'role' || g === 'scene' ? null : scene[g]?.[sel.index]
  const Icon =
    g === 'cameras'
      ? Camera
      : g === 'dialogue'
        ? Mic
        : g === 'role'
          ? User
          : g === 'scene'
            ? Clapperboard
            : SlidersHorizontal
  const warnings = jobs.find(
    (j) => j.project === project.id && j.revision === project.revision && j.warnings?.length && !dirty,
  )?.warnings
  return (
    <aside className="inspector">
      <div className="panelTitle">
        <SlidersHorizontal />
        <b>Инспектор</b>
        <div className="spacer" />
        <button title="Настройки сцены" onClick={() => select('scene')}>
          <Clapperboard />
        </button>
      </div>
      <div className="scroll" key={[si, g, sel.index, actor].join('-')}>
        <div className="what">
          <span>
            <Icon />
          </span>
          <b>
            {item
              ? label(g) + ' ' + pad(sel.index + 1)
              : g === 'role'
                ? label(actor)
                : 'Сцена ' + pad(si + 1)}
          </b>
          <div className="spacer" />
          {item && (
            <button title="Удалить элемент" onClick={remove}>
              <Trash2 />
            </button>
          )}
        </div>
        {errors && (
          <div role="alert" className="warning">
            <AlertTriangle />
            {naturalError(errors)}
          </div>
        )}
        {warnings && (
          <div className="warning">
            Кадрирование ·{' '}
            {warnings.slice(0, 3).map((w: Data, i: number) => (
              <div key={i}>{framingMessage(w)}</div>
            ))}
          </div>
        )}
        {g === 'role' ? (
          <Role />
        ) : item ? (
          <ClipEditor item={item} group={g as Group} index={sel.index} />
        ) : (
          <Environment />
        )}
      </div>
    </aside>
  )
}
