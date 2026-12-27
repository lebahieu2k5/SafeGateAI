"""Measure SafeGate model stages, pose sizes and CPU scheduling on a local clip."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter

import cv2
import numpy as np
import onnxruntime as ort
from ultralytics.data.augment import LetterBox

from safegate.vision.combined_ppe import checked_model
from safegate.vision.media_web import FrameDetector
from scripts.run_demo import default_model


def timing(function, frames):
    function(frames[0])
    samples = []
    for _ in range(5):
        start = perf_counter()
        outputs = [function(frame) for frame in frames]
        samples.append((perf_counter() - start) * 1000 / len(frames))
    return {"mean_ms": mean(samples), "sd_ms": stdev(samples), "samples_ms": samples}, outputs


def main():
    root = Path.cwd()
    ppe = default_model(root)
    pose = checked_model(root, "ppe_pose_model.json", "models/yolo26n-pose.pt")
    model = FrameDetector(str(ppe), pose=pose).combined
    assert model is not None
    capture = cv2.VideoCapture("data/raw_videos/videooo/videoplayback.mp4")
    frames = []
    for at in (375, 1250, 3000, 5000):
        capture.set(cv2.CAP_PROP_POS_MSEC, at)
        ok, image = capture.read()
        assert ok
        frames.append(image)
    capture.release()

    stages = {}
    def callback(key):
        def record(predictor):
            stages.setdefault(key, []).extend(item.speed.copy() for item in predictor.results)
        return record

    model.detector.model.add_callback("on_predict_batch_end", callback("ppe"))
    model.pose.add_callback("on_predict_batch_end", callback("pose"))
    result = {}
    result["pipeline"], _ = timing(lambda frame: model.predictions(frame, still=False), frames)
    result["stages"] = {}
    for key, rows in stages.items():
        result["stages"][key] = {}
        for stage in ("preprocess", "inference", "postprocess"):
            blocks = [mean(row[stage] for row in rows[i:i+len(frames)])
                      for i in range(1, len(rows), len(frames))]
            result["stages"][key][stage] = [mean(blocks), stdev(blocks)]
    result["pose_sizes"] = {}
    for size in (320, 416, 512, 640):
        m, observations = timing(lambda frame, size=size: model.pose_observations(frame, image_size=size), frames)
        result["pose_sizes"][size] = {
            **m, "people": [len(items) for items in observations],
            "head_regions": [sum(any(d.label == "head" for d in item.detections) for item in items)
                             for items in observations],
        }

    def equipment(frame):
        return model.detector.detect(frame, confidence=.35)
    def landmarks(frame):
        return model.pose_observations(frame)
    result["serial"], serial = timing(lambda frame: (equipment(frame), landmarks(frame)), frames)
    with ThreadPoolExecutor(max_workers=2) as pool:
        def parallel(frame):
            task = pool.submit(equipment, frame)
            people = landmarks(frame)
            return task.result(), people
        result["parallel"], paired = timing(parallel, frames)
    result["parallel_same_boxes"] = serial == paired

    inputs = [np.ascontiguousarray(LetterBox((640, 640))(image=frame)[..., ::-1].transpose(2, 0, 1)[None],
                                  dtype=np.float32) / 255 for frame in frames]
    reference = None
    result["onnx_threads"] = {}
    for threads in (0, 1, 2, 4):
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        session = ort.InferenceSession(str(ppe), options, providers=["CPUExecutionProvider"])
        input_name = session.get_inputs()[0].name
        m, observed = timing(lambda array, session=session, name=input_name: session.run(None, {name: array}), inputs)
        if reference is None:
            reference = observed
        result["onnx_threads"][threads] = {**m, "numerical_parity": all(
            np.allclose(x, y, rtol=1e-4, atol=1e-4)
            for frame, prior in zip(observed, reference, strict=True)
            for x, y in zip(frame, prior, strict=True)
        )}
        del session
    out = Path("dist/realtime-review/models.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
