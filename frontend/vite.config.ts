import path from 'node:path';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig, loadEnv } from 'vite';

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const rootEnv = loadEnv(mode, path.resolve(import.meta.dirname, '..'), '');
  const environment = (
    rootEnv.VITE_ENVIRONMENT ||
    rootEnv.ENVIRONMENT ||
    process.env.VITE_ENVIRONMENT ||
    process.env.ENVIRONMENT ||
    'development'
  )
    .trim()
    .toLowerCase();

  return {
    plugins: [react(), tailwindcss()],
    define: {
      'import.meta.env.VITE_ENVIRONMENT': JSON.stringify(environment),
    },
    server: {
      host: '0.0.0.0',
      port: 5173,
    },
    preview: {
      host: '0.0.0.0',
      port: 5173,
    },
  };
});
