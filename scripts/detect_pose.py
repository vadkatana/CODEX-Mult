"""Optional, isolated CPU worker. Reads a bounded local video, writes landmarks only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.cinema.video_motion import reconstruct, Detector


class PoseCPU:
    def __init__(self):
        import mediapipe as mp
        folder = Path(mp.__file__).parent / "modules"
        for name,expected in (
            ("pose_detection/pose_detection", "9ba9dd3d42efaaba86b4ff0122b06f29c4122e756b329d89dca1e297fd8f866c"),
            ("pose_landmark/pose_landmark_full", "e9a5c5cb17f736fafd4c2ec1da3b3d331d6edbe8a0d32395855aeb2cdfd64b9f"),
        ):
            if hashlib.sha256((folder/(name+".tflite")).read_bytes()).hexdigest()!=expected:
                raise ValueError("Check pose model version")
        self.pose = mp.solutions.pose.Pose(model_complexity=1,smooth_landmarks=False,
                                           min_detection_confidence=.4,min_tracking_confidence=.4)

    def detect(self,rgb):
        result = self.pose.process(rgb)
        if not result.pose_world_landmarks or not result.pose_landmarks:
            return None
        p = result.pose_world_landmarks.landmark
        image = result.pose_landmarks.landmark
        return ([(v.x,v.y,v.z) for v in p],[(v.x,v.y) for v in image],
                [v.visibility if 0<=v.x<=1 and 0<=v.y<=1 else 0 for v in image])


def capture(path, ff, detector: Detector):
    cmd = [ff,"-nostdin","-v","error","-xerror","-protocol_whitelist","file","-f","mov",
           "-enable_drefs","0","-threads","2","-i",path,"-map","0:v:0","-an","-sn",
           "-vf","fps=30,scale=640:640:force_original_aspect_ratio=decrease,pad=640:640:(ow-iw)/2:(oh-ih)/2",
           "-frames:v","901","-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
    frames = []
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
        try:
            while True:
                pixels = proc.stdout.read(640*640*3)
                if not pixels:
                    break
                if len(frames)>=900:
                    raise ValueError("Video exceeds 30 seconds")
                frames.append(detector.detect(np.frombuffer(pixels,dtype=np.uint8).reshape(640,640,3)))
            if proc.wait():
                raise ValueError("Video decoding failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    return frames


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video",type=Path)
    parser.add_argument("result",type=Path)
    parser.add_argument("--ffmpeg",default="ffmpeg")
    parser.add_argument("--depth",type=float,default=0.)
    parser.add_argument("--passes",type=int,default=1)
    args = parser.parse_args()
    with args.video.open("rb") as src:
        sha = hashlib.file_digest(src,"sha256").hexdigest()
    cpu = PoseCPU()
    try:
        frames = capture(args.video,args.ffmpeg,cpu)
    finally:
        cpu.pose.close()
    draft = reconstruct(frames,args.depth,args.passes)
    draft.update(backend="MediaPipe Pose 0.10.21 full",sha256=sha)
    with args.result.open("x",encoding="utf-8") as out:
        json.dump(draft,out,allow_nan=False)


if __name__=="__main__":
    main()
