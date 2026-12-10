"""Local-only Studio HTTP application. Attendee private keys stay in the browser."""

from copy import deepcopy
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import parse_qs, urlparse
import uuid

from ..crypto import digest, load_wallet, new_key, public_pem, save_wallet
from .cluster import Cluster
from .lab import DifficultyLab
from .ledger import Ledger, block_hash, now_ms, registration, session, verify_proof


STATIC = Path(__file__).parent / "static"


class Studio:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.path = self.directory / "cluster.json"
        token_path = self.directory / "organizer-token.txt"
        if not token_path.exists():
            token = secrets.token_urlsafe(32)
            with token_path.open("x", encoding="utf-8") as stream:
                token_path.chmod(0o600)
                stream.write(token + "\n")
        self.token = token_path.read_text(encoding="utf-8").strip()
        if len(self.token) < 32:
            raise ValueError("Invalid organizer token file")
        organizer_path = self.directory / "organizer.pem"
        if not organizer_path.exists():
            save_wallet(organizer_path, new_key(), self.token)
        self.organizer = load_wallet(organizer_path, self.token)
        if self.path.exists():
            self.cluster = Cluster.load(self.path)
            if self.cluster.nodes[0].config["organizer_public_key"] != public_pem(self.organizer):
                raise ValueError("Organizer wallet does not match the network's pinned key")
        else:
            self.cluster = Cluster({"network_id": f"conference-{uuid.uuid4().hex}",
                                    "initial_difficulty": 10, "interval": 10,
                                    "target_seconds": 0.15,
                                    "organizer_public_key": public_pem(self.organizer)})
            current = now_ms()
            for identity, title, room in (("S1", "Digital payments & trust", "Lecture Theatre A"),
                                          ("S2", "Cryptography in practice", "Lab 204"),
                                          ("S3", "Consensus under pressure", "Lecture Theatre B")):
                self.cluster.broadcast(session(self.organizer, identity, title, room,
                                               current - 300_000, current + 86_400_000,
                                               self.network_id))
            self.cluster.mine()
            self.cluster.save(self.path)
        self.lab = DifficultyLab(self.directory / "experiments")

    @property
    def network_id(self):
        return self.cluster.nodes[0].config["network_id"]

    def state(self):
        with self.lock:
            index = self.cluster.leader()
            ledger = self.cluster.nodes[index]
            view = ledger.view()
            blocks = [{
                **{key: deepcopy(value) for key, value in block.items()
                   if key not in ("transactions", "config")},
                "records": len(block["transactions"]),
                "tx_summaries": [{
                    "tx_id": tx["tx_id"],
                    "type": tx["payload"]["type"],
                    "timestamp_ms": tx["payload"]["timestamp_ms"],
                    "attendee_id": tx["payload"].get("attendee_id"),
                    "name": tx["payload"].get("name"),
                    "session_id": tx["payload"].get("session_id"),
                    "title": tx["payload"].get("title"),
                } for tx in block["transactions"]],
            } for block in ledger.blocks]
            return {"network_id": self.network_id, "now_ms": now_ms(),
                    "config": ledger.config, "nodes": self.cluster.status(),
                    "view": view, "pending": deepcopy(ledger.pending),
                    "blocks": blocks, "events": deepcopy(self.cluster.events[-60:]),
                    "difficulty": ledger.difficulty_info(), "lab": self.lab.snapshot(),
                    "scope": "Three independent ledger states in one local process; simulated transport."}

    def submit(self, record):
        if not isinstance(record, dict):
            raise ValueError("Expected a signed transaction object")
        # Unknown top-level keys (including any private-key material) are rejected
        # by the ledger's strict transaction schema.
        payload = record.get("payload", {})
        if isinstance(payload, dict) and payload.get("type") == "attendance":
            with self.lock:
                events = self.cluster.nodes[self.cluster.leader()].view()["sessions"]
            event = next((event for event in events if event["session_id"] == payload.get("session_id")), None)
            current = now_ms()
            if event and not event["opens_ms"] <= current <= event["closes_ms"]:
                raise ValueError("This session is not currently open for check-in")
            timestamp = payload.get("timestamp_ms")
            if type(timestamp) is not int or abs(current - timestamp) > 120_000:
                raise ValueError("Check-in timestamp must be within two minutes of server time")
        with self.lock:
            try:
                return self.cluster.broadcast(record)
            finally:
                self.cluster.save(self.path)

    def mine(self, index=None):
        with self.lock:
            result = self.cluster.mine(index)
            self.cluster.save(self.path)
            return result

    def create_session(self, values):
        if not isinstance(values, dict) or set(values) != {"session_id", "title", "room", "opens_ms", "closes_ms"}:
            raise ValueError("Expected session ID, title, room, opening and closing times")
        record = session(self.organizer, **values, network_id=self.network_id)
        with self.lock:
            result = self.cluster.broadcast(record)
            self.cluster.save(self.path)
            return result

    def set_online(self, index, online):
        with self.lock:
            result = self.cluster.set_online(index, online)
            self.cluster.save(self.path)
            return result

    def receipt(self, tx_id):
        with self.lock:
            ledger = self.cluster.nodes[self.cluster.leader()]
            proof = ledger.proof_for(tx_id)
            record = next(record for block in ledger.blocks[1:] for record in block["transactions"]
                          if record["tx_id"] == tx_id)
            registry = ledger.view()["attendees"]
            payload = record["payload"]
            identity = payload.get("attendee_id")
            person = next((person for person in registry if person["attendee_id"] == identity), None)
            pem = person["public_key"] if person else ledger.config["organizer_public_key"]
            return {"receipt_version": 2, "network_id": self.network_id, "record": deepcopy(record),
                    "public_key": pem, **proof,
                    "trust_note": "An inclusion proof checks a claim against this header. "
                                  "Compare block_hash with a trusted node to establish chain membership."}

    def attack(self):
        """Probe disposable copies. The live ledger and wallets are never modified."""
        with self.lock:
            ledger = self.cluster.nodes[self.cluster.leader()]
            original = ledger.to_dict()
            outcomes = []

            def probe(name, action):
                try:
                    action()
                except ValueError as exc:
                    outcomes.append({"name": name, "blocked": True, "reason": str(exc)})
                else:
                    outcomes.append({"name": name, "blocked": False, "reason": "Unexpected acceptance"})

            fresh = registration(new_key(), "Attack probe", f"probe-{uuid.uuid4().hex}@example.edu",
                                 self.network_id)
            fresh["payload"]["name"] = "Changed after signing"
            fresh["tx_id"] = digest({"payload": fresh["payload"], "signature": fresh["signature"]})
            probe("Changed signed registration", lambda: Ledger.from_dict(original).submit(fresh))

            foreign = registration(new_key(), "Replay probe", "replay@example.edu", "a-different-network")
            probe("Cross-network replay", lambda: Ledger.from_dict(original).submit(foreign))

            corrupted = deepcopy(original)
            block = next(block for block in corrupted["blocks"][1:] if block["transactions"])
            block["transactions"][0]["payload"]["title"] = "Tampered title"
            probe("Edited confirmed block", lambda: Ledger.from_dict(corrupted))

            disposable = Ledger.from_dict(original)
            candidate = disposable.mine()["block"]
            candidate["target"] = "7" + "f" * 63
            candidate["hash"] = block_hash(candidate)
            probe("Miner chooses an easier target", lambda: Ledger.from_dict(original).accept_block(candidate))

            first_tx = original["blocks"][1]["transactions"][0]["tx_id"]
            inclusion = ledger.proof_for(first_tx)
            altered_leaf = hashlib.sha256(b"altered transaction").hexdigest()
            outcomes.append({"name": "Altered Merkle receipt", "blocked": not verify_proof(
                altered_leaf, inclusion["proof"], inclusion["tx_root"]),
                "reason": "Transaction leaf does not match the committed Merkle root"})
            unchanged = ledger.to_dict() == original
            self.cluster.event("attack", "Isolated attack probes completed", outcomes=outcomes,
                               live_chain_unchanged=unchanged)
            self.cluster.save(self.path)
            return {"outcomes": outcomes, "live_chain_unchanged": unchanged,
                    "all_blocked": all(outcome["blocked"] for outcome in outcomes)}

    def export(self):
        with self.lock:
            return {"exported_at_ms": now_ms(), "cluster": self.cluster.to_dict(),
                    "validation": self.cluster.validate(), "lab": self.lab.snapshot(),
                    "scope": "Local node simulation. No attendee private keys or organizer token included."}


class StudioServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, studio):
        self.studio = studio
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def respond(self, status, value, content_type="application/json; charset=utf-8"):
        body = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8") if not isinstance(value, bytes) else value
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def allowed_host(self):
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def admin(self):
        expected = "Bearer " + self.server.studio.token
        if not hmac.compare_digest(self.headers.get("Authorization", ""), expected):
            raise PermissionError("Unlock organizer controls using the token printed in your terminal")

    def do_GET(self):
        try:
            if not self.allowed_host():
                raise PermissionError("Use the local Studio address printed in your terminal")
            path = urlparse(self.path)
            if path.path == "/api/state":
                self.respond(200, self.server.studio.state())
            elif path.path == "/api/receipt":
                tx_id = parse_qs(path.query).get("tx_id", [""])[0]
                self.respond(200, self.server.studio.receipt(tx_id))
            elif path.path == "/api/export":
                self.admin()
                self.respond(200, self.server.studio.export())
            elif path.path in ("/", "/app.js", "/style.css"):
                name = "index.html" if path.path == "/" else path.path[1:]
                mime = {"index.html": "text/html", "app.js": "text/javascript", "style.css": "text/css"}[name]
                self.respond(200, (STATIC / name).read_bytes(), mime + "; charset=utf-8")
            else:
                self.respond(404, {"error": "Not found"})
        except PermissionError as exc:
            self.respond(403, {"error": str(exc)})
        except (ValueError, KeyError, TypeError, OSError) as exc:
            self.respond(400, {"error": str(exc)})

    def do_POST(self):
        try:
            if not self.allowed_host():
                raise PermissionError("Invalid local host")
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + self.headers["Host"]:
                raise PermissionError("Cross-origin requests are not allowed")
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_048_576:
                raise ValueError("Request body must be between 1 byte and 1 MiB")
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                raise ValueError("Expected application/json")
            values = json.loads(self.rfile.read(length))
            if not isinstance(values, dict):
                raise ValueError("Expected a JSON object")
            path = urlparse(self.path).path
            studio = self.server.studio
            if path == "/api/tx":
                result = studio.submit(values)
            else:
                self.admin()
                if path == "/api/mine":
                    result = studio.mine(values.get("node"))
                elif path == "/api/session":
                    result = studio.create_session(values)
                elif path == "/api/node":
                    result = studio.set_online(values.get("node"), values.get("online"))
                elif path == "/api/attack":
                    result = studio.attack()
                elif path == "/api/lab/start":
                    mode = values.get("mode", "epoch")
                    result = studio.lab.start(mode)
                elif path == "/api/lab/stop":
                    studio.lab.stop()
                    result = {"status": "stopping"}
                else:
                    self.respond(404, {"error": "Not found"})
                    return
            self.respond(200, result)
        except PermissionError as exc:
            self.respond(403, {"error": str(exc)})
        except (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError) as exc:
            self.respond(400, {"error": str(exc)})


def serve(directory="data/studio", port=8765):
    studio = Studio(directory)
    server = StudioServer(("127.0.0.1", port), studio)
    print(f"ConferenceChain Studio: http://127.0.0.1:{server.server_address[1]}", flush=True)
    print(f"Organizer token: {studio.token}", flush=True)
    print("Attendee wallets are created, encrypted and used inside the browser.", flush=True)
    print("Keep this terminal open. Ctrl+C stops the local server.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStudio stopped. Saved data is preserved.")
    finally:
        studio.lab.stop()
        server.server_close()
