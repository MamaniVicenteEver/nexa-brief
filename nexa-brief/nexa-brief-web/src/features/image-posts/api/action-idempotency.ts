const STORAGE_PREFIX = "nexa:image-posts:idempotency:v1";
const memory = new Map<string, string>();

function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  if (value && typeof value === "object") {
    const entries = Object.entries(value).sort(([left], [right]) => left.localeCompare(right));
    return `{${entries.map(([key, item]) => `${JSON.stringify(key)}:${canonicalJson(item)}`).join(",")}}`;
  }
  return JSON.stringify(value) ?? "null";
}

async function slotFor(action: string, identity: unknown): Promise<string> {
  const bytes = new TextEncoder().encode(canonicalJson(identity));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const fingerprint = Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
  return `${STORAGE_PREFIX}:${action}:${fingerprint}`;
}

function storedKey(slot: string): string | null {
  try {
    const value = window.localStorage.getItem(slot);
    if (value) return value;
  } catch {
    // El mapa en memoria cubre sesiones donde el navegador bloquea localStorage.
  }
  return memory.get(slot) ?? null;
}

function saveKey(slot: string, key: string): void {
  memory.set(slot, key);
  try {
    window.localStorage.setItem(slot, key);
  } catch {
    // El reintento sigue estable durante la sesión mediante el mapa en memoria.
  }
}

function clearKey(slot: string, key: string): void {
  if (storedKey(slot) !== key) return;
  memory.delete(slot);
  try {
    window.localStorage.removeItem(slot);
  } catch {
    // La respuesta ya llegó; no conservar una clave vencida en memoria.
  }
}

export async function withActionIdempotency<T>(
  action: string,
  identity: unknown,
  send: (key: string) => Promise<T>,
): Promise<T> {
  // The app also runs over HTTP on the local network. Keep the retry receipt
  // in memory there, without writing the unhashed request identity to disk.
  const protectedStorage = Boolean(crypto.subtle);
  const slot = protectedStorage ? await slotFor(action, identity) : `${action}:${canonicalJson(identity)}`;
  const key = (protectedStorage ? storedKey(slot) : memory.get(slot)) ?? randomRequestId();
  if (protectedStorage) saveKey(slot, key);
  else memory.set(slot, key);
  const clear = () => {
    if (protectedStorage) clearKey(slot, key);
    else if (memory.get(slot) === key) memory.delete(slot);
  };
  try {
    const result = await send(key);
    clear();
    return result;
  } catch (error) {
    if (
      error &&
      typeof error === "object" &&
      "status" in error &&
      typeof error.status === "number" &&
      error.status > 0
    ) {
      clear();
    }
    throw error;
  }
}

export function randomRequestId(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
