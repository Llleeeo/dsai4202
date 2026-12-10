"""Versioned, independently replayable conference ledger and small PoW engine.

Consensus uses committed millisecond timestamps and integer targets. Measured
hash rates and elapsed mining time are diagnostics, never trusted consensus data.
"""

import base64
from copy import deepcopy
import hashlib
import math
from fractions import Fraction
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from ..crypto import attendee_id, canonical, digest, public_pem


DEFAULT_CONFIG = {
    "network_id": "conferencechain-v2", "initial_difficulty": 12,
    "interval": 10, "target_seconds": 0.2, "min_bits": 1,
    "max_bits": 24, "retarget_limit": 4, "retarget_enabled": True,
    "organizer_public_key": None,
}
OPTIONAL_CONFIG = {"retarget_mode"}
RETARGET_MODES = ("epoch", "sliding")
BLOCK_FIELDS = {"height", "prev", "timestamp_ms", "target", "nonce", "miner",
                "tx_root", "transactions", "hash"}
MAX_FUTURE_MS = 120_000


class MiningCancelled(Exception):
    """Mining stopped before committing a block; pending records remain available."""


def now_ms():
    return time.time_ns() // 1_000_000


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _integer(value):
    return type(value) is int and value >= 0


def _hex(value):
    return (isinstance(value, str) and len(value) == 64
            and all(char in "0123456789abcdef" for char in value))


def _target(bits):
    return max(1, int(2 ** (256 - bits)) - 1)


def _bits(target):
    return 256 - math.log2(target + 1)


def _config(config):
    supplied = {} if config is None else config
    if not isinstance(supplied, dict) or set(supplied) - (set(DEFAULT_CONFIG) | OPTIONAL_CONFIG):
        raise ValueError("Unknown ledger configuration")
    result = {**DEFAULT_CONFIG, **supplied}
    if not _text(result["network_id"]):
        raise ValueError("Network ID is required")
    if type(result["retarget_enabled"]) is not bool:
        raise ValueError("retarget_enabled must be a boolean")
    if "retarget_mode" in result and result["retarget_mode"] not in RETARGET_MODES:
        raise ValueError("Retarget mode must be 'epoch' or 'sliding'")
    for key in ("initial_difficulty", "target_seconds", "min_bits", "max_bits", "retarget_limit"):
        value = result[key]
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"Invalid configuration: {key}")
    if not 1 <= result["min_bits"] <= result["initial_difficulty"] <= result["max_bits"] <= 24:
        raise ValueError("Difficulty bounds must satisfy 1 <= min <= initial <= max <= 24")
    if type(result["interval"]) is not int or result["interval"] < 2:
        raise ValueError("Retarget interval must be an integer >= 2")
    if not 0.001 <= result["target_seconds"] <= 86400:
        raise ValueError("Target block time must be between .001 and 86400 seconds")
    if not 1 <= result["retarget_limit"] <= 16:
        raise ValueError("Retarget factor must be between 1 and 16")
    if result["organizer_public_key"] is not None:
        _public_key(result["organizer_public_key"])
    return result


def _public_key(pem):
    try:
        key = serialization.load_pem_public_key(pem.encode("ascii"))
    except (ValueError, TypeError, AttributeError, UnicodeError) as exc:
        raise ValueError("Invalid public key") from exc
    if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
        raise ValueError("Expected an RSA public key of at least 2048 bits")
    return key


def sign_record(payload, private_key):
    """RSA-PSS with a 32-byte salt, matching browser WebCrypto."""
    payload = deepcopy(payload)
    signature = private_key.sign(canonical(payload), padding.PSS(
        mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    record = {"payload": payload, "signature": base64.b64encode(signature).decode("ascii")}
    record["tx_id"] = digest(record)
    return record


def verify_record(record, pem):
    try:
        if not isinstance(record, dict) or set(record) != {"payload", "signature", "tx_id"}:
            return False
        if not _hex(record["tx_id"]) or record["tx_id"] != digest({
                "payload": record["payload"], "signature": record["signature"]}):
            return False
        _public_key(pem).verify(base64.b64decode(record["signature"], validate=True),
                               canonical(record["payload"]), padding.PSS(
                                   mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
                               hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError, KeyError, UnicodeError):
        return False


def registration(private_key, name, email, network_id="conferencechain-v2", timestamp_ms=None):
    pem = public_pem(private_key)
    return sign_record({"type": "registration", "network_id": network_id,
                        "attendee_id": attendee_id(pem), "name": name, "email": email,
                        "public_key": pem,
                        "timestamp_ms": now_ms() if timestamp_ms is None else timestamp_ms}, private_key)


def attendance(private_key, session_id, network_id="conferencechain-v2", timestamp_ms=None):
    return sign_record({"type": "attendance", "network_id": network_id,
                        "attendee_id": attendee_id(public_pem(private_key)), "session_id": session_id,
                        "timestamp_ms": now_ms() if timestamp_ms is None else timestamp_ms}, private_key)


def session(private_key, session_id, title, room, opens_ms, closes_ms,
            network_id="conferencechain-v2", timestamp_ms=None):
    return sign_record({"type": "session", "network_id": network_id, "session_id": session_id,
                        "title": title, "room": room, "opens_ms": opens_ms, "closes_ms": closes_ms,
                        "timestamp_ms": now_ms() if timestamp_ms is None else timestamp_ms}, private_key)


def merkle_root(tx_ids):
    if any(not _hex(tx_id) for tx_id in tx_ids):
        raise ValueError("Invalid Merkle leaf")
    if not tx_ids:
        return hashlib.sha256(b"").hexdigest()
    level = [bytes.fromhex(tx_id) for tx_id in tx_ids]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256(level[i] + level[i + 1]).digest()
                 for i in range(0, len(level), 2)]
    return level[0].hex()


def merkle_proof(tx_ids, index):
    if type(index) is not int or not 0 <= index < len(tx_ids):
        raise ValueError("Invalid transaction index")
    merkle_root(tx_ids)  # Validate every leaf.
    proof = {"index": index, "count": len(tx_ids), "siblings": []}
    level = [bytes.fromhex(tx_id) for tx_id in tx_ids]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        proof["siblings"].append({"side": "left" if index % 2 else "right",
                                  "hash": level[index ^ 1].hex()})
        level = [hashlib.sha256(level[i] + level[i + 1]).digest()
                 for i in range(0, len(level), 2)]
        index //= 2
    return proof


def verify_proof(tx_id, proof, root):
    try:
        if not _hex(tx_id) or not _hex(root) or set(proof) != {"index", "count", "siblings"}:
            return False
        index, count = proof["index"], proof["count"]
        if type(index) is not int or type(count) is not int or not 0 <= index < count:
            return False
        current = bytes.fromhex(tx_id)
        for sibling in proof["siblings"]:
            side = "left" if index % 2 else "right"
            if count <= 1 or set(sibling) != {"side", "hash"} or sibling["side"] != side or not _hex(sibling["hash"]):
                return False
            other = bytes.fromhex(sibling["hash"])
            if count % 2 and index == count - 1 and other != current:
                return False
            current = hashlib.sha256(other + current if side == "left" else current + other).digest()
            index //= 2
            count = (count + 1) // 2
        return count == 1 and current.hex() == root
    except (ValueError, TypeError, KeyError):
        return False


def block_header(block):
    return {key: value for key, value in block.items() if key not in ("hash", "transactions")}


def block_hash(block):
    return digest(block_header(block))


def satisfies_pow(hash_hex, target):
    return _hex(hash_hex) and _hex(target) and int(hash_hex, 16) <= int(target, 16)


def block_work(target_hex):
    """Expected hashes (work) represented by a 256-bit hexadecimal target."""
    return (1 << 256) // (int(target_hex, 16) + 1)


def _header_template(header):
    """Pre-serialize fixed canonical header fragments around dynamic nonce and timestamp_ms."""
    expected = {"height", "miner", "nonce", "prev", "target", "timestamp_ms", "tx_root"}
    if set(header) != expected:
        raise ValueError("Unexpected block header fields")
    prefix = canonical({"height": header["height"], "miner": header["miner"]})[:-1] + b',"nonce":'
    mid = b"," + canonical({"prev": header["prev"], "target": header["target"]})[1:-1] + b',"timestamp_ms":'
    suffix = b"," + canonical({"tx_root": header["tx_root"]})[1:]
    return prefix, mid, suffix


class Ledger:
    def __init__(self, config=None, genesis_timestamp_ms=None):
        self.config = _config(config)
        timestamp = now_ms() if genesis_timestamp_ms is None else genesis_timestamp_ms
        if not _integer(timestamp):
            raise ValueError("Invalid genesis timestamp")
        genesis = {"height": 0, "prev": "0" * 64, "timestamp_ms": timestamp,
                   "target": "0" * 64, "nonce": 0, "miner": "genesis",
                   "tx_root": merkle_root([]), "transactions": [], "config": deepcopy(self.config)}
        genesis["hash"] = block_hash(genesis)
        self.blocks, self.pending = [genesis], []
        self._registry, self._sessions, self._attendance, self._seen = {}, {}, {}, set()
        self.last_dropped = []

    def _state(self):
        return (dict(self._registry), dict(self._sessions), dict(self._attendance), set(self._seen))

    def _apply(self, record, state, confirmed_ids, confirmed_sessions, reference_ms=None):
        registry, sessions, attended, seen = state
        if not isinstance(record, dict) or set(record) != {"payload", "signature", "tx_id"}:
            raise ValueError("Malformed transaction")
        payload = record["payload"]
        if not isinstance(payload, dict):
            raise ValueError("Malformed transaction payload")
        kind = payload.get("type")
        fields = {"type", "network_id", "timestamp_ms"}
        extras = {"registration": {"attendee_id", "name", "email", "public_key"},
                  "attendance": {"attendee_id", "session_id"},
                  "session": {"session_id", "title", "room", "opens_ms", "closes_ms"}}
        if not isinstance(kind, str) or kind not in extras or set(payload) != fields | extras[kind]:
            raise ValueError("Unknown transaction type or invalid fields")
        if payload["network_id"] != self.config["network_id"]:
            raise ValueError("Transaction belongs to a different network")
        if not _integer(payload["timestamp_ms"]):
            raise ValueError("Invalid transaction timestamp")
        if not _hex(record["tx_id"]) or record["tx_id"] in seen:
            raise ValueError("Repeated or invalid transaction ID")
        if kind == "registration":
            if not all(_text(payload[key]) for key in ("name", "email", "public_key", "attendee_id")):
                raise ValueError("Registration fields cannot be empty")
            pem = payload["public_key"]
            _public_key(pem)
            identity = payload["attendee_id"]
            if identity != attendee_id(pem) or identity in registry:
                raise ValueError("Identity mismatch or attendee already registered")
            if any(person["email"].strip().casefold() == payload["email"].strip().casefold()
                   for person in registry.values()):
                raise ValueError("Email or unique identifier already registered")
        elif kind == "session":
            if not all(_text(payload[key]) for key in ("session_id", "title", "room")):
                raise ValueError("Session fields cannot be empty")
            if (not _integer(payload["opens_ms"]) or not _integer(payload["closes_ms"])
                    or payload["opens_ms"] >= payload["closes_ms"]):
                raise ValueError("Session closing time must follow opening time")
            if payload["session_id"] in sessions:
                raise ValueError("Session ID already exists")
            pem = self.config["organizer_public_key"]
            if pem is None:
                raise ValueError("This network has no configured organizer")
        else:
            identity, session_id = payload["attendee_id"], payload["session_id"]
            if not _text(identity) or not _text(session_id):
                raise ValueError("Attendee and session IDs are required")
            if identity not in confirmed_ids:
                raise ValueError("Attendee registration must be confirmed in a previous block")
            if session_id not in confirmed_sessions:
                raise ValueError("Session must be confirmed in a previous block")
            if (identity, session_id) in attended:
                raise ValueError("Attendee has already checked in to this session")
            event = sessions[session_id]
            if not event["opens_ms"] <= payload["timestamp_ms"] <= event["closes_ms"]:
                raise ValueError("Attendance timestamp is outside the session window")
            if reference_ms is not None and payload["timestamp_ms"] < reference_ms - MAX_FUTURE_MS:
                raise ValueError("Attendance is too old for this block (120-second confirmation grace)")
            pem = registry[identity]["public_key"]
        if not verify_record(record, pem):
            raise ValueError("Invalid digital signature or transaction hash")
        if kind == "registration":
            registry[identity] = deepcopy(payload)
        elif kind == "session":
            sessions[payload["session_id"]] = deepcopy(payload)
        else:
            attended[(identity, session_id)] = deepcopy(payload)
        seen.add(record["tx_id"])

    def submit(self, record):
        state = self._state()
        for existing in self.pending:
            self._apply(existing, state, self._registry, self._sessions)
        self._apply(record, state, self._registry, self._sessions)
        if record["payload"]["timestamp_ms"] > now_ms() + MAX_FUTURE_MS:
            raise ValueError("Transaction timestamp is too far in the future")
        self.pending.append(deepcopy(record))
        return record["tx_id"]

    def difficulty_info(self):
        height = len(self.blocks) - 1
        previous = (int(self.blocks[-1]["target"], 16) if height
                    else _target(self.config["initial_difficulty"]))
        target = previous
        mode = self.config.get("retarget_mode", "epoch")
        interval = self.config["interval"]
        info = {"mode": mode, "previous": _bits(previous), "next": _bits(previous), "adjusted": False,
                "next_target": f"{target:064x}", "window_complete": False,
                "blocks_until_adjustment": interval - height % interval}
        if mode == "sliding":
            if height < 2:
                info["blocks_until_adjustment"] = 2 - height
                return info
            k = min(height, interval)
            target_ms = max(1, round(self.config["target_seconds"] * 1000))
            max_span = max(6 * target_ms, 1)
            elapsed = sum(
                min(max_span, max(1, self.blocks[i]["timestamp_ms"] - self.blocks[i - 1]["timestamp_ms"]))
                for i in range(height - k + 1, height + 1)
            )
            total_work = sum(block_work(self.blocks[i]["target"]) for i in range(height - k + 1, height + 1))
            desired_work = max(1, total_work * target_ms // elapsed)
            raw_target = max(1, (1 << 256) // desired_work - 1)
            limit = Fraction(str(self.config["retarget_limit"]))
            step_limit = min(limit, Fraction(3, 2))
            low_target = max(1, previous * step_limit.denominator // step_limit.numerator)
            high_target = previous * step_limit.numerator // step_limit.denominator
            target = max(low_target, min(high_target, raw_target))
            target = max(_target(self.config["max_bits"]), min(_target(self.config["min_bits"]), target))
            if not self.config["retarget_enabled"]:
                target = previous
            info.update(next=_bits(target), next_target=f"{target:064x}", adjusted=target != previous,
                        window_complete=(k == interval), blocks_until_adjustment=1,
                        actual_seconds=elapsed / 1000, expected_seconds=(k * target_ms) / 1000,
                        adjustment_factor=float(Fraction(target, previous)),
                        window_start_height=height - k, window_end_height=height)
            return info
        if height and height % interval == 0:
            elapsed = max(1, self.blocks[-1]["timestamp_ms"] - self.blocks[-1 - interval]["timestamp_ms"])
            expected = max(1, round(interval * self.config["target_seconds"] * 1000))
            factor = Fraction(elapsed, expected)
            limit = Fraction(str(self.config["retarget_limit"]))
            factor = max(1 / limit, min(limit, factor))
            target = previous * factor.numerator // factor.denominator
            target = max(_target(self.config["max_bits"]), min(_target(self.config["min_bits"]), target))
            if not self.config["retarget_enabled"]:
                target = previous
            info.update(next=_bits(target), next_target=f"{target:064x}", adjusted=target != previous,
                        window_complete=True, actual_seconds=elapsed / 1000,
                        expected_seconds=expected / 1000, adjustment_factor=float(factor),
                        window_start_height=height - interval, window_end_height=height)
        return info

    def _rebuild_pending(self, records, reference_ms=None):
        state, kept, dropped = self._state(), [], []
        for record in records:
            try:
                self._apply(record, state, self._registry, self._sessions, reference_ms)
                kept.append(deepcopy(record))
            except ValueError as exc:
                dropped.append({"tx_id": record.get("tx_id") if isinstance(record, dict) else None,
                                "reason": str(exc)})
        self.pending, self.last_dropped = kept, dropped
        return dropped

    def mine(self, miner="node-0", hash_rate=None, cancelled=None):
        if not _text(miner):
            raise ValueError("Miner name is required")
        if hash_rate is not None and (type(hash_rate) not in (int, float)
                                     or not math.isfinite(hash_rate) or hash_rate <= 0):
            raise ValueError("Hash rate limit must be positive and finite")
        if cancelled is not None and not callable(cancelled):
            raise ValueError("Cancellation signal must be a callable")

        def check_cancelled():
            if cancelled is not None and cancelled():
                raise MiningCancelled("Mining cancelled before block confirmation")

        check_cancelled()
        start_ts = max(now_ms(), self.blocks[-1]["timestamp_ms"])
        rejected = self._rebuild_pending(self.pending, start_ts)
        records = deepcopy(self.pending)
        block = {"height": len(self.blocks), "prev": self.blocks[-1]["hash"],
                 "timestamp_ms": start_ts,
                 "target": self.difficulty_info()["next_target"], "nonce": 0, "miner": miner,
                 "tx_root": merkle_root([record["tx_id"] for record in records]), "transactions": records}
        started, attempts = time.perf_counter(), 0
        # Header hashing is independent of transaction size; timestamp is part of
        # every attempted header, so a solution commits its actual discovery time.
        header = block_header(block)
        prefix, mid, suffix = _header_template(header)
        prev_ts = self.blocks[-1]["timestamp_ms"]
        target_bytes = bytes.fromhex(header["target"])
        expiry_ms = min((r["payload"]["timestamp_ms"] + MAX_FUTURE_MS
                         for r in records if r["payload"]["type"] == "attendance"), default=None)
        last_ts = None
        tail = b""
        while True:
            check_cancelled()
            if hash_rate is not None:
                target_elapsed = (attempts + 1) / hash_rate
                while True:
                    delay = target_elapsed - (time.perf_counter() - started)
                    if delay <= 0:
                        break
                    if delay > 0.002:
                        time.sleep(min(delay - 0.001, 0.05))
                    check_cancelled()
            ts = max(now_ms(), prev_ts)
            if expiry_ms is not None and ts > expiry_ms:
                dropped_mid = self._rebuild_pending(self.pending, ts)
                rejected.extend(dropped_mid)
                records = deepcopy(self.pending)
                tx_root = merkle_root([r["tx_id"] for r in records])
                block["transactions"] = records
                block["tx_root"] = tx_root
                header["tx_root"] = tx_root
                prefix, mid, suffix = _header_template(header)
                expiry_ms = min((r["payload"]["timestamp_ms"] + MAX_FUTURE_MS
                                 for r in records if r["payload"]["type"] == "attendance"), default=None)
                last_ts = None
            if ts != last_ts:
                tail = mid + str(ts).encode("ascii") + suffix
                last_ts = ts
            raw = hashlib.sha256(prefix + str(attempts).encode("ascii") + tail).digest()
            nonce = attempts
            attempts += 1
            if raw <= target_bytes:
                candidate = raw.hex()
                block.update(timestamp_ms=ts, nonce=nonce, hash=candidate)
                if block_hash(block) != candidate:
                    raise RuntimeError("Header template hash mismatch")
                break
        elapsed = time.perf_counter() - started
        check_cancelled()
        self.accept_block(block)
        return {"block": deepcopy(block), "mining_seconds": elapsed, "hashes": attempts,
                "attempts": attempts, "hash_rate": attempts / max(elapsed, 1e-9),
                "observed_hash_rate": attempts / max(elapsed, 1e-9), "rejected": rejected,
                "next_difficulty": self.difficulty_info()}

    def accept_block(self, block, *, check_wall_clock=True):
        if not isinstance(block, dict) or set(block) != BLOCK_FIELDS:
            raise ValueError("Malformed block")
        if type(block["height"]) is not int or block["height"] != len(self.blocks):
            raise ValueError("Wrong block height")
        if block["prev"] != self.blocks[-1]["hash"]:
            raise ValueError("Broken previous-hash link")
        if not _integer(block["timestamp_ms"]) or block["timestamp_ms"] < self.blocks[-1]["timestamp_ms"]:
            raise ValueError("Block timestamp must be nondecreasing")
        if check_wall_clock and block["timestamp_ms"] > now_ms() + MAX_FUTURE_MS:
            raise ValueError("Block timestamp is too far in the future")
        if block["target"] != self.difficulty_info()["next_target"]:
            raise ValueError("Incorrect target for this height")
        if not _integer(block["nonce"]) or not _text(block["miner"]):
            raise ValueError("Invalid nonce or miner")
        if not isinstance(block["transactions"], list):
            raise ValueError("Invalid transaction list")
        state = self._state()
        for record in block["transactions"]:
            self._apply(record, state, self._registry, self._sessions, block["timestamp_ms"])
            if record["payload"]["timestamp_ms"] > block["timestamp_ms"] + MAX_FUTURE_MS:
                raise ValueError("Transaction timestamp exceeds block time")
        expected_root = merkle_root([record["tx_id"] for record in block["transactions"]])
        if block["tx_root"] != expected_root:
            raise ValueError("Transaction Merkle root mismatch")
        if block["hash"] != block_hash(block) or not satisfies_pow(block["hash"], block["target"]):
            raise ValueError("Invalid block hash or proof of work")
        self.blocks.append(deepcopy(block))
        self._registry, self._sessions, self._attendance, self._seen = state
        included = {record["tx_id"] for record in block["transactions"]}
        remaining = [record for record in self.pending
                     if not isinstance(record, dict) or record.get("tx_id") not in included]
        self._rebuild_pending(remaining, block["timestamp_ms"])
        return True

    def chain_work(self):
        return sum(block_work(block["target"]) for block in self.blocks[1:])

    def replace_chain(self, blocks):
        if not isinstance(blocks, list) or not blocks or blocks[0] != self.blocks[0]:
            raise ValueError("Candidate chain has a different pinned genesis")
        candidate = self.from_dict({"format_version": 2, "config": self.config,
                                    "blocks": blocks, "pending": []})
        if candidate.chain_work() <= self.chain_work():
            return False
        # Preserve unconfirmed and orphaned records if valid on the new branch.
        records = self.pending + [record for block in self.blocks[1:] for record in block["transactions"]
                                  if record["tx_id"] not in candidate._seen]
        candidate._rebuild_pending(records, candidate.blocks[-1]["timestamp_ms"])
        self.blocks, self.pending = candidate.blocks, candidate.pending
        self._registry, self._sessions = candidate._registry, candidate._sessions
        self._attendance, self._seen = candidate._attendance, candidate._seen
        self.last_dropped = candidate.last_dropped
        return True

    def proof_for(self, tx_id):
        for block in self.blocks[1:]:
            ids = [record["tx_id"] for record in block["transactions"]]
            if tx_id in ids:
                return {"tx_id": tx_id, "block_height": block["height"], "block_hash": block["hash"],
                        "tx_root": block["tx_root"], "root": block["tx_root"],
                        "header": block_header(block), "proof": merkle_proof(ids, ids.index(tx_id))}
        raise ValueError("Transaction is not confirmed")

    def view(self):
        result = {"attendees": [], "sessions": [], "attendance": []}
        destination = {"registration": "attendees", "session": "sessions", "attendance": "attendance"}
        for block in self.blocks[1:]:
            ids = [record["tx_id"] for record in block["transactions"]]
            for index, record in enumerate(block["transactions"]):
                result[destination[record["payload"]["type"]]].append({
                    **deepcopy(record["payload"]), "tx_id": record["tx_id"],
                    "block_height": block["height"], "block_hash": block["hash"],
                    "tx_root": block["tx_root"], "proof": merkle_proof(ids, index)})
        return result

    def to_dict(self):
        return deepcopy({"format_version": 2, "config": self.config,
                         "blocks": self.blocks, "pending": self.pending})

    @classmethod
    def from_dict(cls, data):
        try:
            if not isinstance(data, dict) or set(data) != {"format_version", "config", "blocks", "pending"}:
                raise ValueError("Malformed v2 ledger file")
            if type(data["format_version"]) is not int or data["format_version"] != 2:
                raise ValueError("Unsupported ledger format; legacy data is not rewritten")
            blocks = data["blocks"]
            if not isinstance(blocks, list) or not blocks or not isinstance(data["pending"], list):
                raise ValueError("Missing genesis or malformed pending pool")
            ledger = cls(data["config"], blocks[0]["timestamp_ms"])
            if ledger.blocks[0] != blocks[0]:
                raise ValueError("Invalid genesis block or configuration")
            for block in blocks[1:]:
                ledger.accept_block(block)
            for record in data["pending"]:
                ledger.submit(record)
            return ledger
        except (KeyError, TypeError, AttributeError, OverflowError) as exc:
            raise ValueError("Malformed v2 ledger data") from exc

    def validate(self):
        restored = self.from_dict(self.to_dict())
        if restored._state() != self._state():
            raise ValueError("Cached state disagrees with replayed ledger")
        return True
