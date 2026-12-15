import { useState } from 'react'
import { api, useStudio, label, Story } from './model'

const examples = [
  'Сделай движения быстрее на 20%', 'Добавь эмоциональную реакцию', 'Добавь испуг',
  'Подбери движения', 'Зафиксируй стопы', 'Удар выглядит слишком слабым', 'Обернись, испугайся и беги',
]

export function Notes() {
  const { story, scene, si, local, actor, replace, seek, setModal, select } = useStudio()
  const [script, mode] = useState(false)
  const [who, role] = useState(actor)
  const [text, write] = useState('')
  const [error, report] = useState('')
  const [busy, wait] = useState(false)
  const [result, draft] = useState<{ story: Story; changes: string[] }>()
  function clear() { report(''); draft(undefined) }
  async function propose() {
    clear()
    wait(true)
    try {
      draft(await api(script?'screenplay':'notes', 'POST', { story, scene: si + 1, frame: local, actor: who, text }))
    } catch (e: any) {
      report(e.message)
    } finally {
      wait(false)
    }
  }
  return (
    <div className="notePanel">
      <div className="row">
        <select aria-label="Роль для правки" value={who} disabled={busy}
          onChange={(e) => { clear(); role(e.target.value) }}>
          {Object.keys(scene.cast).map((id) => <option key={id} value={id}>{label(id)}</option>)}
        </select>
        <span>Сцена {si + 1} · кадр {local} из {scene.length}</span>
      </div>
      <label><input type="checkbox" checked={script} disabled={busy}
        onChange={e=>{clear(); write(''); mode(e.target.checked)}}/> Сценарий · добавить сцену в конец</label>
      {script && <small>Начальные позиции из выбранной сцены. Укажите ID роли или используйте «герой». Проверьте путь и кадрирование.</small>}
      <textarea aria-label={script?'Текст сцены':'Замечание'} value={text} disabled={busy} maxLength={script?4000:500}
        placeholder={script?"На складе. Герой идёт и машет рукой.":"Сделай бег быстрее на 15%"} onChange={(e) => { clear(); write(e.target.value) }} />
      <small>Локальные команды · без отправки в сеть</small>
      <div className="noteExamples">
        {(script?['В лесу. Герой машет рукой и пугается.', 'На складе. Герой идёт влево, затем замирает.',
          'В переулке. Герой бежит вправо, оборачивается и вздрагивает.']:examples).map((value) => <button className="standard" key={value} disabled={busy}
          onClick={() => { clear(); write(value) }}>{value}</button>)}
      </div>
      {error && <div className="warning">{error}</div>}
      {result?.changes.map((change) => <p key={change}>{change}</p>)}
      <div className="row tools">
        <button className="standard" disabled={busy || !text.trim()} onClick={propose}>{script?'Разобрать сценарий':'Проверить правку'}</button>
        <button className="primary" disabled={!result || busy} onClick={() => {
          if (!result) return
          replace(result.story)
          if (script) seek(story.scenes.reduce((n,s)=>n+s.length,1))
          select('role', 0, who)
          setModal(null)
        }}>{script?'Добавить сцену':'Применить к сцене'}</button>
      </div>
    </div>
  )
}
