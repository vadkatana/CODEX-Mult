import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  FolderOpen,
  Save,
  Undo2,
  Redo2,
  History,
  ChevronDown,
  Check as Tick,
  Clapperboard,
  Settings2,
  PanelLeft,
  FileJson,
  MessageSquareText,
  LoaderCircle,
  TriangleAlert,
  Film,
  Users,
  Activity,
  Video,
  Mic,
  Boxes,
  AudioLines,
  X,
} from 'lucide-react'
import {
  api,
  Context,
  AppState,
  Data,
  Catalog,
  Project,
  Story,
  Check,
  Job,
  Scene,
  Mode,
  Modal,
  Selection,
  Panel,
  Group,
  size,
  locate,
  offset,
  clamp,
  label,
  media,
  stillName,
  title,
  newStory,
  resetAction,
  setCamera,
  naturalError,
  isAuto,
} from './model'
import { Production } from './Production'
import { Library } from './Library'
import { Monitor } from './Monitor'
import { Inspector } from './Inspector'
import { Timeline } from './Timeline'
import { Dialogs } from './Dialogs'
import '@fontsource-variable/inter'
import './styles.css'

const panes = [
  ['scenes', 'Сцены', Film],
  ['cast', 'Герои', Users],
  ['movement', 'Движения', Activity],
  ['cameras', 'Камеры', Video],
  ['voice', 'Голоса', Mic],
  ['sound', 'Звук', AudioLines],
  ['set', 'Среда', Boxes],
] as const
const blank: Selection = { kind: 'scene', index: 0 }
function first(p: Project): Selection {
  return p.story.scenes[0]?.cameras?.length ? { kind: 'cameras', index: 0 } : blank
}

function Studio({ initial, catalog }: { initial: Project; catalog: Catalog }) {
  const [project, setProject] = useState(initial),
    [story, setStory] = useState(initial.story)
  const [panel, setPanel] = useState<Panel>('scenes'),
    [mode, modeTo] = useState<Mode>(initial.reference ? 'film' : 'scene')
  const [frame, toFrame] = useState(initial.reference ? 19 : 1),
    [playing, setPlaying] = useState(false)
  const [sel, selection] = useState<Selection>(first(initial)),
    [modal, setModal] = useState<Modal>(null)
  const [jobs, jobList] = useState<Job[]>([]),
    [check, validate] = useState<Check>({ valid: true, shots: [] })
  const [muted, setMuted] = useState(false),
    [message, notify] = useState(''),
    [offline, connection] = useState(false)
  const [busy, working] = useState(false),
    [left, showLeft] = useState(true)
  const [focusJob, setFocusJob] = useState<string>()
  const latest = useRef(story)
  latest.current = story
  const past = useRef<Story[]>([]),
    future = useRef<Story[]>([])
  const fps = story.fps || 30,
    total = size(story),
    si = locate(story, frame),
    scene = story.scenes[si]
  const base = offset(story, si),
    local = frame - base,
    dirty = JSON.stringify(project.story) !== JSON.stringify(story)
  const active = jobs.find((j) => j.state === 'running'),
    mine = jobs.filter(
      (j) => !dirty && j.project === project.id && j.revision === project.revision && j.state === 'done',
    )
  const ready = mine.find((j) => j.film)
  const reopened = useRef(false)
  useEffect(() => {
    if (!reopened.current && ready && !dirty && mode === 'scene' && frame === 1) setMode('film')
    if (jobs.length) reopened.current = true
  }, [jobs])
  const film = ready ? media(ready, 'film.mp4') : project.reference && !dirty ? '/api/reference' : undefined
  const actor = (sel.actor && scene.cast[sel.actor] ? sel.actor : Object.keys(scene.cast)[0]) || ''
  const still = (n: number) => {
    const source = mine.find((j) => j.previews?.includes(n))
    return source ? media(source, stillName(n)) : ready ? media(ready, stillName(n, 'frames')) : undefined
  }
  const refresh = async () => jobList(await api('jobs'))
  useEffect(() => {
    const es = new EventSource('/api/events')
    es.onopen = () => connection(false)
    es.onerror = () => connection(true)
    es.onmessage = (e) => jobList(JSON.parse(e.data))
    return () => es.close()
  }, [])
  useEffect(() => {
    const id = setTimeout(() => notify(''), 4600)
    return () => clearTimeout(id)
  }, [message])
  useEffect(() => {
    let valid = true
    const id = setTimeout(
      () =>
        api<Check>('validate', 'POST', { story })
          .then((v) => valid && validate(v))
          .catch((e) => valid && notify(e.message)),
      125,
    )
    return () => {
      valid = false
      clearTimeout(id)
    }
  }, [story])
  useEffect(() => {
    if (!dirty) return
    const unload = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = true
    }
    window.addEventListener('beforeunload', unload)
    return () => window.removeEventListener('beforeunload', unload)
  }, [dirty])
  function choose(p: Project) {
    setProject(p)
    setStory(p.story)
    selection(first(p))
    setPanel('scenes')
    setModal(null)
    setMuted(false)
    setFocusJob(undefined)
    showLeft(true)
    setPlaying(false)
    toFrame(p.reference ? 19 : 1)
    modeTo(
      p.reference || jobs.some((j) => j.project === p.id && j.revision === p.revision && j.film)
        ? 'film'
        : 'scene',
    )
    past.current = []
    future.current = []
    validate({ valid: true, shots: [] })
  }
  async function open(id: string) {
    choose(await api('projects/' + id + '/open', 'POST'))
  }
  function setMode(m: Mode) {
    modeTo(m)
    setPlaying(false)
  }
  function seek(n: number) {
    const f = clamp(Math.round(n), 1, size(latest.current))
    toFrame(f)
    if (locate(story, f) !== si) selection(blank)
  }
  function select(kind: Selection['kind'], index = 0, who?: string) {
    selection({ kind, index, actor: who })
  }
  function apply(s: Story) {
    latest.current = s
    setStory(s)
    toFrame((f) => clamp(f, 1, size(s)))
    setMode('scene')
  }
  function replace(s: Story) {
    if (JSON.stringify(s) === JSON.stringify(story)) return
    past.current = [...past.current.slice(-79), story]
    future.current = []
    apply(s)
  }
  function edit(fn: (draft: Story, scene: Scene) => void) {
    const d = structuredClone(latest.current)
    fn(d, d.scenes[si])
    if (!d.scenes.length) return
    if (size(d) !== total) d.duration = size(d) / (d.fps || 30)
    replace(d)
  }
  function travel(back: boolean) {
    const [src, dest] = back ? [past, future] : [future, past]
    const s = src.current.pop()
    if (!s) return
    dest.current.push(story)
    apply(s)
    selection(blank)
  }
  async function save() {
    if (!dirty) return project
    const p = await api<Project>('projects/' + project.id, 'PUT', {
      story,
      revision: project.revision,
      description: project.description,
    })
    setProject(p)
    notify('Сохранена версия ' + p.revision)
    return p
  }
  function requireSpeech() {
    const t = catalog.tools
    if (story.version !== 2 || (t.silero && t.rhubarb && t.model)) return true
    if (!story.scenes.some((s) => s.dialogue?.length || s.audio?.some((e) => e.type === 'narrator')))
      return true
    setModal('render')
    notify('Для озвучки нужны Silero и Rhubarb. Можно выбрать рендер без реплик.')
    return false
  }
  async function retake() {
    if (!requireSpeech()) return
    if (sel.kind !== 'dialogue' && sel.kind !== 'audio') return
    const d = structuredClone(story)
    const target = d.scenes[si][sel.kind]![sel.index]
    target.take = (target.take ?? 0) + 1
    try {
      const check = await api<Check>('validate', 'POST', { story: d })
      if (!check.valid) throw Error(check.error)
      const p = await api<Project>('projects/' + project.id, 'PUT', {
        story: d,
        revision: project.revision,
        description: project.description,
      })
      replace(d)
      setProject(p)
      const task = await api('projects/' + p.id + '/jobs', 'POST', { kind: 'audio', revision: p.revision })
      setFocusJob(task.id)
      notify('Новый дубль в очереди')
    } catch (e: any) {
      notify(e.message)
    }
  }
  async function launch(kind: string, quiet = muted) {
    if (busy || (!quiet && !requireSpeech())) return
    working(true)
    try {
      const verified: Check = await api('validate', 'POST', { story })
      validate(verified)
      if (!verified.valid) throw Error(naturalError(verified.error || 'Ошибка в истории'))
      const p = await save()
      const result = await api('projects/' + p.id + '/jobs', 'POST', {
        kind,
        revision: p.revision,
        frame,
        scene: si,
        muted: quiet,
      })
      setFocusJob(result.id)
      await refresh()
      notify(label(kind) + ' · в очереди')
      if (kind === 'render') setModal('render')
    } catch (e: any) {
      notify(e.message)
    } finally {
      working(false)
    }
  }
  useEffect(() => {
    const j = jobs.find((x) => x.id === focusJob)
    if (!j || ['queued', 'running'].includes(j.state)) return
    setFocusJob(undefined)
    if (j.state === 'done' && j.project === project.id && !dirty && j.revision === project.revision) {
      if (j.kind === 'preview') {
        setMode('frame')
        seek(j.frames[0])
      }
      if (j.kind === 'board') setMode('board')
      if (j.kind === 'scene') {
        setMode('scene')
        seek(j.frames[0])
      }
      if (j.kind === 'render') {
        setMode('film')
        seek(1)
      }
      notify(label(j.kind) + ' · готово')
    } else if (j.error) notify('Задание остановлено. Откройте журнал рендера.')
  }, [jobs, focusJob])
  function add(kind: Group, data: Data, at = local) {
    if (!actor) {
      notify('Сначала добавьте героя в сцену')
      return
    }
    const camera = kind === 'cameras'
    let index = 0,
      who = data.actor || actor
    if (kind === 'props') {
      edit((_, s) => {
        index = (s.props ??= []).push([data.type, 0, 2, 0]) - 1
      })
      select(kind, index)
      return
    }
    const start = clamp(at, 1, kind === 'actions' || kind === 'dialogue' ? scene.length - 1 : scene.length)
    edit((_, s) => {
      const rows: Data[] = (s[kind] ??= [])
      const e: Data = { at: start, ...data }
      if (!['audio', 'effects'].includes(kind)) e.actor = who
      if (!camera)
        e.end = Math.min(s.length, start + (kind === 'dialogue' || kind === 'audio' ? fps * 2 : fps) - 1)
      if (kind === 'actions') resetAction(e, data.do, s, fps)
      if (camera) {
        const old = rows.findIndex((x) => x.at === start)
        if (old >= 0) {
          rows[old].actor = who
          setCamera(rows[old], data.type, s)
          index = old
          return
        }
        setCamera(e, data.type, s)
      }
      if (kind === 'dialogue' || e.type === 'narrator') {
        if (story.version === 2) e.id = 'line_' + crypto.randomUUID().slice(0, 8)
        e.text = data.text || 'Привет!'
      }
      rows.push(e)
      if (camera || kind === 'actions') rows.sort((a, b) => a.at - b.at)
      index = rows.indexOf(e)
    })
    select(kind, index, who)
    seek(base + start)
  }
  function inspectProblem() {
    const problem = check.error || ''
    const group = problem.match(
      /scenes\[(\d+)\](?:\.(actions|emotions|dialogue|cameras|audio|effects|props)\[(\d+)\])?/,
    )
    const i = group ? +group[1] : Number(problem.match(/scene (\d+)/)?.[1]) - 1
    const sc = story.scenes[i]
    if (!sc) {
      setModal('settings')
      return
    }
    const key = group?.[2] as Group | undefined
    const n = Number(group?.[3])
    const event = key && (sc[key]?.[n] as Data)
    setMode('scene')
    seek(offset(story, i) + clamp(event?.at || 1, 1, sc.length))
    select(key && event ? key : 'scene', event ? n : 0, event?.actor)
  }
  function remove() {
    if (sel.kind === 'scene' || sel.kind === 'role') return
    const group = sel.kind
    if (group === 'cameras' && sel.index === 0 && scene.cameras?.length === 1 && !isAuto(story, scene)) {
      notify('Для ручного монтажа нужен хотя бы один план')
      return
    }
    edit((_, s) => {
      s[group]?.splice(sel.index, 1)
      if (group === 'cameras' && sel.index === 0 && !isAuto(story, s) && s.cameras?.length)
        s.cameras[0].at = 1
    })
    selection(blank)
  }
  function play() {
    if (mode === 'board' || mode === 'frame') modeTo(film ? 'film' : 'scene')
    if (!playing && frame >= total) seek(1)
    setPlaying((v) => !v)
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const control = e.ctrlKey || e.metaKey
      if (modal) {
        if (e.key === 'Escape') setModal(null)
        return
      }
      if (control && e.code === 'KeyS') {
        e.preventDefault()
        save().catch((e) => notify(e.message))
        return
      }
      if ((e.target as Element).closest('input,textarea,select,[contenteditable=true]')) return
      if (control && ['KeyZ', 'KeyY'].includes(e.code)) {
        e.preventDefault()
        travel(e.code === 'KeyZ' && !e.shiftKey)
      }
      if (e.code === 'Space') {
        e.preventDefault()
        play()
      }
      if (e.key === 'Delete') remove()
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        e.preventDefault()
        seek(frame + (e.key === 'ArrowRight' ? 1 : -1))
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  })
  const ctx: AppState = {
    project,
    story,
    dirty,
    check,
    jobs,
    catalog,
    frame,
    fps,
    total,
    si,
    scene,
    base,
    local,
    sel,
    panel,
    mode,
    modal,
    playing,
    setPanel,
    setMode,
    setModal,
    seek,
    select,
    edit,
    replace,
    add,
    remove,
    play,
    launch,
    retake,
    save,
    notify,
    choose,
    open,
    muted,
    setMuted,
    refresh,
    film,
    still,
    ready,
    errors: check.error || '',
    actor,
  }
  return (
    <Context.Provider value={ctx}>
      <main className={left ? '' : 'hideLeft'}>
        <header>
          <div className="brand">
            <img src="/mark.svg" />
            TOON<span>FACTORY</span>
            <small>STUDIO</small>
          </div>
          <button className="projects" onClick={() => setModal('projects')}>
            <FolderOpen />
            Проекты
          </button>
          <span className="sep" />
          <button className="projectTitle" onClick={() => setModal('settings')}>
            {dirty ? story.title : title(project)} <ChevronDown />
          </button>
          <span className="revision">v{project.revision}</span>
          <div className="spacer" />
          <button
            title="Отменить · Ctrl Z"
            aria-label="Отменить"
            disabled={!past.current.length}
            onClick={() => travel(true)}
          >
            <Undo2 />
          </button>
          <button
            title="Повторить · Ctrl Y"
            aria-label="Повторить"
            disabled={!future.current.length}
            onClick={() => travel(false)}
          >
            <Redo2 />
          </button>
          <span className="sep" />
          <button title="История версий" onClick={() => setModal('history')}>
            <History />
          </button>
          <button
            title="Сохранить · Ctrl S"
            className={'saving ' + (dirty ? 'hot' : '')}
            onClick={() =>
              save()
                .then(() => !dirty && notify('Все изменения сохранены'))
                .catch((e) => notify(e.message))
            }
          >
            {dirty ? <Save /> : <Tick />}
            {dirty ? 'Сохранить' : 'Сохранено'}
          </button>
          <button
            onClick={() => {
              setPlaying(false)
              setModal('production')
            }}
          >
            <Film />Production
          </button>
          <button className="primary renderButton" onClick={() => setModal('render')}>
            {active ? <LoaderCircle className="spin" /> : <Clapperboard />}Рендер{' '}
            {active && active.total > 0 ? (active.done ?? 0) + '/' + active.total : <ChevronDown />}
          </button>
        </header>
        <div className="workspace">
          <nav>
            {panes.map(([key, name, Icon]) => (
              <button
                key={key}
                className={panel === key && left ? 'active' : ''}
                onClick={() => {
                  setPanel(key)
                  showLeft(true)
                }}
              >
                <Icon />
                {name}
              </button>
            ))}
            <div className="spacer" />
            {story.version === 2 && (
              <button onClick={() => { setPlaying(false); setModal('notes') }} title="Режиссёрская правка">
                <MessageSquareText />
                Правка
              </button>
            )}
            <button onClick={() => setModal('json')} title="Редактор JSON">
              <FileJson />
              JSON
            </button>
            <button title="Свернуть библиотеку" onClick={() => showLeft(!left)}>
              <PanelLeft />
            </button>
          </nav>
          {left && <Library />}
          <Monitor />
          <Inspector />
        </div>
        <Timeline />
        <footer>
          <button onClick={inspectProblem} className={!check.valid || offline ? 'warn' : ''}>
            {!check.valid || offline ? <TriangleAlert /> : <i />}
            {offline
              ? 'Подключение…'
              : !check.valid
                ? naturalError(check.error || 'Ошибка')
                : active
                  ? label(active.stage || 'running')
                  : 'Проект проверен'}
          </button>
          <div className="spacer" />
          <span>Story V{story.version}</span>
          <b>·</b>
          <span>{fps} FPS</span>
          <b>·</b>
          <span>{total} кадр.</span>
          <button onClick={() => setModal('settings')} title="Настройки проекта">
            <Settings2 />
          </button>
        </footer>
        {modal === 'production' ? <Production onClose={() => setModal(null)} /> : modal && <Dialogs key={modal} />}
        {message && (
          <div role="status" className="toast">
            {message}
            <button onClick={() => notify('')}>
              <X />
            </button>
          </div>
        )}
      </main>
    </Context.Provider>
  )
}
function Boot() {
  const [init, setInit] = useState<{ project: Project; catalog: Catalog }>(),
    [err, error] = useState('')
  useEffect(() => {
    ;(async () => {
      const [catalog, index] = await Promise.all([api('catalog'), api('projects')])
      const available = index.items.filter((p: Project) => !p.archived)
      const id = available.find((p: Project) => p.id === index.last)?.id || available[0]?.id
      const project = id
        ? await api('projects/' + id + '/open', 'POST')
        : await api('projects', 'POST', { story: newStory('Новый фильм') })
      setInit({ project, catalog })
    })().catch((e) => error(e.message))
  }, [])
  return init ? (
    <Studio initial={init.project} catalog={init.catalog} />
  ) : (
    <div className="splash">
      <img src="/mark.svg" />
      {err || 'Открываем студию…'}
    </div>
  )
}
createRoot(document.getElementById('root')!).render(<Boot />)
