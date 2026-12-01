// Fetch a pinned official Liblouis build and the matching Korean tables.
// No npm wrapper is used; the application calls the LGPL library C API directly.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const out=path.join(root,'braille-studio/vendor/liblouis');
const engineCommit='a694d1d947d473677b5fe56c0faff360a9ce1a74';
const tableTag='v3.39.0';
const hash=s=>crypto.createHash('sha256').update(s).digest('hex');
async function download(url) {
  const response=await fetch(url);
  if(!response.ok)throw new Error(`Cannot download ${url}: ${response.status}`);
  return await response.text();
}
await fs.mkdir(out,{recursive:true});
const engineUrl=`https://raw.githubusercontent.com/liblouis/js-build/${engineCommit}/build-no-tables-utf32.js`;
const upstream=await download(engineUrl);
const footer='liblouisBuild = liblouisBuild();';
if(upstream.split(footer).length!==2)throw new Error('Unexpected upstream engine footer');
// The SHELL environment leaves all host filesystem/network access unused. Table
// bytes are mounted explicitly in Emscripten's in-memory FS by translation.mjs.
const engine='// Official Liblouis build; see provenance.json and COPYING.LESSER.\n'+
  'const engineMessages = [];\n'+upstream.replace(footer,
    'liblouisBuild = liblouisBuild({ENVIRONMENT:"SHELL",noInitialRun:true,print:function(){},printErr:function(message){if(engineMessages.length<20)engineMessages.push(String(message));}});')+
  '\nexport { engineMessages };\nexport default liblouisBuild;\n';
await fs.writeFile(path.join(out,'engine.mjs'),engine,'utf8');
const tables={};
const pending=['ko-g1.ctb','ko-g2.ctb','ko-2006-g1.ctb','ko-2006-g2.ctb','unicode.dis','unicode-without-blank.dis'];
const records=[];
while(pending.length) {
  const name=pending.shift();
  if(Object.hasOwn(tables,name))continue;
  if(!/^[\w.-]+$/.test(name))throw new Error(`Unexpected include name: ${name}`);
  const url=`https://raw.githubusercontent.com/liblouis/liblouis/${tableTag}/tables/${name}`;
  const contents=await download(url);tables[name]=contents;
  records.push({name,url,sha256:hash(contents),bytes:Buffer.byteLength(contents)});
  for(const include of contents.matchAll(/^\s*include\s+(\S+)/gm))
    if(!Object.hasOwn(tables,include[1]))pending.push(include[1]);
}
await fs.writeFile(path.join(out,'tables.mjs'),
  '// Unmodified upstream table contents, including each license header.\nexport default '+JSON.stringify(tables)+';\n','utf8');
for(const name of ['COPYING.LESSER','COPYING','README'])
  await fs.writeFile(path.join(out,name),await download(`https://raw.githubusercontent.com/liblouis/liblouis/${tableTag}/${name}`),'utf8');
const harnesses={};
for(const name of ['ko-g2_harness.yaml','ko-2006-g2_harness.yaml'])
  harnesses[name]=await download(`https://raw.githubusercontent.com/liblouis/liblouis/${tableTag}/tests/braille-specs/${name}`);
await fs.writeFile(path.join(out,'upstream-tests.json'),JSON.stringify(harnesses,null,2),'utf8');
const provenance={library:'Liblouis',version:'3.39.0',widechar_bytes:4,
  engine:{url:engineUrl,commit:engineCommit,upstream_sha256:hash(upstream),packaged_sha256:hash(engine),
    modifications:['Explicit host-independent SHELL initialization with noInitialRun','Bounded local diagnostics instead of console output','ES module exports']},
  tables:{tag:tableTag,files:records},
  core_source:'https://github.com/liblouis/liblouis/tree/v3.39.0',
  js_build_source:'https://github.com/liblouis/liblouis-js',
  license:'Liblouis LGPL-2.1-or-later; table license/copyright headers retained. Emscripten generated runtime originates upstream.',
  validation_scope:'Korean tables supplied by Liblouis, not a claim of exhaustive conformance to the Korean2024code.'};
await fs.writeFile(path.join(out,'provenance.json'),JSON.stringify(provenance,null,2),'utf8');
console.log(JSON.stringify({out,tables:records.length,engineVersion:provenance.version,engineCommit}));
