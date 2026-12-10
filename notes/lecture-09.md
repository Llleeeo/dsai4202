# Lecture 9 · Blockchain Consensus Algorithms

What is a consensus algorithm:

a consensus algorithm is a decision-making mechanism that enables participants in a distributed system to agree on a common state or decision.

Proof of stake:

proof of stake is a consensus mechanism in which validators are selected to create new blocks based on their staked cryptocurrency and protocol rules.

What is Proof of work:

proof of work is a consensus mechanism in which miners compete to solve computational puzzles to create new blocks.

Advantage of PoS:

energy efficiency

economic security→ attackers must put their assets at risk

What is the nothing at stake problem:

validators supports multiple competing forks at little or no additional cost to maximize their rewards, disrupting consensus.

How to solve the nothing at stake problem:

slashing→ penalize malicious validators by confiscating part or all of their stake.

Random block selection:

random block selection uses a pseudo-random process weighted by the amount of staked cryptocurrency to select the next block validator.

Advantage→ randomness prevents the wealthiest validators from always being selected

Disadvantage→ wealthier validators still have a higher probability of being selected

Six steps of randomized block selection:

![Lecture 9 figure 1](figures/lecture-09-figure-01.png)

Coin age based selection:

coin age based selection selects validators based on the number of coins staked and the duration of which they have been held.

What is Casper:

casper is ethereum’s PoS consensus protocol designed to replace PoW and address the nothing at stake problem through economic penalties.

Three validator roles:

proposer→ proposes a new block

attester→ verifies and votes for blocks

aggregator→ aggregates attestations

What is Gasper:

gasper is ethereum’s consensus protocol that combines LMD-GHOST and casper FFG to provide liveness and safety.

LMD-GHOST→ selects the chain with the highest attestation weight

Casper FFG→ justifies and finalizes checkpoints through validator voting

LMD-GHOST→ latest message driven greedy heaviest observed sub tree

What is a checkpoint:

a checkpoint is the block in the first slot of an epoch, or the most recent preceding block if that slot is empty.

FFG vote contains two checkpoints:

source→ prior checkpoint

target→ current epoch checkpoint

Justified→ a checkpoint receives at least two-thirds of the required FFG voting weight through a valid link

Finalized→ a justified checkpoint becomes finalized when the next consecutive checkpoint is justified through the appropriate link.

What is BFT:

byzantine fault tolerance is the ability of a distributed system to reach consensus and continue operating correctly even when some nodes fail or behave maliciously.

Two objectives of BFT:

agreement→ all loyal generals obey the same order

validity→ if the commander is loyal, all loyal lieutenants obey the order sent by the commander

Lamport’s oral messages algorithm:

Three assumptions:

every message that is sent is delivered correctly

the receiver knows who sent the message

the absence of a message can be detected

Why is PBFT more practical:

PBFT reduces communication complexity to approximately O(n\^2), avoiding the expensive recursive message forwarding of OM(m)
