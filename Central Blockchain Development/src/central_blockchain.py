# src/central_blockchain.py
import hashlib, json, time, os
from dataclasses import dataclass, asdict
from typing import Any, List, Optional, Union
from rich import print as rprint
from rich.table import Table

try:
    from flask import Flask, request, jsonify
    HAVE_FLASK = True
except Exception:
    HAVE_FLASK = False

def sha256(x: bytes) -> str:
    return hashlib.sha256(x).hexdigest()

@dataclass
class Block:
    index: int
    timestamp: float
    data: Any
    prev_hash: str
    nonce: int = 0
    hash: str = ""

    def compute_hash(self) -> str:
        payload = json.dumps({
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "prev_hash": self.prev_hash,
            "nonce": self.nonce
        }, sort_keys=True, separators=(",", ":"))
        return sha256(payload.encode())

class CentralBlockchain:
    """
    Centralized chain: a single authority holds the array of blocks.
    """
    def __init__(self, difficulty: int = 3) -> None:
        self.chain: List[Block] = []
        self.difficulty = max(1, int(difficulty))

    def set_block(self, data: Any) -> Block:
        if not self.chain:
            # ensure genesis exists
            self.mine_genesis()
        index = self.chain[-1].index + 1
        block = Block(index=index, timestamp=time.time(), data=data, prev_hash=self.chain[-1].hash)
        self.mine_block(block)
        self.chain.append(block)
        return block

    def get_block(self, q: Union[int, str]) -> Optional[Block]:
        if isinstance(q, int):
            return self.chain[q] if 0 <= q < len(self.chain) else None
        s = str(q).lower()
        for b in self.chain:
            h = b.hash.lower()
            if h == s or h.startswith(s):
                return b
        return None

    def blocks_explorer(self) -> List[dict]:
        return [{
            "index": b.index,
            "timestamp": b.timestamp,
            "hash": b.hash,
            "prev_hash": b.prev_hash,
            "data": b.data,
            "nonce": b.nonce
        } for b in self.chain]

    def mine_block(self, block: Block) -> Block:
        target = "0" * self.difficulty
        while True:
            block.hash = block.compute_hash()
            if block.hash.startswith(target):
                return block
            block.nonce += 1

    def mine_genesis(self) -> Block:
        if self.chain:
            return self.chain[0]
        g = Block(index=0, timestamp=time.time(), data={"note":"genesis"}, prev_hash="0"*64)
        self.mine_block(g)
        self.chain.append(g)
        return g

    def is_valid(self) -> bool:
        if not self.chain:
            return True
        g = self.chain[0]
        if g.hash != g.compute_hash() or not g.hash.startswith("0"*self.difficulty):
            return False
        for i in range(1, len(self.chain)):
            c, p = self.chain[i], self.chain[i-1]
            if c.prev_hash != p.hash:
                return False
            if c.compute_hash() != c.hash:
                return False
            if not c.hash.startswith("0"*self.difficulty):
                return False
        return True

def demo():
    bc = CentralBlockchain(difficulty=3)
    rprint("[bold cyan][Central] Mining genesis...[/]")
    bc.mine_genesis()

    rprint("[bold cyan][Central] Mining new block #1...[/]")
    bc.set_block({"from": "Ali", "to": "Sara", "amount": 10})

    rprint("[bold cyan][Central] Mining new block #2...[/]")
    bc.set_block({"from": "Sara", "to": "Omar", "amount": 2})

    table = Table(title="Explorer")
    for col in ["index","timestamp","hash","prev_hash","nonce","data"]:
        table.add_column(col)
    for row in bc.blocks_explorer():
        table.add_row(
            str(row["index"]),
            f'{row["timestamp"]:.3f}',
            row["hash"][:16]+"…",
            row["prev_hash"][:16]+"…",
            str(row["nonce"]),
            json.dumps(row["data"])
        )
    rprint(table)

    rprint("[green]Fetch index 1:[/]", bc.get_block(1))
    prefix = bc.chain[2].hash[:8]
    rprint(f"[green]Fetch by hash prefix {prefix}:[/]", bc.get_block(prefix))

    rprint("[yellow]Chain valid?[/]", bc.is_valid())

if HAVE_FLASK:
    app = Flask(__name__)
    BC_SINGLETON = CentralBlockchain(difficulty=int(os.environ.get("DIFFICULTY", "3")))

    @app.route("/mine_genesis", methods=["POST"])
    def api_genesis():
        b = BC_SINGLETON.mine_genesis()
        return jsonify(asdict(b))

    @app.route("/set_block", methods=["POST"])
    def api_set():
        payload = request.get_json(force=True, silent=True) or {}
        b = BC_SINGLETON.set_block(payload.get("data"))
        return jsonify(asdict(b))

    @app.route("/get_block/<q>", methods=["GET"])
    def api_get(q):
        try:
            idx = int(q)
            b = BC_SINGLETON.get_block(idx)
        except Exception:
            b = BC_SINGLETON.get_block(q)
        return jsonify(asdict(b) if b else None)

    @app.route("/blocks", methods=["GET"])
    def api_blocks():
        return jsonify(BC_SINGLETON.blocks_explorer())

if __name__ == "__main__":
    demo()
