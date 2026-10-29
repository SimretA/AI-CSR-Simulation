import { defineConfig, loadEnv } from 'vite';
import { defineConfig as defineTestConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
export default defineConfig(({mode})=>{ const env=loadEnv(mode,'.','CSAT_'); return defineTestConfig({ plugins:[react()], server:{strictPort:true,proxy:{'/api':{target:env.CSAT_API_TARGET||'http://127.0.0.1:8000',changeOrigin:false}}},test:{environment:'jsdom',setupFiles:'./src/test/setup.ts',restoreMocks:true,include:['src/**/*.test.{ts,tsx}']} }); });