import { defineConfig } from '@playwright/test';
import base from './playwright.config';

export default defineConfig({
  ...base,
  testMatch: 'sender.spec.ts',
  webServer: (base.webServer as any[]).map(server => ({ ...server, env: {
    ...server.env, PHISLENS_DNS_ENABLED: 'false', PHISLENS_SAFE_BROWSING_ENABLED: 'false',
    PHISLENS_TRUSTED_DOMAINS: 'example.com',
  }})),
});
