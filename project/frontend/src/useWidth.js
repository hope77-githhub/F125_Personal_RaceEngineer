import { useCallback, useRef, useState } from 'react';

// The width of an element in pixels, kept up to date. A chart drawn at its real width keeps its text at the same size
// in every window; a scaled one is unreadable in a narrow window and oversized in a wide one.
export function useWidth(initial) {
  const [width, setWidth] = useState(initial);
  const observer = useRef(null);
  const ref = useCallback((element) => {
    observer.current?.disconnect();
    if (!element) return;
    observer.current = new ResizeObserver(([entry]) => setWidth(Math.max(300, Math.round(entry.contentRect.width))));
    observer.current.observe(element);
  }, []);
  return [ref, width];
}
