const test = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const { BrailleDevice } = require('../src/main/device.cjs');

class FakePort extends EventEmitter {
  constructor(config) { super();this.config = config;this.isOpen = false;this.writes = [];this.session = null;this.autoDone = true; }
  open(callback) {
    this.isOpen = true;queueMicrotask(() => { callback();this.emit('data', Buffer.from('READY BB1 6\n')); });
  }
  write(text, callback) {
    this.writes.push(text);
    queueMicrotask(() => {
      callback();
      if (text.startsWith('ARM ')) { this.session = text.trim().slice(4);this.reply(`ARMED ${this.session}`); }
      if (text.startsWith('CELL ') && this.autoDone) {
        const [, sid, seq, mask] = text.trim().split(' ');
        this.reply(`BEGIN ${sid} ${seq} ${mask}`);
        for (let bit = 0;bit < 6;bit++) if (parseInt(mask, 16) & (1 << bit)) {
          this.reply(`DOT ${sid} ${seq} ${bit + 1} 1`);this.reply(`DOT ${sid} ${seq} ${bit + 1} 0`);
        }
        this.reply(`DONE ${sid} ${seq} ${mask}`);
      }
      if (text.includes('!')) this.reply('STOPPED');
    });
  }
  drain(callback) { queueMicrotask(() => callback()); }
  close(callback) { this.isOpen = false;queueMicrotask(() => { this.emit('close');callback(); }); }
  reply(line) { this.emit('data', Buffer.from(line + '\n')); }
}
function fixture() {
  let port;
  const device = new BrailleDevice({
    enumeratePorts: async () => [{ path: 'TEST_UNO', manufacturer: 'test fixture' }],
    makePort: config => (port = new FakePort(config)),
  });
  const events = [];device.on('event', event => events.push(event));
  return { device, events, get port() { return port; } };
}
const turn = () => new Promise(resolve => setImmediate(resolve));

test('USB listing/opening never arms or prints', async t => {
  const f = fixture();t.after(() => f.device.disconnect());
  assert.deepEqual(await f.device.listPorts(), [{ path: 'TEST_UNO', manufacturer: 'test fixture', vendorId: undefined, productId: undefined }]);
  const state = await f.device.connect('TEST_UNO');
  assert.deepEqual(state, { connected: true, ready: true, path: 'TEST_UNO', armed: false });
  assert.equal(f.port.config.autoOpen, false);
  assert.deepEqual(f.port.writes, []);
});
test('unlisted paths are rejected before creating a port', async () => {
  const f = fixture();
  await assert.rejects(f.device.connect('NOT_A_PORT'), { code: 'PORT_NOT_FOUND' });
  assert.equal(f.port, undefined);
});
test('one-cell output resolves on matching DONE and emits dot events', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');
  const result = await f.device.printCell({ mask: 0x15 });
  assert.deepEqual(result, { sequence: 1, mask: 0x15, pulseMs: 20 });
  const writes = f.port.writes;
  assert.match(writes[0], /^ARM [A-F0-9]{8}\n$/);
  assert.match(writes[1], /^CELL [A-F0-9]{8} 1 15 20\n$/);
  assert.deepEqual(f.events.filter(e => e.type === 'dot').map(e => [e.dot, e.on]), [[1, true], [1, false], [3, true], [3, false], [5, true], [5, false]]);
  assert.equal(f.events.filter(e => e.type === 'cellDone').length, 1);
});
test('invalid masks and pulse widths never write commands', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');
  for (const mask of [-1, 64, 1.5, NaN]) await assert.rejects(f.device.printCell({ mask }), { code: 'BAD_MASK' });
  for (const pulseMs of [0, 19, 81, Infinity]) await assert.rejects(f.device.printCell({ mask: 1, pulseMs }), { code: 'BAD_PULSE' });
  assert.deepEqual(f.port.writes, []);
});
test('BEGIN does not complete a cell and concurrent output is rejected', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');f.port.autoDone = false;
  const job = f.device.printCell({ mask: 1 });await turn();
  await assert.rejects(f.device.printCell({ mask: 2 }), { code: 'BUSY' });
  let done = false;job.then(() => { done = true; });
  f.port.reply(`BEGIN ${f.port.session} 1 01`);await turn();assert.equal(done, false);
  f.port.reply(`DONE ${f.port.session} 1 01`);
  assert.equal((await job).mask, 1);
});
test('STOP rejects an in-flight cell and requires a fresh session', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');f.port.autoDone = false;
  const job = f.device.printCell({ mask: 63 });const rejected = assert.rejects(job, { code: 'STOPPED' });await turn();
  const oldSession = f.port.session;
  const stopped = await f.device.stop();await rejected;
  assert.equal(stopped.armed, false);assert(f.port.writes.includes('!\n'));
  f.port.autoDone = true;
  await f.device.printCell({ mask: 1 });assert.notEqual(f.port.session, oldSession);
});
test('USB removal rejects the cell instead of reporting completion', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');f.port.autoDone = false;
  const job = f.device.printCell({ mask: 1 });const rejected = assert.rejects(job, { code: 'PORT_CLOSED' });await turn();
  f.port.isOpen = false;f.port.emit('close');await rejected;
  assert.equal(f.device.snapshot().connected, false);
  assert.equal(f.events.some(e => e.type === 'cellDone'), false);
});
test('a stale or wrong-session DONE cannot complete a new cell', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');f.port.autoDone = false;
  const job = f.device.printCell({ mask: 2 });await turn();
  let done = false;job.then(() => { done = true; });
  f.port.reply('DONE 00000000 1 02');await turn();assert.equal(done, false);
  f.port.reply(`DONE ${f.port.session} 1 02`);await job;
});
test('STOP while ARM is pending prevents the subsequent CELL write', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');
  f.port.write = function(text, callback) {
    this.writes.push(text);queueMicrotask(() => {
      callback();
      if (text.startsWith('ARM ')) this.session = text.trim().slice(4); // delayed ARMED
      if (text.includes('!')) this.reply('STOPPED');
    });
  };
  const job = f.device.printCell({ mask: 1 });const rejected = assert.rejects(job, { code: 'STOPPED' });
  await turn();const oldSession = f.port.session;
  await f.device.stop();await rejected;
  f.port.reply(`ARMED ${oldSession}`);await turn();
  assert.equal(f.port.writes.some(text => text.startsWith('CELL ')), false);
  assert.equal(f.device.snapshot().armed, false);
});
test('fragmented serial lines still require a whole matching completion', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');f.port.autoDone = false;
  const job = f.device.printCell({ mask: 4 });await turn();let done = false;
  job.then(() => { done = true; });
  f.port.emit('data', Buffer.from(`DONE ${f.port.session} 1 `));await turn();assert.equal(done, false);
  f.port.emit('data', Buffer.from('04\r\n'));await job;
  assert.equal(f.events.filter(e => e.type === 'cellDone').length, 1);
});
test('repeated STOP clicks share one stop request', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');
  const first = f.device.stop();const second = f.device.stop();assert.equal(first, second);
  await Promise.all([first, second]);
  assert.equal(f.port.writes.filter(text => text === '!\n').length, 1);
});
test('concurrent connect clicks cannot open two serial ports', async t => {
  const f = fixture();t.after(() => f.device.disconnect());let release;
  f.device.enumeratePorts = () => new Promise(resolve => { release = resolve; });
  const first = f.device.connect('TEST_UNO');
  await assert.rejects(f.device.connect('TEST_UNO'), { code: 'BUSY' });
  release([{ path: 'TEST_UNO' }]);await first;
  assert.equal(f.device.snapshot().path, 'TEST_UNO');
});
test('STOP while enumerating cancels a connect before any port is created', async () => {
  const f = fixture();let release;
  f.device.enumeratePorts = () => new Promise(resolve => { release = resolve; });
  const connection = f.device.connect('TEST_UNO');const rejected = assert.rejects(connection, { code: 'CANCELLED' });
  await f.device.stop();release([{ path: 'TEST_UNO' }]);await rejected;
  assert.equal(f.port, undefined);assert.equal(f.device.snapshot().connected, false);
});

test('a pending STOP blocks both output and reconnect until STOPPED', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');
  const originalWrite = f.port.write;
  f.port.write = function(text, callback) {
    if (text === '!\n') { this.writes.push(text);queueMicrotask(callback); }
    else originalWrite.call(this, text, callback);
  };
  const stopped = f.device.stop();await turn();
  await assert.rejects(f.device.printCell({ mask: 1 }), { code: 'BUSY' });
  await assert.rejects(f.device.connect('TEST_UNO'), { code: 'BUSY' });
  assert.deepEqual(f.port.writes, ['!\n']);
  f.port.reply('STOPPED');await stopped;
  await f.device.printCell({ mask: 2 });
  assert.equal(f.events.filter(event => event.type === 'cellDone').length, 1);
});

test('unacknowledged STOP closes the port and requires an explicit reconnect', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');
  const oldPort = f.port;
  oldPort.write = function(text, callback) { this.writes.push(text);queueMicrotask(callback); };
  await assert.rejects(f.device.stop(), { code: 'DEVICE_TIMEOUT' });
  assert.deepEqual(f.device.snapshot(), { connected: false, ready: false, path: null, armed: false });
  assert.equal(oldPort.isOpen, false);
  oldPort.reply('READY BB1 6');assert.equal(f.device.snapshot().ready, false);
  await assert.rejects(f.device.printCell({ mask: 1 }), { code: 'NOT_READY' });
  await f.device.connect('TEST_UNO');await f.device.printCell({ mask: 1 });
  assert.notEqual(f.port, oldPort);
});

test('STOP write failure also closes the connection instead of accepting another ARM', async t => {
  const f = fixture();t.after(() => f.device.disconnect());await f.device.connect('TEST_UNO');
  const oldPort = f.port;
  oldPort.write = function(text, callback) {
    this.writes.push(text);queueMicrotask(() => callback(Object.assign(new Error('fixture write failed'), { code: 'EIO' })));
  };
  await assert.rejects(f.device.stop(), { code: 'EIO' });
  assert.equal(oldPort.isOpen, false);assert.equal(f.device.snapshot().ready, false);
  await assert.rejects(f.device.printCell({ mask: 1 }), { code: 'NOT_READY' });
  assert.equal(oldPort.writes.some(text => text.startsWith('ARM ')), false);
});
