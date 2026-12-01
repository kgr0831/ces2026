// Offline integration: real translator + USB controller + compiled Uno HEX.
// This fake serial port never loads SerialPort or touches a physical USB device.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { EventEmitter } from 'node:events';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { translateKorean } from '../braille-studio/src/core/translation.mjs';
import { layoutBraille, dotPosition } from '../braille-studio/src/core/layout.mjs';
import deviceModule from '../braille-studio/src/main/device.cjs';
import avr from './controller_validation/node_modules/avr8js/dist/cjs/index.js';

const { BrailleDevice } = deviceModule;
const { CPU, avrInstruction, AVRIOPort, AVRTimer, AVRUSART,
  portBConfig, portCConfig, portDConfig, timer0Config, timer1Config, timer2Config, usart0Config } = avr;
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const qa = path.join(root, 'tmp/qa_studio_device');
const build = JSON.parse(fs.readFileSync(path.join(qa, 'build.json'), 'utf8'));
const buildPath = value => path.join(root, ...value.split(/[\\/]/));
const sha = value => crypto.createHash('sha256').update(value).digest('hex');
const binary = fs.readFileSync(buildPath(build.hex));
assert.equal(sha(binary), build.hex_sha256, 'Recompile when the HEX changes');
assert.equal(sha(fs.readFileSync(buildPath(build.source))), build.source_sha256, 'Recompile when the sketch changes');

function loadHex() {
  const bytes = new Uint8Array(32768);
  let base = 0;
  for (const line of binary.toString().trim().split(/\r?\n/)) {
    assert.equal(line[0], ':');
    const record = Uint8Array.from(line.slice(1).match(/../g), value => parseInt(value, 16));
    assert.equal(record.length, record[0] + 5);
    assert.equal(record.reduce((sum, value) => sum + value, 0) & 255, 0);
    const offset = (record[1] << 8) | record[2], type = record[3];
    if (type === 0) bytes.set(record.slice(4, -1), base + offset);
    else if (type === 4) base = ((record[4] << 8) | record[5]) * 65536;
    else assert([1, 3, 5].includes(type));
  }
  return new Uint16Array(bytes.buffer);
}

class CompiledUnoPort extends EventEmitter {
  constructor(config) {
    super();this.config = config;this.isOpen = false;this.writes = [];this.lines = [];
    this.input = [];this.drains = [];this.timer = null;this.pulses = [];this.current = null;this.line = '';
    this.cpu = new CPU(loadHex(), 2048);
    this.b = new AVRIOPort(this.cpu, portBConfig);this.c = new AVRIOPort(this.cpu, portCConfig);this.d = new AVRIOPort(this.cpu, portDConfig);
    this.timers = [new AVRTimer(this.cpu, timer0Config), new AVRTimer(this.cpu, timer1Config), new AVRTimer(this.cpu, timer2Config)];
    this.serial = new AVRUSART(this.cpu, usart0Config, 16e6);
    this.serial.onByteTransmit = byte => {
      this.line += String.fromCharCode(byte);
      if (byte === 10) { this.lines.push({ ms: this.ms, line: this.line.trim() });this.line = ''; }
      // Deliberately fragment every byte: the production controller must buffer
      // complete ASCII lines rather than treating each USB chunk as a reply.
      this.emit('data', Buffer.from([byte]));
    };
    this.d.addListener(() => {
      const high = this.cpu.data[portDConfig.PORT] & this.cpu.data[portDConfig.DDR] & 0xfc;
      assert.equal(high & (high - 1), 0, 'Only one solenoid GPIO may be HIGH');
      const dot = high ? Math.log2(high) - 1 : null;
      if (this.current && this.current.dot !== dot) {
        this.pulses.push({ ...this.current, endMs: this.ms, widthMs: this.ms - this.current.startMs });this.current = null;
      }
      if (dot !== null && !this.current) this.current = { dot, startMs: this.ms };
    });
    for (const [port, config, mask] of [[this.b, portBConfig, 0x0f], [this.c, portCConfig, 0x0c]])
      port.addListener(() => assert.equal(this.cpu.data[config.PORT] & this.cpu.data[config.DDR] & mask, 0, 'Unused motor/die outputs stay LOW'));
  }
  get ms() { return this.cpu.cycles / 16000; }
  open(callback) {
    this.isOpen = true;this.wallTarget = performance.now();
    queueMicrotask(() => { callback();this.pump(); });
  }
  pump() {
    if (!this.isOpen) return;
    const end = this.cpu.cycles + 160000; //10ms at16MHz; no injected millis or altered flash.
    while (this.cpu.cycles < end) {
      if (this.input.length && !this.serial.rxBusy && this.serial.writeByte(this.input[0])) this.input.shift();
      avrInstruction(this.cpu);this.cpu.tick();
    }
    if (!this.input.length && !this.serial.rxBusy)
      for (const callback of this.drains.splice(0)) queueMicrotask(callback);
    this.wallTarget += 10;
    this.timer = setTimeout(() => this.pump(), Math.max(0, this.wallTarget - performance.now()));
  }
  write(text, callback) {
    if (!this.isOpen) { queueMicrotask(() => callback(new Error('Virtual port is closed')));return; }
    this.writes.push({ ms: this.ms, text: text.trim() });
    this.input.push(...Buffer.from(text, 'ascii'));queueMicrotask(callback);
  }
  drain(callback) {
    if (!this.input.length && !this.serial.rxBusy) queueMicrotask(callback);
    else this.drains.push(callback);
  }
  close(callback) {
    this.isOpen = false;clearTimeout(this.timer);
    for (const drain of this.drains.splice(0)) queueMicrotask(drain);
    queueMicrotask(callback);
  }
  assertOff() { assert.equal(this.cpu.data[portDConfig.PORT] & 0xfc, 0);assert.equal(this.current, null); }
}

const input = '가 나';
const translation = await translateKorean(input);
assert.deepEqual(translation.cells, [43, 0, 9], 'Known Korean contraction plus explicit blank');
const plan = layoutBraille(translation.lines);
const events = [];
let port;
const device = new BrailleDevice({
  enumeratePorts: async () => [{ path: 'AVR8JS_COMPILED_UNO', manufacturer: 'local emulator; no real USB' }],
  makePort: config => (port = new CompiledUnoPort(config)),
});
device.on('event', event => events.push(event));
const cells = [];
try {
  const connection = await device.connect('AVR8JS_COMPILED_UNO');
  assert.equal(connection.ready, true);assert.equal(connection.armed, false);
  assert.equal(port.writes.some(write => /^(?:ARM|CELL) /.test(write.text)), false);
  for (const cell of plan.cells) {
    const pulseStart = port.pulses.length;
    const result = await device.printCell({ mask: cell.mask, pulseMs: 20 });
    port.assertOff();assert.equal(result.mask, cell.mask);
    const pulses = port.pulses.slice(pulseStart);
    const expected = [1, 2, 3, 4, 5, 6].filter(dot => cell.mask & (1 << (dot - 1)));
    assert.deepEqual(pulses.map(pulse => pulse.dot), expected);
    assert(pulses.every(pulse => pulse.widthMs >= 19.8 && pulse.widthMs <= 20.2));
    const dotEvents = events.filter(event => event.type === 'dot' && event.sequence === result.sequence);
    assert.deepEqual(dotEvents.map(event => [event.dot, event.on]), expected.flatMap(dot => [[dot, true], [dot, false]]));
    const previewMask = dotEvents.filter(event => !event.on).reduce((mask, event) => mask | (1 << (event.dot - 1)), 0);
    assert.equal(previewMask, cell.mask, 'GPIO replies reconstruct the same2D preview mask');
    cells.push({ index: cell.index, mask: cell.mask, sequence: result.sequence, gpioDots: pulses.map(pulse => pulse.dot),
      previewDotsMm: expected.map(dot => ({ dot, ...dotPosition(cell, dot) })) });
    // No automatic feed or next CELL: completion must leave the device idle
    // until the caller explicitly requests another manually positioned cell.
    const count = port.pulses.length;await delay(100);assert.equal(port.pulses.length, count);
    assert.equal(port.writes.filter(write => write.text.startsWith('CELL ')).length, cell.index + 1);
  }
  assert.equal(events.filter(event => event.type === 'cellDone').length, plan.cells.length);
  const normalPulses = port.pulses.slice();
  for (let index = 1;index < normalPulses.length;index++)
    assert(normalPulses[index].startMs - normalPulses[index - 1].endMs >= 1000);

  const interrupted = device.printCell({ mask: 63, pulseMs: 80 });
  const rejected = assert.rejects(interrupted, { code: 'STOPPED' });
  const deadline = Date.now() + 4000;
  while (!port.current && Date.now() < deadline) await delay(2);
  assert(port.current, 'An actual compiled GPIO pulse must start before testing STOP');
  const stopAt = port.ms;const stopped = await device.stop();await rejected;
  port.assertOff();assert.equal(stopped.armed, false);
  const cutAt = port.pulses.at(-1).endMs;
  assert(cutAt - stopAt < 20, 'STOP crosses the paced UART pump and cuts the active GPIO');
  assert.equal(events.filter(event => event.type === 'cellDone').length, plan.cells.length);
  const oldSession = port.writes.find(write => write.text.startsWith('ARM ')).text;
  await device.printCell({ mask: 1, pulseMs: 20 });port.assertOff();
  assert.notEqual(port.writes.filter(write => write.text.startsWith('ARM ')).at(-1).text, oldSession);
  assert.equal(events.filter(event => event.type === 'error').length, 0);

  const report = {
    input, translatedUnicode: translation.unicode, masks: translation.cells, cells,
    firmwareSourceSha256: build.source_sha256, firmwareHexSha256: build.hex_sha256,
    normalPulseWidthsMs: normalPulses.map(pulse => pulse.widthMs),
    minimumOffIntervalMs: Math.min(...normalPulses.slice(1).map((pulse, index) => pulse.startMs - normalPulses[index].endMs)),
    stopObservedCutoffMs: cutAt - stopAt, serialWrites: port.writes, serialReplies: port.lines,
    checks: ['Korean offline translation matches known masks', 'connect never ARM/CELL',
      'production BrailleDevice talks to compiled Uno HEX over byte-fragmented fakeSerial',
      'all requested GPIO dots match DOT events and2D coordinates', 'blank cell completes without a pulse',
      'DONE is required and no next cell prints automatically', 'normal1s OFF spacing and20ms pulse widths',
      'STOP cuts a real emulated GPIO pulse and rejects incomplete cell', 'explicit next print uses a fresh session'],
    realBoardUsed: false, uploadPerformed: false,
    scope: 'Real translator/controller/compiled16MHz application; no clock or flash injection. Fake UART paced to wall time. Does not exercise Electron IPC/React, bootloader, USB OS drivers, coil current, thermal behavior or mechanics.',
  };
  fs.writeFileSync(path.join(qa, 'roundtrip.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify({ input, masks: translation.cells, cells: cells.length, checks: report.checks.length,
    minimumOffIntervalMs: report.minimumOffIntervalMs, stopObservedCutoffMs: report.stopObservedCutoffMs, realBoardUsed: false }));
} finally { await device.disconnect(); }
