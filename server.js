// relay-mirror: zero-dependency reverse proxy.
// Forwards every request to the main relay panel so this deployment is just
// another entrance to the SAME station (data stays on the main server).
const http = require('http');
const https = require('https');

const TARGET = new URL(process.env.TARGET_ORIGIN || 'https://panel.qiuyu.dynv6.net');
const PORT = process.env.PORT || 3000;
const BROWSER_UA =
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';

const server = http.createServer((req, res) => {
  const headers = { ...req.headers };
  delete headers['host'];
  delete headers['connection'];
  delete headers['content-length'];
  headers['host'] = TARGET.host;
  // The panel sits behind Cloudflare; plain library user agents get 403 on API paths.
  headers['user-agent'] = BROWSER_UA;
  if (req.headers['x-forwarded-for']) {
    headers['x-forwarded-for'] = req.headers['x-forwarded-for'];
  }

  const upstream = https.request(
    {
      protocol: TARGET.protocol,
      hostname: TARGET.hostname,
      port: 443,
      method: req.method,
      path: req.url,
      headers,
    },
    (up) => {
      const outHeaders = { ...up.headers };
      delete outHeaders['connection'];
      res.writeHead(up.statusCode || 502, outHeaders);
      up.pipe(res);
    }
  );

  upstream.on('error', (err) => {
    if (!res.headersSent) {
      res.writeHead(502, { 'content-type': 'application/json' });
    }
    res.end(JSON.stringify({ error: 'mirror_upstream_error', detail: String(err && err.message || err) }));
  });

  req.pipe(upstream);
});

server.listen(PORT, '0.0.0.0', () => {
  console.log(`relay-mirror listening on ${PORT}, target ${TARGET.origin}`);
});
