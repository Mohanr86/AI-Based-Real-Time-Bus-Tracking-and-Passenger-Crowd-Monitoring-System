// Bounded retry window is shorter than the server's acceptance window.
export function enqueue(queue, fix, now) {
  return [...queue, fix]
    .filter((p) => p.bus === fix.bus && p.ts >= now - 110)
    .sort((a, b) => a.ts - b.ts)
    .slice(-6);
}
export async function deliver(queue, send, save) {
  while (queue.length) {
    try {
      await send(queue[0]);
    } catch (e) {
      if (![409, 422].includes(e.status) || e.message.includes("Start a trip"))
        throw e;
      // Already received or too old. Do not block the next location.
    }
    queue = queue.slice(1);
    await save(queue);
  }
}
