"""Command-line entry points. All output and demo labels are presentation-ready English."""

import argparse
from contextlib import contextmanager
import getpass
import json
import os
from pathlib import Path
import sys

try:
    import fcntl
except ImportError:
    fcntl = None
    import msvcrt

from .core import Config, attendance, registration
from .crypto import attendee_id, load_wallet, new_key, public_pem, save_wallet
from .network import LocalNetwork


def output(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def read_password(prompt="Password: "):
    if sys.stdin is not None and not sys.stdin.isatty():
        line = sys.stdin.readline()
        if not line:
            raise EOFError("End of input while reading password")
        return line.rstrip("\r\n")
    return getpass.getpass(prompt)


@contextmanager
def locked(path):
    """Serialize local CLI commands across the entire load/update/save cycle."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")
    with lock_path.open("a+b") as stream:
        if fcntl is not None:
            fcntl.flock(stream, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)
        else:
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b"\0")
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def parser():
    root = argparse.ArgumentParser(description="Blockchain conference registration (two-person scope)")
    root.add_argument("--data", default="data/network.json", help="Network JSON file")
    commands = root.add_subparsers(dest="command", required=True)
    studio = commands.add_parser("studio", help="Launch the local browser application and experiment lab")
    studio.add_argument("--directory", default="data/studio")
    studio.add_argument("--port", type=int, default=8765)
    receipt = commands.add_parser("verify-receipt", help="Verify a Studio receipt without running the server")
    receipt.add_argument("--file", required=True)
    receipt.add_argument("--trusted-block-hash", help="Optional hash obtained from an independently trusted node")
    experiment = commands.add_parser("verify-lab", help="Replay exported experiment PoW and retarget rules")
    experiment.add_argument("--file", required=True)
    commands.add_parser("menu", help="Open the interactive conference registration application")
    init = commands.add_parser("init", help="Create a new simulated network")
    init.add_argument("--nodes", type=int, default=3)
    init.add_argument("--difficulty", type=int, default=12, help="Leading zero BITS")
    init.add_argument("--interval", type=int, default=10)
    init.add_argument("--target-seconds", type=float, default=0.2)
    wallet = commands.add_parser("wallet", help="Create a password-encrypted RSA wallet")
    wallet.add_argument("--out", required=True)
    register = commands.add_parser("register", help="Broadcast a registration; mine to confirm")
    register.add_argument("--wallet", required=True)
    register.add_argument("--name", required=True)
    register.add_argument("--email", required=True)
    checkin = commands.add_parser("checkin", help="Sign and broadcast session attendance")
    checkin.add_argument("--wallet", required=True)
    checkin.add_argument("--session", required=True)
    mine = commands.add_parser("mine", help="Validate pending records, mine and broadcast a block")
    mine.add_argument("--miner", default="student-miner")
    mine.add_argument("--node", type=int, default=0)
    sessions = commands.add_parser("sessions", help="Query confirmed sessions for an attendee")
    sessions.add_argument("--attendee", required=True, help="Full attendee ID returned by wallet/register")
    attendees = commands.add_parser("attendees", help="Query confirmed participants in a session")
    attendees.add_argument("--session", required=True)
    for name in ("status", "validate", "chain", "pending"):
        commands.add_parser(name)
    submit = commands.add_parser("submit", help="Broadcast a signed transaction JSON file")
    submit.add_argument("--file", required=True)
    demo = commands.add_parser("demo", help="Run the complete scripted demonstration")
    demo.add_argument("--out", help="New/empty evidence directory; default: unique directory under data/")
    return root


def run(args):
    if args.command == "verify-lab":
        from .v2.receipt import verify_experiment
        result = verify_experiment(json.loads(Path(args.file).read_text(encoding="utf-8")))
        output(result)
        if not result["valid"]:
            raise ValueError("Experiment verification failed")
        return
    if args.command == "verify-receipt":
        from .v2.receipt import verify_receipt
        result = verify_receipt(json.loads(Path(args.file).read_text(encoding="utf-8")),
                                args.trusted_block_hash)
        output(result)
        if not result["valid"]:
            raise ValueError("Receipt verification failed")
        return
    if args.command == "studio":
        from .v2.app import serve
        serve(args.directory, args.port)
        return
    if args.command == "menu":
        from .menu import run_menu
        run_menu(args.data)
        return
    if args.command == "demo":
        from .demo import run_demo
        run_demo(args.out)
        return
    if args.command == "wallet":
        password = read_password("New wallet password: ")
        if password != read_password("Confirm password: "):
            raise ValueError("Passwords do not match")
        key = new_key()
        save_wallet(args.out, key, password)
        output({"wallet": args.out, "attendee_id": attendee_id(public_pem(key))})
        return
    with locked(args.data):
        if args.command == "init":
            if Path(args.data).exists():
                raise ValueError("Network file already exists; choose a new --data path")
            network = LocalNetwork(Config(initial_difficulty=args.difficulty,
                                          adjustment_interval=args.interval,
                                          target_block_seconds=args.target_seconds), args.nodes)
            network.save(args.data)
            output(network.status())
            return
        if not Path(args.data).exists():
            raise ValueError("Network does not exist; run init first")
        network = LocalNetwork.load(args.data)
        chain = network.nodes[0]
        if args.command in ("register", "checkin"):
            key = load_wallet(args.wallet, read_password("Wallet password: "))
            record = (registration(key, args.name, args.email) if args.command == "register"
                      else attendance(key, args.session))
            network.broadcast(record)
            network.save(args.data)
            output({"status": "pending", "attendee_id": record["payload"]["attendee_id"],
                    "tx_id": record["tx_id"], "broadcast_nodes": len(network.nodes)})
        elif args.command == "submit":
            record = json.loads(Path(args.file).read_text(encoding="utf-8"))
            network.broadcast(record)
            network.save(args.data)
            output({"status": "pending", "tx_id": record["tx_id"]})
        elif args.command == "mine":
            result = network.mine(args.miner, args.node)
            network.save(args.data)
            output(result)
        elif args.command == "sessions":
            output({"attendee_id": args.attendee, "sessions": chain.sessions_for(args.attendee)})
        elif args.command == "attendees":
            output({"session_id": args.session, "attendees": chain.attendees_for(args.session)})
        elif args.command == "status":
            output(network.status())
        elif args.command == "validate":
            network.validate()
            output({"valid": True, "synchronized_nodes": len(network.nodes),
                    "confirmed_blocks": len(chain.blocks) - 1})
        elif args.command == "chain":
            output(chain.blocks)
        elif args.command == "pending":
            output(chain.pending)


def main():
    args = parser().parse_args()
    try:
        run(args)
    except (EOFError, KeyboardInterrupt):
        print("\nExited. Previously saved changes are preserved.")
        return 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0
