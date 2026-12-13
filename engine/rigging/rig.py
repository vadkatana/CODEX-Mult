data=b.data.armatures.new('Hero')
rig=b.data.objects.new('Hero',data);s.collection.objects.link(rig)
b.context.view_layer.objects.active=rig;rig.select_set(True)
b.ops.object.mode_set(mode='EDIT')
for k,(a,c,parent) in bones.items():
 u=data.edit_bones.new(k);u.head=a;u.tail=c
 if parent:u.parent=data.edit_bones[parent]
b.ops.object.mode_set(mode='OBJECT')
data.display_type='STICK'
for o in parts:o.modifiers['Pose'].object=rig

for o in parts:o.parent=rig
