# SYNTHETIC - KHONG DUNG CHO BAO CAO
import argparse
import csv
import ctypes
from ctypes import wintypes


class ProcessMemory(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("faults", wintypes.DWORD),
        ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
        ("peak_paged_pool", ctypes.c_size_t), ("paged_pool", ctypes.c_size_t),
        ("peak_nonpaged_pool", ctypes.c_size_t), ("nonpaged_pool", ctypes.c_size_t),
        ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t),
        ("private_usage", ctypes.c_size_t),
    ]


def sample(elapsed):
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    handle = wintypes.HANDLE(kernel32.GetCurrentProcess())
    memory = ProcessMemory()
    memory.size = ctypes.sizeof(memory)
    count = wintypes.DWORD()
    if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.size):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel32.GetProcessHandleCount(handle, ctypes.byref(count)):
        raise ctypes.WinError(ctypes.get_last_error())
    return ("SYNTHETIC KHONG DUNG CHO BAO CAO", round(elapsed),
            memory.working_set, memory.private_usage, count.value)


import logging
from pathlib import Path
from time import monotonic

import cv2
from safegate.core.geometry import Box, Point
from safegate.core.ppe import Detection
from safegate.vision.detector import PersonDetection
from safegate.vision.pipeline import DemoPipeline

logging.disable(logging.CRITICAL)
cv2.setNumThreads(1)
parser = argparse.ArgumentParser()
parser.add_argument("--work", type=Path, required=True)
parser.add_argument("--csv", type=Path, required=True)
parser.add_argument("--seconds", type=int, default=180)
args = parser.parse_args()
if not 1 <= args.seconds <= 1800:
    parser.error("Duration must be between 1 and 1800 seconds")
for path in (args.work.resolve(), args.csv.resolve()):
    if Path.cwd() not in path.parents or not any(
        "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO" in part for part in path.parts
    ):
        parser.error("Use a synthetic directory under the repository")
db = str(args.work / "soak.db")
source = str(args.work / "smoke.mp4")
started = monotonic()
deadline = started + args.seconds
next_sample = started
log = args.csv
with log.open("x", encoding="utf-8", newline="") as stream:
    csv.writer(stream).writerow(("warning", "elapsed_seconds", "working_set_bytes", "private_bytes", "handles"))
positions = (180, 190, 200, 205, 235, 270)
loops = 0
while monotonic() < deadline:
    demo = DemoPipeline(source, None, ["hardhat"], (Point(400, 700), Point(1500, 700)),
                        database=db, sound=False)
    frames = iter(range(40))

    def predict(frame):
        index = next(frames)
        if index % 25 >= len(positions):
            return []
        foot = positions[index % 25]
        person = Box(220, foot - 150, 320, foot)
        head = Detection("head", Box(240, foot - 145, 280, foot - 115))
        return [PersonDetection(person, 1.0, (head,))]

    demo.detector.predict = predict
    assert demo.run(display=False, max_frames=40) == 40
    loops += 1
    now = monotonic()
    if now >= next_sample:
        row = sample(now - started)
        with log.open("a", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerow(row)
        if row[2] > 536870912:
            raise SystemExit("Working set exceeded cap")
        next_sample += 5
print(f"completed_loops={loops}", flush=True)
