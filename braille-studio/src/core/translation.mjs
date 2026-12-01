/** Offline six-dot translation. The LGPL Liblouis runtime is loaded on demand. */
export const TRANSLATION_PROFILE = 'Liblouis 3.39.0 · 한국어 약자 표 ko-2006-g2.ctb';
export const MAX_TEXT_CODEPOINTS = 4096;
export const PROFILE_NOTICE = 'Liblouis ko-2006 한국어 표를 사용하며 2024 규정의 기본 문장부호·순수 숫자를 표본 대조했습니다. 전체 규정 검증은 미완료이며 괄호·따옴표·줄임표·숫자 사이 구두점은 지원하지 않습니다.';

export class TranslationError extends Error {
  constructor(code,message,details={}) {
    super(message);this.name='TranslationError';this.code=code;Object.assign(this,details);
  }
}

let enginePromise=null;
async function getEngine() {
  if(!enginePromise)enginePromise=(async()=>{
    const [{default:engine},{default:tables}]=await Promise.all([
      import('../../vendor/liblouis/engine.mjs'),import('../../vendor/liblouis/tables.mjs')]);
    const version=engine.ccall('lou_version','string',[],[]);
    const charSize=engine.ccall('lou_charSize','number',[],[]);
    if(version!=='3.39.0'||charSize!==4)
      throw new TranslationError('ENGINE_VERSION','점자 엔진의 버전 또는 문자 크기가 예상과 다릅니다.');
    // A Vite hot reload may reuse the already imported engine instance.
    if(!engine.FS.analyzePath('/braille-tables').exists)engine.FS.mkdir('/braille-tables');
    for(const [name,contents] of Object.entries(tables))engine.FS.writeFile('/braille-tables/'+name,contents);
    for(const name of ['ko-2006-g1.ctb','ko-2006-g2.ctb'])
      if(!engine.ccall('lou_checkTable','number',['string'],['/braille-tables/'+name]))
        throw new TranslationError('TABLE_LOAD','한국어 점자 표를 불러오지 못했습니다.');
    return engine;
  })().catch(error=>{enginePromise=null;throw error;});
  return enginePromise;
}

function normalizeInput(value) {
  if(typeof value!=='string')throw new TranslationError('INPUT_TYPE','문자열을 입력해 주세요.');
  const normalized=value.replace(/\r\n?/g,'\n').normalize('NFC');
  if(Array.from(normalized).length>MAX_TEXT_CODEPOINTS)
    throw new TranslationError('TEXT_TOO_LONG',`한 번에 ${MAX_TEXT_CODEPOINTS}자까지 변환할 수 있습니다.`);
  return normalized;
}
function makeResult(sourceText,lines,profile,warnings=[]) {
  const cells=lines.flat();
  if(cells.some(mask=>!Number.isInteger(mask)||mask<0||mask>63))
    throw new TranslationError('INVALID_ENGINE_DOTS','6점 범위를 벗어나는 결과가 있습니다.');
  return {cells,unicode:lines.map(line=>line.map(mask=>String.fromCodePoint(0x2800+mask)).join('')).join('\n'),
    lines,profile,warnings,sourceText};
}
function allowedKoreanInput(text) {
  // The public support scope is deliberately smaller than the upstream table.
  // Parentheses/quotes/numeric punctuation are known to need further Korean2024
  // review. Do not silently pass such text through legacy computer-braille rules.
  let offset=0;
  for(const character of text) {
    const cp=character.codePointAt(0);
    if(!(character==='\n'||character==='\t'||character===' '||/[A-Za-z0-9.,!?:/\-]/.test(character)||(cp>=0xac00&&cp<=0xd7a3)))
      throw new TranslationError('UNSUPPORTED_CHARACTER',
        `지원하지 않는 문자 '${character}'가 있습니다. 완성형 한글·영문·숫자와 . , ! ? : - / 문장부호를 사용해 주세요.`,
        {character,index:offset});
    offset+=character.length;
  }
  if(/[0-9][.,:/\-][0-9]/.test(text))
    throw new TranslationError('UNREVIEWED_SEQUENCE','숫자 사이 구두점(자릿점·소수점·날짜·시간 등)은 규정 대조 전입니다. 구두점 없는 숫자 또는 확인한 점자 데이터를 직접 입력해 주세요.');
  if(/\.{2,}|[:/\-]{2,}|\bwww\.|\.(?:com|edu|gov|ini|mil|net|org|doc|xml|xsl|html?|tex|txt|gif|jpg|png|wav|tar|zip)\b/i.test(text))
    throw new TranslationError('UNREVIEWED_SEQUENCE','줄임표·URL·파일명 등 복합 기호는 현재 검증 범위 밖입니다. 확인한 점자 데이터를 직접 입력해 주세요.');
}
function translateLine(engine,text,table) {
  if(text.length===0)return [];
  const codepoints=Array.from(text,c=>c.codePointAt(0));
  const capacity=codepoints.length*16+128;
  const allocations=[];
  const allocate=bytes=>{
    const pointer=engine._malloc(bytes);
    if(!pointer)throw new TranslationError('ENGINE_MEMORY','점자 변환 메모리를 할당하지 못했습니다.');
    allocations.push(pointer);return pointer;
  };
  try {
    const input=allocate((codepoints.length+1)*4),output=allocate(capacity*4),
      inLength=allocate(4),outLength=allocate(4);
    engine.HEAPU32.set(codepoints,input>>>2);
    engine.HEAPU32[(input>>>2)+codepoints.length]=0;
    engine.HEAPU32[inLength>>>2]=codepoints.length;
    engine.HEAPU32[outLength>>>2]=capacity;
    const ok=engine.ccall('lou_translateString','number',
      ['string','number','number','number','number','number','number','number'],
      ['/braille-tables/'+table,input,inLength,output,outLength,0,0,4|64]); // dotsIO | ucBrl
    if(!ok||engine.HEAPU32[inLength>>>2]!==codepoints.length)
      throw new TranslationError('TRANSLATION_FAILED','입력 전체를 점자로 변환하지 못했습니다.');
    const count=engine.HEAPU32[outLength>>>2];
    if(count>capacity)throw new TranslationError('TRANSLATION_OVERFLOW','점자 변환 결과가 너무 깁니다.');
    const masks=[];
    for(const cp of engine.HEAPU32.subarray(output>>>2,(output>>>2)+count)) {
      if(cp===0x20)masks.push(0);
      else if(cp>=0x2800&&cp<=0x283f)masks.push(cp-0x2800);
      else if(cp>=0x2840&&cp<=0x28ff)
        throw new TranslationError('EIGHT_DOT_RESULT','이 입력은 표에서 7·8점을 사용합니다. 현재 장치는 6점만 지원합니다.');
      else throw new TranslationError('NON_BRAILLE_RESULT','점자로 정의되지 않은 변환 결과가 있어 출력을 중단했습니다.');
    }
    return masks;
  } finally {for(const pointer of allocations)engine._free(pointer);}
}

/** grade defaults to the table's Korean contractions, not an invented alphabet. */
export async function translateKorean(input,options={}) {
  let sourceText=normalizeInput(input);allowedKoreanInput(sourceText);
  const warnings=[PROFILE_NOTICE];
  if(sourceText.includes('\t')) {sourceText=sourceText.replace(/\t/g,'    ');warnings.push('탭을 공백 4칸으로 바꿨습니다.');}
  const grade=options.grade??'contracted';
  if(!['contracted','uncontracted'].includes(grade))
    throw new TranslationError('INVALID_GRADE','지원하지 않는 점자 변환 방식입니다.');
  const table=grade==='uncontracted'?'ko-2006-g1.ctb':'ko-2006-g2.ctb';
  const profile=grade==='uncontracted'?'Liblouis 3.39.0 · 한국어 풀어쓰기 표 ko-2006-g1.ctb':TRANSLATION_PROFILE;
  const engine=await getEngine();
  const lines=sourceText.split('\n').map(line=>translateLine(engine,line,table));
  if(/[A-Za-z]/.test(sourceText))warnings.push('영문은 해당 Liblouis 한국어 표에 포함된 영문 규칙으로 변환합니다.');
  return makeResult(sourceText,lines,profile,warnings);
}

/** Accept Unicode6-dot cells, or whitespace-separated two-digit hex masks. */
export function parseDirectBraille(input) {
  const sourceText=normalizeInput(input);
  if(/[\u2800-\u28ff]/u.test(sourceText)) {
    const lines=sourceText.split('\n').map((line,lineIndex)=>{
      const cells=[];
      for(const character of line) {
        const cp=character.codePointAt(0);
        if(character===' ')cells.push(0);
        else if(character==='\t')cells.push(0,0,0,0);
        else if(cp>=0x2800&&cp<=0x283f)cells.push(cp-0x2800);
        else if(cp>=0x2840&&cp<=0x28ff)
          throw new TranslationError('EIGHT_DOT_INPUT',`${lineIndex+1}행에 7·8점을 사용하는 셀이 있습니다. 6점 점자만 입력해 주세요.`);
        else throw new TranslationError('MIXED_BRAILLE_INPUT',`${lineIndex+1}행의 점자 데이터에 일반 문자가 섞여 있습니다.`);
      }
      return cells;
    });
    return makeResult(sourceText,lines,'직접 입력 · 유니코드 6점 점자');
  }
  const lines=sourceText.split('\n').map((line,lineIndex)=>{
    if(!line.trim())return [];
    return line.trim().split(/\s+/u).map(token=>{
      if(!/^(?:0[xX])?[0-9a-fA-F]{2}$/.test(token))
        throw new TranslationError('INVALID_HEX_FORMAT',`${lineIndex+1}행의 '${token}' 형식이 잘못되었습니다. 01 15 3F처럼 16진수 두 자리로 입력해 주세요.`);
      const mask=Number.parseInt(token.replace(/^0[xX]/,''),16);
      if(mask>63)throw new TranslationError('MASK_OUT_OF_RANGE',`${lineIndex+1}행의 '${token}' 값이 6점 범위 00~3F를 벗어납니다.`);
      return mask;
    });
  });
  return makeResult(sourceText,lines,'직접 입력 · 6비트 16진수 마스크');
}
