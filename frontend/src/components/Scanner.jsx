/* Reads EAN barcodes and QR codes, from the live camera or a photo. */
import { BrowserMultiFormatReader } from "@zxing/browser";
import { BarcodeFormat, DecodeHintType } from "@zxing/library";
import { useEffect, useRef, useState } from "react";
import { extractIsbn } from "../utils/isbn";

const hints = new Map([
  [DecodeHintType.POSSIBLE_FORMATS, [BarcodeFormat.EAN_13, BarcodeFormat.QR_CODE]],
  [DecodeHintType.TRY_HARDER, true],
]);

export default function Scanner({ onIsbn }) {
  const video = useRef(null);
  const callback = useRef(onIsbn);
  const [active, setActive] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => { callback.current = onIsbn; });

  useEffect(() => {
    if (!active) return;
    let controls = null;
    let done = false;
    const reader = new BrowserMultiFormatReader(hints);
    reader
      .decodeFromConstraints({ video: { facingMode: "environment" } }, video.current, (result, _err, c) => {
        if (!result || done) return;
        const isbn = extractIsbn(result.getText());
        if (!isbn) {
          setMessage("That code isn't an ISBN. Look for the barcode starting 978 or 979.");
          return;
        }
        done = true;
        c.stop();
        setActive(false);
        setMessage("");
        callback.current(isbn);
      })
      .then((c) => { controls = c; if (done) c.stop(); })
      .catch((e) => {
        setActive(false);
        setMessage(e?.name === "NotAllowedError"
          ? "Camera access was blocked. Allow it in your browser settings, or upload a photo."
          : "Couldn't start the camera. Upload a photo of the barcode instead.");
      });
    return () => { done = true; controls?.stop(); };
  }, [active]);

  const fromPhoto = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setMessage("Reading photo…");
    const url = URL.createObjectURL(file);
    try {
      const result = await new BrowserMultiFormatReader(hints).decodeFromImageUrl(url);
      const isbn = extractIsbn(result.getText());
      if (!isbn) return setMessage("That code isn't an ISBN.");
      setMessage("");
      callback.current(isbn);
    } catch {
      setMessage("No barcode found. Try a closer, well-lit, straight-on photo.");
    } finally {
      URL.revokeObjectURL(url);
    }
  };

  const start = () => {
    setMessage("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setMessage("This browser can't open the camera here (it needs HTTPS). Upload a photo instead.");
      return;
    }
    setActive(true);
  };

  return (
    <div>
      <div className={`relative mb-3 overflow-hidden rounded-2xl bg-black ${active ? "" : "hidden"}`}>
        <video ref={video} className="aspect-video w-full object-cover" muted playsInline />
        <div aria-hidden className="pointer-events-none absolute inset-x-[12%] top-1/2 h-0.5 bg-accent shadow-[0_0_8px_#c2410c]" />
      </div>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn-primary" onClick={active ? () => setActive(false) : start}>
          {active ? "Stop camera" : "Scan with camera"}
        </button>
        <label className="btn-secondary cursor-pointer focus-within:ring-2 focus-within:ring-accent">
          Upload a photo
          <input type="file" accept="image/*" className="sr-only" onChange={fromPhoto} />
        </label>
      </div>
      {message && <p role="status" className="mt-2 text-sm text-muted">{message}</p>}
    </div>
  );
}
