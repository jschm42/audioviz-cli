/** The model answered, but not usably. That is a result, unlike a lost connection. */
export class NoAnswer extends Error {}

const NO_ANSWER = 424;
const NO_SESSION = 401;

let signedOut = () => {};
/** Calls `listener` when the server wants somebody to sign in. */
export const onSignedOut = (listener: () => void) => { signedOut = listener; };

export async function errorMessage(response: Response): Promise<string> {
  const text = await response.text();
  try {
    const { detail } = JSON.parse(text);
    if (typeof detail === 'string') return detail;
    // Validation errors come as a list of places and reasons.
    return detail.map((item: { loc: string[]; msg: string }) => `${item.loc.slice(1).join('.')}: ${item.msg}`).join('\n');
  } catch {
    return text || `The server reports error ${response.status}`;
  }
}

async function send(url: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new Error('The studio does not answer. Is the program still running in the terminal?');
  }
  if (response.ok) return response;
  if (response.status === NO_SESSION) signedOut();
  const message = await errorMessage(response);
  throw response.status === NO_ANSWER ? new NoAnswer(message) : new Error(message);
}

const withJson = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify(body),
});

export const api = {
  get: async <T>(url: string): Promise<T> => (await send(url)).json(),
  post: async <T>(url: string, body: unknown = {}): Promise<T> => (await send(url, withJson('POST', body))).json(),
  put: async <T>(url: string, body: unknown): Promise<T> => (await send(url, withJson('PUT', body))).json(),
  upload: async <T>(url: string, body: Blob): Promise<T> => (await send(url, { method: 'PUT', body })).json(),
  remove: async <T>(url: string): Promise<T> => (await send(url, { method: 'DELETE' })).json(),
  bytes: async (url: string): Promise<ArrayBuffer> => (await send(url)).arrayBuffer(),
  /** Decoded upside down, as WebGL expects it. */
  picture: async (url: string): Promise<ImageBitmap> =>
    createImageBitmap(await (await send(url)).blob(), { imageOrientation: 'flipY' }),
};

export const fileUrl = (projectId: string, path: string) =>
  `/api/projects/${projectId}/files/${path.split('/').map(encodeURIComponent).join('/')}`;
