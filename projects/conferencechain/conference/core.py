"""Hash-linked blocks, transaction validation and time-based PoW adjustment."""

from copy import deepcopy
from dataclasses import asdict, dataclass
import math
import time

from .crypto import attendee_id, digest, public_pem, sign, verify


@dataclass(frozen=True)
class Config:
    initial_difficulty: int = 12
    adjustment_interval: int = 10
    target_block_seconds: float = 0.2
    min_difficulty: int = 1
    max_difficulty: int = 24
    max_adjustment: int = 4

    def __post_init__(self):
        integers = (self.initial_difficulty, self.adjustment_interval,
                    self.min_difficulty, self.max_difficulty, self.max_adjustment)
        if any(type(value) is not int for value in integers):
            raise ValueError("Difficulty and interval parameters must be integers")
        if not 1 <= self.min_difficulty <= self.initial_difficulty <= self.max_difficulty <= 24:
            raise ValueError("Difficulty bounds must satisfy 1 <= min <= initial <= max <= 24")
        if self.adjustment_interval < 2 or not 1 <= self.max_adjustment <= 8:
            raise ValueError("Interval must be >= 2 and max adjustment between 1 and 8")
        if not math.isfinite(self.target_block_seconds) or self.target_block_seconds <= 0:
            raise ValueError("Target block time must be positive and finite")


def registration(private_key, name, email, timestamp=None):
    public_key = public_pem(private_key)
    return sign({"type": "registration", "attendee_id": attendee_id(public_key),
                 "name": name, "email": email, "public_key": public_key,
                 "timestamp": time.time() if timestamp is None else timestamp}, private_key)


def attendance(private_key, session_id, timestamp=None):
    return sign({"type": "attendance", "attendee_id": attendee_id(public_pem(private_key)),
                 "session_id": session_id,
                 "timestamp": time.time() if timestamp is None else timestamp}, private_key)


def _timestamp(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def apply_record(record, registry, attended, seen):
    """Validate against prior confirmed state; mutate state only after verification."""
    if not isinstance(record, dict) or set(record) != {"payload", "signature", "tx_id"}:
        raise ValueError("Malformed transaction")
    payload = record["payload"]
    if not isinstance(payload, dict):
        raise ValueError("Malformed transaction payload")
    kind = payload.get("type")
    fields = {"type", "attendee_id", "timestamp"}
    fields |= {"name", "email", "public_key"} if kind == "registration" else {"session_id"}
    if kind not in ("registration", "attendance") or set(payload) != fields:
        raise ValueError("Unknown transaction type or invalid fields")
    identity = payload["attendee_id"]
    if not _text(identity) or not _timestamp(payload["timestamp"]):
        raise ValueError("Invalid attendee ID or timestamp")
    if not _text(record["tx_id"]) or record["tx_id"] in seen:
        raise ValueError("Repeated or invalid transaction ID")
    if kind == "registration":
        if not all(_text(payload[field]) for field in ("name", "email", "public_key")):
            raise ValueError("Name, email and public key are required")
        public_key = payload["public_key"]
        try:
            expected_id = attendee_id(public_key)
        except UnicodeError as exc:
            raise ValueError("Invalid public key") from exc
        if identity != expected_id or identity in registry:
            raise ValueError("Identity mismatch or attendee already registered")
        if any(person["email"].casefold() == payload["email"].casefold()
               for person in registry.values()):
            raise ValueError("Email/unique identifier already registered")
    else:
        if identity not in registry:
            raise ValueError("Attendee registration must be confirmed first")
        if not _text(payload["session_id"]):
            raise ValueError("Session ID cannot be empty")
        if (identity, payload["session_id"]) in attended:
            raise ValueError("Attendee has already checked in to this session")
        public_key = registry[identity]["public_key"]
    if not verify(record, public_key):
        raise ValueError("Invalid digital signature or transaction hash")
    if kind == "registration":
        registry[identity] = deepcopy(payload)
    else:
        attended.add((identity, payload["session_id"]))
    seen.add(record["tx_id"])


def block_hash(block):
    return digest({key: value for key, value in block.items() if key != "hash"})


def satisfies_pow(hash_hex, difficulty):
    # Difficulty is measured in binary bits, not hexadecimal zero characters.
    return int(hash_hex, 16) < (1 << (256 - difficulty))


class Blockchain:
    def __init__(self, config=None, genesis_timestamp=None):
        self.config = config or Config()
        genesis = {"index": 0, "previous_hash": "0" * 64,
                   "timestamp": time.time() if genesis_timestamp is None else genesis_timestamp,
                   "difficulty": 0, "nonce": 0, "miner": "genesis",
                   "config": asdict(self.config), "transactions": []}
        genesis["hash"] = block_hash(genesis)
        self.blocks = [genesis]
        self.pending = []

    def state(self):
        registry, attended, seen = {}, set(), set()
        for block in self.blocks[1:]:
            for record in block["transactions"]:
                apply_record(record, registry, attended, seen)
        return registry, attended, seen

    def difficulty_info(self):
        height = len(self.blocks) - 1
        previous = self.blocks[-1]["difficulty"] if height else self.config.initial_difficulty
        result = {"previous": previous, "next": previous, "adjusted": False}
        if height and height % self.config.adjustment_interval == 0:
            elapsed = max(self.blocks[-1]["timestamp"] -
                          self.blocks[-1 - self.config.adjustment_interval]["timestamp"], 1e-9)
            expected = self.config.adjustment_interval * self.config.target_block_seconds
            # Each bit doubles expected work. Round down the size of the change,
            # leaving a factor-of-two dead band to avoid oscillation.
            ratio = expected / elapsed
            step = int(math.log2(ratio))
            step = max(-self.config.max_adjustment, min(self.config.max_adjustment, step))
            following = max(self.config.min_difficulty,
                            min(self.config.max_difficulty, previous + step))
            result.update(next=following, adjusted=following != previous,
                          actual_seconds=elapsed, expected_seconds=expected,
                          adjustment_bits=following - previous)
        return result

    def submit(self, record):
        if not isinstance(record, dict) or not isinstance(record.get("payload"), dict):
            raise ValueError("Malformed transaction")
        registry, attended, seen = self.state()
        # Pending registrations do not grant attendance rights until confirmed.
        if record.get("payload", {}).get("type") == "attendance":
            if record["payload"].get("attendee_id") not in registry:
                raise ValueError("Attendee registration must be confirmed first")
        for existing in self.pending:
            apply_record(existing, registry, attended, seen)
        apply_record(record, registry, attended, seen)
        self.pending.append(deepcopy(record))

    def mine(self, miner="student-miner", timestamp=None):
        if not _text(miner):
            raise ValueError("Miner name cannot be empty")
        registry, attended, seen = self.state()
        valid, rejected = [], []
        for record in self.pending:
            try:
                apply_record(record, registry, attended, seen)
                valid.append(deepcopy(record))
            except ValueError as exc:
                rejected.append(str(exc))
        candidate_time = time.time() if timestamp is None else timestamp
        if not _timestamp(candidate_time) or candidate_time < self.blocks[-1]["timestamp"]:
            raise ValueError("Block timestamp must be finite and nondecreasing")
        block = {"index": len(self.blocks), "previous_hash": self.blocks[-1]["hash"],
                 "timestamp": candidate_time, "difficulty": self.difficulty_info()["next"],
                 "nonce": 0, "miner": miner, "transactions": valid}
        started = time.perf_counter()
        while True:
            candidate_hash = block_hash(block)
            if satisfies_pow(candidate_hash, block["difficulty"]):
                block["hash"] = candidate_hash
                break
            block["nonce"] += 1
        mining_seconds = time.perf_counter() - started
        self.accept_block(block)
        self.pending = []
        return {"block": deepcopy(block), "mining_seconds": mining_seconds,
                "rejected": rejected, "next_difficulty": self.difficulty_info()}

    def accept_block(self, block):
        fields = {"index", "previous_hash", "timestamp", "difficulty", "nonce",
                  "miner", "transactions", "hash"}
        if not isinstance(block, dict) or set(block) != fields:
            raise ValueError("Malformed block")
        if type(block["index"]) is not int or block["index"] != len(self.blocks):
            raise ValueError("Wrong block index")
        if block["previous_hash"] != self.blocks[-1]["hash"]:
            raise ValueError("Broken previous-hash link")
        if not _timestamp(block["timestamp"]) or block["timestamp"] < self.blocks[-1]["timestamp"]:
            raise ValueError("Invalid block timestamp")
        if type(block["difficulty"]) is not int or block["difficulty"] != self.difficulty_info()["next"]:
            raise ValueError("Incorrect difficulty for this height")
        if type(block["nonce"]) is not int or block["nonce"] < 0 or not _text(block["miner"]):
            raise ValueError("Invalid nonce or miner")
        if block["hash"] != block_hash(block) or not satisfies_pow(block["hash"], block["difficulty"]):
            raise ValueError("Invalid block hash or proof of work")
        if not isinstance(block["transactions"], list):
            raise ValueError("Invalid transaction list")
        registry, attended, seen = self.state()
        for record in block["transactions"]:
            apply_record(record, registry, attended, seen)
        self.blocks.append(deepcopy(block))
        included = {record["tx_id"] for record in block["transactions"]}
        self.pending = [record for record in self.pending
                        if isinstance(record, dict) and record.get("tx_id") not in included]

    def sessions_for(self, identity):
        registry, attended, _ = self.state()
        if identity not in registry:
            raise ValueError("Attendee is not registered on-chain")
        return sorted(session for person, session in attended if person == identity)

    def attendees_for(self, session):
        registry, attended, _ = self.state()
        identities = sorted(identity for identity, event in attended if event == session)
        return [{"attendee_id": identity, "name": registry[identity]["name"],
                 "email": registry[identity]["email"]} for identity in identities]

    def to_dict(self):
        return deepcopy({"config": asdict(self.config), "blocks": self.blocks,
                         "pending": self.pending})

    @classmethod
    def from_dict(cls, data):
        """Replay every block and signature rather than trusting a saved index."""
        config = Config(**data["config"])
        blocks = data["blocks"]
        if not isinstance(blocks, list) or not blocks:
            raise ValueError("Missing genesis block")
        chain = cls(config, blocks[0]["timestamp"])
        if not _timestamp(blocks[0]["timestamp"]) or chain.blocks[0] != blocks[0]:
            raise ValueError("Invalid genesis block or configuration")
        for block in blocks[1:]:
            chain.accept_block(block)
        for record in data["pending"]:
            chain.submit(record)
        return chain

    def validate(self):
        self.from_dict(self.to_dict())
        return True
