// Browser-facing addresses, fixed when the pages are built.
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
export const SEARCH_BASE_URL =
  process.env.NEXT_PUBLIC_SEARCH_BASE_URL ?? "http://localhost:8001";

// An answer of the API that is not 2xx. `body` is the parsed error body
// (`{ detail: ... }`), or null when it is not JSON.
export class ApiError extends Error {
  constructor(
    readonly status: number,
    statusText: string,
    readonly body: unknown,
  ) {
    super(`${status} ${statusText}`);
  }
}

async function request(
  method: string,
  url: string,
  body?: unknown,
): Promise<Response> {
  const response = await fetch(url, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const errorBody: unknown = await response.json().catch(() => null);
    throw new ApiError(response.status, response.statusText, errorBody);
  }
  return response;
}

export async function getJson<T>(path: string, baseUrl = API_BASE_URL): Promise<T> {
  return (await (await request("GET", baseUrl + path)).json()) as T;
}

// For an answer with no body (204).
export async function deleteRequest(path: string): Promise<void> {
  await request("DELETE", API_BASE_URL + path);
}

export async function postJson<T>(path: string, body: unknown): Promise<T> {
  return (await (await request("POST", API_BASE_URL + path, body)).json()) as T;
}

export async function patchJson<T>(path: string, body: unknown): Promise<T> {
  return (await (await request("PATCH", API_BASE_URL + path, body)).json()) as T;
}
