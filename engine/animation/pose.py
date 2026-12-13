P=rig.pose.bones
def aim(k,direction):
 p=P[k];b.context.view_layer.update()
 old=p.matrix.copy()
 rot=old.to_3x3().col[1].rotation_difference(Vector(direction).normalized())
 p.matrix=Matrix.Translation(old.translation)@rot.to_matrix().to_4x4()@old.to_3x3().to_4x4()
 b.context.view_layer.update()
def pose(kind):
 for p in P:p.matrix_basis=Matrix.Identity(4)
 b.context.view_layer.update()
 if kind=='cross':
  for d,l in [(1,'.L'),(-1,'.R')]:
   aim('clavicle'+l,(d*.455,-.24,-.095))
   aim('upper_arm'+l,(-d*.18,-.42,-.65 if d>0 else -.95))
   aim('forearm'+l,(-d*.66,-.14,.386 if d>0 else -.015))
   aim('hand'+l,(-d*.32,.094,.076))
 if kind=='action':
  aim('spine',(.12,-.28,1))
  aim('head',(-.18,-.21,1))
  aim('upper_arm.L',(.56,.59,-.57));aim('forearm.L',(.42,-.49,-.52))
  aim('upper_arm.R',(-.55,-.62,-.51));aim('forearm.R',(.21,-.51,.49))
  aim('thigh.R',(-.52,-.65,-.88));aim('shin.R',(-.14,.41,-1))
  aim('thigh.L',(.52,.38,-1));aim('shin.L',(.52,.9,-.6))
  aim('foot.R',(-.18,-.9,-.42))
  P['hips'].location.y=-.342


