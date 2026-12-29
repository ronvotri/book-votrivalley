// Trạm trung gian cho DownPic web, chạy trên Cloudflare Workers.
// Trình duyệt không cho một trang tự lấy ảnh từ trang khác, nên trạm này lấy hộ.
// Chỉ nhận yêu cầu từ trang của VotriValley, chỉ trả về trang web, ảnh và PDF.
const ALLOWED = ['https://ronvotri.github.io'];
const TYPES = /^(text\/html|image\/|application\/(pdf|octet-stream))/i;

export default {
  async fetch(request) {
    const origin = request.headers.get('Origin');
    if (!ALLOWED.includes(origin) || request.method !== 'GET') return new Response('Forbidden', { status: 403 });
    const headers = { 'Access-Control-Allow-Origin': origin, 'Access-Control-Expose-Headers': 'X-Final-Url', Vary: 'Origin' };
    const query = new URL(request.url).searchParams;
    let target, referer;
    try {
      target = new URL(query.get('url'));
      referer = new URL(query.get('ref') || target.origin);
    } catch {
      return new Response('Bad address', { status: 400, headers });
    }
    if (!/^https?:$/.test(target.protocol)) return new Response('Bad address', { status: 400, headers });
    let upstream;
    try {
      upstream = await fetch(target, {
        headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) VotriValleyDownPic/1.0', Referer: referer.href },
      });
    } catch {
      return new Response('Unreachable', { status: 502, headers });
    }
    const type = upstream.headers.get('Content-Type') || 'application/octet-stream';
    if (!upstream.ok) return new Response('Upstream error', { status: upstream.status, headers });
    if (!TYPES.test(type)) return new Response('Type not allowed', { status: 415, headers });
    return new Response(upstream.body, { headers: { ...headers, 'Content-Type': type, 'X-Final-Url': upstream.url } });
  },
};
