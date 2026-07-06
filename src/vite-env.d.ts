/// <reference types="vite/client" />

interface AppConfig {
  marketDataProxyUrl?: string;
  marketDataProxyPath?: string;
  brokerApiBaseUrl?: string;
  brokerApiPath?: string;
  mt5BridgeUrl?: string;
  mt5BridgePath?: string;
  economicCalendarUrl?: string;
  economicCalendarPath?: string;
}

declare const __APP_CONFIG__: AppConfig;

interface Window {
  __APP_CONFIG__?: AppConfig;
}
