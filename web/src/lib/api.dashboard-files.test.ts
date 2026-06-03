import { encodeDashboardFilenameHeader } from './api';

function assertEqual(actual: unknown, expected: unknown, message: string): void {
  if (actual !== expected) {
    throw new Error(`${message}: expected ${String(expected)}, got ${String(actual)}`);
  }
}

const unicodeName = '螢幕擷取畫面 測試.png';
const asciiName = 'plain-output.txt';

assertEqual(encodeDashboardFilenameHeader(unicodeName), '6J6i5bmV5pO35Y+W55Wr6Z2iIOa4rOippi5wbmc=', 'unicode filename base64');
assertEqual(encodeDashboardFilenameHeader(asciiName), 'cGxhaW4tb3V0cHV0LnR4dA==', 'ascii filename base64');

let rawHeaderFailed = false;
try {
  new Headers({ 'X-Hermes-Filename': unicodeName });
} catch (err) {
  rawHeaderFailed = err instanceof TypeError;
}
assertEqual(rawHeaderFailed, true, 'raw unicode header must reproduce browser ByteString failure');

const safeHeaders = new Headers();
safeHeaders.set('X-Hermes-Filename-B64', encodeDashboardFilenameHeader(unicodeName));
assertEqual(safeHeaders.get('X-Hermes-Filename-B64'), '6J6i5bmV5pO35Y+W55Wr6Z2iIOa4rOippi5wbmc=', 'encoded header is safe');
