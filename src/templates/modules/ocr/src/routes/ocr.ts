import { Router, Request, Response } from "express";
import multer from "multer";
import OcrService from "../services/ocrService";

const maxMb = Number(process.env.OCR_MAX_UPLOAD_MB ?? 10);
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: maxMb * 1024 * 1024 },
});

const ocrRouter = Router();

// POST /ocr with one multipart field named "image". Mount with:
//   app.use("/ocr", ocrRouter);
ocrRouter.post("/", upload.single("image"), async (req: Request, res: Response) => {
  if (!req.file) {
    return res.status(400).json({ message: "expected an image field" });
  }
  try {
    const text = await OcrService.recognise(req.file.buffer);
    res.json({ text });
  } catch (error) {
    res.status(500).json({ message: "could not read the image", error: String(error) });
  }
});

export default ocrRouter;
