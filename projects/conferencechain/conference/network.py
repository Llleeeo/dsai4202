"""Synchronous, in-process node broadcast; no sockets or fork resolution."""

import json
import os
from pathlib import Path
import tempfile

from .core import Blockchain


class LocalNetwork:
    def __init__(self, config=None, node_count=3):
        if type(node_count) is not int or not 1 <= node_count <= 10:
            raise ValueError("Use between 1 and 10 simulated nodes")
        first = Blockchain(config)
        self.nodes = [Blockchain.from_dict(first.to_dict()) for _ in range(node_count)]

    def broadcast(self, record):
        # Prepare all copies before committing, so a failed submission changes no node.
        candidates = [Blockchain.from_dict(node.to_dict()) for node in self.nodes]
        for node in candidates:
            node.submit(record)
        self.nodes = candidates

    def mine(self, miner="student-miner", node_index=0):
        if not 0 <= node_index < len(self.nodes):
            raise ValueError("Unknown node index")
        candidates = [Blockchain.from_dict(node.to_dict()) for node in self.nodes]
        result = candidates[node_index].mine(miner)
        for index, node in enumerate(candidates):
            if index != node_index:
                node.accept_block(result["block"])
        self.nodes = candidates
        return result

    def status(self):
        return [{"node": index, "height": len(node.blocks) - 1,
                 "tip_hash": node.blocks[-1]["hash"], "pending": len(node.pending),
                 "difficulty": node.difficulty_info()}
                for index, node in enumerate(self.nodes)]

    def validate(self):
        for node in self.nodes:
            node.validate()
        first = self.nodes[0].to_dict()
        if any(node.to_dict() != first for node in self.nodes[1:]):
            raise ValueError("Simulated nodes disagree")
        return True

    def save(self, path):
        self.validate()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"format_version": 1, "nodes": [node.to_dict() for node in self.nodes]}
        # Atomic replacement keeps a partial JSON write from destroying the chain.
        fd, temporary = tempfile.mkstemp(prefix=".network-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data["format_version"] != 1 or not 1 <= len(data["nodes"]) <= 10:
            raise ValueError("Unsupported network file")
        network = cls.__new__(cls)
        network.nodes = [Blockchain.from_dict(node) for node in data["nodes"]]
        network.validate()
        return network
