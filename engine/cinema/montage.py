"""Frame-accurate picture edits. Speech stays on the project clock."""
def arrange(sc,shots):
 out=[]
 for sh in shots:
  r=dict(sh);cut=r.setdefault('cut',sc.get('transition','cut') if not out else 'cut')
  n=r.get('frames',6)
  # J/L split edits: move the picture boundary relative to the sound cue.
  if cut=='j_cut':r['at']+=n
  if cut=='l_cut':r['at']-=n
  if cut=='action':
   moves=[a for a in sc.get('actions',[]) if a['do'] not in ('idle','look','talk')]
   if moves:
    a=min(moves,key=lambda a:abs(r['at']-a['at']))
    if abs(r['at']-a['at'])<=n:r['at']=a['at']+min(n//2,(a['end']-a['at'])//3)
  if cut in ('match','jump') and out:
   for key in ('angle','place'):
    if key in out[-1]:r.setdefault(key,out[-1][key])
   if cut=='jump':r.setdefault('span',out[-1].get('span',6.6)*.68)
  if cut=='whip':r['whip_in']=n
  if cut=='whip' and out:out[-1]['whip_out']=n
  out.append(r)
 return out
def video(d):
 # A short dissolve uses a held outgoing image as its handle. Preserve length.
 filters=[];offset=0
 for sc in d['scenes']:
  for i,s in enumerate(sc['cameras']):
   f=offset+s['at']-1;n=s.get('frames',6);kind=s['cut']
   end=offset+(sc['cameras'][i+1]['at']-1 if i+1<len(sc['cameras']) else sc['length'])
   if kind in ('fade_in','dip'):filters.append(f'fade=t=in:s={f}:n={n}')
   if kind=='fade_out' or (kind=='dip' and f):
    stop=end if kind=='fade_out' else f
    filters.append(f'fade=t=out:s={max(0,stop-n)}:n={n}')
   if kind=='dissolve' and f:
    # loop last image n times in an independent branch, select it only during blend.
    filters.append(f"split[main{f}][hold{f}];[hold{f}]loop=loop={n}:size=1:start={f-1}[h{f}];[main{f}][h{f}]blend=all_expr='if(between(N,{f+1},{f+n}),A*(N-{f})/{n}+B*(1-(N-{f})/{n}),A)':shortest=1")
  offset+=sc['length']
 return ['-vf',','.join(filters)] if filters else []

