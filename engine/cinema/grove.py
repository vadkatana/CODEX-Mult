"""Deterministic forest stage. Shared crown meshes and batched ground cover."""
import random
from math import sin, cos, pi
from geometry import b, box, emit, geo, rod


def make():
    rng = random.Random(671)
    rand = rng.uniform
    box("Sky", (0,49,12),(160,.2,88),"ffdfa1")
    box("Glade", (0,0,-.11),(120,120,.2),"365448")
    for j,color in enumerate(("e9b18a","a78a89","766c7f","465474")):
        y = 44-5*j
        verts = []
        for i in range(-48,49):
            x = i*1.6
            h = 16-2.9*j+2.6*sin(i*.27+j)+1.4*cos(i*.54)+rand(-.85,.85)
            verts.extend([(x,y,0),(x,y,h)])
        geo("Ridge",verts,[(i,i+2,i+3,i+1) for i in range(0,len(verts)-2,2)],color)

    def blob(colors):
        verts,faces = [],[]
        for j,(radius,z) in enumerate(((.21,-.8),(.95,-.35),(1,.18),(.77,.6),(.2,.8))):
            for i in range(9):
                a = 2*pi*(i+.33*(j%2))/9
                r = radius*rand(.82,1.15)
                verts.append((cos(a)*r,sin(a)*r,z+rand(-.1,.1)))
                if j:
                    p,q = 9*j+i,9*j+(i+1)%9
                    faces.extend([(p-9,q-9,q),(p-9,q,p)])
        faces.extend([tuple(reversed(range(9))),tuple(range(36,45))])
        obj = geo("Foliage",verts,faces,colors[0])
        for h in colors[1:]:
            obj.data.materials.append(emit(h))
        for poly in obj.data.polygons:
            n = poly.normal
            value = n.z*.48+n.x*.31+n.y*.18+rand(-.12,.12)
            poly.material_index = sum(value>t for t in (-.22,.19,.41))
        return obj

    trees = [blob(colors) for colors in [
        ("28394e","305158","51725b","9b9d5c"),("413447","8c5045","c77742","f6ac58"),
        ("344459","446056","77894e","c4ae5e"),("27334d","404664","75677a","b57b69")]]
    stone = blob(("23293f","3a4055","545265","876764"))

    def copy(obj,point,size):
        part = obj.copy()
        b.context.scene.collection.objects.link(part)
        part.location,part.scale = point,size
        part.rotation_euler.z = rand(-.3,.3)

    for depth,count in ((23,18),(14,13),(8,9)):
        for i in range(count):
            x,y = (i-count/2)*3.9+rand(-1,1),depth+rand(-1.5,1.5)
            if abs(x-1)<3.8 and depth<=14:
                continue
            h,lean = rand(7,14),rand(-1,1)
            bark = "30334a" if depth<16 else "535674"
            rod("Trunk",(x,y,0),(x+lean,y,h),.37,bark,8,.09)
            crown = trees[3] if depth>16 else rng.choice(trees[:3])
            for side in (-1,1):
                end = x+lean+side*rand(1.3,2.4),y+rand(-1,1),h*rand(.72,1.12)
                rod("Bough",(x+lean*.4,y,h*.41),end,.17,bark,6,.055)
                copy(crown,end,(rand(2,3.8),2.6,rand(1.7,3.2)))
                copy(crown,(end[0]+side*.9,end[1]-.65,end[2]-.9),(1.6,1.2,.9))
            copy(crown,(x+lean,y,h+1),(2.6,2.8,2.5))

    verts = []
    for i in range(-18,20):
        x = i*1.6
        verts.extend([(x,y+rand(-.24,.24),0) for y in (-2.8,3.45)])
    geo("Path",verts,[(i,i+2,i+3,i+1) for i in range(0,len(verts)-2,2)],"96664f")
    for j,color in enumerate(("503d44","b98557","d79859","e9b96a")):
        verts = []
        for i in range(115):
            x,y = rand(-20,20),rand(-2.8,3.3)
            r = rand(.035,.35)*(1.6 if j==1 else 1)
            z = .004+j*.003
            verts.extend([(x-r,y,z),(x+r,y+.12*r,z),(x+.6*r,y+.4*r,z),(x-.8*r,y+.25*r,z)])
        geo("Leaves",verts,[tuple(range(i,i+4)) for i in range(0,len(verts),4)],color)
    for i in range(68):
        x,y = rand(-22,22),rand(4.5,12)
        r = rand(.3,1.8)
        copy(stone if i%4==0 else rng.choice(trees[:3]),(x,y,.25*r),(1.6*r,r,.84*r))
    for color in ("2a4045","5b7448","8c9146","dfac58"):
        grass = []
        for i in range(280):
            x,y = rand(-20,20),rand(3.55,7.8)
            h = rand(.11,.87)
            for k in (-1,0,1):
                grass.extend([(x-.075,y,0),(x+.075,y,0),(x+h*k*.55,y+.06,h*rand(.64,1))])
        geo("Blades",grass,[(i,i+1,i+2) for i in range(0,len(grass),3)],color)
    for prototype in trees+[stone]:
        b.data.objects.remove(prototype,do_unlink=True)
