"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.validateJamaUrl = validateJamaUrl;
exports.createConnection = createConnection;
exports.readConnection = readConnection;
exports.findUv = findUv;
const node_child_process_1 = require("node:child_process");
const node_crypto_1 = require("node:crypto");
const node_os_1 = require("node:os");
const path = require("node:path");
const node_util_1 = require("node:util");
const execute = (0, node_util_1.promisify)(node_child_process_1.execFile);
function validateJamaUrl(value) {
    try {
        const url = new URL(value.trim());
        if (url.protocol === 'https:' && url.hostname && !url.username && !url.password &&
            url.pathname === '/' && !url.search && !url.hash && url.port !== '0' &&
            !/\s/.test(value.trim()) && !value.includes('\\')) {
            return undefined;
        }
    }
    catch {
        // URL syntax errors have the same actionable validation message as invalid roots.
    }
    return 'Enter an HTTPS Jama instance root, e.g. https://yourorg.jamacloud.com (no /rest or item URL).';
}
function createConnection(url, clientId, clientSecret, uvCommand) {
    const validation = validateJamaUrl(url);
    if (validation) {
        throw new Error(validation);
    }
    if (!clientId.trim() || !clientSecret.trim() || !uvCommand.trim()) {
        throw new Error('Jama OAuth client ID, secret and UV executable are required.');
    }
    return {
        url: new URL(url.trim()).origin,
        clientId: clientId.trim(),
        clientSecret: clientSecret.trim(),
        uvCommand,
        revision: (0, node_crypto_1.randomUUID)(),
    };
}
function readConnection(value) {
    if (value === undefined) {
        return undefined;
    }
    let parsed;
    try {
        parsed = JSON.parse(value);
    }
    catch {
        throw new Error('Saved Radia MCP account is unreadable. Run Radia MCP: Connect or Update Account.');
    }
    if (typeof parsed !== 'object' || parsed === null ||
        !('url' in parsed) || typeof parsed.url !== 'string' || validateJamaUrl(parsed.url) ||
        !('clientId' in parsed) || typeof parsed.clientId !== 'string' || !parsed.clientId.trim() ||
        !('clientSecret' in parsed) || typeof parsed.clientSecret !== 'string' || !parsed.clientSecret.trim() ||
        !('uvCommand' in parsed) || typeof parsed.uvCommand !== 'string' || !parsed.uvCommand.trim() ||
        !('revision' in parsed) || typeof parsed.revision !== 'string' || !parsed.revision) {
        throw new Error('Saved Radia MCP account is invalid. Run Radia MCP: Connect or Update Account.');
    }
    return {
        url: parsed.url, clientId: parsed.clientId, clientSecret: parsed.clientSecret,
        uvCommand: parsed.uvCommand, revision: parsed.revision,
    };
}
async function findUv(configured) {
    const executable = process.platform === 'win32' ? 'uv.exe' : 'uv';
    const candidates = configured !== 'uv'
        ? [configured]
        : ['uv', path.join((0, node_os_1.homedir)(), '.local', 'bin', executable)];
    for (const candidate of candidates) {
        try {
            const result = await execute(candidate, ['--version'], { timeout: 5000, windowsHide: true });
            if (/^uv \d+\./.test(result.stdout.trim())) {
                return candidate;
            }
        }
        catch (error) {
            if (typeof error === 'object' && error !== null && 'code' in error &&
                (error.code === 'ENOENT' || error.code === 'EACCES')) {
                continue;
            }
            throw new Error('UV could not run. Check Radia MCP: UV Path in settings and restart setup.');
        }
    }
    throw new Error('UV was not found. Install UV from https://docs.astral.sh/uv/getting-started/installation/, ' +
        'restart VS Code, and run Radia MCP: Connect or Update Account again. ' +
        'For a custom installation, set Radia MCP: UV Path.');
}
