import {defineConfig,devices} from '@playwright/test';
import path from 'node:path';
import {randomBytes} from 'node:crypto';
const root=path.resolve(__dirname,'../..');
const audit=path.resolve(root,'../PRIVATE');
const python='C:/Python315/python.exe';
const data=path.join(audit,'e2e-data');
const env={...process.env,JWT_SECRET:randomBytes(32).toString('hex'),ACCESS_TOKEN_EXPIRE_MINUTES:'30',AUTH_BCRYPT_ROUNDS:'4',AUTH_DATA_DIR:path.join(data,'auth'),SUPPLIERS_DATA_DIR:path.join(data,'suppliers'),INCIDENTS_DATA_DIR:path.join(data,'incidents'),SUPPLIERS_AUTOSEED:'1',PYTHONPATH:[path.join(audit,'nexova-extra-deps'),path.join(audit,'nexova-deps'),path.join(root,'packages'),path.join(root,'services/api')].join(path.delimiter),NEXT_TELEMETRY_DISABLED:'1'};
export default defineConfig({testDir:'./e2e',timeout:60000,expect:{timeout:20000},fullyParallel:false,workers:1,reporter:'list',outputDir:path.join(audit,'e2e-artifacts'),use:{baseURL:'http://127.0.0.1:3000',channel:'chrome',trace:'off',video:'off',screenshot:'only-on-failure'},projects:[{name:'chrome',use:{...devices['Desktop Chrome'],channel:'chrome'}}],webServer:[{command:`"${python}" -m uvicorn app.main:app --host 127.0.0.1 --port 8000`,cwd:root,env,url:'http://127.0.0.1:8000/docs',reuseExistingServer:false,timeout:120000},{command:'npm run start',cwd:__dirname,env,url:'http://127.0.0.1:3000/login',reuseExistingServer:false,timeout:120000},{command:`"${python}" -m http.server 4173 --bind 127.0.0.1`,cwd:root,env,url:'http://127.0.0.1:4173/index.html',reuseExistingServer:false,timeout:30000}]});
