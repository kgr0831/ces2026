import React from 'react';
import {createRoot} from 'react-dom/client';
import {App} from './App';
import './fonts.css';
import './style.css';

createRoot(document.getElementById('root')!).render(<App/>);

// 설치형 웹앱(PWA): 배포한 http(s) 페이지에서만 등록한다. 데스크톱 앱(file://)과 개발 서버에서는 쓰지 않는다.
if(import.meta.env.PROD&&/^https?:$/.test(location.protocol)&&'serviceWorker' in navigator&&!window.studioDesktop){
  const link=document.createElement('link');link.rel='manifest';link.href='./manifest.webmanifest';document.head.append(link);
  addEventListener('load',()=>{navigator.serviceWorker.register('./sw.js').catch(()=>{});});
}
