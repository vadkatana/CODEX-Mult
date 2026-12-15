"""Numerical screening for non-looping takes at the bank's nominal 30 samples/s."""
import hashlib
import numpy as np


def screen(clip, preview, parents, metadata):
    pts = np.asarray(preview, dtype=float).reshape(len(preview), len(parents), 3)
    roots = np.asarray(clip["knots"])[:, :3]
    if len(pts) < 10 or not np.isfinite(pts).all():
        raise ValueError("Missing or short capture")
    relative = pts - pts[:, :1]
    # Compare local poses independently of file, labels and initial translation.
    signature = np.rint(relative * 500).astype("<i4")
    digest = hashlib.sha256(signature.tobytes()).hexdigest()
    changes = np.linalg.norm(np.diff(pts,axis=0),axis=-1)
    peak = float(changes.max())
    if peak > 1.05 or np.linalg.norm(np.ptp(relative, axis=0),axis=1).max() < .08:
        raise ValueError("Discontinuous or static motion")
    bones = list(parents)
    first, end = metadata["start"], metadata["end"]

    def frame(i):
        return first + round(int(i)*(end-first)/(len(pts)-1))

    contacts = []
    feet = [pts[:,bones.index("foot."+side)] for side in "LR"]
    floor = float(np.percentile(np.concatenate(feet)[:,2], 3))
    for side, foot in zip("LR", feet):
        planted = (foot[:,2] <= floor+.055) & (np.linalg.norm(np.gradient(foot,axis=0),axis=1)<.032)
        bounds = np.flatnonzero(np.diff(np.r_[False,planted,False])).reshape(-1,2)
        for a,b in bounds:
            if b-a >= 3:
                contacts.append(dict(joint="foot."+side, frame=frame(a), until=frame(b-1)))
    contacts.sort(key=lambda c:c["frame"])
    # These are candidates for the editor, never assertions of physical impact.
    accents = []
    for side in "LR":
        for end_bone, base in (("hand","clavicle"),("foot","thigh")):
            name = end_bone+"."+side
            reach = pts[:,bones.index(name)] - pts[:,bones.index(base+"."+side)]
            score = -reach[:,1]
            for i in np.argsort(-score):
                if i < 4 or i+4 >= len(pts) or score[i] < .42:
                    continue
                if score[i] < max(score[i-4:i+5]) or score[i]-min(score[i-4:i+1]) < .06:
                    continue
                if all(abs(a["sample"]-i)>7 or name!=a["joint"] for a in accents):
                    accents.append(dict(joint=name,sample=int(i),frame=frame(i),reach=round(float(score[i]),3)))
                if sum(a["joint"]==name for a in accents)>=5:
                    break
    return dict(pose_sha256=digest, peak=round(peak,5), root_path=round(float(
        np.linalg.norm(np.diff(roots,axis=0),axis=1).sum()),4),
        review=peak>.60 or not contacts, contacts=contacts, accents=sorted(accents,key=lambda a:a["sample"]))
