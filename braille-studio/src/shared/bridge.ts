export type ArtifactSaveOptions = { kind: 'holder-pack' } | { kind: 'braille-data'; text: string };

// 데스크톱 앱에만 있다. USB 통신은 웹과 앱 모두 Web Serial(core/printer.mjs)을 쓴다.
export type StudioDesktopBridge = {
  saveArtifact(options: ArtifactSaveOptions): Promise<boolean>;
};

declare global {
  interface Window {
    studioDesktop?: StudioDesktopBridge;
  }
}
