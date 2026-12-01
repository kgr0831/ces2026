import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {translateKorean,parseDirectBraille,TranslationError,MAX_TEXT_CODEPOINTS} from '../src/core/translation.mjs';

const braille=s=>s.replace(/ /g,'\u2800');
const masks=s=>Array.from(braille(s),c=>c.codePointAt(0)-0x2800);

test('official Liblouis Korean harness: number followed by Hangul',async()=>{
  const result=await translateKorean('2000년');
  assert.equal(result.unicode,braille('⠼⠃⠚⠚⠚ ⠉⠡'));
  assert.deepEqual(result.cells,masks('⠼⠃⠚⠚⠚ ⠉⠡'));
});
test('official Liblouis Korean harness: English contractions',async()=>{
  const result=await translateKorean('unity');assert.equal(result.unicode,'⠥⠝⠰⠽');
  assert(result.warnings.some(w=>w.includes('영문')));
});
test('normal Korean greeting and a supported phrase have known six-dot output',async()=>{
  assert.equal((await translateKorean('안녕하세요')).unicode,'⠣⠒⠉⠻⠚⠠⠝⠬');
  assert.equal((await translateKorean('한글 점자')).unicode,braille('⠚⠒⠈⠮ ⠨⠎⠢⠨'));
});
test('explicit uncontracted profile differs without using fake mappings',async()=>{
  const result=await translateKorean('한글',{grade:'uncontracted'});
  assert.equal(result.unicode,'⠚⠣⠒⠈⠪⠂');assert(result.profile.includes('ko-2006-g1'));
});
test('NFC composition and CRLF preserve logical blank lines',async()=>{
  const result=await translateKorean('가'.normalize('NFD')+'\r\n\r\n나');
  const normalized=await translateKorean('가\n\n나');
  assert.deepEqual(result,normalized);assert.equal(result.lines.length,3);assert.deepEqual(result.lines[1],[]);
  assert.equal(result.unicode.split('\n').length,3);
});
test('leading, repeated and trailing spaces remain blank cells',async()=>{
  const result=await translateKorean('  한글  ');
  assert.deepEqual(result.cells.slice(0,2),[0,0]);assert.deepEqual(result.cells.slice(-2),[0,0]);
  assert.equal((await translateKorean('   ')).cells.length,3);
});
test('tabs become four explicit blank cells with a notice',async()=>{
  const result=await translateKorean('한\t글');
  assert.equal(result.sourceText,'한    글');assert(result.warnings.some(w=>w.includes('탭')));
  assert(result.cells.join(',').includes('0,0,0,0'));
});
test('unsupported emoji, Hanja, isolated jamo and controls fail before printing',async()=>{
  for(const input of ['한글🙂','漢字','ㄱ','\u0000','가\u001b'])
    await assert.rejects(translateKorean(input),e=>e instanceof TranslationError&&e.code==='UNSUPPORTED_CHARACTER');
});
test('empty Korean input is an empty line, not an invented blank cell',async()=>{
  const result=await translateKorean('');assert.deepEqual(result.cells,[]);assert.deepEqual(result.lines,[[]]);
  assert.equal(result.unicode,'');assert(result.warnings.some(w=>w.includes('2024')));
});
test('input bounds and options are explicit',async()=>{
  await assert.rejects(translateKorean('가'.repeat(MAX_TEXT_CODEPOINTS+1)),e=>e.code==='TEXT_TOO_LONG');
  await assert.rejects(translateKorean('가',{grade:'invented'}),e=>e.code==='INVALID_GRADE');
  await assert.rejects(translateKorean(null),e=>e.code==='INPUT_TYPE');
});
test('remaining non-xfail official ko-2006-g2 examples',async()=>{
  for(const [source,expected] of [
    ['불이야!','⠘⠯⠕⠜⠖'],['파란색','⠙⠐⠣⠒⠠⠗⠁'],['동굴','⠊⠿⠈⠯'],
    ['샀다.','⠇⠌⠊⠲'],['진공 청소기','⠨⠟⠈⠿ ⠰⠻⠠⠥⠈⠕']])
    assert.equal((await translateKorean(source)).unicode,braille(expected),source);
});
test('Korean2024article49 selected punctuation matches the official visual table',async()=>{
  for(const [source,expected] of [['.','⠲'],[',','⠐'],['!','⠖'],['?','⠦'],[':','⠐⠂'],['/','⠸⠌'],['-','⠤']])
    assert.equal((await translateKorean(source)).unicode,expected,source);
});
test('Korean2024article40 selected pure-number examples match the official table',async()=>{
  for(const [source,expected] of [['10',[60,1,26]],['99',[60,10,10]],['375',[60,9,27,17]]])
    assert.deepEqual((await translateKorean(source)).cells,expected,source);
});
test('known unreviewed formats are rejected instead of silently giving legacy dots',async()=>{
  for(const source of ['9,375명','5,700,000원','3.14','2026/11/11','12:30','1-2','...','https://example.com'])
    await assert.rejects(translateKorean(source),error=>error.code==='UNREVIEWED_SEQUENCE',source);
  for(const source of ['()','[가]','"한글"','가…나'])
    await assert.rejects(translateKorean(source),error=>error.code==='UNSUPPORTED_CHARACTER',source);
});
test('every modern Hangul syllable is translated without a silent undefined fallback',async()=>{
  const {default:tables}=await import('../vendor/liblouis/tables.mjs');
  const defined=new Set(Array.from(tables['ko-chars.cti'].matchAll(/^sign\s+(.)\s/gmu),match=>match[1]));
  for(let cp=0xac00;cp<=0xd7a3;cp++)assert(defined.has(String.fromCodePoint(cp)),'Upstream has a defined syllable');
  for(let start=0xac00;start<=0xd7a3;start+=1500) {
    const text=Array.from({length:Math.min(1500,0xd7a4-start)},(_,i)=>String.fromCodePoint(start+i)).join(' ');
    const result=await translateKorean(text);
    assert(result.cells.length>0);assert(result.cells.every(mask=>mask>=0&&mask<=63));
  }
});
test('selected Korean2024reference vectors are kept with source-page provenance',async()=>{
  const fixtures=JSON.parse(fs.readFileSync(new URL('./translation-2024-selected.json',import.meta.url),'utf8'));
  for(const fixture of fixtures.accepted)
    assert.deepEqual((await translateKorean(fixture.input)).cells,fixture.expected_masks,fixture.id);
  for(const fixture of fixtures.explicitly_rejected)
    await assert.rejects(translateKorean(fixture.input),error=>error.code===fixture.error_code,fixture.id);
});
test('all64 direct masks round trip through Unicode without bit reversal',()=>{
  const expected=Array.from({length:64},(_,i)=>i);
  const hex=expected.map(mask=>mask.toString(16).padStart(2,'0')).join(' ');
  const parsed=parseDirectBraille(hex);assert.deepEqual(parsed.cells,expected);
  assert.deepEqual(parseDirectBraille(parsed.unicode).cells,expected);
  assert.equal(parsed.unicode.codePointAt(1)-0x2800,1); // dot1 remains bit0
});
test('direct masks accept0x and preserve explicit rows and00 blanks',()=>{
  const result=parseDirectBraille('0x01 0X15 3f\r\n\r\n00');
  assert.deepEqual(result.lines,[[1,21,63],[],[0]]);assert.equal(result.unicode,'⠁⠕⠿\n\n⠀');
});
test('Unicode spaces are blank cells, not separators',()=>{
  assert.deepEqual(parseDirectBraille('⠁ ⠃\n⠀').lines,[[1,0,3],[0]]);
});
test('7/8-dot cells and ambiguous direct data are never silently truncated',()=>{
  for(let mask=64;mask<256;mask++)
    assert.throws(()=>parseDirectBraille(String.fromCodePoint(0x2800+mask)),e=>e.code==='EIGHT_DOT_INPUT');
  for(const input of ['40','FF','01 80'])assert.throws(()=>parseDirectBraille(input),e=>e.code==='MASK_OUT_OF_RANGE');
  for(const input of ['1','-1','0101','0x3F,','01 text'])
    assert.throws(()=>parseDirectBraille(input),e=>e.code==='INVALID_HEX_FORMAT');
  assert.throws(()=>parseDirectBraille('⠁A'),e=>e.code==='MIXED_BRAILLE_INPUT');
});
