// Minimal WakeLockSentinel type for the screen-wake-lock API. Some Next.js
// builds don't ship the lib.dom type. Augmenting the global so we can store
// the sentinel reference without `any`.

declare global {
  interface WakeLockSentinel {
    released: boolean;
    type: "screen";
    release(): Promise<void>;
  }
}

export {};
