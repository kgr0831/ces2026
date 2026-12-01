export type SerialPortInfo = {
  path: string;
  manufacturer?: string;
  vendorId?: string;
  productId?: string;
};

export type DeviceConnection = {
  connected: boolean;
  ready: boolean;
  path: string | null;
  armed: boolean;
};

export type CellPrintResult = {
  sequence: number;
  mask: number;
  pulseMs: number;
};

export type ArtifactSaveOptions = { kind: 'holder-pack' } | { kind: 'braille-data'; text: string };

export type DeviceEvent =
  | ({ type: 'connection' } & DeviceConnection)
  | { type: 'ready'; protocol: 'BB1'; pins: 6 }
  | { type: 'dot'; dot: number; on: boolean; sequence: number }
  | ({ type: 'cellDone' } & CellPrintResult)
  | { type: 'stopped' }
  | { type: 'error'; message: string; code?: string }
  | { type: 'log'; line: string };

export type BrailleDeviceBridge = {
  listPorts(): Promise<SerialPortInfo[]>;
  connect(path: string): Promise<DeviceConnection>;
  disconnect(): Promise<DeviceConnection>;
  printCell(options: { mask: number; pulseMs?: number }): Promise<CellPrintResult>;
  stop(): Promise<DeviceConnection>;
  saveArtifact(options: ArtifactSaveOptions): Promise<boolean>;
  onEvent(callback: (event: DeviceEvent) => void): () => void;
};

declare global {
  interface Window {
    brailleDevice?: BrailleDeviceBridge;
  }
}
