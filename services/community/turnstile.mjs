// Server-only helper for the future community Worker. The static preview has
// no posting endpoint. Call before a shared write, with the action selected
// by the route and the hostname configured by the operator.
const endpoint = 'https://challenges.cloudflare.com/turnstile/v0/siteverify';
const actions = new Set(['discussion', 'reply', 'edit', 'vote', 'report']);

export async function verifyGuestWrite(env, action, token, request = fetch) {
  const secret = env?.TURNSTILE_SECRET_KEY;
  const hostname = env?.COMMUNITY_HOSTNAME;
  if (typeof secret !== 'string' || !secret.trim() ||
      typeof hostname !== 'string' || !hostname.trim() || !actions.has(action)) {
    return {ok:false, status:503};
  }
  if (typeof token !== 'string' || !token.trim() || token.length > 2048) {
    return {ok:false, status:403};
  }
  try {
    const response = await request(endpoint, {
      method:'POST',
      redirect:'error',
      signal:AbortSignal.timeout(8000),
      body:new URLSearchParams({secret, response:token}),
    });
    if (!response.ok) return {ok:false, status:503};
    const result = await response.json();
    if (result?.success !== true || result.hostname !== hostname || result.action !== action) {
      return {ok:false, status:403};
    }
    return {ok:true};
  } catch {
    // Preserve the draft and offer retry. Never include the token in logs.
    return {ok:false, status:503};
  }
}
