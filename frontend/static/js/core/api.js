const JSON_HEADERS = { "Content-Type": "application/json" };

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function queryString(params = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  });
  const encoded = query.toString();
  return encoded ? `?${encoded}` : "";
}

async function request(path, { method = "GET", body, params } = {}) {
  let response;
  try {
    response = await fetch(`${path}${queryString(params)}`, {
      method,
      headers: body === undefined ? {} : JSON_HEADERS,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    throw new ApiError("Cannot reach the local Lexidia server. Check that it is still running.");
  }
  if (response.status === 204) return null;
  let payload = null;
  try {
    payload = await response.json();
  } catch (error) {
    if (response.ok) throw new ApiError("The server returned an unreadable response.", response.status);
  }
  if (!response.ok) {
    const message = payload?.error?.message || `Request failed with HTTP ${response.status}.`;
    throw new ApiError(message, response.status);
  }
  return payload;
}

export function get(path, params) {
  return request(path, { params });
}

export function post(path, body = {}) {
  return request(path, { method: "POST", body });
}

export function put(path, body) {
  return request(path, { method: "PUT", body });
}

export function remove(path) {
  return request(path, { method: "DELETE" });
}

export async function upload(path, formData) {
  let response;
  try {
    response = await fetch(path, { method: "POST", body: formData });
  } catch (error) {
    throw new ApiError("Cannot reach the local Lexidia server. Check that it is still running.");
  }
  let payload = null;
  try {
    payload = await response.json();
  } catch (error) {
    if (response.ok) throw new ApiError("The server returned an unreadable response.", response.status);
  }
  if (!response.ok) {
    const message = payload?.error?.message || `Upload failed with HTTP ${response.status}.`;
    throw new ApiError(message, response.status);
  }
  return payload;
}
