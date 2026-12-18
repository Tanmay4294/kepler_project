import { useState } from "react";

function validBox(box) {
  return (
    box &&
    ["x", "y", "w", "h"].every((key) => Number.isFinite(box[key])) &&
    box.w > 0 &&
    box.h > 0
  );
}

// box = { x, y, w, h } as fractions (0 to 1) of the page image, origin top-left
export default function HighlightViewer({ src, box, label }) {
  const [failedSrc, setFailedSrc] = useState(null);
  const pct = (n) => `${n * 100}%`;
  const failed = failedSrc === src;
  const showBox = validBox(box);

  return (
    <figure className="page">
      {!failed ? (
        <img
          src={src}
          alt={`Document page${label ? `, showing ${label}` : ""}`}
          onError={() => setFailedSrc(src)}
        />
      ) : (
        <figcaption role="alert">
          The page image could not be loaded. Upload the file again or try
          another document.
        </figcaption>
      )}
      {!failed && showBox && (
        <div
          className="highlight"
          aria-hidden="true"
          style={{
            left: pct(box.x),
            top: pct(box.y),
            width: pct(box.w),
            height: pct(box.h),
          }}
        />
      )}
      {!failed && !showBox && (
        <figcaption>No exact location available for this value.</figcaption>
      )}
    </figure>
  );
}
