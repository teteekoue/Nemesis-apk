import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({ build: { target: 'chrome80' }, plugins: [react()], server: { host: '0.0.0.0', allowedHosts: ['.e2b.app'], proxy: { '/api': { target: 'http://127.0.0.1:8765', changeOrigin: false } } } });
