// Real compiled Uno application executed locally. No USB or physical board use.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import avr from './controller_validation/node_modules/avr8js/dist/cjs/index.js';
const { CPU, avrInstruction, AVRIOPort, AVRTimer, AVRUSART,
  portBConfig, portCConfig, portDConfig, timer0Config, timer1Config, timer2Config, usart0Config } = avr;
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const qa = path.join(root, 'tmp/qa_studio_device');
const build = JSON.parse(fs.readFileSync(path.join(qa, 'build.json'), 'utf8'));
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const binary = fs.readFileSync(path.join(root, build.hex));
assert.equal(sha(binary), build.hex_sha256);
assert.equal(sha(fs.readFileSync(path.join(root, build.source))), build.source_sha256);
function program() {
  const bytes = new Uint8Array(32768);
  let base = 0;
  for (const line of binary.toString().trim().split(/\r?\n/)) {
    assert.equal(line[0], ':');
    const record = Uint8Array.from(line.slice(1).match(/../g), x => parseInt(x, 16));
    assert.equal(record.length, record[0] + 5);assert.equal(record.reduce((sum, x) => sum + x, 0) & 255, 0);
    const offset = (record[1] << 8) | record[2], type = record[3];
    if (type === 0) bytes.set(record.slice(4, -1), base + offset);
    else if (type === 4) base = ((record[4] << 8) | record[5]) * 65536;
    else assert([1, 3, 5].includes(type));
  }
  return new Uint16Array(bytes.buffer);
}
class Uno {
  constructor() {
    this.cpu = new CPU(program(), 2048);
    this.b = new AVRIOPort(this.cpu, portBConfig);this.c = new AVRIOPort(this.cpu, portCConfig);this.d = new AVRIOPort(this.cpu, portDConfig);
    this.timers = [new AVRTimer(this.cpu, timer0Config), new AVRTimer(this.cpu, timer1Config), new AVRTimer(this.cpu, timer2Config)];
    this.serial = new AVRUSART(this.cpu, usart0Config, 16e6);
    this.lines = [];this.pulses = [];this.current = null;this.instructions = 0;
    this.serial.onLineTransmit = line => this.lines.push({ ms: this.ms, line: line.replace(/\r$/, '') });
    this.d.addListener(() => {
      const high = this.cpu.data[portDConfig.PORT] & this.cpu.data[portDConfig.DDR] & 0xfc;
      assert.equal(high & (high - 1), 0, 'At most one solenoid GPIO HIGH');
      const dot = high ? Math.log2(high) - 1 : null;
      if (this.current && this.current.dot !== dot) {
        this.pulses.push({ ...this.current, endMs: this.ms, widthMs: this.ms - this.current.startMs });this.current = null;
      }
      if (dot !== null && !this.current) this.current = { dot, startMs: this.ms };
    });
    for (const [port, config, mask] of [[this.b, portBConfig, 0x0f], [this.c, portCConfig, 0x0c]])
      port.addListener(() => assert.equal(this.cpu.data[config.PORT] & this.cpu.data[config.DDR] & mask, 0, 'Unused motor/die GPIO stays LOW'));
    this.runMs(30);assert(this.has('READY BB1 6'));this.assertOff();
  }
  get ms() { return this.cpu.cycles / 16000; }
  runMs(ms) {
    const end = this.cpu.cycles + Math.ceil(ms * 16000);
    while (this.cpu.cycles < end) { avrInstruction(this.cpu);this.cpu.tick();this.instructions++; }
  }
  send(text, settle = 6) {
    const index = this.lines.length;
    for (const byte of Buffer.from(text, 'ascii')) {
      assert(this.serial.writeByte(byte));this.runMs(.15);
    }
    this.runMs(settle);return this.lines.slice(index).map(x => x.line);
  }
  has(line) { return this.lines.some(x => x.line === line); }
  assertOff() { assert.equal(this.cpu.data[portDConfig.PORT] & 0xfc, 0);assert.equal(this.current, null); }
  arm(sid = '12345678') { assert(this.send(`ARM ${sid}\n`).includes(`ARMED ${sid}`)); }
  ping(sid = '12345678') { this.send(`PING ${sid}\n`, 1); }
  advanceIdleClock(ms) {
    this.assertOff();
    const address = build.timer0_millis_sram_address;
    const value = this.cpu.dataView.getUint32(address, true);
    this.cpu.dataView.setUint32(address, (value + ms) >>> 0, true);
  }
  finishFast(sid, seq, mask) {
    const done = `DONE ${sid} ${seq} ${mask.toString(16).padStart(2, '0').toUpperCase()}`;
    for (let n = 0;n < 12 && !this.has(done);n++) {
      this.ping(sid);
      if (!this.current) this.advanceIdleClock(1001);
      this.runMs(85);
    }
    assert(this.has(done), done);this.assertOff();
  }
}
const checks = [];
let u = new Uno();
u.send('CELL 12345678 1 3F 20\n');u.runMs(50);u.assertOff();
assert(u.has('ERR NOT_ARMED'));assert.equal(u.pulses.length, 0);checks.push('boot and unarmed commands never pulse');
u.arm();
const selection = [];
for (let mask = 0;mask < 64;mask++) {
  const seq = mask + 1, hex = mask.toString(16).padStart(2, '0').toUpperCase(), start = u.pulses.length;
  u.ping();u.send(`CELL 12345678 ${seq} ${hex} 20\n`);u.finishFast('12345678', seq, mask);
  const pulses = u.pulses.slice(start);
  const expected = Array.from({ length: 6 }, (_, i) => i + 1).filter(n => mask & (1 << (n - 1)));
  assert.deepEqual(pulses.map(p => p.dot), expected);
  assert(pulses.every(p => p.widthMs >= 19.8 && p.widthMs <= 20.2));
  selection.push({ mask, expected, gpioDots: pulses.map(p => p.dot) });
}
checks.push('all64 masks select the expected physical GPIO pins, including blank');
const duplicateCount = u.pulses.length;
assert(u.send('CELL 12345678 64 3F 20\n').includes('DONE 12345678 64 3F'));
u.runMs(50);assert.equal(u.pulses.length, duplicateCount);
assert(u.send('CELL 12345678 64 01 20\n').includes('ERR SEQUENCE_REUSE'));
assert(u.send('CELL 12345678 66 01 20\n').includes('ERR SEQUENCE_ORDER'));
checks.push('completed duplicate never re-pulses; sequence reuse and gaps rejected');

// Full1000ms cooldown and pulse widths are separately tested on the unmodified
// real-time16MHz clock, without the selection test's idle millis injections.
u = new Uno();u.arm();u.send('CELL 12345678 1 3F 80\n');
for (let n = 0;n < 35 && !u.has('DONE 12345678 1 3F');n++) { u.runMs(200);u.ping(); }
assert(u.has('DONE 12345678 1 3F'));assert.equal(u.pulses.length, 6);
assert(u.pulses.every(p => p.widthMs >= 79.8 && p.widthMs <= 80.2));
for (let i = 1;i < u.pulses.length;i++) assert(u.pulses[i].startMs - u.pulses[i - 1].endMs >= 1000,
  JSON.stringify({ gapMs: u.pulses[i].startMs - u.pulses[i - 1].endMs, pulses: u.pulses }));
const realTimePulses = u.pulses.slice();checks.push('six80ms pulses have no overlap and at least1000ms OFF interval');

u = new Uno();u.arm();u.runMs(1100);u.send('CELL 12345678 1 01 80\n', 1);
assert(u.current);const stopSentAt = u.ms;u.send('!', 1);u.assertOff();
assert(u.pulses.at(-1).endMs - stopSentAt < 2);u.runMs(8);assert(u.has('STOPPED'));
assert(u.send('ARM 12345678\n').includes('ERR OLD_SESSION'));
u.send('CELL 12345678 2 01 20\n');u.runMs(50);u.assertOff();assert.equal(u.pulses.length, 1);
checks.push('out-of-band STOP cuts an active pulse; stopped session cannot re-arm or replay');

u = new Uno();u.arm();u.send('CELL 12345678 1 3F 20\n');u.runMs(1700);u.assertOff();
assert(u.has('ERR HEARTBEAT_TIMEOUT'));const afterLoss = u.pulses.length;
u.runMs(1500);assert.equal(u.pulses.length, afterLoss);assert(afterLoss <= 1);
checks.push('heartbeat loss cancels an unfinished cell with no later resumption');

for (const command of ['CELL 12345678 1 40 20','CELL 12345678 1 3F 81','CELL 12345678 1 01 19','CELL 12345678 -1 01 20']) {
  u = new Uno();u.arm();assert(u.send(command + '\n').includes('ERR BAD_CELL'));u.runMs(100);u.assertOff();assert.equal(u.pulses.length, 0);
}
checks.push('invalid masks, pulse widths and sequence syntax never energize an output');

u = new Uno();u.arm();u.send('X'.repeat(80) + '\n');u.assertOff();assert(u.has('ERR BAD_LINE'));
u.send('ARM 23456789\n');u.send('CELL 23456789 1 01');u.runMs(270);u.assertOff();assert(u.has('ERR RX_TIMEOUT'));
checks.push('oversized and incomplete serial input aborts without energizing');

// Fault injection: trap only the foreground program in an infinite AVR RJMP.
// Interrupts are left enabled; the unchanged compiled Timer1 ISR must still OFF.
u = new Uno();u.arm();u.runMs(1100);u.send('CELL 12345678 1 01 80\n', 1);
assert(u.current);
for (let n = 0;n < 10 && !(u.cpu.data[95] & 0x80);n++) u.runMs(.01);
assert(u.cpu.data[95] & 0x80, 'Global interrupts enabled at stall injection');
const idleAddress = u.cpu.progMem.length - 1;
u.cpu.progMem[idleAddress] = 0xcfff;u.cpu.pc = idleAddress;
u.runMs(100);u.assertOff();assert.equal(u.pulses.length, 1);
assert(u.pulses[0].widthMs >= 79.8 && u.pulses[0].widthMs <= 80.2);
checks.push('Timer1 ISR ends an80ms pulse even when foreground execution is trapped');

const report = { compiledSource: build, emulator: 'avr8js0.21.1,ATmega328P16MHz application',
  checks, all64Selections: selection, realTimePulses,
  realTimePulseWidthRangeMs: [Math.min(...realTimePulses.map(p => p.widthMs)), Math.max(...realTimePulses.map(p => p.widthMs))],
  minimumRealTimeOffIntervalMs: Math.min(...realTimePulses.slice(1).map((p, i) => p.startMs - realTimePulses[i].endMs)),
  overlappingGPIOHigh: false, realBoardUsed: false, uploadPerformed: false,
  scope: '64selection tests advance millis only during LOW; separate pulse/cooldown/STOP/heartbeat tests use normal clock. Foreground-stall test injects oneRJMP into unused test flash. No bootloader,current,driver,mechanics orUSBlatency model.' };
fs.writeFileSync(path.join(qa, 'emulation.json'), JSON.stringify(report, null, 2));
console.log(JSON.stringify({ checks: checks.length, masks: selection.length, ...Object.fromEntries(['realTimePulseWidthRangeMs', 'minimumRealTimeOffIntervalMs', 'overlappingGPIOHigh', 'realBoardUsed'].map(k => [k, report[k]])) }));
