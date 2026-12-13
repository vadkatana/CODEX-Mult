"""Query the installed build without loading any external animations or installing add-ons."""
import bpy
for panel,action in [('import_anim','bvh'),('import_scene','fbx'),('wm','fbx_import')]:
 op=getattr(getattr(bpy.ops,panel),action)
 try:print(panel,action,list(op.get_rna_type().properties.keys()))
 except Exception as error:print(panel,action,str(error))
