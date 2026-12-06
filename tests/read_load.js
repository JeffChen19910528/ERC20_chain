// Read-path load test (k6): balanceOf eth_calls plus eth_blockNumber.
//   docker run --rm -i -e RPC=http://host.docker.internal:8545 -e TOKEN=0x... \
//     grafana/k6 run - < tests/read_load.js
import http from 'k6/http';
import { check } from 'k6';

const RPC = __ENV.RPC || 'http://localhost:8545';
const TOKEN = __ENV.TOKEN;
// The node only answers allow-listed Host headers; send one it accepts.
const HOST = __ENV.HOST_HEADER || 'localhost';

export const options = {
  stages: [
    { duration: '10s', target: 50 },
    { duration: '20s', target: 200 },
    { duration: '20s', target: 500 },
    { duration: '5s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

const params = { headers: { 'Content-Type': 'application/json', Host: HOST } };

export default function () {
  const owner = '000000000000000000000000' + '1'.repeat(40);
  const call = Math.random() < 0.8
    ? { method: 'eth_call', params: [{ to: TOKEN, data: '0x70a08231' + owner }, 'latest'] }
    : { method: 'eth_blockNumber', params: [] };
  const res = http.post(RPC, JSON.stringify({ jsonrpc: '2.0', id: 1, ...call }), params);
  check(res, { 'rpc result': (r) => r.status === 200 && r.json('result') !== undefined });
}
