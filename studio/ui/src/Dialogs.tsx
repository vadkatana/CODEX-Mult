import { Notes } from './Notes'
import React, { useEffect, useState } from 'react'
import {
  X,
  Copy,
  Trash2,
  Pencil,
  Plus,
  Download,
  Upload,
  FolderOpen,
  Film,
  RotateCcw,
  Clapperboard,
  Play,
  Square,
  Check,
  Search,
  ArrowLeft,
  RefreshCw,
  FileText,
  Clock,
  AlertTriangle,
  LoaderCircle,
  Save,
} from 'lucide-react'
import {
  api,
  download,
  saveText,
  Project,
  Job,
  useStudio,
  title,
  poster,
  label,
  newStory,
  size,
  media,
  naturalError,
  framingMessage,
  Data,
  Check as Validation,
} from './model'
import { Pick } from './Inspector'
const date = (v: number) =>
  new Date(v * 1000).toLocaleString('ru-RU', { dateStyle: 'short', timeStyle: 'short' })
function Projects() {
  const { setModal, choose, open, project, notify, dirty, save } = useStudio()
  const [items, set] = useState<Project[]>([]),
    [query, search] = useState(''),
    [trash, show] = useState(false)
  async function refresh() {
    set((await api('projects')).items)
  }
  useEffect(() => {
    refresh().catch((e) => notify(e.message))
  }, [])
  async function action(p: Project, op: string) {
    try {
      if (op === 'open') {
        if (dirty) await save()
        await open(p.id)
      }
      if (op === 'duplicate') {
        if (dirty) await save()
        choose(await api('projects/' + p.id + '/duplicate', 'POST'))
      }
      if (op === 'rename') {
        const name = prompt('Название проекта', p.title)?.trim()
        if (!name) return
        if (dirty) {
          const saved = await save()
          if (p.id === saved.id) p = saved
        }
        const old = await api('projects/' + p.id + '/versions/' + p.revision)
        old.story.title = name
        const updated = await api('projects/' + p.id, 'PUT', { ...old, revision: p.revision })
        if (p.id === project.id) choose(updated)
        else await refresh()
      }
      if (op === 'trash') {
        if (!trash && !confirm('Переместить «' + title(p) + '» в корзину? Все версии и рендеры сохранятся.'))
          return
        if (dirty && p.id === project.id) await save()
        await api('projects/' + p.id + '/trash?restore=' + trash, 'POST')
        if (!trash && p.id === project.id) {
          const next = items.find((v) => !v.archived && v.id !== p.id)
          if (next) await open(next.id)
          else choose(await api('projects', 'POST', { story: newStory('Новый фильм') }))
        } else await refresh()
      }
    } catch (e: any) {
      notify(e.message)
    }
  }
  async function upload(f?: File) {
    if (!f) return
    try {
      if (f.size > 4000000) throw Error('Максимальный размер истории 4 МБ')
      const story = JSON.parse((await f.text()).replace(/^\uFEFF/, ''))
      if (dirty) await save()
      const p = await api('projects', 'POST', { story })
      choose(p)
      notify('Импортирована отдельная копия')
    } catch (e: any) {
      notify(e.message)
    }
  }
  const filtered = items.filter(
    (p) =>
      !!p.archived === trash &&
      [title(p), p.description, p.title].join(' ').toLowerCase().includes(query.toLowerCase()),
  )
  return (
    <>
      <div className="row tools">
        <label className="search">
          <Search />
          <input placeholder="Поиск проектов" value={query} onChange={(e) => search(e.target.value)} />
        </label>
        <div className="spacer" />
        <button className="standard" onClick={() => show(!trash)}>
          {trash ? <ArrowLeft /> : <Trash2 />}
          {trash ? 'Все проекты' : 'Корзина'}
        </button>
        <label className="standard">
          <Upload />
          Импорт JSON
          <input
            hidden
            aria-label="Импорт JSON"
            type="file"
            accept=".json"
            onChange={(e) => upload(e.target.files?.[0])}
          />
        </label>
        <button className="primary" onClick={() => setModal('new')}>
          <Plus />
          Новый проект
        </button>
      </div>
      <div className="projectGrid">
        {filtered.map((p) => (
          <article className={p.id === project.id ? 'current' : ''} key={p.id}>
            <button className="cover" onClick={() => action(p, trash ? 'trash' : 'open')}>
              {p.cover || p.origin ? <img src={p.cover || poster(p.origin)} alt="" /> : <Film />}
              <small>v{p.revision}</small>
            </button>
            <div>
              <button className="name" onClick={() => action(p, trash ? 'trash' : 'open')}>
                {title(p)}
                {p.origin === 'tram' ? ' · V1' : ''}
              </button>
              <small>{date(p.modified)}</small>
              {p.description && <p>{p.description}</p>}
              <div className="row">
                {trash ? (
                  <button onClick={() => action(p, 'trash')}>
                    <RotateCcw />
                    Восстановить
                  </button>
                ) : (
                  <>
                    <button title="Переименовать" onClick={() => action(p, 'rename')}>
                      <Pencil />
                    </button>
                    <button title="Дублировать" onClick={() => action(p, 'duplicate')}>
                      <Copy />
                    </button>
                    <div className="spacer" />
                    <button title="В корзину" onClick={() => action(p, 'trash')}>
                      <Trash2 />
                    </button>
                  </>
                )}
              </div>
            </div>
          </article>
        ))}
      </div>
      {!filtered.length && <p>Здесь пока нет проектов.</p>}
    </>
  )
}
function Settings({ create = false }: { create?: boolean }) {
  const { story, project, choose, notify, check, catalog, save, dirty, setModal } = useStudio()
  const [name, rename] = useState(create ? '' : story.title),
    [description, desc] = useState(create ? '' : project.description)
  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (!name.trim()) return
    try {
      if (create && dirty) await save()
      const result = await api('projects' + (create ? '' : '/' + project.id), create ? 'POST' : 'PUT', {
        story: create ? newStory(name.trim()) : { ...story, title: name.trim() },
        description,
        revision: project.revision,
      })
      choose(result)
    } catch (e: any) {
      notify(e.message)
    }
  }
  return (
    <form className="form" onSubmit={submit}>
      <label>
        Название
        <input
          autoFocus
          maxLength={200}
          required
          value={name}
          onChange={(e) => rename(e.target.value)}
          placeholder="Название фильма"
        />
      </label>
      <label>
        Описание
        <textarea
          maxLength={4000}
          value={description}
          onChange={(e) => desc(e.target.value)}
          placeholder="Коротко о сюжете"
        />
      </label>
      {create ? (
        <p>
          Story V2 · 30 FPS · FAST. В первой сцене уже есть Макс. Профиль и ориентацию можно изменить перед
          рендером.
        </p>
      ) : (
        <>
          {check.valid ? (
            <p>
              Story V{story.version} · {check.shots.length} планов · {size(story)} кадров
            </p>
          ) : (
            <div className="warning">{naturalError(check.error || '')}</div>
          )}
          <div className="system">
            {Object.entries(catalog.tools).map(([k, v]) => (
              <span key={k} className={v ? '' : 'warn'}>
                {k} {v ? '✓' : '—'}
              </span>
            ))}
          </div>
        </>
      )}
      <div className="buttonBar">
        <button type="button" className="standard" onClick={() => setModal(create ? 'projects' : null)}>
          Отмена
        </button>
        <button className="primary" type="submit">
          {create ? <Plus /> : <Save />}
          {create ? 'Создать проект' : 'Сохранить'}
        </button>
      </div>
    </form>
  )
}
function JsonEditor() {
  const { story, replace, setModal, select, notify } = useStudio()
  const [text, set] = useState(JSON.stringify(story, null, 2)),
    [error, report] = useState('')
  async function check(apply: boolean) {
    try {
      const data = JSON.parse(text)
      const result: Validation = await api('validate', 'POST', { story: data })
      if (!result.valid) {
        const message = naturalError(result.error || 'Проверьте поля')
        report(message)
        if (
          !apply ||
          !result.draftable ||
          !confirm(message + '\nПрименить как черновик? Рендер потребует исправлений.')
        )
          return
      } else {
        report('')
        notify('Story проверена')
      }
      if (apply) {
        replace(data)
        select('scene')
        setModal(null)
      }
    } catch (e: any) {
      report(e.message)
    }
  }
  return (
    <>
      <textarea
        className="code"
        spellCheck={false}
        aria-label="Story JSON"
        value={text}
        onChange={(e) => set(e.target.value)}
      />
      {error && <div className="warning">{error}</div>}
      <div className="row tools">
        <button
          className="standard"
          onClick={() => {
            try {
              download(JSON.parse(text))
            } catch (e: any) {
              report(e.message)
            }
          }}
        >
          <Download />
          Экспорт JSON
        </button>
        {story.version === 2 && (
          <button
            className="standard"
            title="Планы и маркеры без медиа · OpenTimelineIO"
            onClick={async () => {
              try {
                const draft = JSON.parse(text)
                const result = await api('editorial?otio=true', 'POST', { story: draft })
                saveText(draft.id + '.otio', result.content)
                report('')
              } catch (e: any) {
                report(e.message)
              }
            }}
          >
            <Download /> Монтаж OTIO
          </button>
        )}
        <div className="spacer" />
        <button className="standard" onClick={() => check(false)}>
          <Check />
          Проверить
        </button>
        <button className="primary" onClick={() => check(true)}>
          Применить
        </button>
      </div>
    </>
  )
}
function History() {
  const { project, choose, notify } = useStudio()
  return (
    <>
      {project.history.map((r) => (
        <div className="row history" key={r.revision}>
          <Clock />
          <b>Версия {r.revision}</b>
          <small>{date(r.stamp)}</small>
          <div className="spacer" />
          <button
            title="Экспорт JSON"
            onClick={async () =>
              download((await api('projects/' + project.id + '/versions/' + r.revision)).story)
            }
          >
            <Download />
          </button>
          <button
            className="standard"
            disabled={r.revision === project.revision}
            onClick={async () => {
              if (!confirm('Сохранить эту версию как новую? Несохранённые изменения будут потеряны.')) return
              try {
                const past = await api('projects/' + project.id + '/versions/' + r.revision)
                choose(
                  await api('projects/' + project.id, 'PUT', {
                    revision: project.revision,
                    story: past.story,
                    description: past.description,
                  }),
                )
              } catch (e: any) {
                notify(e.message)
              }
            }}
          >
            <RotateCcw />
            Вернуть
          </button>
        </div>
      ))}
    </>
  )
}
function JobRow({ j }: { j: Job }) {
  const { refresh, notify } = useStudio()
  const [log, display] = useState<string>(),
    [look, watch] = useState(false)
  const active = ['queued', 'running'].includes(j.state)
  const done = j.done || 0,
    total = j.total
  const prefix = 'jobs/' + j.id + '/'
  const act = async (cmd: string) => {
    try {
      await api(prefix + cmd, 'POST')
      await refresh()
    } catch (e: any) {
      notify(e.message)
    }
  }
  return (
    <article className="job" data-kind={j.kind} data-state={j.state}>
      <div className="row">
        {active ? <LoaderCircle className="spin" /> : j.state === 'failed' ? <AlertTriangle /> : <Film />}
        <b>{label(j.kind)}</b>
        <span>
          {j.title} · v{j.revision}
        </span>
        <div className="spacer" />
        <strong>
          {j.cancel && j.state === 'running'
            ? 'Отмена…'
            : j.state === 'running'
              ? label(j.stage || 'running')
              : label(j.state)}
        </strong>
      </div>
      <div className="row">
        <small>
          {date(j.created)} {j.muted ? '· без реплик' : ''}
        </small>
        <div className="spacer" />
        {total > 0 && (
          <small>
            {done} / {total} кадров
          </small>
        )}
        {j.average > 0 && <small>{j.average.toFixed(2)} с/кадр</small>}
        {j.eta > 0 && <small>Осталось ≈ {j.eta} с</small>}
      </div>
      {total > 0 && <progress value={done} max={total} />}
      {j.error && <div className="warning">{j.error}</div>}
      {j.warnings?.length > 0 && (
        <div className="warning">
          Кадрирование ·{' '}
          {j.warnings.map((w: Data, i: number) => (
            <div key={i}>{framingMessage(w)}</div>
          ))}
        </div>
      )}
      <div className="row wrap">
        {active ? (
          <button className="standard" disabled={!!j.cancel} onClick={() => act('cancel')}>
            <Square />
            Отменить
          </button>
        ) : (
          <>
            {j.film && (
              <>
                <button className="primary" onClick={() => watch(!look)}>
                  <Play />
                  Смотреть MP4
                </button>
                <a className="standard" href={media(j, 'film.mp4') + '?download=true'} download="film.mp4">
                  <Download />
                  Экспорт MP4
                </a>
              </>
            )}
            {j.previews?.length > 0 && (
              <button className="standard" onClick={() => watch(!look)}>
                <Film />
                Кадры
              </button>
            )}
            {j.mix && (
              <button onClick={() => watch(!look)}>
                <Play />
                Микс
              </button>
            )}
            <button title="Повторить с начала в новой папке" onClick={() => act('retry?fresh=true')}>
              <RefreshCw />
              Повторить
            </button>
            {j.state !== 'done' && (
              <button className="standard" onClick={() => act('retry')}>
                <Play />
                Возобновить
              </button>
            )}
          </>
        )}
        {j.folder && (
          <>
            <button title="Папка результата" onClick={() => act('folder')}>
              <FolderOpen />
            </button>
            <button
              title="Журнал"
              onClick={async () =>
                display(log === undefined ? (await api(prefix + 'log')).log || 'Журнал пока пуст' : undefined)
              }
            >
              <FileText />
              Лог
            </button>
          </>
        )}
      </div>
      {look && (
        <div className="inspectMedia">
          {j.film && <video controls src={media(j, 'film.mp4')} />}
          {j.mix && <audio controls src={media(j, 'mix.wav')} />}
          {j.previews?.map((f: number) => (
            <button
              key={f}
              onClick={async () => {
                try {
                  await api(prefix + 'cover?frame=' + f, 'POST')
                  notify('Обложка обновлена')
                } catch (e: any) {
                  notify(e.message)
                }
              }}
              title="Сделать обложкой"
            >
              <img alt={'Кадр ' + f} src={media(j, 'previews/' + String(f).padStart(6, '0') + '.png')} />
            </button>
          ))}
        </div>
      )}
      {log !== undefined && <pre>{log}</pre>}
    </article>
  )
}
function Render() {
  const { story, jobs, project, check, catalog, edit, launch, muted, setMuted, frame, dirty } = useStudio()
  const v2 = story.version === 2,
    profiles = catalog.cinema.profiles
  const hasVoice = story.scenes.some((s) => s.dialogue?.length || s.audio?.some((e) => e.type === 'narrator'))
  const tools = catalog.tools
  const unavailable = v2 && hasVoice && !(tools.silero && tools.rhubarb && tools.model)
  const update = (k: string, v: string) =>
    edit((d) => {
      d[k] = v
      delete d.resolution
    })
  const submit = (kind: string) => {
    if (
      story.profile === 'cinematic' &&
      kind === 'render' &&
      !confirm('Начать длительный рендер Full HD? Перед запуском проверьте FAST.')
    )
      return
    launch(kind, muted && hasVoice)
  }
  return (
    <div className="renderGrid">
      <div className="renderSetup">
        <h4>Параметры вывода</h4>
        <h3>{title(project)}</h3>
        {v2 ? (
          <>
            {Object.keys(profiles).map((p) => {
              const [w, h] = profiles[p],
                portrait = story.orientation === 'portrait'
              return (
                <button
                  key={p}
                  onClick={() => update('profile', p)}
                  className={'profile ' + ((story.profile || 'fast') === p ? 'chosen' : '')}
                >
                  <i />
                  {p.toUpperCase()}
                  <div className="spacer" />
                  {portrait ? h : w} × {portrait ? w : h}
                </button>
              )
            })}
            <Pick
              title="Формат"
              value={story.orientation || 'landscape'}
              options={['landscape', 'portrait']}
              set={(x) => update('orientation', x)}
              show={(x) => (x === 'landscape' ? 'Горизонтальный' : 'Вертикальный')}
            />
          </>
        ) : (
          <p>V1 · {story.resolution?.join(' × ')}</p>
        )}
        <p>
          {story.fps || 30} FPS · {size(story)} кадров · {story.duration.toFixed(2)} с
        </p>
        {hasVoice && (
          <label className="row">
            <input type="checkbox" checked={muted} onChange={(e) => setMuted(e.target.checked)} />
            Без реплик и диктора
          </label>
        )}
        {unavailable && (
          <div className="warning">
            Нет полного комплекта Silero и Rhubarb. Выберите «Без реплик и диктора». Текст останется в
            проекте.
          </div>
        )}
        {!check.valid && <div className="warning">{naturalError(check.error || '')}</div>}
        <div className="renderControls">
          <button className="standard" onClick={() => submit('audio')}>
            Свести звук
          </button>
          <button className="standard" onClick={() => submit('build')}>
            Собрать .blend
          </button>
          <button className="standard" onClick={() => submit('preview')}>
            Кадр {frame}
          </button>
          <button className="standard" onClick={() => submit('board')}>
            Раскадровка
          </button>
        </div>
        <button className="primary full" onClick={() => submit('render')}>
          <Clapperboard />В очередь рендера
        </button>
        {dirty && <p>Перед запуском изменения сохранятся в новой версии.</p>}
      </div>
      <div className="queue">
        <h4>Очередь и результаты · {jobs.length}</h4>
        {!jobs.length && <p>В очереди пока нет заданий. Studio выполняет их по одному.</p>}
        {[...jobs]
          .sort(
            (a, b) =>
              Number(['running', 'queued'].includes(b.state)) -
                Number(['running', 'queued'].includes(a.state)) ||
              (a.state === 'queued' && b.state === 'queued' ? a.created - b.created : b.created - a.created),
          )
          .map((j) => (
            <JobRow key={j.id} j={j} />
          ))}
      </div>
    </div>
  )
}
export function Dialogs() {
  const { modal, setModal } = useStudio()
  if (!modal) return null
  const titles: Record<string, string> = {
    notes: 'Режиссёрская правка',
    projects: 'Проекты',
    new: 'Новый проект',
    settings: 'Параметры проекта',
    history: 'История версий',
    render: 'Центр рендера',
    json: 'Редактор Story JSON',
  }
  return (
    <div
      className="veil"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) setModal(null)
      }}
    >
      <section className={'dialog ' + modal} role="dialog" aria-label={titles[modal]}>
        <div className="dialogHead">
          <b>{titles[modal]}</b>
          <button title="Закрыть" onClick={() => setModal(null)}>
            <X />
          </button>
        </div>
        <div className="dialogBody scroll">
          {modal === 'notes' ? (
            <Notes />
          ) : modal === 'projects' ? (
            <Projects />
          ) : modal === 'new' || modal === 'settings' ? (
            <Settings create={modal === 'new'} />
          ) : modal === 'history' ? (
            <History />
          ) : modal === 'json' ? (
            <JsonEditor />
          ) : (
            <Render />
          )}
        </div>
      </section>
    </div>
  )
}
