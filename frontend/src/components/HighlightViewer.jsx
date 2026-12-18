import { useLayoutEffect, useRef, useState } from "react";

function validBox(box) {
  return (
    box &&
    ["x", "y", "w", "h"].every((key) => Number.isFinite(box[key])) &&
    box.w > 0 &&
    box.h > 0
  );
}

// box = { x, y, w, h } as fractions (0 to 1) of the page image, origin top-left
export default function HighlightViewer({ src, box, label, zoom, fitWidth, focusRequest }) {
  const [failedSrc, setFailedSrc] = useState(null);
  const [image, setImage] = useState(null);
  const canvas = useRef(null);
  const marker = useRef(null);
  const pct = (n) => `${n * 100}%`;
  const failed = failedSrc === src;
  const showBox = validBox(box);
  const ready = image?.src === src;
  const { x, y, w, h } = box ?? {};

  useLayoutEffect(() => {
    const viewport = canvas.current;
    if (!viewport || !ready) return;
    const align = () => {
      if (!marker.current) {
        viewport.scrollTo({ left: 0, top: 0 });
        return;
      }
      const area = viewport.getBoundingClientRect();
      const target = marker.current.getBoundingClientRect();
      viewport.scrollTo({
        left: viewport.scrollLeft + target.left - area.left - (viewport.clientWidth - target.width) / 2,
        top: viewport.scrollTop + target.top - area.top - (viewport.clientHeight - target.height) / 2,
      });
    };
    align();
    const observer = new ResizeObserver(align);
    observer.observe(viewport);
    return () => observer.disconnect();
  }, [ready, src, focusRequest, zoom, fitWidth, x, y, w, h]);

  const figure = (
    <figure className="page" style={zoom ? { "--page-ratio": ready ? image.ratio : 0.7, "--zoom": zoom } : undefined}>
      {!failed ? (
        <div className="page-image">
          <img src={src} alt={`Document page${label ? `, showing ${label}` : ""}`}
            onLoad={({ currentTarget }) => {
              if (zoom) setImage({ src, ratio: currentTarget.naturalWidth / currentTarget.naturalHeight });
            }}
            onError={() => setFailedSrc(src)} />
          {showBox && (
            <div className="highlight" ref={marker} aria-hidden="true"
              style={{ left: pct(box.x), top: pct(box.y), width: pct(box.w), height: pct(box.h) }} />
          )}
        </div>
      ) : (
        <figcaption role="alert">
          The page image could not be loaded. Upload the file again or try
          another document.
        </figcaption>
      )}
      {!failed && !showBox && (
        <figcaption>No exact location available for this value.</figcaption>
      )}
    </figure>
  );
  return zoom ? (
    <div className={fitWidth ? "preview-canvas fit-width" : "preview-canvas"}
      ref={canvas} tabIndex={0} role="region" aria-label="Scrollable document preview">
      {figure}
    </div>
  ) : figure;
}
