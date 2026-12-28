// Runs the real WhatsApp bot file with stand-ins, so tests can send it messages.
//
//   node whatsapp_harness.js <bot entry file> '["eng", "a question", "2"]'
//
// A message is its text, or {"from": "<sender id>", "body": "<text>"}.
//
// Nothing leaves the machine: WhatsApp, the open port and every outgoing request
// are replaced. Run it in an empty folder, where no saved WhatsApp login exists.
// Prints, for each message, what the bot sent and the session ID it gave the backend.
//
// With HARNESS_SERVE=1 and no messages, the bot's web page is served on a free
// localhost port instead. One line reports the address the bot asked for and the
// port in use; the process then runs until it is killed.

const Module = require('module');
const net = require('net');
const http = require('http');
const https = require('https');
const { EventEmitter } = require('events');

const [entry, script] = process.argv.slice(2);
let replies; // { sent: [...], session } for the message being handled
let onMessage;
let lastInput;

class Client {
    on(name, handler) { if (name === 'message') onMessage = handler; }
    initialize() { return Promise.resolve(); }
    async sendMessage(to, content) { replies.sent.push(typeof content === 'string' ? content : '<media>'); }
}

class FormData {
    append(name, value) {
        if (name === 'input') lastInput = value;
        if (name === 'session_id') replies.session = value;
    }
    getHeaders() { return {}; }
    pipe() {}
}

const stubs = {
    'whatsapp-web.js': { Client, LocalAuth: class {}, MessageMedia: class {} },
    'form-data': FormData,
    'node-fetch': () => new Promise(() => {}), // speech requests never answer
    child_process: { exec: () => {} },
};
const load = Module._load;
Module._load = function (request, ...rest) {
    return Object.hasOwn(stubs, request) ? stubs[request] : load.call(this, request, ...rest);
};

// The chat backend answers at once; every other request is left unanswered.
http.request = https.request = (url, options, onResponse) => {
    const request = new EventEmitter();
    request.write = request.end = request.destroy = request.setTimeout = () => {};
    if (String(url).endsWith('/chat/')) {
        setImmediate(() => {
            const response = new EventEmitter();
            onResponse(response);
            response.emit('data', Buffer.from(JSON.stringify({ response: `Answer to ${lastInput}` })));
            response.emit('end');
        });
    }
    return request;
};

const serve = process.env.HARNESS_SERVE === '1';
const listen = net.Server.prototype.listen;
net.Server.prototype.listen = function (port, host) {
    if (!serve) return this;
    return listen.call(this, 0, '127.0.0.1', () => {
        process.stdout.write(JSON.stringify({ asked: [port, host], port: this.address().port }) + '\n');
    });
};
net.Socket.prototype.connect = () => { throw new Error('the harness does not allow network connections'); };

console.log = console.warn = console.error = (...args) => process.stderr.write(args.join(' ') + '\n');

async function main() {
    require(entry);
    if (serve) return;
    const transcript = [];
    for (const message of JSON.parse(script)) {
        const { from = 'tester@c.us', body } = typeof message === 'string' ? { body: message } : message;
        replies = { sent: [], session: null };
        transcript.push(replies);
        await onMessage({
            from, body, fromMe: false, type: 'chat', hasMedia: false, timestamp: 0,
            id: { _serialized: 'test' },
            getChat: async () => ({ isGroup: false }),
        });
        await new Promise(resolve => setTimeout(resolve, 20)); // the reply arrives after the handler returns
    }
    process.stdout.write(JSON.stringify(transcript), () => process.exit(0));
}

main().catch(error => {
    process.stderr.write(String(error.stack || error));
    process.exit(1);
});
