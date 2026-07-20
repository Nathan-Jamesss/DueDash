import "@testing-library/jest-dom";

// jsdom does not implement ResizeObserver, which recharts' ResponsiveContainer
// requires. Minimal no-op stub so recharts-based components render in tests.
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
