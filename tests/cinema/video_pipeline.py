"""CPU postprocessing without a detector, Blender or a video fixture."""
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.cinema.video_motion import reconstruct, build, smooth, swing


def observations():
    rows = []
    for frame in range(40):
        points = np.zeros((33,3))
        points[0] = (0,-.8,-.1)
        for i,s in enumerate((1,-1)):
            for j,x,y in [(11,.18,-.55),(13,.28,-.35),(15,.44,-.3),
                          (23,.1,0),(25,.1,.4),(27,.12,.8)]:
                points[j+i] = (s*x,y,0)
        points[16,1] -= .01*frame
        uv = points[:,:2]*.4+.5
        uv[:,0] += .001*frame
        rows.append((points,uv,np.ones(33)))
    return rows


class Video(unittest.TestCase):
    def test_interpolation_and_fades(self):
        rows = observations()
        rows[10] = None
        rows[20][2][16] = .21
        d = reconstruct(rows,.4,1)
        self.assertIn([16,21,21],d["missing"])
        self.assertEqual(d["detected"],39)
        d.update(backend="fixture",sha256="0"*64)
        base = build(d,[],"daily","Fixture")
        fix = dict(shift=(0,.08,0),frame=20,joint="hand.R",radius=5)
        altered = build(d,[fix],"daily","Fixture")
        a,b = [np.asarray(r["clip"]["knots"]) for r in (base,altered)]
        self.assertAlmostEqual(a[-1,1],.4)
        self.assertLess(np.linalg.norm(a[12]-b[12]),1e-6)
        self.assertGreater(np.linalg.norm(a[19]-b[19]),.01)
        self.assertAlmostEqual(max(abs(np.linalg.norm(b[:,3:].reshape(-1,4),axis=1)-1)),0,5)
        for invalid in [dict(radius=-1),dict(joint="invalid"),dict(shift=[0,float("nan"),0])]:
            with self.assertRaises(ValueError):
                build(d,[fix|invalid],"daily","Fixture")

    def test_long_loss_is_not_motion(self):
        rows = observations()
        rows[10:20] = [None]*10
        with self.assertRaisesRegex(ValueError,"Перекрытие"):
            reconstruct(rows)
        with self.assertRaises(ValueError):
            reconstruct([None]*40)

    def test_smoothing_and_opposite(self):
        x = np.arange(60)%2
        self.assertLess(np.std(smooth(x,2)),np.std(x))
        v = np.array([0.,0.,1.])
        np.testing.assert_allclose(swing(v,-v)@v,-v)


if __name__=="__main__":
    unittest.main()
