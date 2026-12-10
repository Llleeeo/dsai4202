"""Persistent interactive application using the same network and validation code."""

from pathlib import Path
import re

from .cli import locked, read_password
from .core import attendance, registration
from .crypto import attendee_id, load_wallet, new_key, public_pem, save_wallet
from .network import LocalNetwork


MENU = """
  1  Create wallet and register an attendee
  2  Sign and submit a session check-in
  3  Mine a block and confirm pending records
  4  Query sessions attended by a participant
  5  Query participants in a session
  6  View pending records
  7  View node status and next difficulty
  8  Validate blockchain and node agreement
  9  View block summaries
 10  Register using an existing wallet
  0  Save and exit
"""


def ask(label, default=None):
    suffix = f" [{default}]" if default is not None else ""
    answer = input(f"{label}{suffix}: ").strip()
    if not answer:
        if default is not None:
            return default
        raise ValueError(f"{label} cannot be empty")
    return answer


def choose_attendee(chain):
    registry, _, _ = chain.state()
    people = sorted(registry.values(), key=lambda person: (person["name"], person["attendee_id"]))
    if not people:
        raise ValueError("No confirmed attendees. Register an attendee and mine a block first")
    for number, person in enumerate(people, 1):
        print(f"  {number}. {person['name']} <{person['email']}>  ID={person['attendee_id'][:12]}...")
    selection = ask("Participant number or full attendee ID")
    if selection in registry:
        return selection
    if selection.isdigit() and 1 <= int(selection) <= len(people):
        return people[int(selection) - 1]["attendee_id"]
    raise ValueError("Choose a displayed participant number or a full registered attendee ID")


def run_menu(data_path):
    data_path = Path(data_path)
    # Only hold the file lock while accessing state, never while waiting for input.
    with locked(data_path):
        if not data_path.exists():
            LocalNetwork().save(data_path)
            print("Created a new network with 3 simulated nodes.")
        else:
            LocalNetwork.load(data_path)
            print("Loaded existing network.")
    print(f"CONFERENCECHAIN | Interactive application\nData: {data_path.resolve()}")
    print("Changes are saved after each successful operation. Choose 0 to exit.")
    last_wallet = None
    while True:
        print(MENU)
        try:
            choice = ask("Choose an action")
            if choice == "0":
                print("Goodbye. All successful changes are saved.")
                return
            if choice in ("1", "10"):
                name = ask("Attendee name")
                email = ask("Email or unique identifier")
                if choice == "1":
                    filename = re.sub(r"[^a-z0-9_-]+", "_", name.lower()).strip("_") or "attendee"
                    wallet = ask("New wallet path", f"wallets/{filename}.pem")
                    password = read_password("New wallet password: ")
                    if password != read_password("Confirm password: "):
                        raise ValueError("Passwords do not match")
                    key = new_key()
                    save_wallet(wallet, key, password)
                    print(f"Encrypted wallet saved to {wallet}. Keep the password to sign check-ins.")
                else:
                    wallet = ask("Wallet path", last_wallet)
                    key = load_wallet(wallet, read_password("Wallet password: "))
                last_wallet = wallet
                record = registration(key, name, email)
                with locked(data_path):
                    network = LocalNetwork.load(data_path)
                    network.broadcast(record)
                    network.save(data_path)
                print(f"Registration broadcast to {len(network.nodes)} nodes.")
                print(f"Attendee ID: {attendee_id(public_pem(key))}")
                print("Status: PENDING. Choose 3 to mine and confirm before checking in.")
            elif choice == "2":
                wallet = ask("Wallet path", last_wallet)
                session = ask("Session ID")
                key = load_wallet(wallet, read_password("Wallet password: "))
                record = attendance(key, session)
                with locked(data_path):
                    network = LocalNetwork.load(data_path)
                    network.broadcast(record)
                    network.save(data_path)
                last_wallet = wallet
                print(f"Signed check-in for {session} broadcast to {len(network.nodes)} nodes.")
                print("Status: PENDING. Choose 3 to confirm; queries show confirmed records only.")
            elif choice == "3":
                with locked(data_path):
                    network = LocalNetwork.load(data_path)
                    pending = len(network.nodes[0].pending)
                    print(f"Mining {pending} pending record(s)...", flush=True)
                    result = network.mine()
                    network.save(data_path)
                block = result["block"]
                print(f"Confirmed block #{block['index']} with {len(block['transactions'])} record(s).")
                print(f"Difficulty: {block['difficulty']} bits | Nonce: {block['nonce']} | "
                      f"Mining: {result['mining_seconds']:.6f}s")
                print(f"Hash: {block['hash']}")
                print(f"All {len(network.nodes)} nodes synchronized. "
                      f"Next difficulty: {result['next_difficulty']['next']} bits.")
            elif choice == "4":
                with locked(data_path):
                    chain = LocalNetwork.load(data_path).nodes[0]
                identity = choose_attendee(chain)
                # Reload after the prompt so a concurrent CLI command is reflected.
                with locked(data_path):
                    sessions = LocalNetwork.load(data_path).nodes[0].sessions_for(identity)
                print("Confirmed sessions: " + (", ".join(sessions) if sessions else "none"))
            elif choice == "5":
                session = ask("Session ID")
                with locked(data_path):
                    people = LocalNetwork.load(data_path).nodes[0].attendees_for(session)
                print(f"Confirmed participants in {session}: {len(people)}")
                for person in people:
                    print(f"  {person['name']} <{person['email']}> | {person['attendee_id']}")
            elif choice in ("6", "7", "8", "9"):
                with locked(data_path):
                    network = LocalNetwork.load(data_path)
                chain = network.nodes[0]
                if choice == "6":
                    print(f"Pending records: {len(chain.pending)}")
                    for record in chain.pending:
                        payload = record["payload"]
                        detail = payload.get("name", payload.get("session_id"))
                        print(f"  {payload['type']} | {detail} | attendee={payload['attendee_id'][:12]}...")
                elif choice == "7":
                    for node in network.status():
                        print(f"Node {node['node']}: height={node['height']}, pending={node['pending']}, "
                              f"next difficulty={node['difficulty']['next']} bits, "
                              f"tip={node['tip_hash'][:16]}...")
                    info = chain.difficulty_info()
                    if "actual_seconds" in info:
                        print(f"Last adjustment window: actual={info['actual_seconds']:.4f}s, "
                              f"expected={info['expected_seconds']:.4f}s; "
                              f"difficulty {info['previous']} -> {info['next']} bits")
                elif choice == "8":
                    network.validate()
                    print(f"PASS: all {len(network.nodes)} nodes validate and agree; "
                          f"{len(chain.blocks) - 1} confirmed blocks.")
                else:
                    for block in chain.blocks:
                        print(f"Block #{block['index']}: difficulty={block['difficulty']} bits, "
                              f"records={len(block['transactions'])}, nonce={block['nonce']}, "
                              f"hash={block['hash'][:16]}...")
            else:
                print("Choose a number from 0 to 10.")
        except (EOFError, KeyboardInterrupt):
            print("\nExited. All previously successful changes are saved.")
            return
        except (ValueError, OSError, KeyError, TypeError, AttributeError, OverflowError) as exc:
            print(f"Action failed: {exc}")
            print("You can correct the input and choose another action.")
