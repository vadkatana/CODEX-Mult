# Record errors in armature space, independent of shot or focal length.
errors=[[] for i in actors]
for f in range(1,241):
 plans,result=cast(f)
 for i,(_,m) in enumerate(result):
  err=max(m['error.L'],m['error.R'])
  if err>.015:errors[i].append((f,round(err,3)))
 if f in (92,180):
  i=int(f==92)
  print('Contact',f,(result[i][1]['hand.L' if i else 'hand.R']-result[1-i][1]['face']).length)
for i,e in enumerate(errors):print(actors[i].name,e)

