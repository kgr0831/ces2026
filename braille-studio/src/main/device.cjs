const { EventEmitter } = require('node:events');
const { randomBytes } = require('node:crypto');

function deviceError(code, message) {
  const error = new Error(message);
  error.code = code;
  return error;
}
function deadline(promise, ms, code, message) {
  let timer;
  return Promise.race([
    promise,
    new Promise((_, reject) => { timer = setTimeout(() => reject(deviceError(code, message)), ms); }),
  ]).finally(() => clearTimeout(timer));
}

class BrailleDevice extends EventEmitter {
  constructor(options = {}) {
    super();
    this.makePort = options.makePort ?? (config => new (require('serialport').SerialPort)(config));
    this.enumeratePorts = options.enumeratePorts ?? (() => require('serialport').SerialPort.list());
    this.state = { connected: false, ready: false, path: null, armed: false };
    this.port = null;
    this.generation = 0;
    this.session = null;
    this.sequence = 0;
    this.input = '';
    this.connecting = false;
    this.connectEpoch = 0;
    this.operation = false;
    this.waiters = new Map();
    this.pending = null;
    this.stopPromise = null;
    this.stopping = false;
    this.helloTimer = null;
    this.heartbeat = null;
  }
  snapshot() { return { ...this.state }; }
  publish(event) { this.emit('event', event); }
  connection() { this.publish({ type: 'connection', ...this.snapshot() }); }
  async listPorts() {
    const ports = await this.enumeratePorts();
    return ports.filter(p => typeof p.path === 'string' && p.path.length <= 256).map(p => ({
      path: p.path, manufacturer: p.manufacturer, vendorId: p.vendorId, productId: p.productId,
    }));
  }
  waiter(key, ms, message) {
    if (this.waiters.has(key)) throw deviceError('BUSY', 'A device request is already waiting.');
    let entry;
    const promise = new Promise((resolve, reject) => {
      entry = { resolve, reject, timer: setTimeout(() => {
        this.waiters.delete(key);
        reject(deviceError('DEVICE_TIMEOUT', message));
      }, ms) };
      this.waiters.set(key, entry);
    });
    // Register before writing so an immediate reply cannot be missed.
    return promise;
  }
  settle(key, value, error) {
    const entry = this.waiters.get(key);
    if (!entry) return;
    clearTimeout(entry.timer);this.waiters.delete(key);
    if (error) entry.reject(error);else entry.resolve(value);
  }
  rejectRequests(error, exceptKey) {
    for (const key of [...this.waiters.keys()]) if (key !== exceptKey) this.settle(key, undefined, error);
    if (this.pending) {
      const pending = this.pending;this.pending = null;clearTimeout(pending.timer);pending.reject(error);
    }
  }
  clearSession() {
    clearInterval(this.heartbeat);this.heartbeat = null;
    this.session = null;this.sequence = 0;this.state.armed = false;
  }
  async rawWrite(port, text, timeout = 700) {
    if (!port?.isOpen) throw deviceError('NOT_CONNECTED', 'The USB serial port is not open.');
    return deadline(new Promise((resolve, reject) => {
      port.write(text, error => {
        if (error) { reject(error);return; }
        port.drain(error => error ? reject(error) : resolve());
      });
    }), timeout, 'WRITE_TIMEOUT', 'The USB write was not confirmed. Do not retry a cell automatically.');
  }
  async send(text) {
    if (!/^[\x20-\x7e]{1,31}$/.test(text)) throw deviceError('BAD_COMMAND', 'Invalid device command.');
    return this.rawWrite(this.port, `${text}\n`);
  }
  async connect(portPath) {
    if (this.stopping) throw deviceError('BUSY', 'Wait for STOP to finish before reconnecting.');
    if (this.connecting) throw deviceError('BUSY', 'A USB connection is already being opened.');
    this.connecting = true;
    const epoch = ++this.connectEpoch;
    let ownsPort = false;
    try {
      if (typeof portPath !== 'string' || !(await this.listPorts()).some(p => p.path === portPath))
        throw deviceError('PORT_NOT_FOUND', 'Choose a port from the current USB port list.');
      if (epoch !== this.connectEpoch) throw deviceError('CANCELLED', 'Connection cancelled.');
      await this.disconnectPort(false);
      if (epoch !== this.connectEpoch) throw deviceError('CANCELLED', 'Connection cancelled.');
      const generation = ++this.generation;
      const port = this.makePort({ path: portPath, baudRate: 115200, autoOpen: false });
      this.port = port;this.input = '';ownsPort = true;
      this.state = { connected: false, ready: false, path: portPath, armed: false };
      const ready = this.waiter('ready', 7000, 'Uno did not announce READY BB1 6. Check the uploaded sketch and close Arduino Serial Monitor.');
      // Avoid an unhandled rejection if opening fails before awaiting READY.
      ready.catch(() => {});
      port.on('data', data => {
        if (generation === this.generation && this.port === port) this.receive(data);
      });
      port.on('error', error => {
        if (generation === this.generation && this.port === port) this.portFailed(error);
      });
      port.on('close', () => {
        if (generation === this.generation && this.port === port)
          this.portFailed(deviceError('PORT_CLOSED', 'The USB device disconnected. The current cell may be incomplete.'));
      });
      await deadline(new Promise((resolve, reject) => {
        port.open(error => {
          if (generation !== this.generation || epoch !== this.connectEpoch) {
            if (port.isOpen) port.close(() => {});
            reject(deviceError('CANCELLED', 'Connection cancelled.'));return;
          }
          error ? reject(error) : resolve();
        });
      }), 4000, 'OPEN_TIMEOUT', 'The selected USB port could not be opened.');
      this.state.connected = true;this.connection();
      this.helloTimer = setTimeout(() => {
        if (generation === this.generation && !this.state.ready)
          this.send('HELLO').catch(error => this.portFailed(error));
      }, 2000);
      await ready;
      clearTimeout(this.helloTimer);this.helloTimer = null;
      return this.snapshot();
    } catch (error) {
      if (ownsPort) await this.disconnectPort(false);
      throw error;
    } finally { this.connecting = false; }
  }
  receive(data) {
    const text = Buffer.isBuffer(data) ? data.toString('ascii') : String(data);
    this.input += text;
    if (this.input.length > 1024) {
      this.input = '';this.portFailed(deviceError('BAD_REPLY', 'The device sent an oversized reply.'));return;
    }
    let newline;
    while ((newline = this.input.indexOf('\n')) !== -1) {
      const line = this.input.slice(0, newline).replace(/\r$/, '');
      this.input = this.input.slice(newline + 1);
      if (line) this.line(line);
    }
  }
  line(line) {
    this.publish({ type: 'log', line });
    if (line === 'READY BB1 6') {
      if (this.state.armed || this.pending)
        this.rejectRequests(deviceError('DEVICE_RESET', 'Uno reset. Reconnect and inspect the current paper position.'));
      this.clearSession();this.state.ready = true;
      this.settle('ready', true);
      this.publish({ type: 'ready', protocol: 'BB1', pins: 6 });this.connection();return;
    }
    if (line === 'STOPPED') {
      this.clearSession();
      this.rejectRequests(deviceError('STOPPED', 'The cell was stopped and may be incomplete.'), 'stop');
      this.publish({ type: 'stopped' });this.connection();this.settle('stop', true);return;
    }
    let match = /^ARMED ([0-9A-F]{8})$/.exec(line);
    if (match) {
      if (this.session === match[1]) {
        this.state.armed = true;this.settle('arm', true);this.connection();
      }
      return;
    }
    match = /^DOT ([0-9A-F]{8}) (\d{1,5}) ([1-6]) ([01])$/.exec(line);
    if (match) {
      if (this.pending && this.session === match[1] && this.pending.sequence === Number(match[2]))
        this.publish({ type: 'dot', dot: Number(match[3]), on: match[4] === '1', sequence: Number(match[2]) });
      return;
    }
    match = /^DONE ([0-9A-F]{8}) (\d{1,5}) ([0-3][0-9A-F])$/.exec(line);
    if (match) {
      const pending = this.pending;
      if (pending && this.session === match[1] && pending.sequence === Number(match[2])) {
        if (pending.mask !== parseInt(match[3], 16)) {
          this.portFailed(deviceError('MASK_MISMATCH', 'Device completion mask differs from the requested cell.'));return;
        }
        this.pending = null;clearTimeout(pending.timer);
        const result = { sequence: pending.sequence, mask: pending.mask, pulseMs: pending.pulseMs };
        pending.resolve(result);this.publish({ type: 'cellDone', ...result });
      }
      return;
    }
    if (/^ERR /.test(line)) {
      const code = line.slice(4);
      const error = deviceError(code, `Uno: ${code}. The cell may be incomplete; inspect before trying again.`);
      this.rejectRequests(error);this.clearSession();this.connection();
      this.publish({ type: 'error', message: error.message, code });
    }
  }
  async arm() {
    if (!this.state.connected || !this.state.ready) throw deviceError('NOT_READY', 'Connect to a Uno running BRAILLE_LIVE first.');
    if (this.state.armed && this.session) return;
    let value;do { value = randomBytes(4).toString('hex').toUpperCase(); } while (value === '00000000');
    this.session = value;this.sequence = 0;
    const reply = this.waiter('arm', 2500, 'Uno did not acknowledge ARM.');
    reply.catch(() => {});
    await this.send(`ARM ${value}`);await reply;
    this.heartbeat = setInterval(() => {
      if (this.state.armed && this.session)
        this.send(`PING ${this.session}`).catch(error => this.portFailed(error));
    }, 250);
    this.heartbeat.unref?.();
  }
  async printCell(options) {
    if (this.stopping) throw deviceError('BUSY', 'Wait for the device to acknowledge STOP.');
    if (!options || !Number.isInteger(options.mask) || options.mask < 0 || options.mask > 63)
      throw deviceError('BAD_MASK', 'A cell must be an integer from0 to63.');
    const pulseMs = options.pulseMs ?? 20;
    if (!Number.isInteger(pulseMs) || pulseMs < 20 || pulseMs > 80)
      throw deviceError('BAD_PULSE', 'Pulse duration must be20 to80ms.');
    if (this.operation) throw deviceError('BUSY', 'Wait for the current cell to finish.');
    this.operation = true;
    try {
      await this.arm();
      if (!this.state.armed || !this.session) throw deviceError('STOPPED', 'Printing was stopped before the cell was sent.');
      if (this.sequence === 65535) throw deviceError('SEQUENCE_LIMIT', 'Stop and reconnect before starting another session.');
      const sequence = ++this.sequence;
      const done = new Promise((resolve, reject) => {
        this.pending = { sequence, mask: options.mask, pulseMs, resolve, reject,
          timer: setTimeout(() => this.portFailed(deviceError('CELL_TIMEOUT', 'Cell completion was not confirmed. Do not retry automatically.')), 12000) };
      });
      done.catch(() => {});
      await this.send(`CELL ${this.session} ${sequence} ${options.mask.toString(16).padStart(2, '0').toUpperCase()} ${pulseMs}`);
      return await done;
    } catch (error) {
      this.rejectRequests(error, 'stop');this.clearSession();
      if (this.port?.isOpen && !['STOPPED', 'DISCONNECTED', 'PORT_CLOSED'].includes(error.code))
        this.rawWrite(this.port, '!\n').catch(() => {});
      throw error;
    } finally { this.operation = false; }
  }
  stop() {
    if (this.stopPromise) return this.stopPromise;
    this.stopping = true;
    this.stopPromise = this.stopRequest().finally(() => { this.stopPromise = null;this.stopping = false; });
    return this.stopPromise;
  }
  async stopRequest() {
    if (this.connecting) ++this.connectEpoch;
    const error = deviceError('STOPPED', 'Printing stopped. The current cell may be incomplete.');
    this.rejectRequests(error);this.clearSession();this.connection();
    if (!this.port?.isOpen) { this.publish({ type: 'stopped' });return this.snapshot(); }
    const reply = this.waiter('stop', 1200, 'STOP was sent but not acknowledged. Cut actuator power and inspect the device.');
    reply.catch(() => {});
    try {
      await this.rawWrite(this.port, '!\n');await reply;
      return this.snapshot();
    } catch (error) {
      // A failed write or missing STOPPED cannot leave a ready connection that
      // accepts a new ARM. Closing also invalidates late replies from this port.
      await this.disconnectPort(true);
      throw error;
    }
  }
  portFailed(error) {
    this.publish({ type: 'error', code: error.code || 'USB_ERROR', message: error.message });
    this.rejectRequests(error);
    void this.disconnect().catch(() => {});
  }
  disconnect() { return this.disconnectPort(true); }
  async disconnectPort(cancelConnection) {
    if (cancelConnection) ++this.connectEpoch;
    const port = this.port;this.port = null;++this.generation;
    clearTimeout(this.helloTimer);this.helloTimer = null;
    this.rejectRequests(deviceError('DISCONNECTED', 'USB disconnected. Inspect the current cell before resuming.'));
    this.clearSession();this.input = '';
    this.state = { connected: false, ready: false, path: null, armed: false };this.connection();
    if (port?.isOpen) {
      try { await this.rawWrite(port, '!\n', 250); } catch { /* best effort; firmware heartbeat also expires */ }
      try { await deadline(new Promise(resolve => port.close(() => resolve())), 500, 'CLOSE_TIMEOUT', 'USB close timed out.'); }
      catch { /* closed generation cannot accept further commands */ }
    }
    return this.snapshot();
  }
}

module.exports = { BrailleDevice, deviceError };
