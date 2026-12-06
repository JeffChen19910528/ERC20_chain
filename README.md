# ERC20 Private Chain

A local geth Clique (proof-of-authority) chain, chain id `10`, for experimenting
with a custom ERC20 token, plus an isolated, intentionally vulnerable token that
demonstrates what a missing allowance check allows.

Test results and findings: [docs/SECURITY_REPORT.md](docs/SECURITY_REPORT.md).

## Architecture

```
 Python scripts ── signs locally with data/keystore
      │ JSON-RPC (127.0.0.1:8545, namespaces: eth, net, web3)
      ▼
  rpc node  ──── p2p over loopback ────  sealer node
  holds no key                           unlocks only the sealing key
                                         no HTTP, IPC only
```

Two processes are deliberate: a key that a node unlocks can be spent by anyone
who can reach that node's RPC, so the unlocked key lives in a node without one.

## Layout

```
.
├── docker-compose.yml / Dockerfile   recommended way to run the chain
├── initproject.sh                    native setup: folders and permissions
├── createAccount.sh / deleteAccount.sh
├── init.sh                           sealing key + genesis + node databases
├── start.sh                          runs the sealer and rpc nodes
├── backup_geth.sh / restore_geth.sh
├── lib.sh                            shared shell helpers
├── genesis.json                      chain template (init.sh adds alloc and signer)
├── contracts/MyToken.sol             the token
├── contracts/demo/VulnerableToken.sol  intentionally vulnerable, demo only
├── python/                           deploy, demos, txsender, key export
└── tests/                            contract tests, pentest, load tests
```

## Run the chain with Docker (recommended)

```bash
mkdir -p data/keystore secrets
export HOST_UID=$(id -u)          # Linux, non-root user; not needed on Windows/macOS
docker compose up -d --build      # first build compiles geth, a few minutes
```

The first start creates 3 funded accounts with random passwords in `secrets/`
(change the number with `ACCOUNTS=5`). Chain data lives in a Docker volume.

## Or run it natively (Linux)

Needs `jq` and geth **1.13.x** (Clique sealing was removed in 1.14). The official
1.13.15 binary has known vulnerabilities; the `Dockerfile` shows how to rebuild
it with patched dependencies.

```bash
./initproject.sh
./createAccount.sh      # repeat per account; the demos need 3
./init.sh
./start.sh              # RPC on http://127.0.0.1:8545
```

## Deploy and use

```bash
pip install -r requirements.txt
npm ci                              # pinned OpenZeppelin
python python/deploy.py --demo      # drop --demo to deploy MyToken only
python python/demo_approve_transfer.py
python python/demo_race_condition.py
python python/decrypt_keystore.py --output my.key
```

| Variable        | Default                  |
|-----------------|--------------------------|
| `ETH_RPC_URL`   | `http://127.0.0.1:8545`  |
| `KEYSTORE_DIR`  | `data/keystore`          |
| `SECRETS_DIR`   | `secrets`                |
| `BUILD_DIR`     | `build`                  |
| `CONTRACT_NAME` | `MyToken`                |

To send many transactions use `python/txsender.py` (`TxSender.send_many` +
`wait_many`): it signs locally, submits in batches and confirms by reading each
block once. Waiting for every receipt before sending the next transaction costs
about 2 seconds per transaction.

## Tests (chain running, MyToken deployed)

```bash
python -m unittest discover -s tests
python tests/pentest.py             # exits non-zero on open MEDIUM+ findings
python tests/stress_test.py --count 3000
docker run --rm -i --network container:$(docker compose ps -q geth)   -e RPC=http://localhost:8545 -e TOKEN=<MyToken address>   grafana/k6 run - < tests/read_load.js
```

## Migrating from the previous version

The chain format changed (PoW → Clique), so an old `data/` folder cannot be
reused. Move it and `password.txt` away, then set up again. Truffle (no longer
maintained) was replaced by `python/deploy.py`.

## Security notes

- For local experimentation only. Never expose port 8545 beyond the machine.
- `secrets/` holds passwords in plain text, readable by your user only. Use
  `./createAccount.sh --no-save` to be prompted instead.
- Earlier commits contain private keys and passwords of old test accounts.
  Treat them as public and never reuse them.
- `VulnerableToken` lets anyone take anyone's balance. Demo use only.
