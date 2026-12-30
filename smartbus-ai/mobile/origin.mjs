export function serverOrigin(value) {
  const input = value.trim();
  if (!/^https:\/\/[a-z0-9.-]+(:\d+)?\/?$/i.test(input))
    throw Error("Enter an HTTPS server address without a path or credentials.");
  return new URL(input).origin;
}
