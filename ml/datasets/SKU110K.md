# SKU-110K preparation and training (not executed)

The dataset owner permits recipient-only academic and non-commercial use: https://github.com/eg4000/SKU110K_CVPR19 . It is approximately 13.6 GB and is not an exact-SKU identity dataset. Download the original archive from the upstream project only after reviewing its terms, and unpack to a dedicated location such as D:/datasets/SKU110K_fixed. Never redistribute the data. Do not overwrite existing data.

Run `python ml/datasets/prepare_sku110k.py D:/datasets/SKU110K_fixed` to validate annotation rows, boxes, images and split separation and create YOLO labels and dataset.yaml. The converter has not been tested on the full dataset. On a free Colab/Kaggle GPU, upload/mount that data and update the `path:` entry in dataset.yaml to the mounted location and install an appropriate ultralytics release, then run:

```
yolo detect train model=yolov8n.pt data=/path/to/SKU110K_fixed/dataset.yaml imgsz=640 epochs=30 batch=16 project=/path/to/output name=sku110k seed=42
yolo detect val model=/path/to/output/sku110k/weights/best.pt data=/path/to/SKU110K_fixed/dataset.yaml split=test imgsz=640
yolo export model=/path/to/output/sku110k/weights/best.pt format=onnx imgsz=640
```

The generic OpenCV ONNX service currently expects a fixed 480x640, 80-class output; a single-class fine-tuned export needs a compatible adapter and test before import. Alternatively use the existing Ultralytics `.pt` path with the runtime installed. Ultralytics model/code uses AGPL-3.0 or a paid alternative: https://www.ultralytics.com/license . No detector training or mAP has been performed here.
