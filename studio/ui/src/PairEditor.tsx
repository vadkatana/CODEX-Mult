import { useState, useEffect } from 'react'
import { api, Data, saveText } from './model'

const phases: Record<string,string> = {approach:'Подход', hold:'Удержание', release:'Возврат'}

function HandReview({frames}: {frames:Data[]}) {
  const [index, seek] = useState(0)
  const frame = frames[index] || frames[0]
  const supportIssue = (f:Data)=>Object.values<Data>(f.steps || {}).some(
    s=>s.drift_mm > 1 || s.sole_slip_mm == null || s.sole_slip_mm > 1)
  const issues = frames.flatMap((f,i)=>supportIssue(f) || f.overlap || f.axial_mm < 0 ||
    f.surface_mm == null || (f.phase==='hold' && f.surface_mm > 5) ? [i] : [])
  const next = issues.find(i=>i>index) ?? issues[0]
  return <div className="handReview">
    <strong>Последняя проба · {frames.length} замеров</strong>
    <div>{Object.entries(frame.hands).map(([k,v])=>k+' '+v).join(' ↔ ')}</div>
    <div>{phases[frame.phase]} · кадр {frame.frame}</div>
    <input type="range" aria-label="Замер контакта" min={0} max={frames.length-1}
      value={index} onChange={e=>seek(+e.target.value)}/>
    <div className={issues.includes(index)?'warning':''}>
      {frame.surface_mm == null ? 'Сетка не определена' : frame.overlap ? 'Пересечение сеток' :
        'Оценка зазора · '+frame.surface_mm.toFixed(1)+' мм'}
      {frame.axial_mm < 0 && <div>Кисти поменялись местами</div>}
    </div>
    {frame.phase==='hold' && <div>Промах IK · {frame.target_mm.toFixed(2)} мм</div>}
    {Object.entries<Data>(frame.steps || {}).map(([name,s])=>
      <div key={name}>
        <strong>{name} · {s.foot}</strong>
        <div>Шаг {s.travel_mm.toFixed(1)} мм · подъём {s.lift_mm.toFixed(1)} мм</div>
        <div>Скольжение опоры · {s.sole_slip_mm == null ? 'нет сетки' : s.sole_slip_mm.toFixed(3)+' мм'}</div>
        <div>Дрейф лодыжки · {s.drift_mm.toFixed(2)} мм</div>
      </div>)}
    {issues.length > 0 && <button onClick={()=>seek(next)}>К замечанию · {issues.length}</button>}
    <small>Кадры всей сцены. Проверьте пересечения и просветы свыше 5 мм при удержании.</small>
  </div>
}

export function PairEditor({path,revision,row,roles,refresh,locked,probe}:{
  locked:boolean; probe:()=>void
  path:string; revision:string; row:Data; roles:Data[]; refresh:()=>Promise<void>
}) {
  const [bank, loaded] = useState<Data[]>([])
  const [beats, update] = useState<Data[]>(row.beats || [])
  const [auto, direct] = useState(false)
  const [plan, setPlan] = useState({text:row.action_ru || '',tempo:1,intensity:.78,pause:12,reverse:false})
  function revise(change:Data) { show(undefined); setPlan({...plan,...change}) }
  const [facing, stage] = useState(false)
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [preview, show] = useState<Data>()
  useEffect(()=>{
    api('motions').then(x=>loaded(x.items)).catch(e=>fail(e.message))
  },[])
  const dirty = facing || JSON.stringify(beats)!==JSON.stringify(row.beats || [])
  function edit(list:Data[]) { show(undefined); update(list); if(!list.length) stage(false) }
  function choices(kind:string) { return bank.filter(x=>x.metadata.category===kind) }
  function track(actor:string, item?:Data) {
    const peak = item?.quality?.accents.find((p:Data)=>p.joint.startsWith('hand.'))
    return {actor,key:item?.key||'',sample:peak?.sample||Math.round((item?.seconds||0)*15),side:peak?.joint.slice(-1)||'R'}
  }
  async function check(save=false) {
    fail(''); wait(true)
    try {
      const result = await api(path+'/beats','POST',{revision,shot:row.id,save,
        beats:auto?[]:beats,facing:!auto&&facing,cinematic:auto?plan:undefined})
      if(save) await refresh()
      else show(result)
    } catch(e:any) { fail(e.message) } finally { wait(false) }
  }
  return <details className="pair">
    <summary>Парные движения · {beats.length}</summary>
    <small>Локальные кадры от 1 до {row.last-row.first+1}. Выберите опорные отсчёты записей с нуля.</small>
    <fieldset disabled={busy || locked}>
      {row.duet && <label><input type="checkbox" checked={auto}
        onChange={e=>{show(undefined); direct(e.target.checked)}}/>Сценарий дуэта</label>}
      {auto ? <>
        <small>Новая ревизия заменит постановку, декорации и звук. Исходный пакет сохранится.</small>
        <textarea aria-label="Сценарий дуэта" maxLength={4000} value={plan.text}
          onChange={e=>revise({text:e.target.value})}/>
        <small>Роли {roles.map(a=>a.id).join(' и ')}. После «атакует» укажите, кто блокирует или уклоняется.
          Пауза задаётся словом «пауза». Для падения предмета напишите «фонарь падает».</small>
        {([['tempo','Темп',.6,1.6,.05],['intensity','Интенсивность',0,1,.01],
          ['pause','Пауза в кадрах',0,60,1]] as const).map(([key,title,min,max,step])=>
          <label key={key}>{title} · {plan[key]}<input aria-label={title} type="range"
            min={min} max={max} step={step} value={plan[key]}
            onChange={e=>revise({[key]:Number(e.target.value)})}/></label>)}
        <label><input type="checkbox" checked={plan.reverse} onChange={e=>revise({reverse:e.target.checked})}/>
          Поменять стороны</label>
      </> : <>
      {row.hasContacts && !dirty && <>
        <button onClick={probe}>Проверить кисти без рендера</button>
        {row.handReport?.length>0 && <HandReview frames={row.handReport}/>}
      </>}
      {dirty && <small>Для замера сохраните связку в новой ревизии.</small>}
      {beats.map((b,i)=>{
        const patch = (p:Data)=>edit(beats.map((old,j)=>j===i?{...old,...p}:old))
        return <section key={i}>
          <select aria-label="Ответ" value={b.kind} onChange={e=>patch({kind:e.target.value,
            lead:{...b.lead,foot:undefined,step_mm:undefined},
            reply:track(b.reply.actor,choices(e.target.value)[0]),sound:e.target.value==='block'?'cloth':undefined,
            point:undefined,intensity:undefined,spacing_mm:undefined,arc_mm:undefined})}>
            <option value="block">Блок кистями</option><option value="dodge">Уклонение</option><option value="react">Реакция</option>
          </select>
          {['lead','reply'].map(k=>{
            const t=b[k]
            const clips=choices(k==='lead'?'strike':b.kind)
            const change=(x:Data)=>patch({[k]:{...t,...x}})
            return <div key={k}>
              <strong>{k==='lead'?'Ведущий':'Партнёр'}</strong>
              <select aria-label={'Роль '+k} value={t.actor} onChange={e=>change({actor:e.target.value})}>
                {roles.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}
              </select>
              <select aria-label={'Запись '+k} value={t.key} onChange={e=>patch({[k]:track(t.actor,clips.find(v=>v.key===e.target.value))})}>
                {!clips.some(c=>c.key===t.key) && <option value={t.key}>Требуется клип</option>}
                {clips.map(c=><option key={c.key} value={c.key}>{c.metadata.name}</option>)}
              </select>
              <label>Отсчёт<input type="number" value={t.sample} onChange={e=>change({sample:+e.target.value})}/>
                <select aria-label={'Сторона '+k} value={t.side} onChange={e=>change({side:e.target.value})}>
                  <option>L</option><option>R</option>
                </select></label>
              {b.kind==='block' && <>
                <label>Шаг, мм<input type="number" min="-180" max="180" value={t.step_mm??0}
                  aria-label={k==='lead'?'Шаг ведущего':'Шаг партнёра'}
                  onChange={e=>change({step_mm:+e.target.value})}/></label>
                <label>Стопа<select aria-label={k==='lead'?'Стопа ведущего':'Стопа партнёра'}
                  value={t.foot??t.side} onChange={e=>change({foot:e.target.value})}>
                  <option value="L">Левая</option><option value="R">Правая</option>
                </select></label>
              </>}
            </div>
          })}
          {b.kind==='block' && <small>Шаг от −180 до 180 мм. Минус — назад. Для шага задайте от 12 кадров на подготовку и возврат.</small>}
          {Object.entries({prepare:'Подготовка',at:'Акцент',hold:'Удержание',release:'Возврат'}).map(([k,title])=>
            <label key={k}>{title}<input type="number" value={b[k]??({prepare:10,hold:2,release:12} as Data)[k]}
              onChange={e=>patch({[k]:+e.target.value})}/></label>)}
          {b.kind==='block' && <>
            <label>Цели IK, мм<input type="number" min="0" max="300" value={b.spacing_mm??111}
              onChange={e=>patch({spacing_mm:+e.target.value})}/></label>
            <label>Прогиб, мм<input type="number" min="0" max="200" value={b.arc_mm??65}
              onChange={e=>patch({arc_mm:+e.target.value})}/></label>
            <small>При пересечении увеличьте расстояние между целями. При просвете уменьшите.</small>
          </>}
          <button onClick={()=>edit(beats.filter((_,j)=>i!==j))}>Убрать движение</button>
        </section>
      })}
      <button disabled={roles.length<2} onClick={()=>edit([...beats,{at:16+beats.length*30,kind:'block',sound:'cloth',
        lead:track(roles[0].id,choices('strike').find(x=>x.metadata.take==='135_09')||choices('strike')[0]),
        reply:track(roles[1].id,choices('block').find(x=>x.metadata.take==='144_07')||choices('block')[0])}])}>Добавить пару</button>
      {beats.length>0 && <label><input type="checkbox" checked={facing} onChange={e=>{show(undefined); stage(e.target.checked)}}/>
        Развернуть первую пару · 94 см. Влияет на последующие планы</label>}
      </>}
      <button onClick={()=>check()}>{auto?'Построить карту':'Проверить связку'}</button>
      {preview && <>
        {auto && <ol>{preview.direction.shots[row.id].cuts.map((c:Data)=>
          <li key={c.at}>{c.at}–{c.end} · {c.reason} · {c.lens} мм</li>)}</ol>}
        <small>Контактов · {preview.contacts.length}. После сохранения откройте «Парные движения» для замера.</small>
        <button onClick={()=>saveText(path.split('/')[1]+'.json',JSON.stringify(preview.direction,null,2))}>Скачать постановку</button>
        <button onClick={()=>check(true)}>Открыть новую ревизию</button>
      </>}
    </fieldset>
    {error && <div className="warning">{error}</div>}
  </details>
}
