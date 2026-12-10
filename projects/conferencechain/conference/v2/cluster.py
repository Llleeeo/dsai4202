"""Independent ledger states with observable delivery failures and catch-up.

All nodes live in one Python process. This is a controlled distributed-systems
laboratory, not a real P2P transport or Byzantine consensus implementation.
"""

from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import time

from .ledger import Ledger


class Cluster:
    def __init__(self, config=None, count=3):
        if type(count) is not int or not 1 <= count <= 10:
            raise ValueError("Use between 1 and 10 independent ledger states")
        first = Ledger(config)
        self.nodes = [Ledger.from_dict(first.to_dict()) for _ in range(count)]
        self.online = [True] * count
        self.events = []

    def event(self, kind, message, **details):
        entry = {"timestamp_ms": int(time.time() * 1000), "kind": kind,
                 "message": message, **details}
        self.events.append(entry)
        self.events = self.events[-300:]
        return entry

    def leader(self):
        eligible = [index for index, online in enumerate(self.online) if online]
        if not eligible:
            raise ValueError("All nodes are offline. Bring one online first.")
        return max(eligible, key=lambda index: self.work(self.nodes[index]))

    @staticmethod
    def work(node):
        return node.chain_work()

    def broadcast(self, record):
        if not isinstance(record, dict):
            raise ValueError("Expected a signed transaction object")
        accepted, rejected = [], []
        for index, node in enumerate(self.nodes):
            if not self.online[index]:
                continue
            try:
                node.submit(record)
                accepted.append(index)
            except ValueError as exc:
                rejected.append({"node": index, "reason": str(exc)})
        self.event("broadcast" if accepted else "rejected",
                   f"Transaction delivered to {len(accepted)} node(s)",
                   tx_id=record.get("tx_id"), accepted=accepted, rejected=rejected)
        if not accepted:
            raise ValueError(rejected[0]["reason"] if rejected else "No online nodes")
        return {"accepted": accepted, "rejected": rejected, "tx_id": record["tx_id"]}

    def mine(self, node_index=None, hash_rate=None):
        index = self.leader() if node_index is None else node_index
        if type(index) is not int or not 0 <= index < len(self.nodes):
            raise ValueError("Unknown node")
        if not self.online[index]:
            raise ValueError("Node is offline; reconnect it before mining")
        result = self.nodes[index].mine(miner=f"node-{index}", hash_rate=hash_rate)
        delivered, rejected = [index], []
        for peer_index, peer in enumerate(self.nodes):
            if peer_index == index or not self.online[peer_index]:
                continue
            try:
                peer.accept_block(result["block"])
                delivered.append(peer_index)
            except ValueError as exc:
                rejected.append({"node": peer_index, "reason": str(exc)})
        self.event("block", f"Block #{result['block']['height']} mined by node {index}",
                   block_hash=result["block"]["hash"], accepted=delivered, rejected=rejected,
                   mining_seconds=result["mining_seconds"])
        return {**result, "accepted": delivered, "rejected_peers": rejected}

    def set_online(self, index, online):
        if type(index) is not int or not 0 <= index < len(self.nodes) or type(online) is not bool:
            raise ValueError("Invalid node or online flag")
        if not online and self.online[index] and sum(self.online) == 1:
            raise ValueError("Keep at least one node online")
        before = len(self.nodes[index].blocks) - 1
        self.online[index] = online
        if online:
            best = self.nodes[self.leader()]
            if self.work(best) > self.work(self.nodes[index]):
                self.nodes[index].replace_chain(deepcopy(best.blocks))
            # Peers may legitimately have different mempools. Retry missing records
            # independently; invalid/conflicting records are never forced through.
            known = {record["tx_id"] for record in self.nodes[index].pending}
            for peer_index, peer in enumerate(self.nodes):
                if peer_index == index or not self.online[peer_index]:
                    continue
                for record in peer.pending:
                    if record["tx_id"] not in known:
                        try:
                            self.nodes[index].submit(record)
                            known.add(record["tx_id"])
                        except ValueError:
                            pass
        after = len(self.nodes[index].blocks) - 1
        return self.event("recovery" if online else "offline",
                          f"Node {index} {'reconnected' if online else 'went offline'}",
                          node=index, recovered_blocks=after - before)

    def status(self):
        best = self.nodes[self.leader()]
        return [{"node": index, "online": self.online[index],
                 "height": len(node.blocks) - 1, "tip_hash": node.blocks[-1]["hash"],
                 "pending": len(node.pending), "work": str(self.work(node)),
                 "in_sync": node.blocks[-1]["hash"] == best.blocks[-1]["hash"],
                 "difficulty": node.difficulty_info()}
                for index, node in enumerate(self.nodes)]

    def validate(self):
        for node in self.nodes:
            Ledger.from_dict(node.to_dict())
        return {"valid": True, "nodes": len(self.nodes),
                "synchronized": len({node.blocks[-1]["hash"] for node in self.nodes}) == 1}

    def to_dict(self):
        return {"format_version": 2, "nodes": [node.to_dict() for node in self.nodes],
                "online": self.online[:], "events": deepcopy(self.events)}

    @classmethod
    def from_dict(cls, data):
        if data.get("format_version") != 2 or not 1 <= len(data["nodes"]) <= 10:
            raise ValueError("Expected a Studio v2 cluster; legacy files are kept separate")
        instance = cls.__new__(cls)
        instance.nodes = [Ledger.from_dict(item) for item in data["nodes"]]
        instance.online = list(data["online"])
        if len(instance.online) != len(instance.nodes) or not any(instance.online):
            raise ValueError("Invalid online state")
        if any(type(flag) is not bool for flag in instance.online):
            raise ValueError("Invalid online flag")
        anchor = instance.nodes[0].blocks[0]["hash"]
        if any(node.blocks[0]["hash"] != anchor for node in instance.nodes):
            raise ValueError("Nodes have different pinned genesis blocks")
        instance.events = data.get("events", [])[-300:]
        return instance

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".studio-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(self.to_dict(), stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
