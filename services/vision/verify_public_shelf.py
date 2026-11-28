"""Research-only, bounded paired shelf detection pilot using held-out SKU-110K.

No sample images, annotations or weights are committed. Viewer rows are mutable
exports; record Hub revision at acquisition and per-row/image hashes rather than
claiming immutable viewer URLs. Upstream test overlap for third-party models is
not independently audited. This is localization, not SKU identification.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from time import monotonic
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

DATASET = "finedet/sku110k"
MODEL = "chistopat/sku110k-yolo11-object-detector"
WEIGHT = "weights/sku110k-yolo11-n640.onnx"
MODEL_SHA = "5810269bf9687ca93b0d4e1bc91cb83ac4311cd48d91c4f6091777721ba083c5"
YOLO_URL = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt"
OFFSETS = (17, 281, 607, 1031, 1741, 2593)
MAX_IMAGE = 8 * 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(url, limit):
    if urlsplit(url).scheme != "https":
        raise ValueError("Only HTTPS research sources allowed")
    with urlopen(Request(url, headers={"User-Agent": "RetailConnect academic shelf pilot"}), timeout=60) as r:
        raw = r.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("Source outside acquisition bound")
    return raw


def iou(a, b):
    iw = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    ih = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = iw * ih
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - inter
    return inter / union if union > 0 else 0.0


def metrics(truth, predictions, threshold=.5):
    """One-to-one confidence-ordered pooled matching and interpolated AP."""
    total = sum(map(len, truth))
    if not total or len(truth) != len(predictions):
        raise ValueError("Nonempty aligned ground truth required")
    matched = [set() for _ in truth]
    ranked = sorted(((float(score), i, box) for i, rows in enumerate(predictions)
                     for box, score in rows), key=lambda item: -item[0])
    tp = fp = 0
    curve = []
    for _, i, box in ranked:
        choices = [(iou(box, b), j) for j, b in enumerate(truth[i]) if j not in matched[i]]
        overlap, j = max(choices, default=(0.0, -1))
        if j >= 0 and overlap >= threshold:
            matched[i].add(j)
            tp += 1
        else:
            fp += 1
        curve.append((tp/total, tp/(tp+fp)))
    ap = sum(max((p for r,p in curve if r >= k/100), default=0.0) for k in range(101))/101
    return {"tp":tp,"fp":fp,"fn":total-tp,"precision":tp/(tp+fp) if tp+fp else 0,
            "recall":tp/total,"ap101":ap}


def summarize(truth, predictions):
    result = metrics(truth, predictions)
    result["mean_ap101_50_95"] = sum(metrics(truth,predictions,(50+i*5)/100)["ap101"] for i in range(10))/10
    result["visible_count_mae"] = sum(abs(len(a)-len(b)) for a,b in zip(truth,predictions))/len(truth)
    result["predictions"] = sum(map(len,predictions))
    return result


def acquire(root):
    from huggingface_hub import dataset_info, hf_hub_download, model_info
    revision = dataset_info(DATASET, token=False).sha
    model_revision = model_info(MODEL, token=False).sha
    if not revision or not model_revision or len(revision)!=40 or len(model_revision)!=40:
        raise ValueError("Cannot identify upstream revisions")
    weights = Path(hf_hub_download(MODEL, WEIGHT, revision=model_revision, token=False, local_dir=root))
    if sha(weights.read_bytes()) != MODEL_SHA:
        raise ValueError("Unexpected shelf-model hash")
    generic = root/"yolov8n.pt"
    generic.write_bytes(read(YOLO_URL, 20*1024*1024))
    rows=[]
    seen=set()
    from pipeline import decode_image
    for offset in OFFSETS:
        query=urlencode({"dataset":DATASET,"config":"default","split":"test","offset":offset,"length":1})
        raw=read("https://datasets-server.huggingface.co/rows?"+query,2*1024*1024)
        response=json.loads(raw)
        if len(response["rows"])!=1 or response["rows"][0]["row_idx"]!=offset:
            raise ValueError("Viewer returned wrong row")
        row=response["rows"][0]["row"]
        image_url=row["image"]["src"]
        if urlsplit(image_url).hostname not in ("datasets-server.huggingface.co","huggingface.co","cdn-lfs.huggingface.co","cdn-lfs.hf.co"):
            raise ValueError("Unexpected dataset image host")
        image_raw=read(image_url,MAX_IMAGE)
        digest=sha(image_raw)
        if digest in seen:raise ValueError("Duplicate source image")
        seen.add(digest)
        img=decode_image(image_raw)
        height,width=img.shape[:2]
        if (width,height)!=(row["width"],row["height"]):
            raise ValueError("Image dimension mismatch")
        boxes=[]
        for x,y,w,h in row["objects"]["bbox"]:
            if not 0<=x<x+w<=width+.01 or not 0<=y<y+h<=height+.01:
                raise ValueError("Invalid annotated box")
            boxes.append([x,y,x+w,y+h])
        if not boxes or len(boxes)>600 or any(c!=0 for c in row["objects"]["category"]):
            raise ValueError("Unexpected annotations")
        path=root/f"sample-{offset}.jpg"
        path.write_bytes(image_raw)
        rows.append({"row_idx":offset,"sha256":digest,"annotation_sha256":sha(json.dumps(boxes,separators=(",",":")).encode()),
                     "path":path.name,"boxes":boxes,"width":width,"height":height})
    if dataset_info(DATASET, token=False).sha != revision:
        raise ValueError("Dataset changed during acquisition")
    return rows,{"dataset":DATASET,"hub_revision_at_acquisition":revision,"viewer_export_revision_pinned":False,
                 "source_split":"test","model":MODEL,"model_revision":model_revision,"model_sha256":MODEL_SHA,
                 "generic_url":YOLO_URL,"generic_sha256":sha(generic.read_bytes()),
                 "license":"Academic/non-commercial research only; https://github.com/eg4000/SKU110K_CVPR19#dataset"}


def evaluate(root):
    os.environ["YOLO_CONFIG_DIR"]=str(root/"ultralytics-config")
    os.environ["YOLO_AUTOINSTALL"]="false"
    from pipeline import decode_image, detect
    rows, provenance=acquire(root)
    os.environ["VISION_YOLO_WEIGHTS"]=str(root/"yolov8n.pt")
    from ultralytics import YOLO
    shelf=YOLO(str(root/WEIGHT),task="detect")
    truth=[row["boxes"] for row in rows]
    predictions={"existing_generic_50":[],"research_shelf_50":[],"research_shelf_300":[]}
    timings={key:[] for key in predictions}
    for row in rows:
        image=decode_image((root/row["path"]).read_bytes())
        start=monotonic()
        generic=detect(image)
        timings["existing_generic_50"].append(monotonic()-start)
        predictions["existing_generic_50"].append([(d["box"],d["detector_confidence"]) for d in generic])
        for cap in (50,300):
            key=f"research_shelf_{cap}"
            start=monotonic()
            result=shelf.predict(source=image,imgsz=640,conf=.25,iou=.45,max_det=cap,device="cpu",verbose=False)[0]
            timings[key].append(monotonic()-start)
            predictions[key].append([(b.xyxy[0].tolist(),float(b.conf[0])) for b in result.boxes])
    report={"scope":"Six held-out viewer test images, class-agnostic shelf localization, confidence cutoff .25; AP is truncated pilot AP, not official benchmark mAP. Third-party test overlap not independently audited. No Indian SKU identity or field accuracy, no model promotion.",
            "provenance":provenance,"samples":[{k:v for k,v in r.items() if k not in ("boxes","path")} | {"ground_truth_count":len(r["boxes"])} for r in rows],
            "metrics":{k:summarize(truth,p)|{"mean_seconds":sum(timings[k])/len(rows)} for k,p in predictions.items()}}
    (root/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("SHELF_PILOT_REPORT "+json.dumps(report))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-dir",required=True,type=Path)
    a=p.parse_args()
    a.work_dir.mkdir(parents=True,exist_ok=False)
    evaluate(a.work_dir.resolve())
