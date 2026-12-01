import {spawn} from 'node:child_process';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const electron=require('electron');
const env={...process.env};
delete env.ELECTRON_RUN_AS_NODE;
const child=spawn(electron,['.'],{cwd:new URL('..',import.meta.url),env,stdio:'inherit',windowsHide:false});
child.once('error',error=>{process.stderr.write(error.message+'\n');process.exitCode=1;});
child.once('exit',code=>{process.exitCode=code??1;});
