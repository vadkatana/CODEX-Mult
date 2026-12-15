import { useState, useEffect } from 'react'
import { api, Data, saveText } from './model'

export function PairEditor({path,revision,row,roles,refresh}:{
  path:string; revision:string; row:Data; roles:Data[]; refresh:()=>Promise<void>
}) {
  const [bank, loaded] = useState<Data[]>([])
  const [beats, update] = useState<Data[]>(row.beats || [])
  const [facing, stage] = useState(false)
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [preview, show] = useState<Data>()
  useEffect(()=>{
    api('motions').then(x=>loaded(x.items)).catch(e=>fail(e.message))
  },[])
  function edit(list:Data[]) { show(undefined); update(list) }
  function choices(kind:string) { return bank.filter(x=>x.metadata.category===kind) }
  function track(actor:string, item?:Data) {
    const peak = item?.quality?.accents.find((p:Data)=>p.joint.startsWith('hand.'))
    return {actor,key:item?.key||'',sample:peak?.sample||Math.round((item?.seconds||0)*15),side:peak?.joint.slice(-1)||'R'}
  }
  async function check(save=false) {
    fail(''); wait(true)
    try {
      const result = await api(path+'/beats','POST',{revision,shot:row.id,beats,facing,save})
      if(save) await refresh()
      else show(result)
    } catch(e:any) { fail(e.message) } finally { wait(false) }
  }
  return <details className="pair">
    <summary>Парные движения · {beats.length}</summary>
    <small>Локальные кадры от 1 до {row.last-row.first+1}. Выберите опорные отсчёты записей с нуля.</small>
    <fieldset disabled={busy}>
      {beats.map((b,i)=>{
        const patch = (p:Data)=>edit(beats.map((old,j)=>j===i?{...old,...p}:old))
        return <section key={i}>
          <select aria-label="Ответ" value={b.kind} onChange={e=>patch({kind:e.target.value,
            reply:track(b.reply.actor,choices(e.target.value)[0]),sound:e.target.value==='block'?'cloth':undefined,
            point:undefined,intensity:undefined})}>
            <option value="block">Блок кистями</option><option value="dodge">Уклонение</option><option value="react">Реакция</option>
          </select>
          {['lead','reply'].map(k=>{
            const t=b[k]
            const clips=choices(k==='lead'?'strike':b.kind)
            const change=(x:Data)=>patch({[k]:{...t,...x}})
            return <div key={k}>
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
            </div>
          })}
          {Object.entries({prepare:'Подготовка',at:'Акцент',hold:'Удержание',release:'Возврат'}).map(([k,title])=>
            <label key={k}>{title}<input type="number" value={b[k]??({prepare:10,hold:2,release:12} as Data)[k]}
              onChange={e=>patch({[k]:+e.target.value})}/></label>)}
          <button onClick={()=>edit(beats.filter((_,j)=>i!==j))}>Убрать движение</button>
        </section>
      })}
      <button disabled={roles.length<2} onClick={()=>edit([...beats,{at:16+beats.length*30,kind:'block',sound:'cloth',
        lead:track(roles[0].id,choices('strike').find(x=>x.metadata.take==='135_09')||choices('strike')[0]),
        reply:track(roles[1].id,choices('block').find(x=>x.metadata.take==='144_07')||choices('block')[0])}])}>Добавить пару</button>
      {beats.length>0 && <label><input type="checkbox" checked={facing} onChange={e=>{show(undefined); stage(e.target.checked)}}/>
        Развернуть первую пару · 94 см. Влияет на последующие планы</label>}
      <button onClick={()=>check()}>Проверить связку</button>
      {preview && <>
        <small>Контактов · {preview.contacts.length}. Для проверки IK соберите сцену в новой ревизии.</small>
        <button onClick={()=>saveText(path.split('/')[1]+'.json',JSON.stringify(preview.direction,null,2))}>Скачать постановку</button>
        <button onClick={()=>check(true)}>Открыть новую ревизию</button>
      </>}
    </fieldset>
    {error && <div className="warning">{error}</div>}
  </details>
}
