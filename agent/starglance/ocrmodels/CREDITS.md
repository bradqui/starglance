# Read the screen's OCR models

Two text models used by Read the screen (`ocr.py`, spec decision 280.1). They are data, not
programs: onnxruntime runs them.

| File | What it is | From |
|---|---|---|
| `det.onnx` | PP-OCRv4 text detection (DBNet), `ch_PP-OCRv4_det_infer.onnx`, sha256 `d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9` | [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR), converted to ONNX by [RapidOCR](https://github.com/RapidAI/RapidOCR) (rapidocr_onnxruntime 1.4.4) |
| `rec.onnx` | PP-OCRv4 text recognition, `ch_PP-OCRv4_rec_infer.onnx`, sha256 `48fc40f24f6d2a207a2b1091d3437eb3cc3eb6b676dc3ef9c37384005483683b` | the same |

Both are under the Apache License 2.0, as PaddleOCR and RapidOCR are: Copyright (c) PaddlePaddle
Authors and RapidAI. The models are used unchanged. The steps around them in `ocr.py` follow
RapidOCR's, written again with numpy and Pillow.
