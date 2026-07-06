import type { AppConfig } from "./types";

declare global {
  interface Window {
    __APP_CONFIG__?: AppConfig;
  }
}

export const APP_CONFIG: AppConfig =
  typeof window !== "undefined" && window.__APP_CONFIG__ ? window.__APP_CONFIG__ : {};
