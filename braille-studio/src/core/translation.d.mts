export interface TranslationResult {
  cells:number[];
  unicode:string;
  lines:number[][];
  profile:string;
  warnings:string[];
  sourceText:string;
}
export const TRANSLATION_PROFILE:string;
export const PROFILE_NOTICE:string;
export const MAX_TEXT_CODEPOINTS:number;
export class TranslationError extends Error {
  code:string;
  character?:string;
  index?:number;
  constructor(code:string,message:string,details?:Record<string,unknown>);
}
export function translateKorean(input:string,options?:{grade?:'contracted'|'uncontracted'}):Promise<TranslationResult>;
export function parseDirectBraille(input:string):TranslationResult;
