# Source and configuration map

Baseline da1159b. Python imports and loop counts come from its syntax trees. Loop counts guide profiling.

| File | Lines | Direct imports | Static loops |
|---|---:|---|---:|
| `configs/class_map.yaml` | 50 | - | - |
| `configs/example.yaml` | 60 | - | - |
| `configs/kaggle.yaml` | 16 | - | - |
| `configs/media_web_model.json` | 7 | - | - |
| `configs/pipeline.yaml` | 20 | - | - |
| `configs/ppe_pose_model.json` | 6 | - | - |
| `dashboard.py` | 25 | __future__, pathlib, safegate.storage.sqlite, streamlit, sys | 0 |
| `kaggle/kernel/requirements.txt` | 3 | - | - |
| `kaggle/kernel/train_sh17.py` | 313 | __future__, argparse, contextlib, io, json, numpy, onnxruntime, os, pathlib, platform, safegate.pipeline.cloud_artifacts, safegate.pipeline.sh17, shutil, subprocess, sys, tempfile, time, torch, typing, ultralytics | 10 |
| `notebooks/colab_train.py` | 41 | - | 0 |
| `notebooks/kaggle_train_sh17.ipynb` | 15 | 8 notebook cells | - |
| `scripts/__init__.py` | 1 | - | 0 |
| `scripts/auto_pipeline.py` | 96 | __future__, argparse, pathlib, safegate.pipeline.cloud_artifacts, safegate.pipeline.common, safegate.pipeline.package, safegate.pipeline.report, safegate.pipeline.scan, safegate.pipeline.split, safegate.pipeline.validate, shutil, yaml | 5 |
| `scripts/benchmark_inference.py` | 86 | __future__, argparse, csv, cv2, pathlib, psutil, time, torch, ultralytics | 1 |
| `scripts/check_dataset.py` | 61 | __future__, argparse, pathlib | 9 |
| `scripts/evaluate.py` | 40 | __future__, argparse, json, pathlib, ultralytics | 1 |
| `scripts/evaluate_events.py` | 53 | __future__, argparse, csv, pathlib | 4 |
| `scripts/import_results.py` | 377 | __future__, argparse, ast, collections.abc, csv, json, math, onnxruntime, os, pathlib, safegate.core.geometry, safegate.pipeline.cloud_artifacts, safegate.pipeline.sh17, shutil, statistics, subprocess, sys, tempfile, time, torch, typing, ultralytics, yaml | 31 |
| `scripts/kaggle_output.py` | 28 | __future__, kaggle.cli, kagglesdk.kernels.services.kernels_api_service, sys, typing, unittest.mock | 0 |
| `scripts/kaggle_smoke.py` | 90 | __future__, argparse, cv2, numpy, os, pathlib, safegate.pipeline.cloud_artifacts, shutil, subprocess, sys, uuid, yaml | 4 |
| `scripts/kaggle_train.py` | 445 | __future__, argparse, filelock, hashlib, json, os, pathlib, re, safegate.pipeline.cloud_artifacts, shutil, subprocess, sys, time, typing, uuid, yaml | 17 |
| `scripts/make_synthetic_dataset.py` | 65 | __future__, argparse, cv2, json, numpy, pathlib, safegate.pipeline.common, zipfile | 3 |
| `scripts/make_test_video.py` | 41 | __future__, argparse, cv2, numpy, pathlib | 1 |
| `scripts/map_classes.py` | 187 | __future__, argparse, collections, csv, hashlib, pathlib, shutil, typing, yaml | 16 |
| `scripts/package_kaggle.py` | 24 | __future__, argparse, pathlib, safegate.pipeline.package | 0 |
| `scripts/prepare_dataset.py` | 119 | __future__, argparse, collections, hashlib, pathlib, random, shutil | 10 |
| `scripts/run_api.py` | 25 | __future__, argparse, os, uvicorn | 0 |
| `scripts/run_demo.py` | 104 | __future__, argparse, logging, pathlib, safegate.core.geometry, safegate.storage.violation_photos, safegate.vision.combined_ppe, safegate.vision.pipeline, scripts.import_results, sys | 0 |
| `scripts/run_media_web.py` | 116 | __future__, argparse, errno, http.client, json, logging, pathlib, safegate.vision.combined_ppe, safegate.vision.media_web, scripts.run_demo, socket, sys, uvicorn | 1 |
| `scripts/train.py` | 36 | __future__, argparse, pathlib, ultralytics | 0 |
| `src/safegate/__init__.py` | 3 | - | 0 |
| `src/safegate/alerts.py` | 42 | __future__, logging, safegate.core.gate, threading, time, winsound | 0 |
| `src/safegate/api/__init__.py` | 1 | - | 0 |
| `src/safegate/api/app.py` | 46 | __future__, fastapi, os, pathlib, safegate.storage.sqlite, typing | 0 |
| `src/safegate/core/__init__.py` | 5 | .gate | 0 |
| `src/safegate/core/gate.py` | 69 | .geometry, .rules, .voting, __future__, dataclasses, math | 0 |
| `src/safegate/core/geometry.py` | 95 | __future__, dataclasses | 0 |
| `src/safegate/core/ppe.py` | 66 | .geometry, __future__, dataclasses | 3 |
| `src/safegate/core/rules.py` | 27 | __future__, dataclasses | 2 |
| `src/safegate/core/voting.py` | 43 | __future__, collections, dataclasses | 4 |
| `src/safegate/pipeline/__init__.py` | 1 | - | 0 |
| `src/safegate/pipeline/cloud_artifacts.py` | 140 | __future__, filelock, hashlib, json, os, pathlib, re, stat, tempfile, typing, zipfile | 12 |
| `src/safegate/pipeline/common.py` | 45 | __future__, hashlib, json, pathlib, typing, zipfile | 3 |
| `src/safegate/pipeline/package.py` | 27 | .common, __future__, json, pathlib, shutil | 0 |
| `src/safegate/pipeline/report.py` | 14 | .common, __future__, datetime, pathlib | 0 |
| `src/safegate/pipeline/scan.py` | 40 | .common, __future__, csv, datetime, pathlib | 7 |
| `src/safegate/pipeline/sh17.py` | 225 | __future__, collections, csv, math, pathlib, random, safegate.pipeline.cloud_artifacts, scripts.map_classes, typing, yaml | 30 |
| `src/safegate/pipeline/split.py` | 54 | .common, __future__, csv, hashlib, pathlib, random, shutil | 9 |
| `src/safegate/pipeline/validate.py` | 71 | .common, __future__, collections, csv, cv2, pathlib, typing | 6 |
| `src/safegate/storage/__init__.py` | 1 | - | 0 |
| `src/safegate/storage/evidence.py` | 47 | __future__, cv2, hashlib, pathlib, time, typing | 2 |
| `src/safegate/storage/sqlite.py` | 83 | __future__, datetime, json, pathlib, safegate.core.gate, sqlite3, threading | 1 |
| `src/safegate/storage/violation_photos.py` | 93 | __future__, cv2, logging, math, pathlib, queue, safegate.core.gate, safegate.storage.evidence, safegate.vision.tracker, tempfile, threading, typing, typing_extensions, uuid | 4 |
| `src/safegate/vision/__init__.py` | 1 | - | 0 |
| `src/safegate/vision/combined_ppe.py` | 263 | __future__, json, math, pathlib, safegate.core.geometry, safegate.core.ppe, safegate.pipeline.cloud_artifacts, safegate.vision.detector, torch, typing, ultralytics | 37 |
| `src/safegate/vision/detector.py` | 114 | __future__, dataclasses, pathlib, safegate.core.geometry, safegate.core.ppe, typing, ultralytics | 10 |
| `src/safegate/vision/media_export.py` | 108 | PIL, __future__, collections.abc, cv2, dataclasses, math, numpy, pathlib, safegate.core.geometry, safegate.vision.media_web, safegate.vision.ppe_warnings, time, typing | 4 |
| `src/safegate/vision/media_web.py` | 260 | PIL, __future__, asyncio, collections, contextlib, cv2, dataclasses, fastapi, fastapi.concurrency, fastapi.responses, fastapi.staticfiles, io, math, numpy, pathlib, safegate.core.geometry, safegate.vision.combined_ppe, safegate.vision.detector, safegate.vision.media_export, safegate.vision.ppe_warnings, starlette.middleware.trustedhost, starlette.types, tempfile, threading, time, typing, uuid | 11 |
| `src/safegate/vision/pipeline.py` | 164 | __future__, collections.abc, contextlib, cv2, logging, safegate.alerts, safegate.core.gate, safegate.core.geometry, safegate.core.ppe, safegate.storage.sqlite, safegate.vision.combined_ppe, safegate.vision.detector, safegate.vision.ppe_warnings, safegate.vision.tracker, time, typing | 8 |
| `src/safegate/vision/ppe_warnings.py` | 82 | __future__, dataclasses, safegate.core.geometry, safegate.core.ppe, safegate.core.voting, safegate.vision.detector, safegate.vision.tracker | 10 |
| `src/safegate/vision/tracker.py` | 60 | __future__, dataclasses, math, safegate.core.geometry, safegate.vision.detector | 3 |
| `tests/folder_zip.test.cjs` | 45 | - | - |
| `tests/integration/test_gate_golden.py` | 84 | numpy, pathlib, pytest, safegate.core.geometry, safegate.core.ppe, safegate.storage.sqlite, safegate.vision, safegate.vision.detector, types | 1 |
| `tests/media_motion.test.cjs` | 27 | - | - |
| `tests/test_api_store.py` | 41 | fastapi.testclient, pathlib, pytest, safegate.api.app, safegate.storage.sqlite | 0 |
| `tests/test_auto_pipeline_config.py` | 114 | cv2, importlib.util, numpy, pathlib, pytest, safegate.pipeline.validate, sys | 1 |
| `tests/test_core.py` | 154 | pytest, safegate.core.gate, safegate.core.geometry, safegate.core.ppe, safegate.core.rules, safegate.core.voting | 9 |
| `tests/test_dataset_tools.py` | 46 | pathlib, scripts.evaluate_events, scripts.prepare_dataset | 2 |
| `tests/test_demo_lifecycle.py` | 101 | numpy, pytest, safegate.core.geometry, safegate.core.ppe, safegate.vision, safegate.vision.detector, scripts, sys, types | 1 |
| `tests/test_deployment_config.py` | 13 | pathlib, yaml | 0 |
| `tests/test_kaggle_workflow.py` | 258 | __future__, argparse, ast, json, pathlib, pytest, runpy, safegate.pipeline.cloud_artifacts, safegate.pipeline.sh17, scripts, sys, yaml, zipfile | 5 |
| `tests/test_media_web.py` | 410 | PIL, cv2, fastapi.testclient, hashlib, io, json, numpy, pathlib, pytest, safegate.core.geometry, safegate.core.ppe, safegate.vision.combined_ppe, safegate.vision.detector, safegate.vision.media_web, safegate.vision.ppe_warnings, scripts, scripts.run_media_web, socket, types, uuid | 15 |
| `tests/test_pipeline.py` | 147 | csv, cv2, hashlib, numpy, pathlib, pytest, safegate.pipeline.common, safegate.pipeline.package, safegate.pipeline.scan, safegate.pipeline.split, safegate.pipeline.validate, zipfile | 4 |
| `tests/test_review_properties.py` | 60 | hypothesis, pathlib, safegate.core.geometry, safegate.pipeline.split, tempfile | 4 |
| `tests/test_storage.py` | 105 | concurrent.futures, cv2, numpy, pathlib, pytest, safegate.alerts, safegate.core.gate, safegate.core.geometry, safegate.core.rules, safegate.storage.evidence, safegate.storage.sqlite, safegate.vision.detector | 0 |
| `tests/test_synthetic_tools.py` | 20 | pathlib, pytest, scripts, sys | 0 |
| `tests/test_tracker_detector.py` | 62 | numpy, pathlib, pytest, safegate.core.geometry, safegate.core.ppe, safegate.vision.detector, safegate.vision.tracker, sys, types | 1 |
| `tests/test_violation_photos.py` | 100 | cv2, numpy, pytest, safegate.core.geometry, safegate.core.ppe, safegate.storage.evidence, safegate.storage.violation_photos, safegate.vision, safegate.vision.detector, scripts, sys, types | 1 |
| `web/media/app.js` | 673 | - | - |
| `web/media/folder.js` | 293 | - | - |
| `web/media/folder_zip.js` | 101 | - | - |
| `web/media/index.html` | 144 | - | - |
| `web/media/motion.js` | 57 | - | - |
| `web/media/style.css` | 147 | - | - |

CPU video measurement starts at FrameDetector.inspect_frame. Gate and voting run in the separate DemoPipeline path. Folder processing and ZIP export run in the web path.
