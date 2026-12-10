import { createWorker } from "tesseract.js";

type Source = Buffer | string;

/**
 * Reads text out of an image. A worker is created per call so a slow or broken
 * recognition cannot wedge the whole process; pass `reuse` when a route is hot.
 */
class OcrService {
  private static worker: Awaited<ReturnType<typeof createWorker>> | null = null;

  static async recognise(source: Source, lang = process.env.OCR_LANG ?? "eng"): Promise<string> {
    const worker = await createWorker(lang);
    try {
      const { data } = await worker.recognize(source);
      return data.text.trim();
    } finally {
      await worker.terminate();
    }
  }

  /** Keep one worker alive between calls. Call close() on shutdown. */
  static async recogniseWithWorker(source: Source, lang = process.env.OCR_LANG ?? "eng"): Promise<string> {
    if (!OcrService.worker) {
      OcrService.worker = await createWorker(lang);
    }
    const { data } = await OcrService.worker.recognize(source);
    return data.text.trim();
  }

  static async close(): Promise<void> {
    if (OcrService.worker) {
      await OcrService.worker.terminate();
      OcrService.worker = null;
    }
  }
}

export default OcrService;
