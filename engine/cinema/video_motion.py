"""One performer, fixed camera. Backends supply 33 landmarks in MediaPipe order at 30 Hz."""
from typing import Protocol
import numpy as np
from . import motion_bank as bank
from .motion_quality import screen


class Detector(Protocol):
    def detect(self, rgb: np.ndarray) -> tuple | None:
        """Return (world XYZ, square-image XY, visibility), or None for a lost frame."""


def smooth(a, passes=1):
    for _ in range(passes):
        extended = np.pad(a, [(2,2)] + [(0,0)]*(a.ndim-1), mode="edge")
        a = sum(w*extended[i:i+len(a)] for i,w in enumerate((1,4,6,4,1)))/16
    return a


def repair(values, valid, confidence, names):
    result = values.copy()
    spans = []
    for j in range(values.shape[1]):
        good = np.flatnonzero(valid[:,j])
        if len(good)<len(values)*.55:
            raise ValueError(f"Сустав {names[j]} слишком долго скрыт. Выберите другой отрывок")
        missing = np.flatnonzero(~valid[:,j])
        for a,b in np.flatnonzero(np.diff(np.r_[False,~valid[:,j],False])).reshape(-1,2):
            # Distinguish a missing track from a weak trace under partial occlusion.
            hard = confidence[a:b,j] < .12
            gaps = np.flatnonzero(np.diff(np.r_[False,hard,False])).reshape(-1,2)
            if b-a>12 or any(y-x>9 for x,y in gaps):
                raise ValueError(f"Перекрытие сустава {names[j]}, кадры {a+1}–{b}. Нужна другая съёмка")
            spans.append([int(j),int(a+1),int(b)])
        for k in range(values.shape[-1]):
            result[missing,j,k] = np.interp(missing,good,values[good,j,k])
    return result, spans


def unit(v):
    size = np.linalg.norm(v)
    if size < 1e-7:
        raise ValueError("Неоднозначная ориентация. Проверьте суставы")
    return v/size


def basis(right, up):
    z = unit(up)
    y = unit(np.cross(z,right))
    return np.column_stack((np.cross(y,z),y,z))


def quat(m):
    # Largest eigenvector remains well-conditioned at a half turn. WXYZ order.
    skew = [m[2,1]-m[1,2],m[0,2]-m[2,0],m[1,0]-m[0,1]]
    k = np.empty((4,4))
    k[0,0] = m.trace()
    k[0,1:] = k[1:,0] = skew
    k[1:,1:] = m+m.T-np.eye(3)*m.trace()
    return np.linalg.eigh(k)[1][:,-1]


def swing(a,b):
    a,b = unit(a),unit(b)
    v = np.cross(a,b)
    c = a@b
    if c < -.99999:
        axis = unit(np.cross(a,np.eye(3)[np.argmin(abs(a))]))
        return 2*np.outer(axis,axis)-np.eye(3)
    x,y,z = v
    cross = np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return np.eye(3)+cross+cross@cross/(1+c)


def rotations(pose, lateral=None):
    p = pose.__getitem__
    x,z = np.array([1.,0.,0.]),np.array([0.,0.,1.])
    hip = basis(p("thigh.L")-p("thigh.R"),z)
    chest = basis(p("upper_arm.L")-p("upper_arm.R"),p("neck")-p("hips"))
    world = dict(hips=hip,spine=chest,chest=chest,neck=chest,head=chest)
    world["head"] = swing(chest@z,p("head")-p("neck")) @ chest
    if lateral is not None and np.linalg.norm(lateral)>.035:
        world["head"] = basis(lateral,p("head")-p("neck"))
    for side,d in ((".L",1),(".R",-1)):
        world["clavicle"+side] = chest
        for a,b,axis in (("upper_arm","forearm",d*x),("forearm","hand",d*x),
                         ("thigh","shin",-z),("shin","foot",-z)):
            name = a+side
            parent = world[bank.PARENTS[name]]
            world[name] = swing(parent@axis,p(b+side)-p(name)) @ parent
        world["hand"+side] = world["forearm"+side]
        world["foot"+side] = hip
    return [quat(world[parent].T@world[name] if parent else world[name])
            for name,parent in bank.PARENTS.items()]


def reconstruct(frames, depth=0., passes=1):
    if not 10<=len(frames)<=900 or not -5<=depth<=5 or passes not in (0,1,2,3):
        raise ValueError("Проверьте длину отрывка, глубину и фильтр")
    joints = [0,11,12,13,14,15,16,23,24,25,26,27,28]
    obs = np.zeros((len(frames),33,6))
    for f,row in enumerate(frames):
        if row is not None:
            xyz,uv,confidence = row
            obs[f,:,:3],obs[f,:,3:5],obs[f,:,5] = xyz,uv,confidence
    if not np.isfinite(obs).all():
        raise ValueError("Некорректные координаты")
    valid = obs[:,:,5] >= .38
    values, spans = repair(obs[:,joints,:5],valid[:,joints],obs[:,joints,5],joints)
    obs[:,joints,:5] = smooth(values,passes)
    xyz = obs[:,:,[0,2,1]] * [1,1,-1]
    uv = obs[:,:,3:5]
    def lengths(p):
        return np.median([np.linalg.norm(p[:,23+i]-p[:,25+i],axis=1)
                          + np.linalg.norm(p[:,25+i]-p[:,27+i],axis=1) for i in (0,1)])
    length, screen_leg = lengths(xyz), lengths(uv)
    if min(length,screen_leg)<.04:
        raise ValueError("В кадре не видны ноги в полный рост")
    center = uv[:,23:25].mean(axis=1)
    xy = (center-center[0])/screen_leg
    root = np.column_stack((xy[:,0],np.linspace(0,depth,len(frames)),-xy[:,1]))
    hip = xyz[:,23:25].mean(axis=1)
    pts = (xyz-hip[:,None])/length + root[:,None]
    shoulder = pts[:,11:13].mean(axis=1)
    # The nose is forward of the neck. Aiming the skull at it biases every pose down.
    ears = smooth(pts[:,7:9],passes+1)
    lateral = ears[:,0]-ears[:,1]
    head = ears.mean(axis=1)
    trusted = (valid[:,7] & valid[:,8] & (np.linalg.norm(lateral,axis=1)>.035)
               & (np.linalg.norm(head-shoulder,axis=1)>.06))
    lateral[~trusted] = 0
    head[~trusted] = shoulder[~trusted]+.32*(shoulder-root)[~trusted]
    data = dict(hips=root,spine=.6*root+.4*shoulder,chest=.22*root+.78*shoulder,
                neck=shoulder,head=head)
    for i,side in enumerate((".L",".R")):
        data["clavicle"+side] = .7*shoulder+.3*pts[:,11+i]
        for j,key in zip((11,13,15,23,25,27),("upper_arm","forearm","hand","thigh","shin","foot")):
            data[key+side] = pts[:,j+i]
    preview = np.stack([data[k] for k in bank.PARENTS],axis=1)
    velocity = np.max(abs(np.diff(preview[:,:,1],axis=0)),axis=1)
    sideways = abs(pts[:,11,0]-pts[:,12,0]) < .12
    issues = [int(i+1) for i in np.flatnonzero(sideways | ~trusted | np.r_[False,velocity>.16])]
    return dict(preview=preview.reshape(len(frames),-1).round(6).tolist(),
                lateral=lateral.round(6).tolist(),missing=[[joints[j],a,b] for j,a,b in spans],depth_review=issues,
                detected=sum(row is not None for row in frames),depth=depth,passes=passes)


def build(draft, changes, category, name):
    """Manual joint corrections in normalized scene space over a compact smooth window."""
    if category not in ("gesture","emotion","daily","talk","interact","dodge","stance","react"):
        raise ValueError("Для захвата по видео требуется нециклическое движение")
    points = np.array(draft["preview"]).reshape(-1,len(bank.PARENTS),3)
    if len(changes)>128:
        raise ValueError("Слишком много исправлений")
    for fix in changes:
        joint,frame,radius = fix["joint"],fix["frame"],fix["radius"]
        shift = np.asarray(fix["shift"],dtype=float)
        if (joint not in bank.PARENTS or joint.startswith(("clavicle","chest","spine")) or type(frame)!=int or not 1<=frame<=len(points)
            or type(radius)!=int or not 0<=radius<=60 or shift.shape!=(3,)
            or not np.isfinite(shift).all() or abs(shift).max()>2):
            raise ValueError("Проверьте кадр и смещение")
        u = np.maximum(0,1-abs(np.arange(len(points))+1-frame)/(radius+1))
        delta = (u*u*(3-2*u))[:,None]*shift
        if joint=="hips":
            points += delta[:,None]
        else:
            points[:,list(bank.PARENTS).index(joint)] += delta
    rows = []
    prior = None
    for pose,axis in zip(points,draft.get("lateral",[None]*len(points))):
        qs = np.asarray(rotations(dict(zip(bank.PARENTS,pose)),axis))
        if prior is not None:
            qs[(prior*qs).sum(axis=1)<0] *= -1
        rows.append(np.r_[pose[0]-points[0,0],qs.ravel()].round(6).tolist())
        prior = qs
    clip = dict(knots=rows, seconds=(len(rows)-1)/30,
                stride=float(np.linalg.norm(points[-1,0,:2]-points[0,0,:2])))
    meta = dict(name=name, category=category,source="local video",sha256=draft["sha256"],
                start=1,end=len(rows),reference=1,fps=30,license="original",
                rights="User-confirmed original video. Verify capture model terms before release.",
                commercial=True,backend=draft["backend"])
    preview = points.reshape(len(rows),-1).round(6).tolist()
    qa = screen(clip,preview,bank.PARENTS,meta)
    meta["contacts"] = qa.pop("contacts")
    qa.update(review=True,missing=draft["missing"],depth_review=draft["depth_review"],
              depth=draft["depth"],passes=draft["passes"],changes=changes)
    record = dict(schema=1,metadata=meta,clip=clip,root="relative",bones=list(bank.PARENTS),
                  preview=preview,quality=qa)
    bank.check(record)
    return record
