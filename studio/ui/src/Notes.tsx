import { useState } from 'react'
import { api, useStudio, label, Story } from './model'

const examples = [
  'Сделай движения быстрее на 20%', 'Добавь эмоциональную реакцию', 'Добавь испуг',
  'Подбери движения', 'Зафиксируй стопы', 'Удар выглядит слишком слабым', 'Обернись, испугайся и беги',
]

export function Notes() {
  const { story, scene, si, local, actor, replace, setModal, select } = useStudio()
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
      draft(await api('notes', 'POST', { story, scene: si + 1, frame: local, actor: who, text }))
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
      <textarea aria-label="Замечание" value={text} disabled={busy} maxLength={500}
        placeholder="Сделай бег быстрее на 15%" onChange={(e) => { clear(); write(e.target.value) }} />
      <small>Локальные команды · без отправки в сеть</small>
      <div className="noteExamples">
        {examples.map((value) => <button className="standard" key={value} disabled={busy}
          onClick={() => { clear(); write(value) }}>{value}</button>)}
      </div>
      {error && <div className="warning">{error}</div>}
      {result?.changes.map((change) => <p key={change}>{change}</p>)}
      <div className="row tools">
        <button className="standard" disabled={busy || !text.trim()} onClick={propose}>Проверить правку</button>
        <button className="primary" disabled={!result || busy} onClick={() => {
          if (!result) return
          replace(result.story)
          select('role', 0, who)
          setModal(null)
        }}>Применить к сцене</button>
      </div>
    </div>
  )
}
